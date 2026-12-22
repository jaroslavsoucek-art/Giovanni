#!/usr/bin/env python3
"""Autonomy profile — the decision half of pre-edit-confirm.sh and stop-autocommit.sh.

Giovanni's default is "never commit unless asked": the principal reviews and
commits. That default assumes the principal reads diffs. An instance run by
someone who does not — or one that runs headless every morning — loses its
state between sessions or never commits at all. The autonomy profile makes the
split explicit, per path, in docs/governance.config.yaml:

  autonomy.auto_commit_paths  globs the Stop hook commits on its own (working state)
  autonomy.confirm_paths      globs that are canon: an Edit/Write there asks first,
                              a headless run may not touch them at all, and the
                              Stop hook never commits them — it puts them in the inbox
  autonomy.auto_push          push after an automatic commit (a private backup remote)

Globs use fnmatch on the repo-relative POSIX path: `*` crosses directories, so
`cases/*` and `cases/**` mean the same. Empty profile = both hooks are no-ops.

Subcommands:
  confirm-gate   stdin PreToolUse JSON → permissionDecision ask (interactive) or
                 deny (headless) for a confirm path; nothing otherwise
  autocommit     commit the auto paths now (the Stop hook runs this in the background)
  backup-check   an inbox item when an automatic backup started and never finished (session start)
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PLUGIN / "scripts"))
import gconfig  # noqa: E402

# Windows starts a program with one string of at most 32,767 characters. Half of that leaves room
# for git's own options, for quotes, and for characters that count twice there.
ARGV_LIMIT = 16000
FINDING = re.compile(r"\[(?:CRITICAL|HIGH|MEDIUM|LOW)\] \[([\w.-]+)\] ")
# What these find does its damage by being committed. Every other lint finding is about order.
LEAK_CHECKS = {"pii-scan", "domain-leak"}


def _rel(repo: Path, path: str) -> str | None:
    p = Path(path)
    if not p.is_absolute():
        p = repo / p
    try:
        return p.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return None


def matches(rel: str, globs) -> bool:
    return any(fnmatch.fnmatchcase(rel, g) or fnmatch.fnmatchcase(rel, g.rstrip("/*") + "/*")
               or rel == g.rstrip("/*") for g in (globs or []))


def confirm_gate() -> int:
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    ti = d.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if not path:
        return 0
    repo = gconfig.repo_root()
    rel = _rel(repo, path)
    if rel is None:
        return 0
    cfg = gconfig.config(repo)["autonomy"]
    if not matches(rel, cfg["confirm_paths"]):
        return 0
    if gconfig.headless():
        decision, reason = "deny", (
            f"{rel} is a confirm path (autonomy.confirm_paths) and this is a headless run: "
            "nobody is here to confirm. Put the proposed change in the inbox "
            "(scripts/inbox.py add --kind canon-patch …) instead.")
    else:
        decision, reason = "ask", (
            f"{rel} is a confirm path (autonomy.confirm_paths): canon changes only with the "
            "principal's explicit OK for this edit.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))
    return 0


def _git(repo: Path, *args, check=False, env=None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, encoding="utf-8",
                          check=check, env=env)


def _busy(repo: Path) -> bool:
    gd = Path(_git(repo, "rev-parse", "--absolute-git-dir").stdout.strip() or ".git")
    return any((gd / m).exists() for m in ("MERGE_HEAD", "rebase-merge", "rebase-apply",
                                            "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG"))


def _changed(repo: Path) -> dict[str, str]:
    """Changed and untracked files, each with git's two status letters (index, working tree).
    A rename is a deletion and a new file."""
    out = _git(repo, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all").stdout
    return {e[3:]: e[:2] for e in out.split("\0") if e}


def _error(r: subprocess.CompletedProcess) -> str:
    """What a failed git command said, on one line, from the first error on."""
    lines = [ln.strip() for ln in (r.stdout + "\n" + r.stderr).splitlines() if ln.strip()]
    first = next((n for n, ln in enumerate(lines) if FINDING.match(ln) or re.match(r"(error|fatal)\b", ln)), 0)
    return " ".join(lines[first:])[:220] or f"git exited with {r.returncode}"


def _on_files(repo: Path, args: list[str], files: list[str]) -> str:
    """`git <args> -- <files>`, in as many calls as a Windows command line needs. A call that
    fails does not stop the ones after it; the first error comes back, or "". The names are
    literal, or `x [1].md` would bring in `x 1.md` as well, which may be canon."""
    calls: list[list[str]] = [[]]
    size = 0
    for f in files:
        if size + len(f) + 3 > ARGV_LIMIT:
            calls.append([])
            size = 0
        calls[-1].append(f)
        size += len(f) + 3
    failed = [r for c in calls if c and (r := _git(repo, "--literal-pathspecs", *args, "--", *c)).returncode]
    return _error(failed[0]) if failed else ""


def _past_lint(repo: Path, *args) -> tuple[str, list[str]]:
    """Run a commit or a push of the backup. Returns what stopped it ("" = nothing) and what its
    lint gate found.

    The gate decides what may become canon. A backup is a copy of what is there, tidy or not: a
    finding is reported and the same command runs again without the gate. As long as a finding
    stopped it, the instance with the most to tidy was the one with no backup. A leak check does
    stop it, because there the commit itself is the damage."""
    r = _git(repo, *args)
    findings = [ln for ln in (r.stdout + r.stderr).splitlines() if FINDING.match(ln)]
    leaks = [ln for ln in findings if FINDING.match(ln)[1] in LEAK_CHECKS]
    if r.returncode and findings and not leaks:
        r = _git(repo, *args, env={**os.environ, "GIOVANNI_SKIP_LINT": "1"})
    return (leaks[0][:220] if leaks else _error(r)) if r.returncode else "", findings


def _lock(repo: Path, cfg_all: dict):
    """The open lock file, or None while another backup runs."""
    import filelock  # noqa: E402 — scripts/ is on sys.path (top of file)
    mem = repo / cfg_all["memory_dir"]
    mem.mkdir(parents=True, exist_ok=True)
    lock = open(mem / ".autocommit.lock", "a+")
    return lock if filelock.lock(lock, blocking=False) else None


def _note(repo: Path) -> tuple[Path, str, str]:
    """The note that is there from the start of a backup to its end: the file, since when, and what
    stopped it ("" and "" without one)."""
    path = Path(_git(repo, "rev-parse", "--absolute-git-dir").stdout.strip()) / "giovanni-backup-unfinished"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    since, why = (lines + ["", ""])[:2]
    return path, since, why


def autocommit() -> int:
    repo = gconfig.repo_root()
    cfg_all = gconfig.config(repo)
    cfg = cfg_all["autonomy"]
    if not cfg["auto_commit_paths"] and not cfg["confirm_paths"]:
        return 0
    if _git(repo, "rev-parse", "--verify", "-q", "HEAD").returncode != 0 and not _changed(repo):
        return 0
    lock = _lock(repo, cfg_all)
    if lock is None:
        return 0  # another turn's backup is running; it will pick these files up
    # The hook runs this in the background and throws its output away, so nobody sees what stops
    # it. That is why the note comes first and goes away only at the end; backup_check reads it.
    note, since, _ = _note(repo)
    since = since or f"{dt.datetime.now():%Y-%m-%d %H:%M}"
    note.write_text(f"{since}\nit was stopped before the end\n", encoding="utf-8")
    try:
        if os.name == "nt" and not _git(repo, "config", "core.longpaths").stdout.strip():
            # Without it git on Windows passes over a path of more than 260 characters, a whole folder
            # of them without an error. In the project's git config, not only for this run, or every
            # other `git status` calls the saved files deleted.
            _git(repo, "config", "core.longpaths", "true")
        if _busy(repo):
            raise RuntimeError("an unfinished merge, rebase, cherry-pick, revert or bisect is in the way")
        _backup(repo, cfg_all)
    except Exception as e:
        note.write_text(f"{since}\n{type(e).__name__}: {e}\n", encoding="utf-8")
        raise
    note.unlink(missing_ok=True)
    return 0


def backup_check() -> int:
    repo = gconfig.repo_root()
    cfg_all = gconfig.config(repo)
    from inbox import Inbox  # noqa: E402
    _, since, why = _note(repo)
    if since > f"{dt.datetime.now() - dt.timedelta(hours=1):%Y-%m-%d %H:%M}" and _lock(repo, cfg_all) is None:
        return 0  # it is running right now
    with Inbox(repo).locked() as box:
        _report(box, "autocommit:unfinished", since and f"No automatic backup since {since}: {why[:220]}",
                "run the plugin's `hooks/lib/autonomy.py autocommit` and fix what it prints")
    return 0


def _report(box, key: str, problem: str, on_yes: str, kind: str = "warning", priority: str = "high") -> None:
    """An open item as long as there is a problem, none once there is not."""
    if problem:
        box.add(kind, problem, key=key, source="autocommit", priority=priority, on_yes=on_yes)
    else:
        box.close(key, "done", "the backup went through")


def _confirm_items(box, confirm: list[str], globs: list[str]) -> None:
    """One question per confirm path, not per file: a skill is thirty files and one decision."""
    keep = set()
    for glob in globs:
        files = [f for f in confirm if matches(f, [glob])]
        confirm = [f for f in confirm if not matches(f, [glob])]
        if not files:
            continue
        what = files[0]
        key = f"autocommit:confirm:{what}"
        text = f"Uncommitted change in `{what}` (a confirm path) waits for your OK."
        if len(files) > 1:
            what = os.path.commonpath(files).replace("\\", "/") or glob
            # The key names the exact files, so that a "no" does not cover a change made later.
            key = f"autocommit:confirm:{what}:" + hashlib.sha1("\n".join(files).encode()).hexdigest()[:8]
            text = f"{len(files)} uncommitted changes under `{what}` (a confirm path) wait for your OK."
        keep.add(key)
        box.add("canon-change", text, key=key, source="autocommit-confirm", ref=what,
                on_yes=f"show what changed under `{what}` (git status, git diff), then commit it with a docs: message")
    box.sync_source("autocommit-confirm", keep, "committed, reverted, or asked together with others")


def _backup(repo: Path, cfg_all: dict) -> None:
    from inbox import Inbox  # noqa: E402
    cfg = cfg_all["autonomy"]
    changed = _changed(repo)
    # The indexes that the pre-commit hook writes and stages. A change there is nobody's work: not
    # canon that waits for an OK, and after a blocked commit not something "staged by hand".
    generated = [f"{cfg_all['knowledge_dir']}/INDEX.md", f"{cfg_all['memory_dir']}/MAP.md",
                 f"{cfg_all['deliverables_dir']}/REGISTRY.md"]
    confirm = sorted(f for f in changed if matches(f, cfg["confirm_paths"]) and f not in generated)
    # `~$name.docx` exists while the document is open, and Windows lets nobody read it.
    auto = sorted(f for f in changed if matches(f, cfg["auto_commit_paths"]) and not matches(f, cfg["confirm_paths"])
                  and not f.rpartition("/")[2].startswith("~$"))
    with Inbox(repo).locked() as box:
        _confirm_items(box, confirm, cfg["confirm_paths"])
    if not auto:
        return

    # -z, or git writes `ř` in a name as `\305\231` and the name is not in any list.
    staged = _git(repo, "diff", "--cached", "--name-only", "--no-renames", "-z").stdout.split("\0")
    by_hand = sorted({f for f in staged if f} - {*auto, *generated})
    if by_hand:
        with Inbox(repo).locked() as box:
            _report(box, "autocommit:staged", f"Automatic backup skipped: {len(by_hand)} file(s) staged by hand "
                    f"({by_hand[0]}…).", "commit or unstage them")
        return

    # --ignore-errors: a file that another program keeps to itself stays out, the rest is saved.
    left_out = _on_files(repo, ["add", "-A", "--ignore-errors"], [f for f in auto if changed[f][1] != " "])
    stopped, findings = left_out, []
    if _git(repo, "diff", "--cached", "--quiet").returncode:
        groups = sorted({f.split("/")[0] + ("/" if "/" in f else "") for f in auto})
        msg = f"{cfg['commit_prefix']} session state — {', '.join(groups)} ({len(auto)} files)"
        stopped, findings = _past_lint(repo, "commit", "-q", "-m", msg)
        if stopped:
            _on_files(repo, ["reset", "-q"], [*auto, *generated])
    with Inbox(repo).locked() as box:
        _report(box, "autocommit:blocked", stopped and f"Automatic backup blocked: {stopped}",
                "fix the cause; the next turn tries again")
        if stopped:
            return
        _report(box, "autocommit:left-out", left_out and f"Automatic backup left something out: {left_out}",
                "close the program that holds the file, or fix what git says; the next turn tries again")
        _report(box, "autocommit:lint", findings and not cfg_all["inbox"]["lint_to_inbox"]
                and f"Backup saved with {len(findings)} open lint finding(s): {findings[0][:220]}",
                "run the lint and fix the findings", "hygiene", "normal")
        for key in ("autocommit:staged", "autocommit:unfinished"):
            _report(box, key, "", "")
    if cfg["auto_push"]:
        if _git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}").returncode == 0:
            stopped, _ = _past_lint(repo, "push", "-q")
            with Inbox(repo).locked() as box:
                _report(box, "autocommit:push", stopped and f"Backup push failed: {stopped}",
                        "fix the cause; the next backup pushes again")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "confirm-gate":
        sys.exit(confirm_gate())
    if cmd in ("autocommit", "backup-check"):
        try:
            sys.exit(autocommit() if cmd == "autocommit" else backup_check())
        except Exception as e:  # noqa: BLE001 — never break a session over a backup
            print(f"{cmd}: {e!r}", file=sys.stderr)
            sys.exit(0)
    sys.stderr.write(__doc__)
    sys.exit(2)
