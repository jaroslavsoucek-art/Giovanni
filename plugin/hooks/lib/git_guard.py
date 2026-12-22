#!/usr/bin/env python3
"""Own-changes guard — the decision half of hooks/git-own-changes-guard.sh.

Reads the PreToolUse JSON of a Bash call. Exit 2 with the reason on stderr when a git
command would take more than this session's own work; exit 0 otherwise. It stops:

  git add -A, git add -u without a path, git add . | ./ | :/ | *
  git commit -a, git commit .
  a push that sets the main branch to anything but an exact commit: a bare `git push`
  on main, `git push origin main`, `HEAD:main`, --all, --mirror
  a push that deletes the main branch

WHY. A scheduled run and an interactive session are already two sessions in one working
tree, and they share its index and its HEAD. In the source implementation the rule "stage
only your own changes" had stood in the operating file for a month when a commit took what
a parallel session had staged. Two days later `git push origin main` carried a commit that
another session had just added, and the same day it happened the other way round.

WHAT IT DOES NOT DO.
  * Tell whose commit lies between the remote branch and <sha>. Every session commits under
    the same name, so looking (`git log origin/<branch>..<sha>`) stays with the session.
  * See what a plain `git commit` finds in the shared index. `git diff --cached` shows it.
  * Read scripts, aliases and nested shells. It breaks a habit; it is no security boundary.
A feature branch can be pushed as usual: what it carries is seen in review.

It acts only in the project's own working tree, only in a project that /giovanni:init has
set up (docs/governance.config.yaml), and not with `own_changes_guard: false` there.

scripts/test-git-own-changes-guard.py holds the table of commands and expected decisions.
A command that got the wrong one = a new row there.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

REPO = os.environ.get("GIOVANNI_REPO_ROOT") or os.getcwd()

WHOLE_TREE = {".", "./", ":/", "*"}
SHA = re.compile(r"[0-9a-f]{7,64}")
# Words that can stand before the command itself: `if git push`, `VAR=1 git push`.
LEADING = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*|if|then|else|elif|while|until|do|!|time|command|\{", re.S)
PUSH_TAKES_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", "-C", *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def commands(text: str):
    """The simple commands in a shell text, as lists of words, in order."""
    # The body of a heredoc is data: a commit message may well mention `git add -A`.
    text = re.sub(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n(?:.*?\n)??[ \t]*\2[ \t]*(?=\n|$)", r" \3", text, flags=re.S)
    text = re.sub(r"\\\r?\n", " ", text)            # line continuation
    text = re.sub(r"\$\([^()]*\)", "$SUBST", text)  # keeps `$(git rev-parse HEAD):main` in one word
    try:
        words = _words(text)
    except ValueError:                               # unbalanced quotes: line by line, as well as it goes
        words = []
        for line in text.splitlines():
            try:
                words += _words(line)
            except ValueError:
                words += line.split()
            words.append("\n")
    cmd: list[str] = []
    for w in words + ["\n"]:
        if w and set(w) <= set("&|;()\n"):
            if cmd:
                yield _clean(cmd)
            cmd = []
        else:
            cmd.append(w)


def _words(text: str) -> list[str]:
    lex = shlex.shlex(text, posix=True, punctuation_chars="();<>|&\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def _clean(cmd: list[str]) -> list[str]:
    """Without redirections (`2>&1` arrives as `2`, `>&`, `1`), a trailing comment and leading words."""
    out: list[str] = []
    k = 0
    while k < len(cmd):
        if set(cmd[k]) <= set("<>&") and cmd[k]:
            if out and out[-1].isdigit():
                out.pop()
            k += 2
            continue
        if cmd[k].startswith("#"):
            break
        out.append(cmd[k])
        k += 1
    while out and LEADING.fullmatch(out[0]):
        out.pop(0)
    return out


def letters(option: str, take_value: str) -> str:
    """`-qam` → `qa`: the letters of a short option up to the first one that takes a value."""
    if not re.match(r"-[A-Za-z]", option):
        return ""
    return re.split(f"[{take_value}]", option[1:])[0] if take_value else option[1:]


def main_branches(repo: str, config: dict) -> set[str]:
    named = os.environ.get("GIOVANNI_MAIN_BRANCH") or config.get("main_branch")
    if named:
        return {named}
    head = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    return {"main", "master"} | ({head.split("/", 1)[1]} if "/" in head else set())


def verdict(sub: str, args: list[str], where: str, main) -> tuple[str, str] | None:
    """(what is wrong, what to run instead) or None. `main` is called only for a push."""
    options = args[:args.index("--")] if "--" in args else args
    if "--dry-run" in options or (sub != "commit" and "-n" in options):
        return None

    if sub in ("add", "stage"):
        paths = [a for a in args if not a.startswith("-")]
        whole = [p for p in paths if p in WHOLE_TREE]
        flags = [o for o in options if o in ("--all", "--update", "--no-ignore-removal") or set(letters(o, "")) & set("Au")]
        if whole or (flags and not paths):
            return f"`git add {(whole or flags)[0]}` stages every change in the tree", "git add <path> <path> …"

    elif sub == "commit":
        everything = [o for o in options if o == "--all" or "a" in letters(o, "mFCctSu")] + [a for a in args if a in WHOLE_TREE]
        if everything:
            return f"`git commit {everything[0]}` takes every change in the tree", "git add <path> <path> … && git commit"

    elif sub == "push":
        words, flags, k = [], set(), 0
        while k < len(args):
            if args[k] in PUSH_TAKES_VALUE:
                k += 1
            elif args[k].startswith("-"):
                flags.add(args[k])
            else:
                words.append(args[k])
            k += 1
        refs = [r.lstrip("+") for r in words[1:]]
        names = main()
        exact = "git log origin/<branch>..<sha>, and when every commit in it is yours: git push origin <sha>:<branch>"
        if flags & {"--all", "--branches", "--mirror"} or ":" in refs:
            return "this push moves every branch", exact
        if not refs and "--tags" in flags:
            return None
        current = git(where, "symbolic-ref", "--short", "HEAD")
        for ref in refs or ["HEAD"]:
            source, _, target = ref.partition(":")
            if flags & {"-d", "--delete"}:
                source, target = "", ref
            target = target or source
            if target in ("HEAD", "@"):
                target = current
            if re.sub(r"^refs/heads/", "", target) not in names:
                continue
            if not source:
                return f"this deletes {target}", "leave the main branch where it is"
            if not SHA.fullmatch(source):
                return f"this moves {target} to whatever {source} is at that moment", exact
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
        text = event["tool_input"]["command"]
    except Exception:
        return 0
    where = event.get("cwd") or REPO
    config: dict = {}

    for cmd in commands(text):
        if len(cmd) > 1 and cmd[0] == "cd":
            where = os.path.join(where, os.path.expanduser(cmd[1]))
            continue
        if not cmd or cmd[0] != "git":
            continue
        target, k = where, 1
        while k < len(cmd) and cmd[k].startswith("-"):
            if cmd[k] == "-C" and k + 1 < len(cmd):
                target = os.path.join(target, os.path.expanduser(cmd[k + 1]))
            k += 2 if cmd[k] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") else 1
        if k >= len(cmd) or cmd[k] not in ("add", "stage", "commit", "push"):
            continue
        if not config:
            if not Path(REPO, "docs", "governance.config.yaml").is_file():
                return 0
            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
            import gconfig  # late: this hook sees every command, and only a few get here
            config = gconfig.config(Path(REPO))
            if not config["own_changes_guard"]:
                return 0
        found = verdict(cmd[k], cmd[k + 1:], target, lambda: main_branches(REPO, config))
        if not found:
            continue
        top, home = (git(d, "rev-parse", "--show-toplevel") for d in (target, REPO))
        if not top or not home or not os.path.samefile(top, home):
            continue  # another repository, or another worktree with an index of its own
        sys.stderr.write(
            f"Own-changes guard: {found[0]}, another session's work included.\n"
            f"Instead: {found[1]}\n"
            "(docs/invariants.md#stage-own-changes; switch: own_changes_guard in docs/governance.config.yaml)\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
