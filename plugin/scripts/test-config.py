#!/usr/bin/env python3
"""Test for the settings: environment, then docs/governance.config.yaml, then the default.

Run by scripts/run-lint-fixtures.sh (pre-push + CI). It holds what the config template promises
and no fixture can see:

  - every key of the template can be overridden with GIOVANNI_<KEY>, also one the lint has no
    default for. Such a key used to crash the reader, and with it the hooks that ask it: the
    gate on the confirm paths and the own-changes guard exited 0 and let everything through
  - the write gate, which reads its one key without PyYAML, understands every way to write the
    list. With one channel per line it saw none, and asked where it should have denied
  - shell code reads the config too. A project whose folders, file names and limits are set in
    the config and nowhere else gets its map, index and registry rebuilt after an edit and in a
    commit, a stale one is a finding, and the session-start hooks find its files. Shell code used
    to know the environment and the default only, so all of that was silent
  - no Python script has a folder of its own: the PII scan missed the learned files of a renamed
    memory_dir, and two hints sent the agent to a folder the project does not have
  - init scaffolds into the folders of the config, and another run adds nothing beside them: a
    project that had renamed its constitution, as the setup guide suggests, got a blank second one
  - the audit dates that init seeds, and those of the bundled example, are in the form the
    session-start hook reads: the example had them in prose, and was never overdue
  - a frozen project (snapshot_date) is as old as it was on its day, at session start as in the lint
  - without PyYAML, or with a config nobody can read, the defaults apply and no hook fails
  - a setting is read through giovanni_config (hooks/lib/env.sh), with the default the template
    shows. This is what keeps the next script from reading the environment only

Works in temporary projects. Synthetic test domain only (docs/test-domain.md).

Exit 0 = all assertions hold · 1 = a failure (listed on stdout).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
TEMPLATE = PLUGIN / "templates" / "governance.config.template.yaml"
sys.path[:0] = [str(PLUGIN / "scripts"), str(PLUGIN / "hooks" / "lib")]
import write_gate  # noqa: E402
from lint import DEFAULT_CONFIG, load_config  # noqa: E402

FAILS: list[str] = []
# GIT_*: in a hook, GIT_DIR may name the real repository.
CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIOVANNI_", "GIT_")) and k != "CLAUDE_PROJECT_DIR"}


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def find_bash():
    """The bash that runs the hooks, or None. Why not a bare "bash": test-external-write-gate.py."""
    path = shutil.which("bash")
    return None if path and os.name == "nt" and "system32" in path.lower() else path


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))              # not write_text: CRLF on Windows


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def git(repo: Path, *args: str, **extra_env: str):
    return subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          cwd=str(repo), env=dict(CLEAN_ENV, **extra_env), capture_output=True, text=True, encoding="utf-8")


def project(path: Path, config: str, files: dict[str, str] | None = None, branch: str = "main") -> Path:
    for name, text in {"docs/governance.config.yaml": config, **(files or {})}.items():
        write(path / name, text)
    git(path, "init", "-q")
    git(path, "config", "core.autocrlf", "false")
    git(path, "symbolic-ref", "HEAD", f"refs/heads/{branch}")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "init")
    return path


def shell(repo: Path, script: str, *args: str, stdin: str = "", **extra_env: str):
    env = dict(CLEAN_ENV, CLAUDE_PLUGIN_ROOT=PLUGIN.as_posix(), CLAUDE_PROJECT_DIR=str(repo),
               GIOVANNI_PYTHON=Path(sys.executable).as_posix(), **extra_env)
    return subprocess.run([find_bash(), (PLUGIN / script).as_posix(), *args], input=stdin, cwd=str(repo),
                          env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)


def hook(repo: Path, name: str, event: dict | None = None, **extra_env: str):
    """The way Claude Code runs it."""
    return shell(repo, f"hooks/{name}", stdin=json.dumps(event or {}), **extra_env)


def python(repo: Path, script: str, *args: str, stdin: str = "", **extra_env: str):
    return subprocess.run([sys.executable, str(PLUGIN / script), *args], input=stdin, cwd=str(repo),
                          env=dict(CLEAN_ENV, GIOVANNI_REPO_ROOT=str(repo), **extra_env), capture_output=True, text=True, encoding="utf-8", timeout=60)


def edited(path: Path) -> dict:
    return {"tool_name": "Edit", "tool_input": {"file_path": str(path)}}


def template_settings() -> dict:
    """Every top-level key the template offers, also a commented-out one, with the value it shows."""
    text = TEMPLATE.read_text(encoding="utf-8")
    shown = dict(re.findall(r"(?m)^# ([a-z][a-z0-9_]*):(.*)$", text))
    return {**{k: yaml.safe_load(v) for k, v in shown.items()}, **yaml.safe_load(text)}


def test_every_key_from_the_environment(tmp: Path) -> None:
    offered = template_settings()
    for key in ("memory_dir", "readonly_channels", "main_branch", "branch_warn_threshold"):
        check(key in offered, f"the template no longer offers {key}")
    repo = project(tmp / "template", TEMPLATE.read_text(encoding="utf-8"))
    path = repo / "docs" / "governance.config.yaml"
    for key, value in offered.items():
        kind = DEFAULT_CONFIG.get(key, value)
        if isinstance(kind, dict) or key == "schedule":
            continue                                    # structured blocks are file-only
        raw, want = (("false", False) if isinstance(kind, bool) else ("7", 7) if isinstance(kind, int)
                     else ("0.5", 0.5) if isinstance(kind, float) else ("a, b", ["a", "b"]) if isinstance(kind, list)
                     else ("other", "other"))
        path.write_text(yaml.safe_dump({key: value}), encoding="utf-8")
        name = f"GIOVANNI_{key.upper()}"
        os.environ[name] = raw
        try:
            got = load_config(repo)[key]
        except Exception as e:  # noqa: BLE001 — the crash is what this test is about
            got = repr(e)
        finally:
            del os.environ[name]
        check(got == want, f"{name}={raw} over {key} in the config: expected {want!r}, got {got!r}")


def test_demoted_channels(tmp: Path) -> None:
    path = tmp / "channels" / "docs" / "governance.config.yaml"
    os.environ["GIOVANNI_REPO_ROOT"] = str(tmp / "channels")
    try:
        for text in ("[slack, teams]", "", "[]", "\n  - slack\n  - teams", "\n- slack\n- teams", """ ["slack", 'teams']  # demoted""",
                     "\n  - slack   # after a misfire\n\n  # both of them\n  - 'teams'", "\n  [slack,\n   teams]", "[slack]\r"):
            write(path, f"memory_dir: memory\nreadonly_channels: {text}\n\n# ---- Git ----\nown_changes_guard: true\n")
            want = yaml.safe_load(path.read_bytes())["readonly_channels"] or []
            check(write_gate.readonly_channels() == want, f"readonly_channels: {text!r}: the write gate reads {write_gate.readonly_channels()}, YAML {want}")
        write(path, TEMPLATE.read_text(encoding="utf-8"))
        check(write_gate.readonly_channels() == [], f"the write gate reads channels from the template: {write_gate.readonly_channels()}")
    finally:
        del os.environ["GIOVANNI_REPO_ROOT"]


