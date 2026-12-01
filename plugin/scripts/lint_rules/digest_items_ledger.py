"""Lint rule: the digest item ledger is valid, and it is the only place a drift's state lives.

`memory/digest_items.yaml` records, for every drift and ask, how many runs rendered it,
how many of those the principal answered, and what was decided. It exists because
"rendered" was being read as "seen" (the story is in `scripts/digest-items.py` and
`docs/digest.md` § Item ledger).

Two checks:

  1. The ledger loads and passes the schema of `scripts/digest-items.py` (`validate()`,
     shared, so the rule and the writer cannot disagree about what valid means).
  2. `memory/digest_state.md` § Active acks carries no ack whose source is a digest drift
     dated on or after the ledger's baseline. A drift ack written as a line in the state
     file is a second source of truth: the ledger still says `open`, the next run flags
     the drift again, and the principal is asked twice. (Acks the principal gave in chat,
     outside a digest, stay in the state file; that is their home.)

No-op until the ledger exists: the first `emit` creates it.

What this rule does NOT hold: whether the agent emitted every item it rendered, and
whether a key is the right fingerprint. The replay test (`scripts/test-digest-items.py`)
holds the mechanics; the fingerprint is judgement.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

CHECK_ID = "digest-items-ledger"
SEVERITY = "high"
LAYER = "digest"

_ACKS_RE = re.compile(r"^## Active acks\s*\n(.*?)(?=^## |\Z)", re.M | re.S)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_ROW_RE = re.compile(r"^- \[ack (\d{4}-\d{2}-\d{2})\b[^\]]*\](.*)$", re.M)


def run(ctx) -> None:
    from lint import rel  # type: ignore[import-not-found]

    ledger = ctx.memory_dir() / "digest_items.yaml"
    if not ledger.is_file():
        return
    mod_path = Path(__file__).resolve().parent.parent / "digest-items.py"
    spec = importlib.util.spec_from_file_location("giovanni_digest_items", mod_path)
    if spec is None or spec.loader is None:
        ctx.add(SEVERITY, CHECK_ID, f"{rel(ledger, ctx.repo)} exists but scripts/digest-items.py cannot be loaded")
        return
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        data = mod.read_file(ledger)
    except Exception as exc:  # a ledger that does not parse is the finding
        ctx.add(SEVERITY, CHECK_ID, f"{rel(ledger, ctx.repo)} does not load: {type(exc).__name__}: {exc}")
        return
    for sev, msg in mod.validate(data):
        ctx.add(sev, CHECK_ID, f"{rel(ledger, ctx.repo)}: {msg}")

    state = ctx.memory_dir() / "digest_state.md"
    if not state.is_file():
        return
    try:
        text = _COMMENT_RE.sub("", state.read_text(encoding="utf-8"))
    except OSError:
        return
    baseline = str((data.get("config") or {}).get("baseline") or "")
    section = _ACKS_RE.search(text)
    if not (section and baseline):
        return
    for m in _ROW_RE.finditer(section.group(1)):
        day, rest = m.group(1), m.group(2)
        if day >= baseline and re.search(r"source:\s*digest\b", rest, re.I):
            ctx.add(SEVERITY, CHECK_ID,
                    f"{rel(state, ctx.repo)} § Active acks: a digest drift acked {day} is written as a line here — "
                    "a drift's state lives in the ledger; record it with "
                    "`digest-items.py verdict --run <run> --msg \"<the principal's words>\" --set <id>=ignore:<days>` "
                    "and delete the line")
