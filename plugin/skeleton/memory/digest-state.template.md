# Digest state

<!--
============================================================================
THIS IS A TEMPLATE. Copy to memory/digest_state.md and edit as digest runs.

Operational state for the daily digest procedure (plugin `skills/digest/procedure.md`).
The session-start hook (plugin `hooks/session-start-digest.sh`) reads from this
file to compute cadence reminders. The digest workflow reads + writes it each run.

Persistence: this file IS committed to git. State changes commit in batch with
related principal action (drift confirms, ack additions, shadow lookback
resolutions). Do NOT commit on every digest run — only when the principal acts.

============================================================================
-->

## Last run

- timestamp: <YYYY-MM-DDTHH:MM:SSZ>
- sha: <git short rev at run time>

<!--
On first run ever: leave blank. The digest workflow will ASK the principal for
a manual seed window rather than guessing. Subsequent runs auto-update.

The timestamp is the upper bound of the LAST run's window. The next run uses
it as the lower bound — so the window is `[timestamp, now]`.
-->

## Source health

<!--
Per-source consecutive-failure counter, maintained by the digest workflow
(Step 12) and read by the health gate (Step 4a).

ONE LINE PER SOURCE. The `last_error` field is one terse sentence about the
most recent failure — not a history. Durable lessons about a connector's
quirks (auth shape, rate limits, which query spellings it refuses) belong in
memory/digest_sources.md, which is meant to accumulate. This file is state:
every run rewrites it, nothing piles up.

A counter at or above `skip_threshold` does NOT mean "skip". It means "probe
before trusting it" — see Step 4a. A successful probe resets the counter to 0.
-->

- skip_threshold: 3

| source | consecutive_failures | last_error |
|---|---|---|
| <source_id> | 0 | — |

## Shadow review cadence

- last_shadow_review_date: <YYYY-MM-DD or null>
- review_cadence_days: 90

<!--
last_shadow_review_date is null until /shadow-review runs the first time.
The digest workflow flags `⚠ /shadow-review due` in render output if
(today - last_shadow_review_date) > review_cadence_days, or if the field is
null AND the framework has been running > review_cadence_days.
-->

## Shadow generation stats

<!--
Rolling counts. Reset by /calibration-report at month boundary. Used by
prediction-architect's calibration aggregation + triage threshold review.
-->

- generated_today: 0
- rejected_specificity_today: 0
- expired_no_ground_truth_today: 0
- hard_fail_triggered_today: false
- last_generated: <comma-separated hypothesis IDs from this cycle, or null>
- lookback_resolved_today: <summary: "N matched, M falsified, K expired" or null>

## Brief generation stats

<!--
Counts how many briefs were generated / refreshed this cycle. Useful for
detecting brief-spam (cadence too loose) or brief-drought (eligibility
criteria too tight). Surfaced in monthly calibration report.
-->

- generated_today: 0
- refreshed_today: 0
- skipped_ineligible_today: 0

## Active acks

<!--
VERBAL acks only: the principal said "X changed" in chat, outside a digest
(procedure § Memory ack flow). An ack on a drift the digest rendered
(`#N ignore Nd`) does NOT go here. It lives in memory/digest_items.yaml,
written by scripts/digest-items.py verdict, and a line here would be a second
source of truth (lint: digest-items-ledger).

Format:
- [ack <YYYY-MM-DD> expires <YYYY-MM-DD>] <one-line description> | source: <chat <date> | digest <date> #N> | trigger: <why this ack was added>

Expiry rules:
- Default ack duration: 7 days. Override with explicit "ignore Nd" or "natrvalo".
- "Permanent" ack: set expires to 9999-12-31. Use sparingly — usually the
  underlying drift signals a documentation gap that should be patched, not
  permanently silenced.
- Expired acks auto-move to "## Expired acks" at next digest run.
- Re-evaluation: if drift still applies after expiry, re-flag (Step 10).
-->

## Expired acks (audit trail)

<!--
Append-only audit trail. Useful for:
- /calibration-report (which drifts kept resurfacing → documentation gap)
- Pattern analysis (drift category vs ack frequency)

Format same as active acks but marked expired.
-->

(none yet)