def test_gates_with_an_override(tmp: Path) -> None:
    repo = project(tmp / "gates", TEMPLATE.read_text(encoding="utf-8") + '\nautonomy:\n  confirm_paths: ["knowledge/*"]\n')
    demoted = {"GIOVANNI_READONLY_CHANNELS": "slack"}
    p = hook(repo, "pre-edit-confirm.sh", edited(repo / "knowledge" / "k.md"), **demoted)
    check('"ask"' in p.stdout, f"a demoted channel in the environment switched the confirm gate off: {p.stderr.strip()[-200:]}")
    p = hook(repo, "git-own-changes-guard.sh", {"tool_name": "Bash", "tool_input": {"command": "git add -A"}, "cwd": str(repo)}, **demoted)
    check(p.returncode == 2, f"a demoted channel in the environment switched the own-changes guard off: {p.stderr.strip()[-200:]}")
    write(repo / "docs/governance.config.yaml", "readonly_channels:\n  - slack\n")
    p = hook(repo, "block-external-writes.sh", {"tool_name": "mcp__slack__slack_send_message", "tool_input": {}})
    check('"deny"' in p.stdout, f"a write on a channel demoted in the config is not denied: {p.stdout.strip()[:200]}")


# ---------------------------------------------------------------------------
# A project that renamed everything, in the config and nowhere else

