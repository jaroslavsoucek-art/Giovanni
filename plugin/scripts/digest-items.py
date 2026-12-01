#!/usr/bin/env python3
"""scripts/digest-items.py — the state of every digest drift and ask: rendered, seen, decided.

The only reader and writer of <memory_dir>/digest_items.yaml (digest procedure Steps 1, 10, 12
and the response sub-flows).

WHY A LEDGER AND NOT PROSE. A digest that runs on a clock renders items nobody is there to read.
In the source implementation the state of a drift was inferred from headings in the state file,
and the age of an ask was the number of digest runs. Two errors followed on one morning. A run on
a public holiday rendered four drifts; the next run carried them as "already shown, no verdict",
one line each, although the principal had never seen them. And an ask was escalated to "decide
now" after two sightings, because it had been through three runs. Rendered is not seen.

So the unit of age is a SIGHTING: a run the principal answered. Every item a run rendered counts
as seen once when the principal answers that run, whatever the answer says about the item.

    open     before rendering: VERDICT · UNSEEN · ASKS · CARRY · expired acks · active acks ·
             recently closed (the same key is not flagged again).
    emit     after rendering: what this run rendered, one --item per drift / ask, with its render
             id; --close KEY=<anchor> for an item its source closed (not the principal),
             --reopen KEY for a key that comes back for a new reason. Creates the ledger on the
             first run.
    verdict  the principal's answer to a run. Every item of that run counts as seen once;
             `<id> = <answer>` pairs in the message set the status, --set says it explicitly.
    stats    one line for the render's System hygiene block.

Usage:
    digest-items.py [--repo R] open  [--now DATE]
    digest-items.py [--repo R] emit  --run DATE --item "<id> ;; <key> ;; <tier> ;; <title> [;; <src>]"...
                    [--reopen KEY]... [--keep KEY]... [--close "KEY=<source anchor>"]... [--now DATE] [--dry]
    digest-items.py [--repo R] verdict --run DATE --msg "<the principal's message, verbatim>" [--on DATE]
                    [--set "<id|key>=closed|discuss|open|acked:YYYY-MM-DD|ignore:N"]... [--dry]
    digest-items.py [--repo R] stats [--now DATE]

Item fields (separator ` ;; `):
    id     d<N> (drift #N of the run) or a<N> (ask #A<N>); `#3` and `#A2` are accepted and normalised
    key    the item's fingerprint, stable across runs: `<type>|<anchor>` for a drift (type = the
           letter of the drift definition, optional suffix: b, f-2) or `ask|<anchor>` for an ask.
           The anchor is what the item is ABOUT (a file and line, a task id, a thread), never its
           wording: reworded items must land on the same key.
    tier   now | this-week | when-convenient (an ask needs one; a drift may give `-`)
    title  one line, ≤ 160 chars
    src    short anchor(s) of the sources to re-read before acting on the item, ≤ 300 chars

Verdict words in `<id> = <answer>`: `discuss` → discuss (seen, wants to talk, not decided) ·
`ignore N d` → acked until on+N · drift `confirm…` / `patch…` → closed · any other ask answer →
closed. Any other drift answer is refused: say what it means with --set. A reply in the principal's
own words ("drift #2 is fine, ignore the first one for a week") goes in --msg verbatim, and the
reading of it goes in --set; the message is the evidence, --set is the interpretation.

Exit 0 = ok · 1 = refused, nothing written · 2 = internal error, nothing written.
Env: GIOVANNI_DIGEST_ITEMS overrides the ledger path (tests); GIOVANNI_SNAPSHOT_DATE pins today.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    import yaml  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    yaml = None

STATUSES = ("open", "discuss", "acked", "closed")
KINDS = ("drift", "ask")
TIERS = ("now", "this-week", "when-convenient")
DEFAULTS = {"verdict_after_seen": 3, "keep_days": 60}
SEP = " ;; "
MAX_TITLE, MAX_SRC, MAX_MSG, MAX_KEY, MAX_VERDICT = 160, 300, 2000, 300, 400

DRIFT_KEY = re.compile(r"^([a-z](?:-[a-z0-9]+)?)\|(\S.*)$")
ASK_KEY = re.compile(r"^ask\|(\S.*)$")
ID_RE = re.compile(r"^([ad])([1-9]\d*)$")
PAIR_RE = re.compile(r"(?<![\w-])(#[Aa]?[1-9]\d*|[ad][1-9]\d*)\s*=\s*([^;\n]+)")
DRIFT_CLOSE = re.compile(r"^(confirm|patch)", re.I)
DISCUSS = re.compile(r"^discuss\b", re.I)
IGNORE = re.compile(r"^ignore\s*(\d+)\s*d", re.I)
DATE_FIELDS = ("first_run", "last_run", "until", "closed", "reopened")
ITEM_ORDER = ("key", "kind", "type", "status", "tier", "title", "src", "first_run", "last_run", "runs",
              "seen_runs", "verdict", "until", "closed", "reopened")

HEADER = """\
# Digest item ledger — the state of every drift and ask: how many runs rendered it, how many of
# those the principal answered, what was decided.
#
# Read and written ONLY by the plugin's scripts/digest-items.py (open · emit · verdict · stats).
# Editing by hand is for `config` and nothing else.
#
# An item = one drift (key `<type>|<anchor>`) or one ask (`ask|<anchor>`).
# status: open (waits for the principal) · discuss (seen, wants to talk) · acked (until `until`) ·
# closed (decided; the same key is not flagged again for `keep_days`).
# seen_runs = runs the principal answered since the item was last opened. Rendered is not seen:
# a run nobody answered adds to `runs`, never to `seen_runs`. VERDICT at `verdict_after_seen`
# sightings without a decision. runs[] = what each run rendered (id → key) and the principal's
# answers, verbatim.
"""


class Refused(Exception):
    pass


def die(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s:
        raise ValueError("empty date")
    return date.fromisoformat(s[:10])


def iso(value) -> str:
    return as_date(value).isoformat()


def today_arg(value: str | None) -> date:
    if value:
        return as_date(value)
    pinned = os.environ.get("GIOVANNI_SNAPSHOT_DATE", "").strip()
    if pinned:
        try:
            return date.fromisoformat(pinned)
        except ValueError:
            pass
    return date.today()


def norm_id(raw: str) -> str:
    """`#3` → d3, `#A2` → a2; d3 / a2 pass through."""
    s = raw.strip()
    if s.startswith("#"):
        s = ("a" + s[2:]) if s[1:2] in ("A", "a") else ("d" + s[1:])
    return s.lower()


# ── paths ─────────────────────────────────────────────────────────────────────

def ledger_path(repo_arg: str | None) -> Path:
    override = os.environ.get("GIOVANNI_DIGEST_ITEMS", "").strip()
    if override:
        return Path(override)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gconfig  # noqa: E402 — late: the lint imports this module for validate() only
    repo = gconfig.repo_root(repo_arg)
    return repo / str(gconfig.config(repo).get("memory_dir") or "memory") / "digest_items.yaml"


@contextlib.contextmanager
def locked(ledger: Path):
    """A headless run and an interactive session can write the ledger at the same moment."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import filelock  # noqa: E402
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger.parent / ".digest_items.lock", "a+") as fh:
        filelock.lock(fh)
        try:
            yield
        finally:
            filelock.unlock(fh)


