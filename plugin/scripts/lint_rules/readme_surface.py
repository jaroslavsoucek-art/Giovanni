"""Lint rule: the README names everything that can be run.

WHY THIS EXISTS. The route table is what the agent dispatches on; the README is what
a person reads to learn what exists. They have different readers and they drift
apart separately. In the source implementation the README was synchronised in one
commit (16 drifts) and the very next commit, the same day, added a workflow and
left the README behind. A measurement then found three missing entries, not one, and
two of them were chain-only workflows: the class nobody looks for by name, so once
they fall out of the README they stay out.

This framework had the same defect when the rule was ported: the plugin README said
"14 skills" and "8 agents" while 15 and 9 shipped.

Two surfaces, like `workflow-route-table`:

  * the plugin: every `skills/<name>/SKILL.md` and every `agents/<name>.md` is named
    in the plugin's `README.md`.
  * the project: when the project has a `README.md`, every `.claude/workflows/*.md`,
    `.claude/commands/*.md` and `.claude/skills/<name>/SKILL.md` of its own is named
    there. A project with no README is not judged: a private repo of one person may
    not have one, and this rule is about a README that lies, not about having one.

Match is by NAME, not by path, and on a token boundary. Plain substring matching
lets `learn` pass on the strength of `learn-history` being in the text, and
`fixture-flow` pass because `st-fixture-flow` is. Those are different things.
"""

from __future__ import annotations

import re

CHECK_ID = "readme-surface"
SEVERITY = "medium"

SKIP_FILENAMES = {"README.md"}


def _named(name: str, text: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9-])" + re.escape(name) + r"(?![A-Za-z0-9-])", text) is not None


def _read(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def run(ctx) -> None:
    plugin = getattr(ctx, "plugin", None)

    # --- plugin surface: skills + agents ↔ the plugin README -------------------
    if plugin is not None:
        expected: list[tuple[str, str]] = []
        skills = plugin / "skills"
        if skills.is_dir():
            for d in sorted(skills.iterdir()):
                if d.is_dir() and (d / "SKILL.md").is_file():
                    expected.append((f"skills/{d.name}/SKILL.md", d.name))
        agents = plugin / "agents"
        if agents.is_dir():
            for f in sorted(agents.glob("*.md")):
                if f.name not in SKIP_FILENAMES:
                    expected.append((f"agents/{f.name}", f.stem))
        text = _read(plugin / "README.md")
        if expected and text is None:
            ctx.add(SEVERITY, CHECK_ID, f"plugin: no README.md — {len(expected)} skill(s) and agent(s) are undocumented")
        elif text is not None:
            for relp, name in expected:
                if not _named(name, text):
                    ctx.add(SEVERITY, CHECK_ID,
                            f"plugin: {relp} is not named in the plugin README.md — a change to what can "
                            "be run updates the README in the same commit")

    # --- project surface: its own runs ↔ its README ---------------------------
    text = _read(ctx.repo / "README.md")
    if text is None:
        return
    expected = []
    for sub in ("workflows", "commands"):
        d = ctx.repo / ".claude" / sub
        if d.is_dir():
            for f in sorted(d.glob("*.md")):
                if f.name not in SKIP_FILENAMES:
                    expected.append((f".claude/{sub}/{f.name}", f.stem))
    skills = ctx.repo / ".claude" / "skills"
    if skills.is_dir():
        for d in sorted(skills.iterdir()):
            if d.is_dir() and (d / "SKILL.md").is_file():
                expected.append((f".claude/skills/{d.name}/SKILL.md", d.name))
    for relp, name in expected:
        if not _named(name, text):
            ctx.add(SEVERITY, CHECK_ID,
                    f"{relp} is not named in README.md — a change to what can be run updates the README "
                    "in the same commit")
