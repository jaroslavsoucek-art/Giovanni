# lint-fixtures

Test fixtures for `scripts/lint.sh` and `scripts/lint.py`. Each fixture is a minimal mock repo subset that exercises one check in either passing or failing state. All fixture content uses the synthetic test domain (Lattice Finance — see `docs/test-domain.md`); never real domain content.

## Layout

```
<check-id>/
├── pass/                  # files that should NOT trigger the check
│   └── <minimal repo subset>
├── fail/                  # files that SHOULD trigger the check
│   └── <minimal repo subset>
└── fail-<what>/           # optional: a second way to fail, on its own
    └── <minimal repo subset>
```

The fixture's directory is treated as `LINT_REPO_ROOT` — so a fixture at `l1-size/fail/memory/CLAUDE_MEMORY.md` is picked up by the `l1-size` check when lint runs with `LINT_REPO_ROOT=scripts/lint-fixtures/l1-size/fail`.

## Test runner

`scripts/run-lint-fixtures.sh` iterates every `<check-id>/{pass,fail}*/` directory, runs `scripts/lint.sh --check <check-id>` against it, and asserts:

- `pass/` → lint exits 0
- `fail/`, `fail-<what>/` → lint exits 1

Some checks run with `GIOVANNI_*` env overrides so fixtures stay compact (e.g. `l1-size` runs with a 7-line warn limit) — see the override table in `run-lint-fixtures.sh`.

## Adding fixtures

New rule ⇒ new fixture suite. When adding a check to `scripts/lint_rules/` or `scripts/lint.sh`:

1. Create `scripts/lint-fixtures/<check-id>/pass/` with files that satisfy the invariant
2. Create `scripts/lint-fixtures/<check-id>/fail/` with files that violate it
3. Run `bash scripts/run-lint-fixtures.sh` and confirm both behave as expected

Fixture content rules: synthetic test domain only (Lattice Finance cast), English only, minimal — just enough structure to trip or satisfy the one check under test.

## Current fixtures

- `l1-size` — pass: short L1; fail: L1 over the (overridden) critical limit
- `l1-strikethrough-ratio` — pass: no strikethrough; fail: ratio over the (overridden) max
- `decision-trigger-conditions` — pass: filled trigger section; fail: empty section
- `topic-shard-frontmatter` — pass: complete frontmatter; fail: missing fields + bad status
- `stakeholder-frontmatter` — pass: schema-complete profile; fail: missing fields, bad enums, slug↔filename mismatch
- `deliverables-registry` — pass: registry ↔ files consistent; fail: invalid status, orphan entry, unregistered file
- `deliverables-consumer` — pass: a draft with `consumer` + `ship_by`, a working paper with its reason, a draft older than `send_queue_from`, a sent file; pass-unset: every defect below but no date in the config, so one note and exit 0; fail: no `ship_by`; fail-consumer: no `consumer`; fail-internal: `consumer: internal` without a reason (each one defect apart from pass)
- `registry-stale` — pass: REGISTRY.md matches regen; fail: REGISTRY.md stale vs `_registry.yaml`
- `silence-counter-verified` — pass: stamped counter, past-fact form, counter in a comment, resolved shard; fail: unstamped counter in L1 + stale stamp in an active shard (clock pinned via `GIOVANNI_SNAPSHOT_DATE`)
- `rules-register-pointers` — pass: every `docs/invariants.md#<id>` pointer has an entry; fail: one pointer dangles
- `decision-propagation` — pass: a reversal whose `## Propagation` has the published-pages line; fail: the same record without that line (one defect apart)
- `readme-surface` — pass: README names the workflow, the command and the skill; fail: `fixture-flow` is missing while `st-fixture-flow` is present (substring matching would pass it)
- `digest-state-size` — pass: short entries, a long comment that does not count; fail: many short entries over the (overridden) file cap; fail-entry: one long entry in a file under that cap
- `control-file-size` — pass: both files under the (overridden) caps, a path that is only mentioned is not counted; fail-import: a short `CLAUDE.md` that imports a long file; fail-state: an audit state that kept its old lines
- `inbox-health` — pass: one valid item; pass-overflow: more open items than `max_open`, so one note and exit 0; fail: a date that is no date, a key used twice, a closed item
- `digest-items-ledger` — pass: a valid ledger + a verbal ack in the state file; fail: the same ledger + a digest drift ack kept as a line in the state file

Checks without fixtures (covered by lint runs against the real repo for now): `index-stale`, `map-stale`, `hook-syntax`, `script-syntax` (need a git repo / scripts tree inside the fixture), `digest-state-freshness` (needs date manipulation), `constitution-anchors`, `domain-leak`, `adversarial-verdict-format`, `slash-command-registry`, `stakeholder-slug-exists`. Follow-up can extend.
