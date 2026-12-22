#!/usr/bin/env python3
"""scripts/build-deliverables-registry.py — render deliverables/REGISTRY.md.

Generates a human-readable lifecycle view of <deliverables_dir>/_registry.yaml.
Deterministic output (no timestamps, stable sort) so lint can diff a regen
against the committed file — same pattern as the INDEX / MAP staleness checks
(`registry-stale` in scripts/lint.sh).

The registry is OPT-IN: it only makes sense once a flat output directory has
grown past the point where filenames alone carry the lifecycle (~50 files).
Status lives in metadata, not in the path — a status flip is a YAML edit,
never a file rename/move (anti-link-rot).

`--queue` prints the send queue instead: every draft somebody outside waits for,
the ones that need a verdict first. It is not a part of REGISTRY.md, because it
depends on today's date and REGISTRY.md has to stay deterministic. The pass that
clears it is in docs/governance.md § Light audit.

Usage:
    python3 scripts/build-deliverables-registry.py                # write REGISTRY.md
    python3 scripts/build-deliverables-registry.py --dry          # print to stdout
    python3 scripts/build-deliverables-registry.py --queue        # print the send queue
    python3 scripts/build-deliverables-registry.py --repo-root <path>

Configuration (docs/governance.config.yaml, or GIOVANNI_* in the environment —
read the way the lint reads it):
    deliverables_dir   deliverables dir relative to repo root (default: deliverables)
    snapshot_date      "today" of a frozen example, for --queue

Requires PyYAML (same soft dependency as scripts/lint.py).
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml  # type: ignore[import-not-found]
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False

STATUS_ORDER = ["live", "draft", "sent", "superseded"]
STATUS_HEADINGS = {
    "live": "Live — maintained artifacts and standing references",
    "draft": "Draft — in preparation / send queue (not yet sent)",
    "sent": "Sent — delivered / presented (frozen, do not edit)",
    "superseded": "Superseded — outdated (candidates for `_archive/`)",
}

# `consumer: internal — <why>` marks a working paper nobody outside waits for. The word has
# to stand alone before the dash: "Internal Audit" is a consumer like any other.
INTERNAL_RE = re.compile(r"^internal\s*(?:$|[:—–(,]\s*|\s-+\s+)(.*)$", re.IGNORECASE)
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load_entries(registry_yaml: Path) -> list[dict]:
    data = yaml.safe_load(registry_yaml.read_text())
    entries = (data or {}).get("entries") or []
    for e in entries:
        for field in ("file", "status", "type", "date"):
            if not e.get(field):
                raise ValueError(f"registry entry missing '{field}': {e}")
        if e["status"] not in STATUS_ORDER:
            raise ValueError(f"invalid status '{e['status']}' for {e['file']}")
    return entries


def render(entries: list[dict]) -> str:
    lines = [
        "# Deliverables registry",
        "",
        "> AUTO-GENERATED from `_registry.yaml` by `scripts/build-deliverables-registry.py` — do not hand-edit.",
        "> Status flip = edit `_registry.yaml` and regenerate (never rename/move the file — status lives in metadata, not in the path).",
        "> A file without an entry = lint finding (`deliverables-registry`).",
        "",
    ]
    counts = ", ".join(
        f"{status} {sum(1 for e in entries if e['status'] == status)}"
        for status in STATUS_ORDER
    )
    lines += [f"**{len(entries)} entries** ({counts}) + `_archive/` outside the registry.", ""]

    for status in STATUS_ORDER:
        group = [e for e in entries if e["status"] == status]
        if not group:
            continue
        group.sort(key=lambda e: (str(e["date"]), e["file"]), reverse=True)
        lines += [f"## {STATUS_HEADINGS[status]}", ""]
        lines += ["| File | Type | Date | Note |", "|---|---|---|---|"]
        for e in group:
            note = str(e.get("note", "")).replace("|", "\\|").strip()
            lines.append(f"| [{e['file']}]({e['file']}) | {e['type']} | {e['date']} | {note} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# internal_reason, iso_date and missing_fields are shared with the lint rule
# (lint_rules/deliverables_consumer.py), so the queue and the lint cannot disagree.

def internal_reason(consumer) -> str | None:
    """None for a draft that goes to somebody; the reason (maybe empty) for a working paper."""
    m = INTERNAL_RE.match(str(consumer or "").strip())
    return m.group(1).strip(" )") if m else None


def iso_date(value) -> datetime.date | None:
    """YYYY-MM-DD, quoted or not (YAML hands an unquoted one over as a date)."""
    text = str(value or "").strip()
    try:
        return datetime.date.fromisoformat(text) if ISO_DATE_RE.match(text) else None
    except ValueError:
        return None


def missing_fields(entry: dict) -> list[str]:
    """What a draft that goes to somebody does not say yet."""
    missing = [] if str(entry.get("consumer") or "").strip() else ["consumer"]
    return missing if iso_date(entry.get("ship_by")) else missing + ["ship_by"]


def queue(entries: list[dict], today: datetime.date) -> str:
    """The send queue. A draft needs a verdict when its day has come, or when nobody ever
    said who it is for and when it goes. One whose day is still ahead is listed, not counted."""
    rows, working_papers = [], 0
    for e in entries:
        if e["status"] != "draft":
            continue
        if internal_reason(e.get("consumer")) is not None:
            working_papers += 1
            continue
        born, ship_by = iso_date(e["date"]), iso_date(e.get("ship_by"))
        why = [f"no {field}" for field in missing_fields(e)]
        if ship_by and ship_by <= today:
            late = (today - ship_by).days
            why.append(f"ship_by passed {late} d ago" if late else "goes today")
        rows.append((not why, -(today - born).days if born else 0, e["file"], e, ship_by, why))
    rows.sort(key=lambda r: r[:3])  # needs a verdict first, then the oldest

    due = [r for r in rows if r[5]]
    if not rows:
        head = "empty"
    elif not due:
        head = f"{len(rows)} draft(s), no verdict needed"
    else:
        head = (f"verdict needed on {len(due)} of {len(rows)} draft(s) (send / kill = superseded / "
                f"re-date ship_by), the oldest is {due[0][2]}, {-due[0][1]} d")
    lines = [f"Send queue {today.isoformat()}: {head}. Working papers, not listed: {working_papers}."]
    if rows:
        lines += ["", "| Age (d) | File | Consumer | ship_by | Verdict needed because |", "|---:|---|---|---|---|"]
        for _, age, fname, e, ship_by, why in rows:
            consumer = str(e.get("consumer") or "—").replace("|", "\\|").strip()
            lines.append(f"| {-age} | {fname} | {consumer} | {ship_by or '—'} | {', '.join(why) or '—'} |")
    return "\n".join(lines) + "\n"


def emit(text: str) -> None:
    # Bytes, not text: on Windows a text-mode stdout turns every \n into \r\n, and the
    # lint compares the --dry output with the committed (LF) REGISTRY.md byte for byte.
    sys.stdout.flush()
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.buffer.flush()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry", action="store_true", help="print to stdout, no file write")
    mode.add_argument("--queue", action="store_true",
                      help="print the send queue: drafts somebody waits for, those that need a verdict first")
    parser.add_argument("--repo-root", default=None,
                        help="project root (default: $GIOVANNI_REPO_ROOT, then the git repo of the cwd)")
    args = parser.parse_args(argv)

    if not HAVE_YAML:
        print(
            "ERROR: PyYAML missing — cannot parse _registry.yaml "
            "(pip install pyyaml)",
            file=sys.stderr,
        )
        return 2

    # The project is not where this script lives: installed as a plugin, the script
    # sits in the plugin cache. Explicit flag, then the env the hooks and lint export,
    # then the git repo of the cwd.
    repo_arg = args.repo_root or os.environ.get("GIOVANNI_REPO_ROOT") or os.environ.get("CLAUDE_PROJECT_DIR")
    if repo_arg:
        repo = Path(repo_arg).resolve()
    else:
        try:
            top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                                 text=True, check=True).stdout.strip()
            repo = Path(top).resolve()
        except (subprocess.CalledProcessError, OSError):
            repo = Path.cwd().resolve()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from lint import LintContext, load_config  # late: the lint loads this module for its helpers
    ctx = LintContext(repo=repo, config=load_config(repo))
    deliv = ctx.deliverables_dir()
    registry_yaml = deliv / "_registry.yaml"
    registry_md = deliv / "REGISTRY.md"

    if not registry_yaml.is_file():
        if args.queue:  # the digest and the light audit ask every project, with a registry or without
            print(f"Send queue: {ctx.config['deliverables_dir']}/_registry.yaml does not exist, nothing to list.")
            return 0
        print(f"ERROR: {registry_yaml} not found — registry is opt-in; "
              f"create it from deliverables/_registry.template.yaml first", file=sys.stderr)
        return 2

    entries = load_entries(registry_yaml)
    if args.queue:
        emit(queue(entries, ctx.today()))
        return 0
    out = render(entries)
    if args.dry:
        emit(out)
    else:
        with open(registry_md, "w", encoding="utf-8", newline="\n") as fh:  # LF on every platform
            fh.write(out)
        print(f"{ctx.config['deliverables_dir']}/REGISTRY.md regenerated ({len(entries)} entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
