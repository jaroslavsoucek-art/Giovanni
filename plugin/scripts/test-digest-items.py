#!/usr/bin/env python3
"""Replay test for scripts/digest-items.py.

Run by scripts/run-lint-fixtures.sh (pre-push + CI). Replays the sequence the ledger exists for:

    Mon  run, the principal answers (discuss on both asks and on one drift)
    Tue  run, nobody answers (public holiday; the digest ran on its clock anyway)
    Wed  run, the principal answers Tuesday's drifts

and asserts the two defects the source implementation had are gone: Tuesday's drifts are UNSEEN
on Wednesday (not "carry"), and an ask is not escalated to VERDICT after two sightings just because
three runs rendered it. Then: refusals leave the ledger untouched, the third sighting escalates,
an expired ack is reopened when the drift recurs and closed when it does not, and an item closed by
its source cannot also be rendered.

Works on a temporary ledger (GIOVANNI_DIGEST_ITEMS); never touches a project's memory.
Synthetic test domain only (docs/test-domain.md).

Exit 0 = all assertions hold · 1 = a failure (listed on stdout).
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

SCRIPT = Path(__file__).resolve().parent / "digest-items.py"
FAILS: list[str] = []

ASK_SOC = "ask|tracker:soc2-evidence-request"
ASK_VPE = "ask|thread:vp-eng-finalist-offer"
RENEWAL = "e|stakeholders/lattice-design-partner-1"
PRICING = "a|knowledge/pricing.md:12"
RUNWAY = "d|knowledge/board-deck.md:40+knowledge/constitution.md:88"
HIRING = "c|decisions/2026-11-10-vp-eng-contractor-bridge"
CHLOG = "b|knowledge@3f9a2c1"
SEATS = "a|knowledge/pricing.md:31"


def call(env: dict, *args: str, expect: int = 0) -> str:
    p = subprocess.run([sys.executable, str(SCRIPT), *args], env=env, capture_output=True, text=True,
                       encoding="utf-8")
    if p.returncode != expect:
        FAILS.append(f"`{' '.join(args[:3])}…` exit {p.returncode}, expected {expect}: {p.stderr.strip()[:300]}")
    return p.stdout


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def items(ledger: Path) -> dict:
    data = yaml.safe_load(ledger.read_text(encoding="utf-8"))
    return {i["key"]: i for i in data["items"]}


def sections(out: str) -> dict[str, set[str]]:
    """`open` output → {section name: {keys}}."""
    res: dict[str, set[str]] = {}
    cur = None
    for raw in out.splitlines():
        if raw and not raw.startswith(" ") and "(" in raw and raw.rstrip().endswith("):"):
            cur = raw.split(" — ")[0].replace("‼ ", "").strip()
            res[cur] = set()
        elif raw.startswith("  ") and cur:
            res[cur].add(raw.strip().split(" | ")[0])
    return res


def item(rid: str, key: str, tier: str, title: str) -> list[str]:
    return ["--item", f"{rid} ;; {key} ;; {tier} ;; {title}"]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "digest_items.yaml"
        env = dict(os.environ, GIOVANNI_DIGEST_ITEMS=str(ledger), PYTHONUTF8="1")
        env.pop("GIOVANNI_SNAPSHOT_DATE", None)

        # No ledger yet: open and stats say so and do not create one.
        out = call(env, "open", "--now", "2026-11-16")
        check("no ledger yet" in out and not ledger.exists(), "open on a fresh repo must not create the ledger")
        call(env, "verdict", "--run", "2026-11-16", "--msg", "a1 = discuss", expect=1)

        # Mon: two asks + the renewal drift; the principal answers `discuss` on all three.
        # The first emit creates the ledger. Render ids in the `#N` / `#A<N>` form are accepted.
        call(env, "emit", "--run", "2026-11-16", "--now", "2026-11-16",
             *item("#A1", ASK_SOC, "when-convenient", "Who signs the SOC 2 evidence request?"),
             *item("a2", ASK_VPE, "this-week", "Offer terms for the VP Eng finalist?"),
             *item("#2", RENEWAL, "-", "Design partner 1: profile says warming, thread says renewal under review"))
        check(ledger.is_file(), "the first emit creates the ledger")
        call(env, "verdict", "--run", "2026-11-16", "--on", "2026-11-16",
             "--msg", "a1 = discuss; #A2 = discuss; d2 = discuss")

        # Tue: run, no answer.
        call(env, "emit", "--run", "2026-11-17", "--now", "2026-11-17",
             *item("a1", ASK_SOC, "when-convenient", "Who signs the SOC 2 evidence request?"),
             *item("a2", ASK_VPE, "this-week", "Offer terms for the VP Eng finalist?"),
             *item("d1", PRICING, "-", "Pricing table still per-seat; decision says platform + entity"),
             *item("d2", RUNWAY, "-", "Board deck says 18 months runway, constitution says 16"),
             *item("d3", HIRING, "-", "Contractor bridge decided, hiring section not updated"),
             *item("d4", CHLOG, "-", "knowledge/ commit without a CHANGELOG entry"),
             *item("d5", RENEWAL, "-", "Design partner 1: profile says warming, thread says renewal under review"))

        # Defect 1: on Wed, Tuesday's drifts are UNSEEN, not CARRY.
        s = sections(call(env, "open", "--now", "2026-11-18"))
        for k in (PRICING, RUNWAY, HIRING, CHLOG):
            check(k in s.get("UNSEEN", set()), f"Wed: {k} should be UNSEEN (nobody answered Tuesday's run)")
            check(k not in s.get("CARRY", set()), f"Wed: {k} must not be CARRY")
        check(RENEWAL in s.get("CARRY", set()), "Wed: the renewal drift was seen on Mon → CARRY")
        check(ASK_VPE in s.get("ASKS", set()), "Wed: the VP Eng ask was seen once → ASKS, not VERDICT")

        # Wed: run + the principal's answers.
        call(env, "emit", "--run", "2026-11-18", "--now", "2026-11-18",
             *item("a1", ASK_SOC, "when-convenient", "Who signs the SOC 2 evidence request?"),
             *item("a2", ASK_VPE, "this-week", "Offer terms for the VP Eng finalist?"),
             *item("d1", PRICING, "-", "Pricing table still per-seat; decision says platform + entity"),
             *item("d2", RUNWAY, "-", "Board deck says 18 months runway, constitution says 16"),
             *item("d3", HIRING, "-", "Contractor bridge decided, hiring section not updated"),
             *item("d4", CHLOG, "-", "knowledge/ commit without a CHANGELOG entry"),
             *item("d5", SEATS, "-", "Seat-count row contradicts the entity layer"),
             *item("d6", RENEWAL, "-", "Design partner 1: profile says warming, thread says renewal under review"))
        msg = ("a1 = discuss; a2 = discuss; d1 = patch the table; d2 = confirm; d3 = discuss; d4 = confirm; "
               "d5 = patch; d6 = ignore 14 d")
        call(env, "verdict", "--run", "2026-11-18", "--on", "2026-11-18", "--msg", msg)
        before = ledger.read_bytes()
        call(env, "verdict", "--run", "2026-11-18", "--on", "2026-11-18", "--msg", msg)   # the same message again
        it = items(ledger)
        check(len(it[ASK_VPE]["seen_runs"]) == 2, f"VP Eng ask seen {it[ASK_VPE]['seen_runs']}, expected 2 sightings")
        check(it[ASK_VPE]["status"] == "discuss", "VP Eng ask: discuss → discuss")
        check(it[RENEWAL]["status"] == "acked" and it[RENEWAL]["until"] == "2026-12-02", "renewal: ignore 14 d → 12-02")
        for k in (PRICING, RUNWAY, CHLOG, SEATS):
            check(it[k]["status"] == "closed", f"{k} should be closed after Wednesday's verdict")
        check(it[HIRING]["status"] == "discuss" and len(it[HIRING]["seen_runs"]) == 1, "hiring drift → discuss, 1 sighting")
        check(ledger.read_bytes() == before, "repeating the same verdict message must not change the ledger")

        # Defect 2: the VP Eng ask is not VERDICT on Thu (two sightings, three runs).
        s = sections(call(env, "open", "--now", "2026-11-19"))
        check(ASK_VPE in s.get("ASKS", set()) and ASK_VPE not in s.get("VERDICT", set()),
              "Thu: VP Eng ask has 2 sightings → ASKS, not VERDICT (ageing by runs escalated it here)")
        check(HIRING in s.get("CARRY", set()), "Thu: hiring drift (discuss, 1 sighting) → CARRY")
        check(CHLOG in s.get("CLOSED within keep_days", set()), "Thu: the closed CHANGELOG drift is listed as CLOSED")

        # Refusals leave the ledger untouched.
        before = ledger.read_bytes()
        call(env, "emit", "--run", "2026-11-19", "--now", "2026-11-19",
             *item("d1", CHLOG, "-", "knowledge/ commit without a CHANGELOG entry"), expect=1)      # closed key
        call(env, "emit", "--run", "2026-11-19", "--now", "2026-11-19",
             *item("d1", RENEWAL, "-", "Design partner 1 renewal"), expect=1)                       # acked key
        call(env, "emit", "--run", "2026-11-19", "--now", "2026-11-19",
             "--item", "a1 ;; a|knowledge/pricing.md:99 ;; now ;; an ask with a drift key", expect=1)
        call(env, "emit", "--run", "2026-11-19", "--now", "2026-11-19",
             "--item", "a1 ;; ask|thread:no-tier ;; - ;; an ask without a tier", expect=1)
        call(env, "verdict", "--run", "2026-11-18", "--on", "2026-11-19", "--msg", "d9 = confirm", expect=1)
        call(env, "verdict", "--run", "2026-11-18", "--on", "2026-11-19",
             "--msg", "d3 = check with Morgan first", expect=1)                                     # unclear drift answer
        check(ledger.read_bytes() == before, "refused calls must not write")

        # An unclear drift answer passes with an explicit --set, and the words are kept verbatim.
        call(env, "verdict", "--run", "2026-11-18", "--on", "2026-11-19",
             "--msg", "d3 = check with Morgan first", "--set", "d3=discuss")
        check(items(ledger)[HIRING]["verdict"].endswith("d3 = check with Morgan first"), "verdict text kept verbatim")

        # A reply in the principal's own words: the message is evidence, --set is the reading.
        call(env, "emit", "--run", "2026-11-19", "--now", "2026-11-19",
             *item("a1", ASK_SOC, "when-convenient", "Who signs the SOC 2 evidence request?"),
             *item("a2", ASK_VPE, "this-week", "Offer terms for the VP Eng finalist?"),
             *item("d1", HIRING, "-", "Contractor bridge decided, hiring section not updated"))
        call(env, "verdict", "--run", "2026-11-19", "--on", "2026-11-19",
             "--msg", "saw it, nothing to decide today")
        s = sections(call(env, "open", "--now", "2026-11-20"))
        check(ASK_VPE in s.get("VERDICT", set()), "Fri: VP Eng ask has 3 sightings → VERDICT")
        check(HIRING not in s.get("VERDICT", set()), "Fri: hiring drift has 2 sightings → not VERDICT yet")

        # Ack expiry: flagged again → reopened and unseen; not flagged again → closed by emit.
        call(env, "emit", "--run", "2026-12-03", "--now", "2026-12-03",
             *item("d1", RENEWAL, "-", "Design partner 1 renewal still under review, 22 d"))
        it = items(ledger)
        check(it[RENEWAL]["status"] == "open" and it[RENEWAL]["seen_runs"] == [], "expired ack flagged again → open, unseen")
        call(env, "verdict", "--run", "2026-12-03", "--on", "2026-12-03", "--msg", "d1 = ignore 7d")
        call(env, "emit", "--run", "2026-12-11", "--now", "2026-12-11",
             *item("a1", ASK_SOC, "when-convenient", "Who signs the SOC 2 evidence request?"))
        it = items(ledger)
        check(it[RENEWAL]["status"] == "closed" and "expired" in it[RENEWAL]["verdict"],
              "expired ack not flagged again → closed by emit")

        # Closed by its source (not by the principal): --close, and not rendered in the same call.
        call(env, "emit", "--run", "2026-12-12", "--now", "2026-12-12",
             *item("a1", ASK_SOC, "when-convenient", "Who signs the SOC 2 evidence request?"),
             "--close", f"{ASK_SOC}=tracker comment, Morgan 2026-12-12: signed", expect=1)
        call(env, "emit", "--run", "2026-12-12", "--now", "2026-12-12",
             "--close", f"{ASK_SOC}=tracker comment, Morgan 2026-12-12: signed")
        it = items(ledger)
        check(it[ASK_SOC]["status"] == "closed" and "closed by its source" in it[ASK_SOC]["verdict"],
              "--close → closed with the source anchor")

        out = call(env, "stats", "--now", "2026-12-12")
        check(out.startswith(("digest items:", "⚠ digest items:")), f"stats prints one line, got: {out[:60]!r}")

    if FAILS:
        print("digest-items replay: FAIL")
        for f in FAILS:
            print(f"  - {f}")
        return 1
    print("digest-items replay: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