def ago(days: int) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


RENAMED = """\
memory_dir: notes/              # the slash people write
knowledge_dir: docs/handbook    # two levels down
deliverables_dir: outbox
constitution_file: principles.md
l1_file: NOW.md
l1_limit: 5
strike_ratio_max: 0.5
audit_full_cadence_days: 100
audit_light_cadence_days: 3
branch_warn_threshold: 2
main_branch: trunk
"""
SHARD = "---\nslug: {0}\nstatus: active\nowner: alex-park\nlast_touch: {1}\nkey_stakeholders: [alex-park]\n---\n\n# {0}\n"


def renamed_files() -> dict[str, str]:
    return {
        "CLAUDE.md": "# Lattice Finance\n",
        "notes/NOW.md": "# Now\n\n~~done~~\n" + "- a line\n" * 5,
        "notes/audit_state.md": f"# Memory audit state\n\n- last_audit_full: {ago(50)}\n- last_audit_light: {ago(5)}\n",
        "notes/digest_state.md": f"# Digest state\n\n## Last run\n\n- timestamp: {ago(9)}T08:00:00Z\n",
        "notes/topics/pricing-v2.md": SHARD.format("pricing-v2", ago(1)),
        "notes/MAP.md": "",
        "docs/handbook/principles.md": "# Principles {#principles}\n",
        "docs/handbook/INDEX.md": "",
        "outbox/_registry.yaml": "entries:\n  - file: memo.md\n    status: sent\n    type: document\n    date: '2026-06-10'\n",
        "outbox/memo.md": "# Memo\n",
    }


def test_generators(tmp: Path) -> None:
    repo = project(tmp / "generators", RENAMED, renamed_files())
    for script, out, expected in (("build-knowledge-index.sh", "docs/handbook/INDEX.md", ["(principles.md)", "(../../notes/)", "(../../CLAUDE.md)"]),
                                  ("build-memory-map.sh", "notes/MAP.md", ["(topics/pricing-v2.md)", "(NOW.md)", "(../docs/handbook/INDEX.md)", "(../docs/handbook/principles.md)"])):
        p = shell(repo, f"scripts/{script}")
        text = read(repo / out)
        check(p.returncode == 0 and bool(text), f"{script} with renamed folders: exit {p.returncode}, {p.stderr.strip()[-200:]}")
        for link in expected:
            check(link in text, f"{out} does not link to {link}")
        for link in re.findall(r"\]\(([^)]+)\)", text):
            check(((repo / out).parent / link).exists(), f"{out}: a link to nowhere, {link}")
        for name in ("memory/", "knowledge/", "deliverables/", "CLAUDE_MEMORY.md", "constitution.md"):
            check(not re.search(rf"(?<![\w/-]){re.escape(name)}", text), f"{out} still speaks of {name}")
    p = shell(repo, "scripts/build-claude-baseline.sh")
    check((repo / "notes/audits/claude-baseline.md").is_file() and not (repo / "memory").exists(),
          f"build-claude-baseline.sh wrote outside memory_dir: {p.stderr.strip()[-200:]}")

    write(repo / "other" / "NOW.md", "# Now\n")
    shell(repo, "scripts/build-memory-map.sh", GIOVANNI_MEMORY_DIR="other")
    check((repo / "other" / "MAP.md").is_file(), "GIOVANNI_MEMORY_DIR does not win over memory_dir in a generator")


def test_lint(tmp: Path) -> None:
    repo = project(tmp / "stale", RENAMED, renamed_files())
    for check_id, out in (("map-stale", "notes/MAP.md"), ("index-stale", "docs/handbook/INDEX.md"), ("registry-stale", "outbox/REGISTRY.md")):
        p = shell(repo, "scripts/lint.sh", "--check", check_id)
        check(p.returncode == 1 and f"[{check_id}] {out} differs" in p.stdout, f"{check_id} with renamed folders: exit {p.returncode}, {p.stdout.strip()[-200:]}")


