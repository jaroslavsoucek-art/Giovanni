#!/usr/bin/env python3
"""scripts/transcript-ledger.py — which meeting transcripts the digest has already dealt with.

The only reader and writer of `memory/digest_transcripts.yaml`. Procedure: the digest skill's
`procedure.md` Step 4f; policy: docs/digest.md § Transcripts.

WHY THIS EXISTS. The digest window moves on whether or not a source answered. Transcripts do not keep
that schedule: the text appears hours after the meeting, the connector is down for a day, the run
reaches its read cap. A window forgets all three. In the source implementation the lane was one line in
the sources config, with no step and no record of what had been read. It ran three times in two months,
and the hole left by a day without the connector was never filled, because the next window started after it.

The state is two things:

    watermark   per platform: every meeting in scope that ended before it has a row
    row         one occurrence of a meeting, and what happened to its transcript

Commands:

    seen    [--via NAME]... [--now ISO]
            What the puller needs: where discovery starts, the read cap, which meetings to read again,
            which are done, which series are in scope already.
    record  --discovery NAME=ok|partial|failed|skipped... [--row "<fields>"]... [--now ISO] [--dry]
            The result of one run. The first call creates the ledger. `--now` is the end of the run's
            window, not the time of writing.
            fields = via ;; start ;; title ;; organizer ;; status [;; findings [;; ref [;; note]]]
            (an empty field in the middle is written as nothing: `queued ;; ;; <ref>`)
    stats   [--now ISO]
            The line for System hygiene; then the series that never yield a text and the meetings that
            expired unread, when there are any.

NAME is the platform's `identifier` in memory/digest_sources.md. A row belongs to a platform whose
discovery is reported in the same call, so a mistyped name is refused instead of starting a new one.

Status of a row:

    processed       read; final, never overwritten by another status
    no-transcript   the meeting has none (yet)
    unreadable      the platform has one and does not hand it over (`note` = the error code)
    error           the connector failed on this one meeting
    queued          found, not read in this run (the read cap, `max_read_per_run`, is per platform)

`processed` is done. `queued` is offered again for `lookback_days` after the meeting, the others for
`retry_days`. Only discovery `ok` moves the watermark: a run that could not look, or did not finish
looking, leaves it where it was, and the next run starts from there.

The ledger never carries a transcript, a quote or a summary: `note` is one line of at most 160
characters, and it is for an error code.

Exit 0 = ok · 1 = refused, nothing written · 2 = the ledger does not load, nothing written.
Env: GIOVANNI_TRANSCRIPT_LEDGER overrides the ledger path (tests).
"""
from __future__ import annotations

import argparse
import contextlib
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import yaml  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    yaml = None

STATUSES = ("processed", "no-transcript", "unreadable", "error", "queued")
DISCOVERY = ("ok", "partial", "failed", "skipped")
DEFAULTS = {"lookback_days": 14, "retry_days": 3, "keep_days": 60, "max_read_per_run": 4, "overlap_hours": 6}
SEP = " ;; "
FIELDS = ("via", "start", "title", "organizer", "status", "findings", "ref", "note")
CAPS = {"title": 160, "organizer": 80, "ref": 400, "note": 160}
VIA_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
STREAK = 3          # this many occurrences of a series in a row without a text → ask the organizer
STALE_DAYS = 4      # discovery older than this is behind (a long weekend is not)

HEADER = """\
# Transcript ledger — which meetings the digest has dealt with, per platform.
#
# Read and written ONLY by the plugin's scripts/transcript-ledger.py (seen · record · stats).
# Edit by hand only `config`, or to delete a platform you stopped using.
#
# platforms.<name>.watermark = every meeting in scope that ended before it has a row below.
# A row = one occurrence. No transcript text and no quotes in here: `note` is an error code.
"""