# ── load / validate / dump ────────────────────────────────────────────────────

def normalize(data: dict) -> dict:
    """Dates as ISO strings, missing sections as empty containers. Raises ValueError on bad dates."""
    if not isinstance(data, dict):
        raise ValueError("ledger root is not a mapping")
    cfg = data.get("config") or {}
    if not isinstance(cfg, dict):
        raise ValueError("`config` is not a mapping")
    data["config"] = cfg
    for k, v in DEFAULTS.items():
        cfg.setdefault(k, v)
    if cfg.get("baseline"):
        cfg["baseline"] = iso(cfg["baseline"])
    data["runs"] = data.get("runs") or []
    data["items"] = data.get("items") or []
    for run in data["runs"]:
        run["run"] = iso(run["run"])
        run["ids"] = {str(k): str(v) for k, v in (run.get("ids") or {}).items()}
        run["answers"] = run.get("answers") or []
        for ans in run["answers"]:
            ans["at"] = iso(ans["at"])
            ans["msg"] = str(ans.get("msg") or "")
    for it in data["items"]:
        for f in DATE_FIELDS:
            if it.get(f):
                it[f] = iso(it[f])
        it["seen_runs"] = [iso(d) for d in (it.get("seen_runs") or [])]
        it["runs"] = int(it.get("runs") or 0)
    return data