def commit_shard(repo: Path, slug: str) -> subprocess.CompletedProcess:
    """Commit one new shard through the pre-commit the plugin ships."""
    hook_file = repo / ".git" / "hooks" / "pre-commit"
    shutil.copy(PLUGIN / "scripts" / "git-hooks" / "pre-commit", hook_file)
    os.chmod(hook_file, 0o755)
    write(repo / f"notes/topics/{slug}.md", SHARD.format(slug, ago(0)))
    git(repo, "add", f"notes/topics/{slug}.md")
    return git(repo, "commit", "-q", "-m", "a shard", GIOVANNI_PLUGIN_ROOT=PLUGIN.as_posix(),
               GIOVANNI_PYTHON=Path(sys.executable).as_posix(), GIOVANNI_L1_LIMIT="50")


def test_commit(tmp: Path) -> None:
    """The commit rebuilds all three from the tree it creates, and passes its own gate."""
    repo = project(tmp / "commit", RENAMED, renamed_files())
    p = commit_shard(repo, "renewals")
    check(p.returncode == 0, f"a commit with renamed folders did not pass the gate: {(p.stdout + p.stderr).strip()[-600:]}")
    committed = {name: git(repo, "show", f"HEAD:{name}").stdout for name in ("notes/MAP.md", "docs/handbook/INDEX.md", "outbox/REGISTRY.md")}
    check("(topics/renewals.md)" in committed["notes/MAP.md"], "the commit left the map as it was")
    check("(principles.md)" in committed["docs/handbook/INDEX.md"], "the commit left the index as it was")
    check("memo.md" in committed["outbox/REGISTRY.md"], "the commit left the registry as it was")


def test_commit_with_a_local_config(tmp: Path) -> None:
    """A config that is not in git (the framework repo has one) counts as well."""
    repo = project(tmp / "local-config", RENAMED, renamed_files())
    git(repo, "rm", "-q", "--cached", "docs/governance.config.yaml")
    git(repo, "commit", "-q", "-m", "a machine-local config")
    p = commit_shard(repo, "soc2")
    check("(topics/soc2.md)" in git(repo, "show", "HEAD:notes/MAP.md").stdout, f"an untracked config did not reach the generators: {(p.stdout + p.stderr).strip()[-400:]}")


def test_edit_hooks(tmp: Path) -> None:
    repo = project(tmp / "edits", RENAMED, renamed_files())
    p = hook(repo, "post-memory-edit.sh", edited(repo / "notes/topics/pricing-v2.md"))
    check("notes/MAP.md auto-refreshed" in p.stdout and "(topics/pricing-v2.md)" in read(repo / "notes/MAP.md"),
          f"an edit under memory_dir did not rebuild the map: {p.stdout.strip()[:200]} {p.stderr.strip()[-200:]}")
    p = hook(repo, "post-knowledge-edit.sh", edited(repo / "docs/handbook/principles.md"))
    check("docs/handbook/INDEX.md auto-refreshed" in p.stdout and "(principles.md)" in read(repo / "docs/handbook/INDEX.md"),
          f"an edit under knowledge_dir did not rebuild the index: {p.stdout.strip()[:200]} {p.stderr.strip()[-200:]}")
    p = hook(repo, "post-constitution-edit-check.sh", edited(repo / "docs/handbook/principles.md"))
    check("docs/handbook/principles.md was just edited" in p.stdout and "notes/decisions/" in p.stdout,
          f"an edit of constitution_file got no checklist: {p.stdout.strip()[:200]} {p.stderr.strip()[-200:]}")
    for name, path in (("post-memory-edit.sh", "memory/topics/x.md"), ("post-knowledge-edit.sh", "knowledge/x.md"),
                       ("post-constitution-edit-check.sh", "knowledge/constitution.md")):
        p = hook(repo, name, edited(repo / path))
        check(p.returncode == 0 and not p.stdout, f"{name} acts on the default folder although the config renamed it: {p.stdout.strip()[:200]}")
    p = hook(repo, "post-memory-edit.sh", edited(repo / "notes/topics/pricing-v2.md"), GIOVANNI_MEMORY_DIR="other")
    check(not p.stdout, "GIOVANNI_MEMORY_DIR does not win over memory_dir in a hook")


