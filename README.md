# Giovanni

> Your own AI Chief of Staff — a **generic** Claude Code plugin anyone can install, fill, and run. (For teams, [**Boss**](#boss--the-org-layer-on-top) aggregates many Giovannis into one org view.)

## The problem

You run a high-context, multi-stakeholder program — as a founder, chief of
staff, head of strategy / legal / operations. Your reality is a moving
time-series: what each stakeholder believes **this month** vs last, why each
decision was made, what counterparties are likely to do next. You want an AI
assistant that still reads the situation correctly in **month six**, not just
on day one.

A prompt library cannot do this. Prompts are stateless; your reality
compounds and rots. Five specific things go wrong — and none of them are
fixed by a better prompt:

| The pain | What it looks like | What Giovanni does about it |
|---|---|---|
| **Context rot** | A single growing notes/`CLAUDE.md` file becomes a junk drawer within ~4 weeks. Canon, this-week's blockers, and dead items pile into one place until the agent can't tell what's *true* from what's merely *tracked* — and acts on the wrong tier. | **4-layer memory** (MAP → operational shortcut → topic shards → deep storage) with classify-before-append discipline, graduation criteria, and hard limits *with teeth* (300-line L1, 2% strikethrough, 14d/35d audit cadence). |
| **Stale stakeholder snapshots** | You stored a one-time bio for a counterparty. The relationship moved — souring since a specific meeting — and the snapshot silently went wrong. | **Stakeholder profiles as sentiment-trajectory time-series** (append-only), with a 6-value relationship-type enum and a *predicted-reactions* section tied to observed patterns. |
| **Prediction contamination** | The moment you read "expect Sarah to push back on Series B timing," you walk in framing the conversation around it. The prediction self-fulfills or self-prevents; the model's "track record" becomes a record of *how surfacing changed your behavior*, not how well it reads people. | **Invisible shadow hypotheses** — predictions the principal never sees during the window (see [The moat](#the-moat--invisible-shadow-hypotheses)). |
| **Honesty erosion** | RLHF trains the base model helpful-then-*agreeable*. Any review function regresses to "overall solid draft, just one concern…" — surfacing nothing you couldn't see, until you stop asking because it never changes anything. | **Adversarial-as-default review**: forced `SHIP / REWRITE / KILL` enum (no compounds), a *mandatory strongest-counter-case*, default-critical — an explicit reversal of the agreeableness bias, not an opt-in flavor. |
| **Canon ↔ reality drift** | A decision gets made but never propagates to the source-of-truth doc. Memory starts contradicting the constitution. A superseded term resurfaces. Nobody notices until a call is made on stale canon. | **Living constitution** (single source of truth, anchor IDs, supersedes-pointers, decision back-links) + **daily-digest drift detection** + a pluggable **lint/governance** layer that fails the build on contradictions. |

## What this is

Giovanni hands you the system layer *underneath* the prompts: memory that
resists drift, stakeholders modeled as trajectories, predictions that are
testable without contaminating themselves, and governance that keeps an AI
honest instead of agreeable.

It ships as **one Claude Code plugin** (`plugin/`) — skills, agents, hooks,
lint, generators, templates — and it operates on **state that lives in your
repo**: `memory/`, `knowledge/`, `deliverables/`, your governance config,
your `CLAUDE.md`. The mechanism updates like any plugin; the state is yours,
in git, forever. Nothing here is tied to a company or a domain; the synthetic
[Lattice instance](examples/lattice-finance/) just shows what a filled one
looks like. Distilled from a real domain-specific implementation, then
sanitized clean-room. It's a framework you make real by filling it — not an
out-of-the-box product.

## Boss — the org layer on top

Giovanni is **one person's** assistant. When many people each run their own
Giovanni, **Boss** sits one level above and aggregates them.

Boss treats each person's Giovanni as a **source, not as truth**: it reads
their knowledge, decisions, and memory, scores where the org **converges**
(many nodes agree → higher confidence) vs **contradicts**, and surfaces the
contested claims for a human to resolve — producing an *emergent,
confidence-ranked org canon* rather than assuming one exists. **Giovanni is
the node; Boss is the network.**

Boss is a separate, evolving design and lives in **its own repository**:
[jaroslavsoucek-art/Boss](https://github.com/jaroslavsoucek-art/Boss).

It used to live on a `Giovanni-Boss` branch here. That was a mistake worth
naming: the Boss tree is a *different* tree, not a superset of this one, so
the branch read as `main` minus ~24k lines. Anyone merging it would have
deleted Giovanni and called it a merge. Two products, two repos.

If you just want a personal Chief of Staff, you never touch Boss. If you're
rolling Giovanni out across a team, Boss is how the individual instances add
up to more than their sum.

## The moat — invisible shadow hypotheses

Most AI assistants either don't predict counterparty behavior, or predict it
**in plain sight** — which contaminates the prediction (see the table above).
Giovanni's predictive layer is three pieces, designed against that trap:

```mermaid
flowchart LR
    digest["Daily digest +<br/>stakeholder updates"] -->|"writes silently"| shadow["📦 Shadow hypotheses<br/>memory/shadow/pending/<br/><br/>Invisible to principal.<br/>Not in digest, not in briefing, not in chat."]
    shadow -->|"+90 days"| review["🔍 /giovanni:shadow-review<br/>quarterly adversarial lookback<br/>'where did the model miss?'<br/>default-skeptical on uncertainty"]
    review -->|"per-actor verdict"| calibration["📊 /giovanni:calibration-report<br/>monthly · per-actor · per-tier<br/>design-target (unvalidated): 60–80 / 20–40 / 5–15 %"]
    calibration -.tunes.-> branchout["🔮 /giovanni:branch-out<br/>3 tiers (no percentages)<br/>max t+2 horizon<br/>hard-stop on shallow actors"]
    situation["High-stakes situation"] -->|"active query"| branchout
    branchout -->|"visible to principal"| principal["👤 Principal acts on<br/>3-tier scenario tree"]
```

1. **Branch-out** *(visible)* — active simulation for a specific situation.
   Three likelihood tiers, **no fake percentages** (numeric probabilities on
   small-N stakeholder predictions are vibes with arithmetic decoration). Max
   `t+2` horizon. **Hard-stop on shallow actors**: if 2+ key actors have <5
   observed touches, `/giovanni:branch-out` refuses to run rather than emit
   caveat-degraded "best effort" predictions.

2. **Shadow hypotheses** *(invisible — the moat)* — predictions the principal
   **never sees** during the prediction window. Stored in
   `memory/shadow/pending/`, absent from digests / briefs / chat. They become
   visible only at `/giovanni:shadow-review`, after the horizon has passed and
   the outcome is structurally determined. The quarterly review runs an
   **adversarial lookback** — *"what are the strongest arguments this was NOT
   fulfilled?"* — default-skeptical, because generous verdicts inflate
   accuracy and corrupt calibration. `>80%` accuracy triggers an immediate
   re-audit (it usually means tier labels drifted).

3. **Per-actor calibration** *(monthly)* — `/giovanni:calibration-report`
   aggregates hit rates **per actor, per tier**. Framework-level accuracy is
   meaningless; what matters is *which specific stakeholders the model reads
   well*. The score tunes the triage heuristic that gates branch-out runs.

The shadow piece is what *lets you measure* — over months, once enough
hypotheses resolve — whether the model actually *sees* your stakeholders or
just generates plausible narrative. The mechanism is designed so you can't
fake your way through it; that measurement has **not happened yet** (no real
shadow hypotheses have resolved — see [Status](#status)). The machinery is
built; the track record is not. Full binding rationale:
[`plugin/docs/prediction.md`](plugin/docs/prediction.md).

## Architecture

```mermaid
flowchart TB
    P[Principal / you] --> Skills["Plugin skills<br/>/giovanni:digest · /giovanni:branch-out · /giovanni:review · /giovanni:shadow-review · ..."]
    Skills --> Workers["Plugin agents<br/>isolated context, tool-scoped<br/>(giovanni:source-puller, giovanni:researcher, giovanni:adversarial-reviewer, giovanni:prediction-runtime, ...)"]
    Workers --> State
    subgraph State["Your repo — commit-tracked state"]
      direction LR
      M["Memory<br/>4-layer:<br/>MAP → shortcut → shards → deep"]
      K["Living constitution<br/>knowledge/<br/>anchored, supersedes-pointer"]
      ST["Stakeholder profiles<br/>per-actor time-series"]
    end
    State --> Procedures["Procedures<br/>daily digest · branch-out · shadow lookback · calibration"]
    Procedures -.feeds back.-> State
    Governance["Plugin governance<br/>lint · hooks · INDEX/MAP auto-regen<br/>hard limits · audit cadence"] -.governs.- State
    Governance -.governs.- Workers
```

Two directories, one rule: **`plugin/` is mechanism, your repo is state.**
The plugin's hooks and scripts never derive the project from their own
location — they read `$CLAUDE_PROJECT_DIR`, which Claude Code hands every
hook — and nothing in the plugin is written to at run time. Update the plugin
and your memory does not move; delete the plugin and your memory is still a
git repo full of Markdown.

## See it filled — the Lattice Finance instance

Reading templates is abstract. [`examples/lattice-finance/`](examples/lattice-finance/)
is a **complete filled instance** on a synthetic domain (Alex Park / Lattice
Finance — a Series A treasury-automation SaaS): a real constitution, four
stakeholder profiles as trajectories, topic shards, decision records, a
predictive layer (branch-out + shadow + calibration), runtime digest config,
and a rendered digest transcript. It exists to prove the templates compose
into a coherent operational instance — and it is **validated in CI** on every
commit:

```bash
python3 plugin/scripts/lint.py              --repo-root examples/lattice-finance   # all governance rules pass
python3 plugin/scripts/run-digest-dryrun.py --repo-root examples/lattice-finance   # the instance is digest-ready
```

## Who this is for

- Anyone running a **high-context, multi-stakeholder program** who needs an
  assistant that *remembers across weeks* without rotting into noise.
- People who already use Claude Code and want **schema-level discipline**
  instead of stitching together yet another prompt library.
- Builders who want to study **one worked architecture** of memory +
  governance + predictive simulation before designing their own.

Not for: people looking for an out-of-the-box assistant. The work is in
filling Giovanni with your domain context and running it for months.

## Quick start

**As a plugin** — into any repo (new or existing):

```bash
# 1. In a Claude Code session, add this repo as a marketplace and install the plugin:
/plugin marketplace add jaroslavsoucek-art/Giovanni
/plugin install giovanni@giovanni

# 2. Open the repo that will hold your state (a private one — stakeholder data is sensitive) and scaffold:
/giovanni:init

# 3. Fill it — the multi-hour part: constitution, stakeholders, sources.
```

`/giovanni:init` creates `memory/`, `knowledge/`, `deliverables/`,
`docs/governance.config.yaml`, the permission half of `.claude/settings.json`
and the `CLAUDE.md` operating contract (beside your own `CLAUDE.md` if you have
one, with a one-line import). It never overwrites a file you have filled. Then
`bash <plugin>/scripts/install-hooks.sh` adds the git pre-commit (regenerate
indexes, lint) and pre-push gates.

**As a fork** — if you want the framework source next to your state (to
contribute back, or to run a pinned version):

```bash
git clone https://github.com/jaroslavsoucek-art/Giovanni.git my-chief-of-staff
cd my-chief-of-staff
git remote set-url origin <your-private-repo-url>
bash plugin/scripts/init-fork.sh          # same scaffold, from ./plugin
claude plugin marketplace add "$PWD"      # register ./plugin as a local marketplace …
claude plugin install giovanni@giovanni --scope project   # … and load it in this repo
```

Either way, filling it with real domain content — and running the predictive
layer long enough to produce accuracy signals — takes weeks; that's the actual
work, walked through in [`plugin/docs/setup-guide.md`](plugin/docs/setup-guide.md).

## Status

**Structurally validated end-to-end; not yet run against a real domain.**
8/8 specialist architects shipped; all layers have templates, schemas, agents,
procedures, and lint integration. The bundled [Lattice
instance](examples/lattice-finance/) proves the templates compose into a
lint-clean, digest-ready operational instance, and CI
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) enforces that on
every commit — plus a fresh-clone `init-fork.sh` smoke test that scaffolds,
installs the git gates and re-runs for idempotence. The plugin passes
`claude plugin validate --strict`.

What that does **not** yet include: an instance in an actual operational
domain running live `/giovanni:digest` against real signal; independent
cross-validation (the same agent built the schemas and filled the synthetic
examples — confirmation bias is acknowledged and unresolved); a listing in
Anthropic's plugin directory: the directory's policy for organizations it has
not verified (November 2026) accepts no hooks, no scripts and no `allowed-tools`
beyond Read/Grep/Glob/LS, which is the mechanism this plugin exists to ship, so
it is distributed only from this repository as a marketplace. The predictive
layer's accuracy claims are unproven until months of real shadow hypotheses resolve. Hobby project — no commercial
support, no roadmap promises. Sanitized clean-room extraction from a private
domain-specific implementation; no proprietary content carried over. See
[`docs/setup1-complete.md`](docs/setup1-complete.md).

## What's NOT in scope

- **No domain content.** No real stakeholders by name (the Lattice instance is
  a synthetic test domain), no real decision logs, no project specifics.
- **No vendor lock-in beyond the plugin format.** The plugin targets Claude
  Code; the state it operates on is plain Markdown and YAML in your repo, and
  the lint and generators are shell + Python that run without any harness.
- **No commercial support.** MIT license; use at your own risk.
- **No automatic value.** Value comes from filling it with your domain
  context and running it for months.

## What's in scope

| Layer | Where | Purpose |
|---|---|---|
| **4-layer memory** | `plugin/skeleton/memory/` (templates, examples, README — copied into your repo by `/giovanni:init`) | MAP → operational shortcut → topic shards → deep storage. Graduation criteria, hard limits, audit cadence. |
| **Living constitution** | `plugin/skeleton/knowledge/` | Single source of truth, commit-traceable, anchor IDs, supersedes-pointer, auto-INDEX. |
| **Per-stakeholder profiles** | `plugin/skeleton/memory/templates/stakeholder.template.md`, `plugin/docs/stakeholder-profiles.md` | Sentiment-trajectory time-series, communication style, predicted reactions, 6-value relationship-type enum. |
| **Daily digest** | `plugin/skills/digest/`, `plugin/skeleton/memory/digest-*.template.md`, `plugin/docs/digest.md` | 12-step procedure, parallel source-puller fan-out, drift detection with ack expiry, brief auto-gen ≤48h, predictive integration. Drifts and asks keep their state across runs in an item ledger with one writer (`plugin/scripts/digest-items.py`): an item is "seen" when the principal answered the run, not when a run rendered it. |
| **Predictive layer** *(the moat)* | `plugin/skeleton/memory/templates/{branch-out,shadow-hypothesis,calibration-actor-score}.*`, `plugin/skeleton/memory/branch-out/canonical-moves.md`, `plugin/docs/prediction.md` | Branch-out (3-tier, no %, hard-stop shallow). Shadow hypotheses (invisible at generation). Per-actor monthly calibration. |
| **Agents** | `plugin/agents/` (operational, shipped) · `.claude/agents/` (framework architects, not shipped) | 9 operational workers as `giovanni:<name>` — generic, model-tagged, tool-scoped, isolated context. Roster: `plugin/docs/agent-roster.md`. |
| **Skills** | `plugin/skills/` | `/giovanni:init`, `digest`, `branch-out`, `shadow-review`, `calibration-report`, `consistency-check`, `consistency-review`, `pulse`, `market-radar`, `review`, `redline`, `inbox`, `learn`, `learn-history`, `schedule`. Procedures sit beside the skill that runs them. |
| **Adversarial-as-default review** | `plugin/agents/adversarial-reviewer.md`, `plugin/skills/review/procedure.md`, `plugin/docs/adversarial.md` | `SHIP / REWRITE / KILL` (no compounds), strongest-counter-case requirement, default-critical. |
| **Autonomy layer** *(opt-in)* | `plugin/docs/autonomy.md`, `plugin/scripts/{inbox,schedule,mine-workflows,gconfig}.py`, `plugin/hooks/lib/{autonomy,learning}.py` | Switchable layers (`init-fork.sh --without …`), project-owned lint rules, one inbox every loop writes to, per-path autocommit vs confirm, headless runs on a clock, a learning loop that proposes skills from repeated workflows and rules from repeated corrections. For instances nobody maintains by hand. |
| **Governance + lint + CI** | `plugin/scripts/lint.{sh,py}`, `plugin/scripts/lint_rules/`, `plugin/scripts/build-*`, `plugin/scripts/init-fork.sh`, `plugin/scripts/install-hooks.sh`, `plugin/hooks/`, `.github/workflows/ci.yml` | Pluggable lint (30 Python rules + 5 bash checks, plus project-owned rules — `bash plugin/scripts/lint.sh --list`) that knows the plugin surface from the project state, INDEX/MAP/REGISTRY auto-regen, hard-limit enforcement, audit cadence, scaffolder, digest-readiness harness, CI. |

## Stats

Loose by design — the live lists are one command away (`bash plugin/scripts/lint.sh --list`, `claude plugin details giovanni`).

- 8 architect agents (framework, `.claude/agents/`) + 9 operational agents (plugin) = 17
- 15 skills · 4 procedures · 35 lint checks (30 Python rules + 5 bash) · 14 hooks
- 13 memory templates + 12 worked Lattice examples · 1 living-constitution template · 1 operating contract (`plugin/templates/CLAUDE.template.md`)
- 12 mechanism docs in `plugin/docs/` + 4 framework docs in `docs/`
- 1 fully-filled reference instance (`examples/lattice-finance/`) validated in CI

## Releasing

**Bump `version` in `plugin/.claude-plugin/plugin.json`, or the release reaches
nobody.** Claude Code detects a plugin update by that string and nothing else.
Commits merged to `main` under an unchanged version stay invisible to every
installed copy: `claude plugin update` answers "already at the latest version".
Checked on 2026-12-10 with Claude Code 2.1.317 — a new commit at an unchanged
`0.2.0` was not delivered, the same commit at `0.2.1` was.

1. Bump `version` in the PR that should reach users, or in a
   `chore(release):` commit right after the merge.
2. Keep the version in `plugin.json` only. The marketplace entry carries none;
   set in both places, `plugin.json` wins silently and the two drift.
3. Do not drop the field. Without it the commit SHA becomes the version and
   every push to `main` is a release, unfinished work included.

Installed copies then update with two commands, in this order — the second one
alone does not reliably refresh the marketplace — and a restart of Claude Code:

```bash
claude plugin marketplace update giovanni
claude plugin update giovanni@giovanni
```

The next session start re-records the plugin root for the git hooks, so
`install-hooks.sh` does not need to run again. Auto-update is off by default
for marketplaces outside Anthropic's own, and it keys on the same version
string, so it does not change the rule above.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Hard "no domain content" rule,
generic-first check before opening a PR, critical-mode default review. Hobby
project — PRs may sit.

## License

MIT — see [`LICENSE`](LICENSE).

## Origin

See [`docs/origin.md`](docs/origin.md). Sanitized clean-room extraction from a
private domain-specific implementation; no proprietary content carried over.
