#!/usr/bin/env python3
"""Decision test for the own-changes guard (hooks/git-own-changes-guard.sh + hooks/lib/git_guard.py).

WHY THIS EXISTS. The guard decides on the text of a command. A false stop gets in the way of
everyday work (a commit with named paths, a push of a feature branch, git in another
repository). A false pass lets through the very forms it was written for. The table below is
the list of forms and the decision each must get:

    block  exit 2
    pass   exit 0

A form that got the wrong decision = a new row here.

Run by scripts/run-lint-fixtures.sh (pre-push + CI).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
GUARD = PLUGIN / "hooks" / "lib" / "git_guard.py"
WRAPPER = PLUGIN / "hooks" / "git-own-changes-guard.sh"
SHA = "0dd0774cf7ab0099498224f5b18cd7fc672c59e2"

# {repo} is the project, on main. {feature} is another project on a feature branch.
BLOCK = [
    # everything in the tree goes into the index
    "git add -A", "git add --all", "git add .", "git add -- .", "git add ./", "git add -Av", "git add -u",
    "git stage -A", "cd memory && git add .", "git status --short && git add -A && git commit -m 'x'",
    "git -C {repo} add -A", "git add -A&&git commit -m x", "if git add -A; then echo ok; fi",
    # everything goes into the commit
    "git commit -a -m 'x'", "git commit -am 'x'", "git commit --all -m 'x'", "git commit -qam 'x'",
    "GIT_AUTHOR_DATE=now git commit -am x", "git commit -m x .",
    # main moves to whatever HEAD is
    "git push", "git push origin", "git push -u origin main", "git push origin main", "git push origin HEAD",
    "git push origin HEAD:main", "git push origin main:main", "git push origin feature/x:main",
    "git push --force origin +HEAD:refs/heads/main", "git push origin \"$SHA:main\"",
    "git push origin $(git rev-parse HEAD):main", "git push origin feature/x main",
    "git push --all origin", "git push --mirror", "git push origin :",
    "git fetch -q origin && git push origin main", "git push 2>&1 | tail -5", "git push origin main 2>&1",
    "git push \\\n  origin \\\n  main", "echo done\ngit push origin main",
    "git status # look first\ngit push origin main",
    "git commit -q -F - <<'EOF' && git push origin main\nmessage\nEOF",
    "git commit -m \"$(cat <<'EOF'\nmessage\nEOF\n)\" && git push",
    "git push --follow-tags",
    # main disappears
    "git push origin --delete main", "git push origin :main", "git push -d origin refs/heads/main",
]
PASS = [
    # named paths
    "git add memory/topics/pricing-v2.md memory/MAP.md", "git add -u memory/topics/pricing-v2.md",
    "git add -A memory/topics/old.md", "git add -- memory/a.md", "git add .gitignore", "git add ./memory/a.md",
    "git add -p memory/a.md", "git add -n .",
    "git commit -m 'docs(memory): x'", "git commit --amend --no-edit", "git commit -m'a b' -- memory/a.md",
    "git commit -uall -m x", "git commit -mall", "git commit -F message-a.txt", "git commit --author='A <a@x.io>' -m x",
    # a message that only talks about it
    "git commit -m 'fix: git add -A is no longer used'",
    "git commit -m \"first line\n\ngit add -A is banned, and so is\ngit push origin main\n\"",
    "git commit -q -F - <<'EOF'\ndocs: mentions git add -A and git push origin main\nEOF",
    "git commit -m \"$(cat <<'EOF'\ngit push origin main\nEOF\n)\"",
    "echo 'git push origin main'", "grep -n 'git add -A' CLAUDE.md", "# git push origin main",
    # an exact commit
    f"git push origin {SHA}:main", f"git push origin {SHA[:8]}:main", f"git push origin {SHA}:refs/heads/main",
    f"git log --oneline origin/main..{SHA} && git push origin {SHA}:main 2>&1 | tail -5",
    f"git push origin \\\n  {SHA}:main", f"git push origin {SHA}:main > /tmp/push.log 2>&1",
    # not the main branch
    "git push -u origin feature/x", "git push origin HEAD:feature/x", "git push origin --delete feature/old",
    "git push origin v1.2.0", "git push --tags", "git push --dry-run origin main",
    "git -C {feature} push",
    # reading, and other repositories
    "git status --short", "git diff --cached --stat", "git log --oneline origin/main..HEAD", "ls -la",
    "git -C {other} add -A", "cd {other} && git add -A && git push", "cd {worktree} && git add -A",
]
# On a feature branch a bare push moves that branch, and main is still main.
FEATURE_BLOCK = ["git push origin HEAD:main", "git push origin main", "git add -A"]
FEATURE_PASS = ["git push", "git push -u origin HEAD", "git push --force-with-lease"]


# GIT_*: in a hook, GIT_DIR may name the real repository, and it wins over -C.
CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIOVANNI_", "GIT_"))}


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, capture_output=True, env=CLEAN_ENV)


def project(path: Path, config: str = "own_changes_guard: true\n", repository: bool = True) -> Path:
    (path / "docs").mkdir(parents=True)
    (path / "memory").mkdir()
    (path / "docs" / "governance.config.yaml").write_text(config, encoding="utf-8")
    if repository:
        git(path, "init", "-q")
        git(path, "symbolic-ref", "HEAD", "refs/heads/main")
        git(path, "add", "docs")
        git(path, "commit", "-q", "-m", "init")
    return path


def find_bash():
    """The bash that runs the hooks, or None. Why not a bare "bash": test-external-write-gate.py."""
    path = shutil.which("bash")
    return None if path and os.name == "nt" and "system32" in path.lower() else path


def decide(repo: Path, command: str, extra_env=None, wrapper: bool = False):
    env = dict(CLEAN_ENV)
    env.update(GIOVANNI_REPO_ROOT=repo.as_posix(), CLAUDE_PROJECT_DIR=repo.as_posix(), CLAUDE_PLUGIN_ROOT=PLUGIN.as_posix(),
               GIOVANNI_PYTHON=Path(sys.executable).as_posix(), PYTHONUTF8="1", **(extra_env or {}))
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)})
    run = [find_bash(), WRAPPER.as_posix()] if wrapper else [sys.executable, str(GUARD)]
    p = subprocess.run(run, input=event, capture_output=True, text=True, encoding="utf-8", env=env, timeout=30)
    return p.returncode, p.stderr


def main() -> int:
    # TemporaryDirectory: git writes its objects read-only, and rmtree cannot delete those on Windows.
    with tempfile.TemporaryDirectory(prefix="giovanni-guard.") as folder:
        tmp = Path(folder)
        repo = project(tmp / "my project")
        feature = project(tmp / "feature")
        git(feature, "checkout", "-q", "-b", "feature/x")
        other = project(tmp / "other")
        git(repo, "worktree", "add", "-q", str(tmp / "worktree"), "-b", "side")
        off = project(tmp / "off", "own_changes_guard: false\n")
        trunk = project(tmp / "trunk", "main_branch: trunk\n")
        inner = project(tmp / "bigger" / "instance", repository=False)      # a folder of a bigger repository
        git(tmp / "bigger", "init", "-q")
        git(tmp / "bigger", "symbolic-ref", "HEAD", "refs/heads/main")
        bare = tmp / "bare"
        bare.mkdir()
        git(bare, "init", "-q")

        def fill(c):
            for key, path in (("repo", repo), ("feature", feature), ("other", other), ("worktree", tmp / "worktree")):
                c = c.replace("{" + key + "}", f"'{path.as_posix()}'")
            return c

        cases = [(repo, fill(c), 2, None, False) for c in BLOCK] + [(repo, fill(c), 0, None, False) for c in PASS]
        cases += [(feature, c, 2, None, False) for c in FEATURE_BLOCK] + [(feature, c, 0, None, False) for c in FEATURE_PASS]
        cases += [
            (off, "git add -A", 0, None, False),                                    # switched off in the config
            (repo, "git add -A", 0, {"GIOVANNI_OWN_CHANGES_GUARD": "false"}, False),  # … or for one session
            (bare, "git add -A", 0, None, False),                                   # not set up by /giovanni:init
            (trunk, "git push origin HEAD:trunk", 2, None, False),                  # the config names the main branch
            (trunk, "git push origin HEAD:main", 0, None, False),
            (inner, "git add -A", 2, None, False),
            (inner, "git push origin main", 2, None, False),
        ]
        if find_bash():                                                             # through the shell wrapper
            cases += [(repo, "git add -A", 2, None, True), (repo, "git add memory/a.md", 0, None, True), (repo, "ls -la", 0, None, True)]
        else:
            print("  note: no usable bash on PATH — the three wrapper cases were skipped")
        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
            results = list(pool.map(lambda c: decide(c[0], c[1], c[3], c[4]), cases))
        failures = [f"  {repo_.name}: expected exit {want}, got {rc}: {command!r}"
                    for (repo_, command, want, _, _), (rc, _err) in zip(cases, results) if rc != want]
        # A block that does not say what to do instead only gets retried.
        failures += [f"  no way out offered: {c[1]!r}" for c, (rc, err) in zip(cases, results) if rc == 2 and "Instead:" not in err]
    if failures:
        print(f"own-changes guard: {len(failures)} of {len(cases)} cases wrong")
        print("\n".join(failures))
        return 1
    print(f"own-changes guard: ok ({len(cases)} cases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
