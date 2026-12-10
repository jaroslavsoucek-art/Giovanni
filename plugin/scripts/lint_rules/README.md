# scripts/lint_rules/

Pluggable lint rules for `scripts/lint.py`. Each `.py` file in this directory is one rule. Files starting with `_` are skipped (use for shared helpers).

## Adding a rule

Create `scripts/lint_rules/<rule_name>.py`:

```python
"""One-line description of what the rule checks."""

CHECK_ID = "kebab-case-identifier"

def run(ctx) -> None:
    """ctx is LintContext (see scripts/lint.py).

    Access:
      ctx.repo                  pathlib.Path of repo root
      ctx.config                dict of governance config (see governance.config.template.yaml)
      ctx.memory_dir()          memory dir path
      ctx.knowledge_dir()       knowledge dir path
      ctx.constitution_path()   constitution file path
      ctx.l1_path()             L1 operational memory path

    Emit findings via:
      ctx.add(severity, CHECK_ID, message)

    Severity: 'critical' | 'high' | 'medium' | 'low' — every one of them gates (exit 1).
    'note' is printed and never gates: use it for a signal about time or tempo, not
    about the tree being committed (see NOTE in lint.py).
    """
    # ...
```

Optional helpers from `lint.py`:

```python
from lint import parse_frontmatter, rel, HAVE_YAML
```

## Conventions

- One rule per file; one `CHECK_ID` per file.
- Description in module docstring (top of file). The docstring is documentation, not used by the runner.
- Default severity in the rule itself — caller cannot override.
- Rules should be **idempotent and side-effect-free**. No writes, no network, no env mutation.
- Rules should **degrade gracefully** when their target doesn't exist (no constitution file → return cleanly, don't crash).
- Rules should **respect config** — if a behaviour is toggled by `governance.config.yaml`, read `ctx.config["<key>"]`.

## Listing rules

```
bash scripts/lint.sh --list
```

## Running one rule

```
bash scripts/lint.sh --check <CHECK_ID>
```

## Built-in rules

| CHECK_ID | Severity (default) | Purpose |
|---|---|---|
| `adversarial-verdict-format` | low | Persisted adversarial reviews use the SHIP/REWRITE/KILL enum + count fields (no-op without `memory/intel/adversarial/`) |
| `branch-out-no-recommendation` | medium / critical | Branch-out artifacts stay generative — no recommendation prose or structure |
| `constitution-anchors` | medium | Constitution headers have `{#anchor-id}` |
| `decision-propagation` | high | A decision that supersedes or amends an earlier one lists where the old state still lives, published pages included |
| `decision-trigger-conditions` | critical | Decision records have non-empty `trigger_conditions` |
| `deliverables-registry` | high | Deliverables ↔ `_registry.yaml` bidirectional completeness, schema + status enum (no-op without `_registry.yaml`) |
| `digest-state-freshness` | note (low for a broken state file) | Digest state `last_run_timestamp` is recent (operational tempo signal; reported, never gates) |
| `digest-items-ledger` | high / medium | The digest item ledger is valid (the writer's own `validate()`) and is the only place a drift's state lives |
| `domain-leak` | high | Configurable denylist for prior-domain content carry-over |
| `l1-size` | high / critical | L1 operational memory line count (warn 300, fail 400) |
| `l1-strikethrough-ratio` | medium / critical | Strikethrough ratio in L1 (warn 2 %, fail 5 %) |
| `no-percentages-in-predictions` | high | Predictive artifacts use the three-tier enum, never numeric probabilities |
| `readme-surface` | medium | The README names everything that can be run (plugin: skills + agents; project: its own run files and skills) |
| `shadow-expired-pending` | medium / high | Pending shadow hypotheses not past `horizon_at`; resolved ones carry a filled `adversarial_check` |
| `slash-command-registry` | low | `skills/README.md` registry table in sync with command files |
| `stakeholder-frontmatter` | medium | Stakeholder profiles match the documented frontmatter schema (required fields, enums, slug ↔ filename) |
| `stakeholder-slug-exists` | medium | `key_stakeholders` slugs resolve to profile files |
| `topic-shard-frontmatter` | medium | Topic shards have required frontmatter fields |
| `silence-counter-verified` | high / medium | A "N days of silence" claim in L1 / an active shard carries `[verified YYYY-MM-DD]` ≤ `silence_stamp_max_days`, or is a past fact with no counter |
| `rules-register-pointers` | medium | Every `docs/invariants.md#<id>` pointer in `CLAUDE.md` / `templates/CLAUDE.template.md` resolves to a Behavioral rules entry |
| `pii-scan` | critical / high | Chat-history workspace never tracked by git; learned skills, house style and `memory/learning/` carry no identifiers (patterns + harvested denylist). No-op without `learning.history` |

Plus bash-side checks (in `scripts/lint.sh`, not Python plugins):

| CHECK_ID | Purpose |
|---|---|
| `index-stale` | `knowledge/INDEX.md` matches `build-knowledge-index.sh --dry` ([SKIP] on shallow clones) |
| `map-stale` | `memory/MAP.md` matches `build-memory-map.sh --dry` ([SKIP] on shallow clones) |
| `registry-stale` | `deliverables/REGISTRY.md` matches `build-deliverables-registry.py --dry` (opt-in — only when `_registry.yaml` exists) |
| `hook-syntax` | Every `hooks/*.sh` passes `bash -n` |
| `script-syntax` | Every `scripts/*.sh` and `scripts/git-hooks/*` passes `bash -n` |

## Self-test fixtures

New rule ⇒ new fixture suite in `scripts/lint-fixtures/<check-id>/{pass,fail}/`
(see `scripts/lint-fixtures/README.md`). Run the harness:

```
bash scripts/run-lint-fixtures.sh
```
