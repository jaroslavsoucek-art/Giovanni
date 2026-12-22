# Deliverables — outbound artifacts + lifecycle registry

`deliverables/` is the landing zone for **outbound artifacts**: drafts in progress, decks, one-pagers, exports, generated documents — anything produced *for* someone outside the repo. Per the authority hierarchy ([`docs/governance.md`](../docs/governance.md) § Authority hierarchy), everything here is explicitly **non-authoritative**: a deliverable may contradict the constitution and memory, because it is a draft or a frozen snapshot, not canon.

This directory also hosts the **opt-in lifecycle registry** that keeps the directory navigable once it grows.

---

## Directory contract

| Path | What it is |
|---|---|
| `deliverables/<file>` | An outbound artifact (any format — md, html, pdf, xlsx, generator scripts). |
| `deliverables/_registry.yaml` | Lifecycle registry — single source of truth for each artifact's status. Opt-in; see "When to activate". |
| `deliverables/_registry.template.yaml` | Template for the registry (this repo ships it; copy to `_registry.yaml` at activation). |
| `deliverables/REGISTRY.md` | Auto-generated, human-readable view of the registry. Built by `<plugin>/scripts/build-deliverables-registry.py`. **Never hand-edit.** |
| `deliverables/_archive/` | Superseded artifacts with zero inbound references. Outside the registry. |

**Not here:** interview transcripts, study files with respondents' names, performance figures about named people. They stay outside git altogether ([`docs/invariants.md`](../docs/invariants.md) → `people-data-outside-repo`).

The external write gate applies here: deliverables are the **draft-first** destination. The agent drafts into `deliverables/`, the principal confirms the specific publish/send action. See [`docs/governance.md`](../docs/governance.md) § External write gate.

---

## Registry schema

`_registry.yaml` holds one entry per file:

```yaml
entries:
  - file: <filename or folder name, relative to deliverables/>
    status: <live | draft | sent | superseded>
    type: <document | artifact | generator | infra | ...>   # free vocabulary, keep it small
    date: 'YYYY-MM-DD'    # creation/send date of the artifact — NOT last edit
    consumer: <who it is for | internal — what it is for>   # every draft
    ship_by: 'YYYY-MM-DD' # every draft with a consumer: the day it goes
    note: <one line — what it is, where it went, what supersedes it>
```

**Status enum (binding):**

| Status | Meaning |
|---|---|
| `live` | Maintained artifact / valid reference — changes as the project changes. |
| `draft` | In preparation / not yet sent (send queue, pending review). |
| `sent` | Delivered / presented / published — **FROZEN**, do not edit. |
| `superseded` | Replaced by a newer version or decision — candidate for `_archive/` once zero-referenced. |

---

## Binding rules

1. **New file in `deliverables/` ⇒ entry in `_registry.yaml`.** The `deliverables-registry` lint rule enforces bidirectional completeness: every file has an entry, every entry points at an existing file. Exempt: `_archive/`, dotfiles, `README.md`, `REGISTRY.md`, `*.template.yaml`.
2. **Status flip = edit the yaml. NEVER rename or move the file.** Status lives in metadata, not in the path. This is the **anti-link-rot rule**: memory shards, decision records, and knowledge docs hold pointers to deliverable paths. Renaming `pricing-deck.md` to `pricing-deck-FINAL-sent.md` breaks every inbound reference for zero information gain — the registry already knows it was sent. **Flip it in the session that sent it.** An entry nobody flipped still says `draft`, and after a while `draft` says nothing: a triage in the source found 66 drafts older than a month, and 15 of them had already gone out.
3. **After any yaml edit, regenerate:** `python3 <plugin>/scripts/build-deliverables-registry.py`. `REGISTRY.md` is deterministic output (grouped by status, date-descending within group); lint flags it as stale when it doesn't match a `--dry` regeneration.
4. **`date` is the artifact's creation/send date**, not its last-edit date. It answers "when did this enter the world", which is what you need when triaging what is stale.
5. **Archive sweep at full-audit cadence.** At each full memory audit (`audit_full_cadence_days`, default 35 — see [`docs/governance.md`](../docs/governance.md) § Audit cadence), sweep `superseded` entries whose files have zero inbound references into `_archive/` and remove their registry entries. Until the sweep, superseded files stay in place so existing pointers keep resolving.
6. **`sent` artifacts are frozen.** If a sent document needs changes, that's a new draft entry — the sent version is the historical record of what the counterparty actually received.
7. **A draft says who it is for and by when it goes.** `consumer` is a person, a group or a forum, `ship_by` the day. A working paper nobody outside waits for says `consumer: internal — <what it is for>`, with the reason, and needs no date. The `deliverables-consumer` lint rule holds new drafts to it from the day in `send_queue_from`; older drafts never fail it.
8. **Drafts leave by a verdict.** `python3 <plugin>/scripts/build-deliverables-registry.py --queue` prints the send queue, and every 14 days the light audit clears it: send, kill (`superseded`) or re-date (a new `ship_by`, and the consumer is told). See [`docs/governance.md`](../docs/governance.md) § Light audit.

---

## When to activate

The registry is **deferred by default** — its three lint checks (`deliverables-registry` schema/orphan check, `deliverables-consumer`, `registry-stale` freshness check) no-op while `_registry.yaml` is absent. New forks should not start with it.

**Activation trigger: your flat deliverables directory exceeds ~50 files.** Below that, you can still eyeball the directory and the maintenance cost outweighs the link-rot risk. Above it, "which version did we actually send?" starts costing real time.

To activate:

1. `cp deliverables/_registry.template.yaml deliverables/_registry.yaml`
2. Replace the example entries with one entry per existing file (one backfill commit).
3. Set `send_queue_from` in `docs/governance.config.yaml` to today: from now on a new draft names its consumer and its date. The backfilled ones go through the send queue instead.
4. `python3 <plugin>/scripts/build-deliverables-registry.py`
5. `bash <plugin>/scripts/lint.sh --check deliverables-registry` — must be clean.

Config: `deliverables_dir` in `docs/governance.config.yaml` (default `deliverables`, env override `GIOVANNI_DELIVERABLES_DIR`).

---

## Worked example (Lattice Finance test domain)

Alex drafts the Series B narrative as `2026-05-30_series-b-narrative-v0.3.md` (`status: draft`, `consumer: sarah-vyas`, `ship_by: '2026-06-30'`, their next monthly 1:1). If the light audit after that day still finds a draft, Alex sends it, drops it, or gives it a new date and tells Sarah. After Sarah's redline, v0.4 goes out — v0.4's entry flips to `sent` (frozen), v0.3 flips to `superseded`. **Neither file is renamed or moved.** The topic shard `memory/topics/series-b-prep.md` keeps pointing at both paths and both pointers still resolve. At the next full audit, v0.3 has zero inbound references left and sweeps to `_archive/`.