def validate(data: dict) -> list[tuple[str, str]]:
    """Schema problems as (severity, message). Shared with the lint rule `digest-items-ledger`."""
    out: list[tuple[str, str]] = []
    if data.get("version") != 1:
        out.append(("high", f"version is {data.get('version')!r}, expected 1"))
    cfg = data.get("config") or {}
    if not cfg.get("baseline"):
        out.append(("high", "config has no `baseline`"))
    for k in DEFAULTS:
        if not isinstance(cfg.get(k), int) or isinstance(cfg.get(k), bool) or cfg[k] < 1:
            out.append(("high", f"config.{k} must be a positive integer"))
    run_dates = set()
    for run in data.get("runs") or []:
        if run["run"] in run_dates:
            out.append(("high", f"run {run['run']} listed twice"))
        run_dates.add(run["run"])
        for rid in run["ids"]:
            if not ID_RE.match(rid):
                out.append(("high", f"run {run['run']}: id `{rid}` is not d<N> / a<N>"))
        for ans in run["answers"]:
            if not ans["msg"].strip():
                out.append(("high", f"run {run['run']}: answer on {ans['at']} has no message"))
    keys = set()
    for it in data.get("items") or []:
        key = str(it.get("key") or "")
        where = f"item {key or '?'}"
        if not key:
            out.append(("high", "item without key"))
            continue
        if key in keys:
            out.append(("high", f"{where}: key listed twice"))
        keys.add(key)
        kind = it.get("kind")
        if kind not in KINDS:
            out.append(("high", f"{where}: kind `{kind}` not in {KINDS}"))
        elif kind == "ask" and not ASK_KEY.match(key):
            out.append(("high", f"{where}: ask key must start with `ask|`"))
        elif kind == "drift" and (not DRIFT_KEY.match(key) or key.startswith("ask|")):
            out.append(("high", f"{where}: drift key must be `<type>|<anchor>`"))
        st = it.get("status")
        if st not in STATUSES:
            out.append(("high", f"{where}: status `{st}` not in {STATUSES}"))
        if st == "acked" and not it.get("until"):
            out.append(("high", f"{where}: acked without `until`"))
        if st == "closed" and not it.get("closed"):
            out.append(("high", f"{where}: closed without `closed` date"))
        tier = it.get("tier")
        if tier not in TIERS and not (tier in (None, "") and kind == "drift"):
            out.append(("medium", f"{where}: tier `{tier}` not in {TIERS}"))
        if not it.get("first_run") or not it.get("last_run"):
            out.append(("high", f"{where}: missing first_run / last_run"))
        elif it["first_run"] > it["last_run"]:
            out.append(("high", f"{where}: first_run after last_run"))
        if len(it["seen_runs"]) > max(it["runs"], 0):
            out.append(("high", f"{where}: seen {len(it['seen_runs'])}× but rendered {it['runs']}×"))
        title = str(it.get("title") or "")
        if not title or len(title) > MAX_TITLE or "\n" in title:
            out.append(("medium", f"{where}: title empty, multi-line or > {MAX_TITLE} chars"))
    return out


