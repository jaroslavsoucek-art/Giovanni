#!/usr/bin/env python3
"""Test for the send queue: scripts/build-deliverables-registry.py --queue.

Run by scripts/run-lint-fixtures.sh (pre-push + CI). The lint rule `deliverables-consumer`
has its own fixtures; this test holds what no fixture can see: which drafts ask for a
verdict, in what order, and what the lint must never turn red for:

  - a draft whose day has come, or that never said who it is for and when it goes, needs a
    verdict; one whose day is ahead is listed and not counted
  - a working paper is counted, not listed; "Internal Audit" is a consumer, not a working paper
  - "today" and the folder come from the project's config, as in the lint
  - `consumer` and `ship_by` leave REGISTRY.md as it is, so no project goes `registry-stale`
    because it updated the plugin

Works in a temporary project. Synthetic test domain only (docs/test-domain.md).

Exit 0 = all assertions hold · 1 = a failure (listed on stdout).
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "build-deliverables-registry.py"
TODAY = "2026-06-22"
FAILS: list[str] = []

# file, status, date, extra fields
ENTRIES = [
    ("scheduled.md", "draft", "2026-03-01", "consumer: sarah-vyas\n    ship_by: 2026-06-30"),
    ("passed.md", "draft", "2026-06-10", "consumer: lattice-design-partner-1\n    ship_by: '2026-06-12'"),
    ("goes-today.md", "draft", "2026-06-20", "consumer: morgan-chen\n    ship_by: 2026-06-22"),
    ("silent.md", "draft", "2026-04-20", ""),
    ("audit-letter.md", "draft", "2026-06-15", "consumer: Internal Audit\n    ship_by: 2026-07-15"),
    ("sizing.md", "draft", "2026-05-02", "consumer: internal — working paper for the pricing decision"),
    ("notes.md", "draft", "2026-05-03", "consumer: internal - notes from the renewal call"),
    ("gone.md", "sent", "2026-05-18", ""),
]


def run(repo: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIOVANNI_") and k != "CLAUDE_PROJECT_DIR"}
    p = subprocess.run([sys.executable, str(SCRIPT), "--repo-root", str(repo), *args],
                       env=env, capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        FAILS.append(f"`{' '.join(args)}` exit {p.returncode}: {p.stderr.strip()[:300]}")
    return p.stdout


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def write_registry(folder: Path, with_fields: bool = True) -> None:
    body = "entries:\n"
    for fname, status, date, extra in ENTRIES:
        body += f"  - file: {fname}\n    status: {status}\n    type: document\n    date: '{date}'\n"
        if extra and with_fields:
            body += f"    {extra}\n"
    (folder / "_registry.yaml").write_text(body, encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp)
    (repo / "docs").mkdir()
    (repo / "out").mkdir()
    (repo / "docs" / "governance.config.yaml").write_text(
        f"deliverables_dir: out\nsnapshot_date: {TODAY}\n", encoding="utf-8")

    none = run(repo, "--queue")
    check("out/_registry.yaml does not exist" in none, f"no registry should be one quiet line, got: {none!r}")

    write_registry(repo / "out")
    text = run(repo, "--queue")
    head = text.splitlines()[0] if text else ""
    order = [ln.split("|")[2].strip() for ln in text.splitlines() if ln.startswith("| ") and "Age (d)" not in ln]
    check(head.startswith(f"Send queue {TODAY}: verdict needed on 3 of 5 draft(s)"), f"head: {head!r}")
    check("the oldest is silent.md, 63 d" in head, f"the oldest one that needs a verdict: {head!r}")
    check(head.endswith("Working papers, not listed: 2."), f"working papers: {head!r}")
    check(order == ["silent.md", "passed.md", "goes-today.md", "scheduled.md", "audit-letter.md"],
          f"needs a verdict first, then by age, got {order}")
    check("no consumer, no ship_by" in text, "a draft without fields says what is missing")
    check("ship_by passed 10 d ago" in text, "a passed date is counted in days")
    check("goes today" in text, "the day itself needs a verdict")

    with_fields = run(repo, "--dry")
    write_registry(repo / "out", with_fields=False)
    check(bool(with_fields) and with_fields == run(repo, "--dry"), "consumer / ship_by changed REGISTRY.md")

if FAILS:
    print("send queue: FAIL")
    for f in FAILS:
        print(f"  FAIL  {f}")
    sys.exit(1)
print("send queue: ok")