def test_session_hooks(tmp: Path) -> None:
    repo = project(tmp / "sessions", RENAMED, renamed_files(), branch="trunk")
    out = hook(repo, "session-start-audit-check.sh").stdout
    check("Light audit overdue: 5d" in out and "(cadence 3d)" in out, f"an audit past the cadence of the config is not reported: {out!r}")
    check("Full memory-audit" not in out, f"an audit within the cadence of the config is reported: {out!r}")
    check("notes/NOW.md = 8 lines (limit 5)" in out, f"l1_file over l1_limit is not reported: {out!r}")
    check("Strikethrough" not in out, f"strike_ratio_max of the config is ignored: {out!r}")
    out = hook(repo, "session-start-audit-check.sh", GIOVANNI_AUDIT_FULL_CADENCE_DAYS="10", GIOVANNI_AUDIT_LIGHT_CADENCE_DAYS="90",
               GIOVANNI_L1_LIMIT="50", GIOVANNI_STRIKE_RATIO_MAX="0.1").stdout
    check("Full memory-audit overdue: 50d" in out and "Strikethrough creep in NOW.md" in out and "Light audit" not in out and "(limit" not in out,
          f"the environment does not win over the config in the audit hook: {out!r}")
    check("Digest stale" in hook(repo, "session-start-digest.sh").stdout, "the digest state under memory_dir is not found")

    write(repo / "notes/decisions/2026-06-12-pricing.md", "---\nslug: pricing\nstatus: active\n---\n\n# Pricing\n")
    git(repo, "add", "notes/decisions/2026-06-12-pricing.md")
    p = hook(repo, "check-decision-records.sh", {"tool_name": "Bash", "tool_input": {"command": "git commit -m x"}})
    check(p.returncode == 2, f"a decision record without trigger conditions passes under memory_dir: exit {p.returncode}")

    frozen = project(tmp / "frozen", "snapshot_date: 2026-06-22\n", {
        "memory/audit_state.md": "- last_audit_full: 2026-06-08\n- last_audit_light: 2026-06-16\n",
        "memory/digest_state.md": "- timestamp: 2026-06-20T08:00:00Z\n- [ack 2026-06-14] a · expires 2026-06-21\n- [ack 2026-06-14] b · expires 2026-06-25\n"})
    out = hook(frozen, "session-start-audit-check.sh").stdout
    check(not out, f"a frozen project is measured by the real clock: {out!r}")
    out = hook(frozen, "session-start-audit-check.sh", GIOVANNI_AUDIT_FULL_CADENCE_DAYS="10").stdout
    check("overdue: 14d since 2026-06-08" in out, f"a frozen project has no age at all: {out!r}")
    out = hook(frozen, "session-start-digest.sh").stdout
    check("last run 63h ago" in out and "1 active ack(s) past expiry" in out, f"the digest reminder of a frozen project: {out!r}")

    for name in ("claude/a", "claude/b"):
        git(repo, "checkout", "-q", "-b", name, "trunk")
        git(repo, "commit", "-q", "--allow-empty", "-m", name)
        out = hook(repo, "check-unmerged-claude-branches.sh").stdout
        check(("ahead of trunk" in out) == (name == "claude/b"), f"branch_warn_threshold 2 / main_branch trunk after {name}: {out!r}")