def read_file(path: Path) -> dict:
    """Parsed + normalized ledger. Raises ValueError / yaml.YAMLError (the lint reports them)."""
    if yaml is None:
        raise ValueError("PyYAML is not installed")
    return normalize(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


def load(ledger: Path) -> dict:
    try:
        data = read_file(ledger)
    except (yaml.YAMLError, ValueError, KeyError, TypeError) as exc:
        die(f"ledger does not load: {exc}", 2)
    bad = [m for sev, m in validate(data) if sev == "high"]
    if bad:
        die("ledger invalid, nothing done: " + "; ".join(bad[:5]), 2)
    return data


def ordered(it: dict) -> dict:
    out = {k: it[k] for k in ITEM_ORDER if k in it and it[k] not in (None, "")}
    out["seen_runs"] = list(it.get("seen_runs") or [])
    out["runs"] = int(it.get("runs") or 0)
    return {k: out[k] for k in ITEM_ORDER if k in out}


STATUS_RANK = {s: i for i, s in enumerate(STATUSES)}


def dump(data: dict) -> str:
    items = sorted(data["items"], key=lambda i: i["key"])
    items = sorted(items, key=lambda i: i["last_run"], reverse=True)
    items = sorted(items, key=lambda i: STATUS_RANK.get(i["status"], 9))
    runs = sorted(data["runs"], key=lambda r: r["run"], reverse=True)
    body = {"version": 1, "config": data["config"],
            "runs": [{"run": r["run"],
                      "ids": dict(sorted(r["ids"].items(), key=lambda kv: (kv[0][0], int(kv[0][1:])))),
                      "answers": r["answers"]} for r in runs],
            "items": [ordered(i) for i in items]}
    return HEADER + "\n" + yaml.safe_dump(body, allow_unicode=True, sort_keys=False, width=200)


def write(ledger: Path, data: dict, dry: bool, summary: str) -> int:
    text = dump(data)
    try:
        check = normalize(yaml.safe_load(text))
    except (yaml.YAMLError, ValueError) as exc:
        die(f"rendered ledger does not parse, nothing written: {exc}", 2)
    bad = [m for sev, m in validate(check) if sev == "high"]
    if bad:
        die("rendered ledger invalid, nothing written: " + "; ".join(bad[:5]), 2)
    if dry:
        print(text)
        print(f"DRY RUN — {summary}")
        return 0
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(text, encoding="utf-8")
    print(summary)
    return 0


# ── classification ────────────────────────────────────────────────────────────

def bucket(it: dict, today: date, cfg: dict) -> str:
    st, seen = it["status"], len(it["seen_runs"])
    if st in ("open", "discuss"):
        if seen >= int(cfg["verdict_after_seen"]):
            return "verdict"
        if seen == 0:
            return "unseen"
        return "ask" if it["kind"] == "ask" else "carry"
    if st == "acked":
        return "expired" if as_date(it["until"]) < today else "acked"
    if st == "closed" and as_date(it["closed"]) >= today - timedelta(days=int(cfg["keep_days"])):
        return "closed"
    return "gone"


def line(it: dict) -> str:
    bits = [it["key"], it.get("tier") or "-",
            f"first {it['first_run']} · runs {it['runs']} · seen {len(it['seen_runs'])} · {it['status']}"]
    if it["status"] == "acked":
        bits[-1] += f" until {it['until']}"
    if it["status"] == "closed":
        bits[-1] += f" {it['closed']}"
    bits.append(it.get("title", ""))
    if it.get("src"):
        bits.append(f"src: {it['src']}")
    if it.get("verdict") and it["status"] in ("discuss", "acked", "closed"):
        bits.append(f"verdict: {it['verdict']}")
    return "  " + " | ".join(bits)


SECTIONS = (
    ("verdict", "‼ VERDICT — first in Asks; the principal picks from fixed options, the item has been seen enough"),
    ("unseen", "UNSEEN — render in full: the principal has not been given this item to decide yet"),
    ("ask", "ASKS — into Asks; `seen` is the number of sightings"),
    ("carry", "CARRY — drift seen without a verdict: one line in the render"),
    ("expired", "ACK EXPIRED — drift detection re-evaluates; if it does not recur, emit closes it"),
    ("acked", "ACKED — do not flag until `until`"),
    ("closed", "CLOSED within keep_days — do not flag the same key again (emit refuses it without --reopen)"),
)


def unanswered_runs(data: dict) -> list[str]:
    return sorted((r["run"] for r in data["runs"] if not r["answers"]), reverse=True)


def cmd_open(args: argparse.Namespace, ledger: Path) -> int:
    if not ledger.is_file():
        print("no ledger yet — the first `emit` creates it. Every drift and ask of this run is new.")
        return 0
    data = load(ledger)
    cfg = data["config"]
    today = today_arg(args.now)
    print(f"today: {today} · verdict_after_seen {cfg['verdict_after_seen']} · keep_days {cfg['keep_days']} · "
          f"baseline {cfg['baseline']}")
    groups: dict[str, list[dict]] = {}
    for it in data["items"]:
        groups.setdefault(bucket(it, today, cfg), []).append(it)
    for name, label in SECTIONS:
        rows = sorted(groups.get(name, []), key=lambda i: (i["kind"] != "ask", i["first_run"], i["key"]))
        print(f"\n{label} ({len(rows)}):")
        for it in rows:
            print(line(it))
    missing = unanswered_runs(data)
    print(f"\nRuns the principal has not answered: {', '.join(missing) if missing else '0'}")
    print("A new item's key is its fingerprint (`<type>|<anchor>` / `ask|<anchor>`). If it equals an ACKED or "
          "CLOSED key, do not flag the item.")
    return 0


# ── emit ──────────────────────────────────────────────────────────────────────

def parse_item(raw: str) -> dict:
    parts = [p.strip() for p in raw.split(SEP)]
    if len(parts) not in (4, 5):
        raise Refused(f"expected 4–5 fields separated by `{SEP.strip()}`, got {len(parts)}")
    rid, key, tier, title = parts[:4]
    rid = norm_id(rid)
    src = parts[4] if len(parts) == 5 else ""
    m = ID_RE.match(rid)
    if not m:
        raise Refused(f"id `{parts[0]}` is not d<N> / a<N> (or #N / #A<N>)")
    kind = "drift" if m.group(1) == "d" else "ask"
    if len(key) > MAX_KEY or "\n" in key:
        raise Refused(f"key `{key[:40]}…` multi-line or > {MAX_KEY} chars")
    if kind == "ask":
        if not ASK_KEY.match(key):
            raise Refused(f"{rid}: ask key must be `ask|<anchor>`, got `{key}`")
        typ = "ask"
    else:
        dm = DRIFT_KEY.match(key)
        if not dm or key.startswith("ask|"):
            raise Refused(f"{rid}: drift key must be `<type>|<anchor>`, got `{key}`")
        typ = dm.group(1)
    if tier in ("-", ""):
        if kind == "ask":
            raise Refused(f"{rid}: an ask needs a tier ({' | '.join(TIERS)})")
        tier = ""
    elif tier not in TIERS:
        raise Refused(f"{rid}: tier `{tier}` not in {TIERS}")
    for label, value, cap in (("title", title, MAX_TITLE), ("src", src, MAX_SRC)):
        if len(value) > cap:
            raise Refused(f"{rid}: {label} is {len(value)} chars (cap {cap})")
        if "\n" in value or "\r" in value:
            raise Refused(f"{rid}: {label} spans lines")
    if not title:
        raise Refused(f"{rid}: empty title")
    return {"id": rid, "key": key, "kind": kind, "type": typ, "tier": tier, "title": title, "src": src}


def cmd_emit(args: argparse.Namespace, ledger: Path) -> int:
    run = iso(args.run)
    if ledger.is_file():
        data = load(ledger)
    else:
        data = normalize({"version": 1, "config": {"baseline": run}})
    cfg = data["config"]
    if as_date(run) > today_arg(args.now) + timedelta(days=1):
        die(f"run {run} is in the future")
    if run < cfg["baseline"]:
        die(f"run {run} is before baseline {cfg['baseline']}")
    parsed, errors = [], []
    for i, raw in enumerate(args.item or [], 1):
        try:
            parsed.append(parse_item(raw))
        except Refused as exc:
            errors.append(f"item {i}: {exc}")
    for field in ("id", "key"):
        vals = [p[field] for p in parsed]
        for v in sorted({v for v in vals if vals.count(v) > 1}):
            errors.append(f"{field} `{v}` given twice in one call")
    by_key = {it["key"]: it for it in data["items"]}
    reopen, keep = set(args.reopen or []), set(args.keep or [])
    for p in parsed:
        old = by_key.get(p["key"])
        if old and old["kind"] != p["kind"]:
            errors.append(f"{p['id']}: key `{p['key']}` is a {old['kind']} in the ledger")
        if old and p["key"] not in reopen:
            if old["status"] == "closed":
                errors.append(f"{p['id']}: `{p['key']}` was closed {old['closed']} ({old.get('verdict', '?')}) — "
                              "do not flag it, or --reopen KEY if it comes back for a new reason")
            elif old["status"] == "acked" and as_date(old["until"]) >= as_date(run):
                errors.append(f"{p['id']}: `{p['key']}` is acked until {old['until']} — do not flag it, "
                              "or --reopen KEY")
    for k in sorted(reopen - {p["key"] for p in parsed}):
        errors.append(f"--reopen {k}: not among this run's items")
    closes: dict[str, str] = {}
    for raw in args.close or []:
        key, sep, reason = raw.partition("=")
        key, reason = key.strip(), reason.strip()
        if not sep or not reason:
            errors.append(f"--close `{raw}`: expected <key>=<anchor of the source that closed the item>")
        elif key not in by_key:
            errors.append(f"--close `{key}`: no such key in the ledger")
        elif by_key[key]["status"] == "closed":
            errors.append(f"--close `{key}`: already closed {by_key[key]['closed']}")
        elif key in {p["key"] for p in parsed}:
            errors.append(f"--close `{key}`: also among this run's items — render it or close it, not both")
        elif len(reason) > MAX_SRC or "\n" in reason:
            errors.append(f"--close `{key}`: reason multi-line or > {MAX_SRC} chars")
        else:
            closes[key] = reason
    if errors:
        for e in errors:
            print(f"REFUSED {e}", file=sys.stderr)
        die("nothing written")

    runs_by_date = {r["run"]: r for r in data["runs"]}
    rerun = run in runs_by_date
    added = updated = reopened = 0
    for p in parsed:
        it = by_key.get(p["key"])
        if it is None:
            it = {"key": p["key"], "kind": p["kind"], "type": p["type"], "status": "open",
                  "first_run": run, "last_run": run, "runs": 1, "seen_runs": []}
            by_key[p["key"]] = it
            added += 1
        else:
            expired = it["status"] == "acked" and as_date(it["until"]) < as_date(run)
            if p["key"] in reopen or expired:
                it["status"] = "open"
                it["seen_runs"] = []
                it["reopened"] = run
                it.pop("until", None)
                it.pop("closed", None)
                reopened += 1
            else:
                updated += 1
            if it["last_run"] != run:
                it["runs"] = int(it["runs"]) + 1
                it["last_run"] = run
        it["title"] = p["title"]
        if p["tier"]:
            it["tier"] = p["tier"]
        if p["src"]:
            it["src"] = p["src"]
    emitted = {p["key"] for p in parsed}

    auto_closed = []
    for it in by_key.values():
        if (it["status"] == "acked" and as_date(it["until"]) < as_date(run)
                and it["key"] not in emitted and it["key"] not in keep):
            it["status"] = "closed"
            it["closed"] = run
            it["verdict"] = (f"{it.get('verdict', '')} · ack until {it['until']} expired, "
                             f"not flagged again in run {run}").strip(" ·")[:MAX_VERDICT]
            it.pop("until", None)
            auto_closed.append(it["key"])
    for key, reason in closes.items():
        it = by_key[key]
        it["status"] = "closed"
        it["closed"] = run
        it.pop("until", None)
        it["verdict"] = f"{run} · closed by its source: {reason}"[:MAX_VERDICT]

    ids = {p["id"]: p["key"] for p in parsed}
    if rerun:
        runs_by_date[run]["ids"] = ids
    else:
        data["runs"].append({"run": run, "ids": ids, "answers": []})

    horizon = as_date(run) - timedelta(days=int(cfg["keep_days"]))
    items = [it for it in by_key.values()
             if not (it["status"] == "closed" and as_date(it["closed"]) < horizon)]
    pruned = len(by_key) - len(items)
    data["items"] = items
    data["runs"] = [r for r in data["runs"] if as_date(r["run"]) >= horizon]

    summary = (f"emitted run {run}{' (re-emit, ids replaced)' if rerun else ''} — items +{added} ~{updated} "
               f"reopened {reopened} · closed by source {len(closes)} · ack expired and closed {len(auto_closed)} · "
               f"pruned {pruned}")
    for k in auto_closed:
        summary += f"\n  closed (ack expired, not flagged again): {k}"
    return write(ledger, data, args.dry, summary)


# ── verdict ───────────────────────────────────────────────────────────────────

def status_from_answer(kind: str, answer: str, on: date) -> tuple[str, str | None] | None:
    a = answer.strip()
    if DISCUSS.match(a):
        return "discuss", None
    m = IGNORE.match(a)
    if m:
        return "acked", (on + timedelta(days=int(m.group(1)))).isoformat()
    if kind == "drift":
        return ("closed", None) if DRIFT_CLOSE.match(a) else None
    return "closed", None


def parse_set(raw: str, on: date) -> tuple[str, str, str | None]:
    if "=" not in raw:
        raise Refused(f"--set `{raw}`: expected <id|key>=<status>")
    target, value = raw.rsplit("=", 1)
    target, value = target.strip(), value.strip()
    if value in ("closed", "discuss", "open"):
        return target, value, None
    m = re.fullmatch(r"acked:(\d{4}-\d{2}-\d{2})", value)
    if m:
        return target, "acked", m.group(1)
    m = re.fullmatch(r"ignore:(\d+)", value)
    if m:
        return target, "acked", (on + timedelta(days=int(m.group(1)))).isoformat()
    raise Refused(f"--set `{raw}`: status must be closed|discuss|open|acked:YYYY-MM-DD|ignore:N")


def cmd_verdict(args: argparse.Namespace, ledger: Path) -> int:
    if not ledger.is_file():
        die("no ledger: a verdict answers a run, and no run has been emitted yet")
    data = load(ledger)
    run = iso(args.run)
    on = today_arg(args.on)
    msg = (args.msg or "").strip()
    runs_by_date = {r["run"]: r for r in data["runs"]}
    by_key = {it["key"]: it for it in data["items"]}
    errors: list[str] = []
    if run not in runs_by_date:
        die(f"run {run} is not in the ledger (emit it first, or name the run the principal answered)")
    if not msg:
        die("--msg is empty: the verdict is the principal's dated statement, verbatim")
    if len(msg) > MAX_MSG:
        die(f"--msg is {len(msg)} chars (cap {MAX_MSG})")
    if on < as_date(run):
        die(f"--on {on} is before run {run}")
    r = runs_by_date[run]
    ids = r["ids"]

    changes: dict[str, tuple[str, str | None, str]] = {}   # key -> (status, until, verdict text)
    for raw_id, answer in PAIR_RE.findall(msg):
        rid, answer = norm_id(raw_id), answer.strip()
        if rid not in ids:
            errors.append(f"`{raw_id}` is not an id of run {run} (ids: {', '.join(sorted(ids)) or 'none'}) — "
                          "wrong --run, or a number from another render")
            continue
        key = ids[rid]
        it = by_key.get(key)
        if it is None:
            errors.append(f"`{raw_id}` → `{key}` is no longer in the ledger")
            continue
        res = status_from_answer(it["kind"], answer, on)
        if res is None:
            changes[key] = ("?", None, f"{on} · {rid} = {answer}")
        else:
            changes[key] = (res[0], res[1], f"{on} · {rid} = {answer}")
    for raw in args.set or []:
        try:
            target, st, until = parse_set(raw, on)
        except Refused as exc:
            errors.append(str(exc))
            continue
        key = ids.get(norm_id(target), target)
        if key not in by_key:
            errors.append(f"--set `{target}`: no such id in run {run} and no such key")
            continue
        prev = changes.get(key)
        text = prev[2] if prev else f"{on} · {target} = {st}{':' + until if until else ''} (--set)"
        changes[key] = (st, until, text)
    for key, (st, _u, text) in changes.items():
        if st == "?":
            errors.append(f"unclear drift verdict: «{text}» — say what it means with "
                          "--set <id>=closed|discuss|acked:<date>|ignore:<days>")
    if errors:
        for e in errors:
            print(f"REFUSED {e}", file=sys.stderr)
        die("nothing written")

    duplicate = any(a["msg"] == msg and a["at"] == on.isoformat() for a in r["answers"])
    if not duplicate:
        r["answers"].append({"at": on.isoformat(), "msg": msg})
    seen = 0
    for key in ids.values():
        it = by_key.get(key)
        if it is not None and run not in it["seen_runs"] and it["status"] in ("open", "discuss"):
            it["seen_runs"] = sorted(it["seen_runs"] + [run])
            seen += 1
    for key, (st, until, text) in changes.items():
        it = by_key[key]
        it["status"] = st
        it["verdict"] = text[:MAX_VERDICT]
        it.pop("until", None)
        it.pop("closed", None)
        if st == "acked":
            it["until"] = until
        elif st == "closed":
            it["closed"] = on.isoformat()
        elif st == "open":
            it["seen_runs"] = []
            it["reopened"] = on.isoformat()
    counts = {s: sum(1 for c in changes.values() if c[0] == s) for s in STATUSES}
    summary = (f"verdict on run {run} ({on}){' — message already recorded' if duplicate else ''}: seen +{seen} · "
               f"closed {counts['closed']} · discuss {counts['discuss']} · acked {counts['acked']} · "
               f"reopened {counts['open']} · no verdict {len(ids) - len(changes)}")
    return write(ledger, data, args.dry, summary)


# ── stats ─────────────────────────────────────────────────────────────────────

def cmd_stats(args: argparse.Namespace, ledger: Path) -> int:
    if not ledger.is_file():
        print("digest items: no ledger yet")
        return 0
    data = load(ledger)
    cfg = data["config"]
    today = today_arg(args.now)
    b: dict[str, int] = {}
    for it in data["items"]:
        name = bucket(it, today, cfg)
        b[name] = b.get(name, 0) + 1
    soon = sum(1 for it in data["items"] if it["status"] == "acked"
               and today <= as_date(it["until"]) <= today + timedelta(days=2))
    closed7 = sum(1 for it in data["items"] if it["status"] == "closed"
                  and as_date(it["closed"]) >= today - timedelta(days=7))
    discuss = sum(1 for it in data["items"] if it["status"] == "discuss")
    missing = unanswered_runs(data)
    flag = "⚠ " if (b.get("expired") or b.get("verdict") or len(missing) >= 2) else ""
    pending = b.get("verdict", 0) + b.get("unseen", 0) + b.get("ask", 0) + b.get("carry", 0)
    print(f"{flag}digest items: waiting {pending} (VERDICT {b.get('verdict', 0)} · unseen {b.get('unseen', 0)} · "
          f"asks {b.get('ask', 0)} · carry {b.get('carry', 0)}; of these discuss {discuss}) · "
          f"acked {b.get('acked', 0)} (expire within 2 d: {soon}) · ack expired {b.get('expired', 0)} · "
          f"closed in 7 d {closed7} · runs not answered: {', '.join(missing) if missing else '0'}")
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
    if yaml is None:
        die("digest-items.py needs PyYAML (pip install pyyaml)", 2)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("open")
    p.add_argument("--now")
    p.set_defaults(fn=cmd_open, writes=False)
    p = sub.add_parser("emit")
    p.add_argument("--run", required=True)
    p.add_argument("--item", action="append")
    p.add_argument("--reopen", action="append")
    p.add_argument("--keep", action="append")
    p.add_argument("--close", action="append")
    p.add_argument("--now")
    p.add_argument("--dry", action="store_true")
    p.set_defaults(fn=cmd_emit, writes=True)
    p = sub.add_parser("verdict")
    p.add_argument("--run", required=True)
    p.add_argument("--msg", required=True)
    p.add_argument("--on")
    p.add_argument("--set", action="append")
    p.add_argument("--dry", action="store_true")
    p.set_defaults(fn=cmd_verdict, writes=True)
    p = sub.add_parser("stats")
    p.add_argument("--now")
    p.set_defaults(fn=cmd_stats, writes=False)
    args = ap.parse_args()
    ledger = ledger_path(args.repo)
    try:
        if args.writes:
            with locked(ledger):
                return args.fn(args, ledger)
        return args.fn(args, ledger)
    except (ValueError, KeyError) as exc:
        die(f"{type(exc).__name__}: {exc}", 2)
    return 2


if __name__ == "__main__":
    sys.exit(main())
