"""Lint rule: a draft says who it is for and by when it goes.

WHY THIS EXISTS. In the source implementation the deliverables registry held 69 drafts
with a median age of 21 days. It was complete, its lint was green, and it could not say
which of the 69 somebody was waiting for: a letter to a sponsor and a page of sizing
notes were both `status: draft`. So nobody went through the list, and the drafts that
mattered aged with the rest.

The rule: a draft names its `consumer` (a person, a group, a forum) and its `ship_by`
(YYYY-MM-DD). A working paper nobody outside waits for says so and says why:
`consumer: internal — <what it is for>`; it needs no date.

It holds only drafts dated on or after `send_queue_from`. A project that already has
drafts would otherwise go red on the day it updates the plugin, on files nobody touched,
and a permanent red teaches a gate to be ignored. While the date is not set, drafts that
do not name both are counted in one note, and nothing fails.

What this rule does NOT hold, on purpose: a `ship_by` that has passed. That would turn
the lint red by the calendar and not by a change. `build-deliverables-registry.py --queue`
lists those, and the light audit gives each of them a verdict: send, kill or re-date
(docs/governance.md § Light audit).

Config:
  send_queue_from   ISO date. Set it to the day the project adopts the rule.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

CHECK_ID = "deliverables-consumer"
SEVERITY = "high"

_HOW = ("`consumer: <who it is for>` and `ship_by: YYYY-MM-DD`, or for a working paper "
        "`consumer: internal — <what it is for>`")


def _registry_script():
    """The script that prints the queue; its helpers decide here too."""
    path = Path(__file__).resolve().parent.parent / "build-deliverables-registry.py"
    spec = importlib.util.spec_from_file_location("giovanni_deliverables_registry", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(ctx) -> None:
    from lint import NOTE, rel, HAVE_YAML  # type: ignore[import-not-found]

    registry_yaml = ctx.deliverables_dir() / "_registry.yaml"
    if not registry_yaml.is_file() or not HAVE_YAML:
        return  # registry not adopted; a missing PyYAML is reported by `deliverables-registry`

    import yaml  # type: ignore[import-not-found]

    try:
        entries = (yaml.safe_load(registry_yaml.read_text(encoding="utf-8")) or {}).get("entries") or []
    except Exception:
        return  # unparseable: `deliverables-registry` reports it
    drafts = [e for e in entries if isinstance(e, dict) and e.get("file") and e.get("status") == "draft"]
    reg = _registry_script()
    where = rel(registry_yaml, ctx.repo)

    start = str(ctx.config.get("send_queue_from") or "").strip()
    if not start:
        silent = [e for e in drafts
                  if reg.internal_reason(e.get("consumer")) is None and reg.missing_fields(e)]
        if silent:
            oldest = min(silent, key=lambda e: str(e.get("date")))
            ctx.add(NOTE, CHECK_ID,
                    f"{where}: {len(silent)} draft(s) do not say who they are for or when they go, the oldest is "
                    f"'{oldest['file']}' ({oldest.get('date')}). Set `send_queue_from` in "
                    "docs/governance.config.yaml to hold new drafts to it")
        return
    active_from = reg.iso_date(start)
    if active_from is None:
        ctx.add("medium", CHECK_ID, f"send_queue_from: '{start}' is not YYYY-MM-DD, so no draft is checked")
        return

    for e in drafts:
        born = reg.iso_date(e.get("date"))
        if born is not None and born < active_from:
            continue  # older than the rule: the light audit goes through it
        reason = reg.internal_reason(e.get("consumer"))
        if reason is None:
            missing = reg.missing_fields(e)
            if missing:
                ctx.add(SEVERITY, CHECK_ID, f"{where}: draft '{e['file']}' has no {' and no '.join(missing)} — add {_HOW}")
        elif len(reason) < 5:
            ctx.add("medium", CHECK_ID,
                    f"{where}: draft '{e['file']}' is marked internal without a reason — "
                    "`consumer: internal — <what it is for>`")