def test_python_scripts(tmp: Path) -> None:
    repo = project(tmp / "python", RENAMED + """\
inbox: {enabled: true}
learning: {enabled: true, correction_markers: ['^no,'], history: {workspace: .history}}
schedule: [{name: morning, prompt: x, at: '07:00'}]
""", {**renamed_files(), ".gitignore": ".history/\n", "notes/digest_sources.md": "- source_type: email\n  identifier: team inbox\n",
      ".history/specs/c01.yaml": "id: c01\nname: Weekly status\nrules_from_corrections: [Lead with the decision]\n",
      ".history/review/decisions.yaml": "c01: {decision: knowledge}\n"})
    p = python(repo, "scripts/run-digest-dryrun.py", "--repo-root", str(repo))
    check(p.returncode == 0 and "docs/handbook/principles.md present" in p.stdout, f"the digest dry run does not find the renamed folders: {p.stdout.strip()[-500:]}")
    p = python(repo, "scripts/history/convert.py", "--repo", str(repo), "apply")
    check(len(list(repo.glob("notes/learning/history-*.md"))) == 1 and "Lead with the decision" in read(repo / "docs/handbook/house-style.md"),
          f"a learning run writes outside the renamed folders: {(p.stdout + p.stderr).strip()[-300:]}")
    for name in ("notes/learning/corrections.md", "docs/handbook/house-style.md"):
        write(repo / name, "Ask alex.park@example.com first\n")
    p = python(repo, "scripts/lint.py", "--repo-root", str(repo), "--check", "pii-scan")
    for name in ("notes/learning/corrections.md", "docs/handbook/house-style.md"):
        check(name in p.stdout.replace("\\", "/"), f"pii-scan does not read {name}: {p.stdout.strip()[-300:]}")
    p = python(repo, "hooks/lib/learning.py", "correction-check", stdin=json.dumps({"prompt": "no, shorter"}))
    check("to notes/learning/corrections.md" in p.stdout, f"the correction note names another folder: {p.stdout.strip()[-300:]} {p.stderr.strip()[-200:]}")
    p = python(repo, "scripts/schedule.py", "--repo", str(repo), "run", "morning", GIOVANNI_CLAUDE_BIN=sys.executable)
    check("read notes/.runs/morning-" in read(repo / "notes/inbox.yaml"), f"a failed run points to another log: {p.stderr.strip()[-200:]}")
    check(not (repo / "memory").exists() and not (repo / "knowledge").exists(), "a Python script created a folder with the default name")


def test_init(tmp: Path) -> None:
    repo = project(tmp / "init", RENAMED)
    p = shell(repo, "scripts/init-fork.sh", "--yes")
    check(p.returncode == 0, f"init with renamed folders: exit {p.returncode}, {p.stderr.strip()[-300:]}")
    for name in ("docs/handbook/principles.md", "docs/handbook/INDEX.md", "notes/NOW.md", "notes/MAP.md", "notes/audit_state.md",
                 "notes/digest_sources.md", "notes/templates/topic-shard.template.md", "notes/decisions/.gitkeep", "outbox/README.md"):
        check((repo / name).is_file(), f"init did not create {name}")
    for name in ("memory", "knowledge", "deliverables"):
        check(not (repo / name).exists(), f"init created {name}/ although the config names it otherwise")
    check("notes/.telemetry/" in read(repo / ".gitignore").splitlines(), "the telemetry of a renamed memory_dir is not in .gitignore")
    out = hook(repo, "session-start-audit-check.sh", GIOVANNI_AUDIT_FULL_CADENCE_DAYS="-1", GIOVANNI_AUDIT_LIGHT_CADENCE_DAYS="-1").stdout
    check("Full memory-audit overdue: 0d" in out and "Light audit overdue: 0d" in out, f"the hook cannot read the audit dates init seeds: {out!r}")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init", "--no-verify")
    p = shell(repo, "scripts/init-fork.sh", "--yes", "--skip-regen")
    changed = git(repo, "status", "--porcelain", "-uall", "--", ".gitignore", "notes", "docs/handbook", "outbox", "memory", "knowledge", "deliverables").stdout
    check(p.returncode == 0 and not changed, f"a second run of init is not a no-op in the folders of the config: {changed[:300]}")


def test_example(tmp: Path) -> None:
    source = PLUGIN.parent / "examples" / "lattice-finance"
    if not source.is_dir():
        return                                          # an installed plugin comes without it
    repo = tmp / "example"
    shutil.copytree(source, repo)
    out = hook(repo, "session-start-audit-check.sh").stdout
    check(not out, f"the example is past a cadence of its own: {out!r}")
    out = hook(repo, "session-start-audit-check.sh", GIOVANNI_AUDIT_FULL_CADENCE_DAYS="13", GIOVANNI_AUDIT_LIGHT_CADENCE_DAYS="5").stdout
    check("Full memory-audit overdue: 14d" in out and "Light audit overdue: 6d" in out, f"the hook cannot read the audit dates of the example: {out!r}")