def die(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def parse_ts(value) -> datetime:
    s = str(value).strip()
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%MZ")


def series(title: str) -> str:
    """The title without case, punctuation and digits: `Board prep 12/21` and `Board prep 12/14` are one series."""
    return " ".join(re.findall(r"[^\W\d_]+", title.lower())) or title.lower()


def key(row: dict) -> tuple[str, str, str]:
    return row["via"], row["start"], " ".join(row["title"].lower().split())


# ── ledger ────────────────────────────────────────────────────────────────────

def ledger_path(repo_arg: str | None) -> Path:
    override = os.environ.get("GIOVANNI_TRANSCRIPT_LEDGER", "").strip()
    if override:
        return Path(override)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gconfig  # noqa: E402
    repo = gconfig.repo_root(repo_arg)
    return repo / str(gconfig.config(repo).get("memory_dir") or "memory") / "digest_transcripts.yaml"


@contextlib.contextmanager
def locked(ledger: Path):
    """A headless run and an interactive session can write the ledger at the same moment."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import filelock  # noqa: E402
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger.parent / ".digest_transcripts.lock", "a+") as fh:
        filelock.lock(fh)
        try:
            yield
        finally:
            filelock.unlock(fh)


def load(ledger: Path) -> dict:
    """The ledger, or an empty one when there is none yet. A broken ledger stops the run."""
    if yaml is None:
        die("PyYAML is not installed", 2)
    data: dict = {}
    try:
        if ledger.is_file():
            data = yaml.safe_load(ledger.read_text(encoding="utf-8")) or {}
        data = {"version": 1, "config": {**DEFAULTS, **(data.get("config") or {})},
                "platforms": data.get("platforms") or {}, "meetings": data.get("meetings") or []}
        for k in DEFAULTS:
            data["config"][k] = int(data["config"][k])
        for p in data["platforms"].values():
            for f in ("watermark", "last_check"):
                if p.get(f):
                    p[f] = fmt(parse_ts(p[f]))
        for r in data["meetings"]:
            r["start"] = fmt(parse_ts(r["start"]))
            if r["status"] not in STATUSES:
                raise ValueError(f"{r['start']} {r['title']}: status `{r['status']}`")
            key(r)
    except (yaml.YAMLError, ValueError, KeyError, TypeError, AttributeError) as exc:
        die(f"{ledger} does not load, nothing done: {type(exc).__name__}: {exc}", 2)
    return data


def waiting(row: dict, cfg: dict, now: datetime) -> bool:
    if row["status"] == "processed":
        return False
    days = cfg["lookback_days"] if row["status"] == "queued" else cfg["retry_days"]
    return now - parse_ts(row["start"]) <= timedelta(days=days)


def discover_from(data: dict, via: str, now: datetime) -> datetime:
    cfg = data["config"]
    floor = now - timedelta(days=cfg["lookback_days"])
    mark = (data["platforms"].get(via) or {}).get("watermark")
    return max(floor, parse_ts(mark) - timedelta(hours=cfg["overlap_hours"])) if mark else floor


def newest_first(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda r: (r["start"], r["title"]), reverse=True)


# ── seen ──────────────────────────────────────────────────────────────────────

def cmd_seen(args: argparse.Namespace, ledger: Path, now: datetime) -> int:
    data = load(ledger)
    cfg = data["config"]
    names = args.via or sorted(data["platforms"])
    if not names:
        die("no ledger yet: name the platforms with --via (their `identifier` in memory/digest_sources.md)")
    for via in names:
        rows = newest_first([r for r in data["meetings"] if r["via"] == via])
        start = discover_from(data, via, now)
        again = [r for r in rows if waiting(r, cfg, now)]
        done = [r for r in rows if r not in again and parse_ts(r["start"]) >= start - timedelta(days=1)]
        known: dict[str, str] = {}
        for r in rows:
            known.setdefault(series(r["title"]), r["title"])
        print(f"## {via} · discover_from {fmt(start)} · until {fmt(now)} · read at most {cfg['max_read_per_run']}")
        print(f"READ AGAIN ({len(again)}):")
        for r in again:
            print(f"  {r['start']} | {r['title']} | {r['status']} | ref={r.get('ref') or '-'}")
        print(f"DONE, skip ({len(done)}):")
        for r in done:
            print(f"  {r['start']} | {r['title']} | {r['status']}")
        print(f"IN SCOPE ALREADY, a series with a row ({len(known)}): {' · '.join(known.values()) or '-'}\n")
    return 0


# ── record ────────────────────────────────────────────────────────────────────

def parse_row(raw: str, platforms: dict[str, str], now: datetime) -> dict:
    parts = [p.strip() for p in raw.split(SEP.strip())]
    if not 5 <= len(parts) <= len(FIELDS):
        raise ValueError(f"expected 5–{len(FIELDS)} fields separated by `{SEP.strip()}`, got {len(parts)}")
    row = dict(zip(FIELDS, parts))
    if row["via"] not in platforms:
        raise ValueError(f"platform `{row['via']}` has no --discovery in this call")
    if row["status"] not in STATUSES:
        raise ValueError(f"status `{row['status']}` not in {STATUSES}")
    start = parse_ts(row["start"])
    if start > now + timedelta(minutes=5):
        raise ValueError(f"start {fmt(start)} is after --now {fmt(now)}")
    row["start"] = fmt(start)
    if not row["title"]:
        raise ValueError("empty title")
    for f, cap in CAPS.items():
        if len(row.get(f, "")) > cap or "\n" in row.get(f, ""):
            raise ValueError(f"{f} is longer than {cap} characters or spans lines; no transcript text in the ledger")
    if row.get("findings"):
        if not row["findings"].isdigit():
            raise ValueError(f"findings `{row['findings']}` is not a number")
        row["findings"] = int(row["findings"])
    if row["status"] == "processed":
        row.pop("ref", None)            # a finished row needs no handle for another try
    return {k: v for k, v in row.items() if v != ""}


def cmd_record(args: argparse.Namespace, ledger: Path, now: datetime) -> int:
    data = load(ledger)
    cfg = data["config"]
    platforms: dict[str, str] = {}
    rows: list[dict] = []
    errors: list[str] = []
    for raw in args.discovery:
        via, _, state = raw.partition("=")
        if not VIA_RE.match(via) or state not in DISCOVERY:
            errors.append(f"--discovery `{raw}`: expected <name>={'|'.join(DISCOVERY)}, name in a-z 0-9 -")
        platforms[via] = state
    for i, raw in enumerate(args.row or [], 1):
        try:
            rows.append(parse_row(raw, platforms, now))
        except ValueError as exc:
            errors.append(f"row {i}: {exc}")
    keys = [key(r) for r in rows]
    errors += [f"{' '.join(k)} given twice" for k in sorted({k for k in keys if keys.count(k) > 1})]
    if errors:
        for e in errors:
            print(f"REFUSED {e}", file=sys.stderr)
        die("nothing written")

    by_key = {key(r): r for r in data["meetings"]}
    added = updated = 0
    for row in rows:
        old = by_key.get(key(row))
        if old is None:
            added += 1
        elif old["status"] == "processed" and row["status"] != "processed":
            print(f"KEPT {row['start']} {row['title']}: read before, `{row['status']}` ignored")
            continue
        else:
            updated += 1
            for f in ("organizer",) if row["status"] == "processed" else ("organizer", "ref"):
                if old.get(f):
                    row.setdefault(f, old[f])
        by_key[key(row)] = row
    horizon = now - timedelta(days=cfg["keep_days"])
    data["meetings"] = newest_first([r for r in by_key.values() if parse_ts(r["start"]) >= horizon])
    for via, state in platforms.items():
        p = data["platforms"].setdefault(via, {})
        if state == "ok" and (not p.get("watermark") or parse_ts(p["watermark"]) < now):
            p["watermark"] = fmt(now)
        p["last_check"], p["last_state"] = fmt(now), state

    text = HEADER + "\n" + yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200)
    left = sum(waiting(r, cfg, now) for r in data["meetings"])
    marks = " · ".join(f"{v} {s} (watermark {data['platforms'][v].get('watermark', 'none')})" for v, s in platforms.items())
    summary = f"rows +{added} ~{updated} · pruned {len(by_key) - len(data['meetings'])} · waiting {left} · {marks}"
    if args.dry:
        print(text)
        print(f"DRY RUN — {summary}")
        return 0
    ledger.write_text(text, encoding="utf-8")
    print(f"recorded — {summary}")
    return 0


# ── stats ─────────────────────────────────────────────────────────────────────

def cmd_stats(args: argparse.Namespace, ledger: Path, now: datetime) -> int:
    data = load(ledger)
    cfg = data["config"]
    rows = newest_first(data["meetings"])
    week = [r["status"] for r in rows if now - parse_ts(r["start"]) <= timedelta(days=7)]
    left = [r for r in rows if waiting(r, cfg, now)]
    expired = [r for r in rows if r["status"] == "queued" and r not in left]
    behind = []
    for via, p in sorted(data["platforms"].items()):
        lag = (now - parse_ts(p["watermark"])).days if p.get("watermark") else None
        if lag is None or lag > STALE_DAYS:
            behind.append(f"{via} {'never complete' if lag is None else f'{lag} d'} (last: {p.get('last_state')})")
    line = "transcripts, 7 d: " + " · ".join(f"{s} {week.count(s)}" for s in STATUSES[:-1]) + f" · waiting {len(left)}"
    if not data["platforms"]:
        line = "transcripts: no run recorded yet"
    if behind:
        line += f" · discovery behind: {', '.join(behind)}"
    if expired:
        line += f" · expired unread: {len(expired)}"
    print(("⚠ " if behind or expired else "") + line)

    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        if r["status"] in STATUSES[:3]:
            groups.setdefault((r["via"], series(r["title"])), []).append(r)
    for items in groups.values():
        texts = [i for i, r in enumerate(items) if r["status"] == "processed"]
        streak = texts[0] if texts else len(items)
        if streak >= STREAK:
            r = items[0]
            last = " ".join(filter(None, (r["start"], r["status"], r.get("note"))))
            print(f"  no text {streak}× in a row: {r['title']} ({r['via']}, organizer {r.get('organizer') or '?'}; "
                  f"last: {last})")
    for r in expired:
        print(f"  expired unread: {r['start']} {r['title']} ({r['via']})")
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", help="project root (default: the session's project)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("seen")
    p.add_argument("--via", action="append")
    p.set_defaults(fn=cmd_seen)
    p = sub.add_parser("record")
    p.add_argument("--discovery", action="append", required=True)
    p.add_argument("--row", action="append")
    p.add_argument("--dry", action="store_true")
    p.set_defaults(fn=cmd_record)
    p = sub.add_parser("stats")
    p.set_defaults(fn=cmd_stats)
    for p in sub.choices.values():
        p.add_argument("--now", help="ISO 8601; default: the current time")
    args = ap.parse_args()
    try:
        now = parse_ts(args.now) if args.now else datetime.now(timezone.utc)
    except ValueError as exc:
        die(f"--now: {exc}")
    ledger = ledger_path(args.repo)
    if args.cmd == "record" and not args.dry:
        with locked(ledger):
            return args.fn(args, ledger, now)
    return args.fn(args, ledger, now)


if __name__ == "__main__":
    sys.exit(main())
