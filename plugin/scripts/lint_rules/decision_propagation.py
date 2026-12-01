"""Lint rule: a decision that reverses or amends an earlier one lists where the old state still lives.

WHY THIS EXISTS. In the source implementation three consistency runs in a row found
high findings with the same root: the principal reversed a decision, the reversal
reached the decision record and the first document that came to mind, and the sibling
copies kept the old state — a second table row for the same number, a draft of a
published page, a canvas. Each run fixed the copies it found. Nothing made the next
reversal list them before it was committed.

The rule: a decision record whose frontmatter has a non-empty `supersedes:` or
`amends:` carries a `## Propagation` section, and that section has at least one line
about published pages — the pages themselves, or an explicit "Published pages: none".
The published row is mandatory because a page outside the repo is the copy no grep of
the repo will ever find.

What this rule does NOT hold, on purpose: whether the list is complete, and whether
the ticked items were really done. That is judgement. The consistency check measures
it afterwards (decided terms, knowledge ↔ knowledge, outbound published pages).

Config:
  decision_propagation_from       ISO date. Records dated earlier (by filename) are not
                                  judged. Empty = every record with the field is judged.
                                  Set it to the day a fork adopts the rule if older
                                  records already use `supersedes:` — a permanent red
                                  teaches a gate to be ignored.
  decision_propagation_headings   extra heading words for the fork's working language
                                  (`Propagation` always applies).
  published_pages_keywords        extra words that count as the published row, e.g. the
                                  name of the wiki (`published` always applies).
"""

from __future__ import annotations

import re

CHECK_ID = "decision-propagation"
SEVERITY = "high"

_FILE_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def _words(ctx, key: str, always: str) -> list[str]:
    extra = ctx.config.get(key) or []
    if isinstance(extra, str):
        extra = [extra]
    return [always] + [str(w).strip() for w in extra if str(w).strip()]


def run(ctx) -> None:
    from lint import parse_frontmatter, rel  # type: ignore[import-not-found]

    decisions_dir = ctx.memory_dir() / "decisions"
    if not decisions_dir.is_dir():
        return

    active_from = str(ctx.config.get("decision_propagation_from") or "").strip()
    headings = _words(ctx, "decision_propagation_headings", "Propagation")
    heading_re = re.compile(r"^##\s+(?:" + "|".join(re.escape(h) for h in headings) + r")\b", re.IGNORECASE)
    published = [w.lower() for w in _words(ctx, "published_pages_keywords", "published")]

    for rec in sorted(decisions_dir.glob("*.md")):
        if rec.name.startswith("_") or rec.name == "README.md":
            continue
        m = _FILE_DATE_RE.match(rec.name)
        if active_from and m and m.group(1) < active_from:
            continue
        fm = parse_frontmatter(rec)
        if fm is None:
            continue  # no frontmatter, no claim to reverse anything
        if fm.get("supersedes") in (None, "", []) and fm.get("amends") in (None, "", []):
            continue
        try:
            text = _COMMENT_RE.sub("", rec.read_text(encoding="utf-8"))
        except OSError:
            continue
        lines = text.splitlines()
        start = next((i for i, ln in enumerate(lines) if heading_re.match(ln)), None)
        if start is None:
            ctx.add(SEVERITY, CHECK_ID,
                    f"{rel(rec, ctx.repo)}: changes an earlier decision (`supersedes` / `amends`) but has no "
                    "`## Propagation` section — grep the old wording and list every place it still lives")
            continue
        section = []
        for ln in lines[start + 1:]:
            if ln.startswith("## "):
                break
            section.append(ln.lower())
        if not any(word in ln for ln in section for word in published):
            ctx.add(SEVERITY, CHECK_ID,
                    f"{rel(rec, ctx.repo)}: `## Propagation` has no line about published pages — name the "
                    "pages that carry the old state, or write \"Published pages: none\"")