def test_defaults_when_the_config_cannot_be_read(tmp: Path) -> None:
    write(tmp / "no-yaml" / "yaml.py", "raise ImportError('no PyYAML here')\n")
    files = {"memory/topics/pricing-v2.md": SHARD.format("pricing-v2", ago(1)), "memory/audit_state.md": f"- last_audit_full: {ago(50)}\n"}
    for name, config, extra in (("no PyYAML", "memory_dir: notes\n", {"PYTHONPATH": str(tmp / "no-yaml")}),
                                ("a broken config", "memory_dir: [notes\n", {}), ("a config that is a list", "- memory_dir\n", {})):
        repo = project(tmp / name.replace(" ", "-"), config, files)
        p = hook(repo, "post-memory-edit.sh", edited(repo / "memory/topics/pricing-v2.md"), **extra)
        check(p.returncode == 0 and "memory/MAP.md auto-refreshed" in p.stdout, f"{name}: no default after an edit: {p.stdout.strip()[:200]} {p.stderr.strip()[-200:]}")
        p = hook(repo, "session-start-audit-check.sh", **extra)
        check(p.returncode == 0 and "Full memory-audit overdue: 50d" in p.stdout, f"{name}: no default at session start: {p.stdout.strip()[:200]} {p.stderr.strip()[-200:]}")


def test_every_script_asks_the_one_reader(_tmp: Path) -> None:
    offered = template_settings()
    asked: dict[str, str] = {}
    files = [f for d in ("hooks", "hooks/lib", "scripts", "scripts/git-hooks") for f in sorted((PLUGIN / d).iterdir())
             if f.suffix == ".sh" or f.name == "pre-commit"]
    for f in files:
        text = f.read_text(encoding="utf-8")
        asked.update(re.findall(r"\b([A-Z][A-Z0-9_]*)=([\w./-]*)", " ".join(re.findall(r'(?m)^(?:GIOVANNI_LAYOUT=|\s*giovanni_config ).*$', text))))
        for name in re.findall(r"\$\{?!?GIOVANNI_([A-Z0-9_]+)", text):
            check(name.lower() not in offered, f"{f.name} reads GIOVANNI_{name} by itself: {name.lower()} is a key of the config, ask giovanni_config")
    asked.pop("GIOVANNI_LAYOUT", None)
    check({"MEMORY_DIR", "L1_FILE", "L1_LIMIT", "MAIN_BRANCH"} <= set(asked), f"this test no longer sees what the scripts ask for: {sorted(asked)}")
    active = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    for name, default in asked.items():
        key = name.lower()
        lints = DEFAULT_CONFIG.get(key, offered.get(key))
        shown = active.get(key, lints)                  # a commented-out key may show an example
        check(str(shown) == str(lints) == default, f"three defaults for {key}: {default} in shell, {lints} in lint.py, {shown} in the template")


def main() -> int:
    for name in [k for k in os.environ if k.startswith("GIOVANNI_")]:
        del os.environ[name]
    # TemporaryDirectory: git writes its objects read-only, and rmtree cannot delete those on Windows.
    with tempfile.TemporaryDirectory(prefix="giovanni-config.") as folder:
        tmp = Path(folder)
        test_every_key_from_the_environment(tmp)        # these two alone: they change this process's environment
        test_demoted_channels(tmp)
        tests = [test_every_script_asks_the_one_reader, test_python_scripts]
        if find_bash():
            tests += [test_gates_with_an_override, test_generators, test_lint, test_commit, test_commit_with_a_local_config, test_edit_hooks,
                      test_session_hooks, test_init, test_example,
                      test_defaults_when_the_config_cannot_be_read]
        else:
            print("  note: no usable bash on PATH — the hooks and shell scripts were not run")
        with ThreadPoolExecutor(max_workers=min(6, os.cpu_count() or 2)) as pool:
            for done in [pool.submit(t, tmp) for t in tests]:
                done.result()
    if FAILS:
        print(f"config: {len(FAILS)} failure(s)")
        print("\n".join(f"  {f}" for f in FAILS))
        return 1
    print("config: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
