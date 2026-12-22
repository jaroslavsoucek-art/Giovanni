#!/usr/bin/env python3
"""Replay test for scripts/transcript-ledger.py.

Run by scripts/run-lint-fixtures.sh (pre-push + CI). Replays the sequence the ledger exists for:

    Mon  both platforms answer; one meeting is over the read cap, one has no text yet
    Tue  one platform's connector is down
    Wed  it is back, and discovery has to start on Monday, not on Tuesday

then the edges: what is offered again and for how long, what is refused with the file untouched,
what never overwrites a transcript already read, and what `stats` says out loud.

Works on a temporary ledger (GIOVANNI_TRANSCRIPT_LEDGER); never touches a project's memory.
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

SCRIPT = Path(__file__).resolve().parent / "transcript-ledger.py"
FAILS: list[str] = []
MON, TUE, WED = "2026-11-16T06:00Z", "2026-11-17T06:00Z", "2026-11-18T06:00Z"


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "digest_transcripts.yaml"
        env = dict(os.environ, GIOVANNI_TRANSCRIPT_LEDGER=str(ledger), PYTHONUTF8="1")

        def call(*args: str, now: str, expect: int = 0) -> str:
            p = subprocess.run([sys.executable, str(SCRIPT), *args, "--now", now], env=env,
                               capture_output=True, text=True, encoding="utf-8")
            if p.returncode != expect:
                FAILS.append(f"`{' '.join(args)[:90]}` exit {p.returncode}, expected {expect}: {p.stderr.strip()[:300]}")
            return p.stdout + p.stderr

        def record(*rows: str, now: str, expect: int = 0, **discovery: str) -> str:
            args = [a for k, v in discovery.items() for a in ("--discovery", f"{k}={v}")]
            return call("record", *args, *[a for r in rows for a in ("--row", r)], now=now, expect=expect)

        def block(out: str, head: str) -> str:
            """The indented lines under the line that starts with `head`."""
            lines, on = [], False
            for line in out.splitlines():
                if not line.startswith("  "):
                    on = line.startswith(head)
                elif on:
                    lines.append(line)
            return "\n".join(lines)

        def status(title: str) -> list[str]:
            data = yaml.safe_load(ledger.read_text(encoding="utf-8"))
            return [m["status"] for m in data["meetings"] if m["title"] == title]

        # A fresh project: `seen` works from the config's platform names and writes nothing.
        call("seen", now=MON, expect=1)
        out = call("seen", "--via", "zoom", now=MON)
        check("discover_from 2026-11-02T06:00Z" in out, "first run: discovery starts lookback_days back")
        check("no run recorded yet" in call("stats", now=MON), "stats before the first run says so")
        check(not ledger.exists(), "seen and stats must not create the ledger")

        record("zoom ;; 2026-11-13T09:00Z ;; Board prep 11/13 ;; Sarah Vyas ;; processed ;; 3",
               "zoom ;; 2026-11-13T14:00+01:00 ;; SOC 2 evidence review ;; Morgan Chen ;; queued ;; ;; uuid-77",
               "meet ;; 2026-11-13T15:00Z ;; Pricing v2 working session ;; Priya Shah ;; no-transcript",
               now=MON, zoom="ok", meet="ok")
        out = call("seen", now=MON)
        check("2026-11-13T13:00Z | SOC 2 evidence review | queued | ref=uuid-77" in block(out, "READ AGAIN"),
              "a queued meeting is offered again, in UTC and with the handle to read it by")
        check("Board prep" not in block(out, "DONE"), "DONE lists only what discovery can still return")

        # Tue: zoom is down. Wed: its discovery starts at Monday's watermark, meet's at Tuesday's.
        record(now=TUE, zoom="failed", meet="ok")
        out = call("seen", now=WED)
        check("## zoom · discover_from 2026-11-16T00:00Z" in out, "after an outage discovery starts before the hole")
        check("## meet · discover_from 2026-11-17T00:00Z" in out, "the platform that answered has moved on")
        for state in ("partial", "skipped"):
            record(now=WED, zoom=state)
            check("discover_from 2026-11-16T00:00Z" in call("seen", "--via", "zoom", now=WED),
                  f"discovery `{state}` must not move the watermark")

        # Retry: no-transcript for retry_days after the meeting, queued for lookback_days.
        check("Pricing v2" not in block(call("seen", "--via", "meet", now=WED), "READ AGAIN"),
              "no-transcript is given up after retry_days")
        check("SOC 2" in block(call("seen", "--via", "zoom", now="2026-11-26T06:00Z"), "READ AGAIN"),
              "queued is still offered after retry_days")
        check("expired unread: 1" in call("stats", now="2026-11-28T06:00Z"), "a meeting that expired unread is reported")

        # A series that has a row is in scope, whatever date its title carries.
        out = call("seen", "--via", "zoom", now=WED)
        known = [line for line in out.splitlines() if line.startswith("IN SCOPE ALREADY")]
        check(len(known) == 1 and "Board prep" in known[0] and "SOC 2" in known[0], "known series are listed")

        # A transcript that was read stays read; the retry of a queued one succeeds and drops its handle.
        out = record("zoom ;; 2026-11-13T09:00Z ;; Board prep 11/13 ;; ;; error ;; ;; ;; 502",
                     "zoom ;; 2026-11-13T13:00Z ;; SOC 2 evidence review ;; ;; processed ;; 0", now=WED, zoom="ok")
        check("KEPT" in out and status("Board prep 11/13") == ["processed"], "processed is never downgraded")
        check(status("SOC 2 evidence review") == ["processed"], "queued → processed on the same row, not a second one")
        text = ledger.read_text(encoding="utf-8")
        check("uuid-77" not in text and "Morgan Chen" in text, "a read row drops its handle and keeps its organizer")

        # Refusals: the whole call, with the file untouched.
        before = ledger.read_bytes()
        good = "zoom ;; 2026-11-17T09:00Z ;; VP Eng finalist debrief ;; Alex Park ;; queued"
        for bad, why in (
            ("zooom ;; 2026-11-17T09:00Z ;; Board prep ;; Sarah Vyas ;; queued", "a platform nobody reported discovery for"),
            ("zoom ;; 2026-11-19T09:00Z ;; Board prep ;; Sarah Vyas ;; queued", "a meeting after the end of the window"),
            ("zoom ;; 2026-11-17T09:00Z ;; Board prep ;; Sarah Vyas ;; read", "an unknown status"),
            ("zoom ;; 2026-11-17T09:00Z ;; Board prep ;; Sarah Vyas", "a row without a status"),
            ("zoom ;; 2026-11-17T09:00Z ;; Board prep ;; Sarah Vyas ;; error ;; ;; ;; " + "word " * 40, "text in the note"),
            (good, "the same meeting twice in one call"),
        ):
            record(good, bad, now=WED, expect=1, zoom="ok")
            check(ledger.read_bytes() == before, f"{why}: refused, but the ledger changed")
        record(good, now=WED, expect=1, zoom="fine")
        call("record", "--discovery", "zoom=ok", "--row", good, "--dry", now=WED)
        check(ledger.read_bytes() == before, "an unknown discovery state and a dry run write nothing")

        # Recording the same run twice changes nothing; a late record of an older run does not move back.
        record(good, now=WED, zoom="ok")
        once = ledger.read_bytes()
        record(good, now=WED, zoom="ok")
        check(ledger.read_bytes() == once, "the same call twice must leave the same file")
        record(now=TUE, zoom="ok")
        check("watermark: 2026-11-18T06:00Z" in ledger.read_text(encoding="utf-8"), "the watermark never moves back")

        # stats: a series that never yields a text is named after three in a row, a text ends the streak.
        weekly = [f"meet ;; 2026-{d}T10:00Z ;; Design partner 1 check-in ;; Priya Shah ;; unreadable ;; ;; ;; 403"
                  for d in ("11-19", "11-26", "12-03")]
        record(*weekly[:2], now="2026-11-27T06:00Z", meet="ok")
        check("in a row" not in call("stats", now="2026-11-27T06:00Z"), "two without a text is not a series yet")
        record(weekly[2], now="2026-12-04T06:00Z", meet="ok")
        out = call("stats", now="2026-12-04T06:00Z")
        check("no text 3× in a row: Design partner 1 check-in (meet, organizer Priya Shah" in out, "three in a row is")
        check("discovery behind: zoom 16 d" in out and "meet 0 d" not in out, "a platform left behind is named")
        record("meet ;; 2026-12-10T10:00Z ;; Design partner 1 check-in ;; Priya Shah ;; processed ;; 2",
               now="2026-12-11T06:00Z", meet="ok")
        check("in a row" not in call("stats", now="2026-12-11T06:00Z"), "a text ends the streak")
        out = call("seen", "--via", "meet", now="2026-12-11T06:00Z")
        check("2026-12-10T10:00Z | Design partner 1 check-in | processed" in block(out, "DONE"),
              "a read meeting that discovery returns again is in DONE")

        # keep_days prunes; a broken ledger stops the run and stays as it is.
        record(now="2027-01-30T06:00Z", meet="ok")
        check(status("Board prep 11/13") == [] and status("Design partner 1 check-in") == ["processed", "unreadable"],
              "rows older than keep_days are pruned, the rest stay")
        ledger.write_text("meetings: [{via: zoom, start: yesterday}]\n", encoding="utf-8")
        record(now=WED, expect=2, zoom="ok")
        check("yesterday" in ledger.read_text(encoding="utf-8"), "a broken ledger is not overwritten")

    if FAILS:
        print("transcript-ledger replay: FAIL")
        for f in FAILS:
            print(f"  - {f}")
        return 1
    print("transcript-ledger replay: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
