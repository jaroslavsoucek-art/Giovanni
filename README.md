# Giovanni

> **You don't prompt it. You raise it.** Your own AI Chief of Staff: a Claude Code plugin that takes the strongest model you can get and removes its permission to guess. Install it in any repo, in any domain. (For teams, [**Boss**](#boss--the-org-layer-on-top) aggregates many Giovannis into one org view.)

## Brilliant, and not allowed to guess

A language model is brilliant and unreliable in the same breath. A chatbot
hands you both and leaves you to tell them apart, every answer, forever.

Giovanni keeps the brilliance and takes away the guessing. It does that with
code that sits between the model and your work, not with a longer prompt. A
prompt is a request the model can talk itself past. A hook and a failing
commit are not.

### What it cannot do

Each line is enforced by a hook or by a lint that fails the commit. None of
them depends on the model agreeing.

- **It cannot record a decision without the conditions for revisiting it.**
  The commit is blocked.
- **It cannot reverse a decision and leave the old one standing somewhere.**
  The reversal must list every place the old state still lives.
- **It cannot write through a connector without asking you, action by
  action.** Chat, email, wiki, tracker: every write verb stops at a gate. A
  channel you marked read-only is refused outright.
- **It cannot let its own map of the repo go stale.** The indexes are
  regenerated and compared on every commit.
- **It cannot carry a number forward as if it had checked it.** "Nine days of
  silence" without the date somebody re-read the thread fails the lint.
- **It cannot mark a finding as seen because it was shown.** Seen means you
  answered.
- **With the autonomy layer on, it cannot touch canon without your yes**, and
  never in an unattended run.

Where code cannot reach, the rule is still written down, with the incident
that caused it, and the list of rules no code enforces is published in the
repo. See [The core](#the-core--never-more-certain-than-its-sources).

### What changes for you

| With a chatbot | With Giovanni |
|---|---|
| You correct an answer. Next week you correct it again. | You correct it once. The correction is classified on the spot, and when it repeats it comes back as a proposed standing rule with the reason attached. |
| You trust the whole answer or none of it. | Every claim is labelled fact, analogy or estimate, and a fact carries a source outside the repo. You know which sentences to lean on. |
| It agrees with you. | A review returns `SHIP`, `REWRITE` or `KILL` and must argue the strongest case against your draft. |
| Its memory is one pile of notes. | Memory is tiered by authority. A stale note cannot outrank a decision. |
| You explain the same job every time. | A sequence you repeat is noticed and proposed as a skill. It starts working only after you say yes. |
| It starts from zero. | It can read months of your chat history and propose your first skills, in the format you already accept. The history itself never enters the repo. |
| It forgets what you decided and why. | Every decision is a record with its reasoning, its alternatives and its back-link from canon. |

That is the shift: from somebody who asks a chatbot questions to somebody who
is raising an assistant. Every correction makes it stricter, and no new rule
or skill goes live without your yes. (Corrections, skills and history are the
learning loop, which is opt-in like the rest of the autonomy layer.)

### One mechanism, any domain

Nothing in the plugin knows what your work is.

- **The mechanism is the plugin; the state is your repo.** Memory, canon,
  decisions and drafts are plain files in git that you own. The plugin updates
  like any other plugin.
- **Layers switch off.** A practice with unconnected cases has no use for
  stakeholder trajectories or a daily digest. Turn them off and their files,
  rules and commands disappear.
- **Your domain adds its own rules.** A case file has a phase, a deadline has
  a source: write that as a lint rule in your repo and it runs next to the
  plugin's 32.
- **It works for a principal who never reads a diff.** One inbox, automatic
  saving outside canon, runs on a clock.

It was distilled from an implementation that runs a multi-stakeholder program
every day. It also runs in a professional office for a principal who does not
read diffs.

### The limit, stated once

It is not infallible. No model is, and a README that says otherwise is the
first thing you should not trust. The claim is narrower and you can check it:
it does not state more than its sources, it tells you which kind of claim you
are reading, and a mistake you corrected leaves a rule behind.

## The problem

You run a high-context, multi-stakeholder program — as a founder, chief of
staff, head of strategy / legal / operations. Your reality is a moving
time-series: what each stakeholder believes **this month** vs last, why each
decision was made, which commitments are still open. You want an AI
assistant that still reads the situation correctly in **month six**, not just
on day one.

A prompt library cannot do this. Prompts are stateless; your reality
compounds and rots. Five specific things go wrong — and none of them are
fixed by a better prompt:

| The pain | What it looks like | What Giovanni does about it |
|---|---|---|
| **Context rot** | A single growing notes/`CLAUDE.md` file becomes a junk drawer within ~4 weeks. Canon, this-week's blockers, and dead items pile into one place until the agent can't tell what's *true* from what's merely *tracked* — and acts on the wrong tier. | **4-layer memory** (MAP → operational shortcut → topic shards → deep storage) with classify-before-append discipline, graduation criteria, and hard limits *with teeth* (300-line L1, 2% strikethrough, 14d/35d audit cadence). |
| **Stale stakeholder snapshots** | You stored a one-time bio for a counterparty. The relationship moved — souring since a specific meeting — and the snapshot silently went wrong. | **Stakeholder profiles as sentiment-trajectory time-series** (append-only), with a 6-value relationship-type enum and a *predicted-reactions* section tied to observed patterns. |
| **Honesty erosion** | RLHF trains the base model helpful-then-*agreeable*. Any review function regresses to "overall solid draft, just one concern…" — surfacing nothing you couldn't see, until you stop asking because it never changes anything. | **Adversarial-as-default review**: forced `SHIP / REWRITE / KILL` enum (no compounds), a *mandatory strongest-counter-case*, default-critical — an explicit reversal of the agreeableness bias, not an opt-in flavor. |
| **Canon ↔ reality drift** | A decision gets made but never propagates to the source-of-truth doc. Memory starts contradicting the constitution. A superseded term resurfaces. Nobody notices until a call is made on stale canon. | **Living constitution** (single source of truth, anchor IDs, supersedes-pointers, decision back-links) + **daily-digest drift detection** + a pluggable **lint/governance** layer that fails the build on contradictions. |
| **Nobody maintains it** | The system assumes a principal who reads diffs, runs audits on a cadence and remembers to say "remember this". Most do not. State never gets committed, audits never run, reminders nag into a void, and by month three the repo describes a world that ended in month one. | **Autonomy layer** *(opt-in)*: one inbox every loop writes to, autocommit per path with canon held for a one-word yes, runs on a clock, and a learning loop that proposes skills and rules from repeated work (see [When nobody maintains it](#when-nobody-maintains-it--the-autonomy-layer)). |

## What this is

Giovanni hands you the system layer *underneath* the prompts: memory that
resists drift, stakeholders modeled as trajectories, a daily digest that
catches where reality left the canon behind, and governance that keeps an AI
honest instead of agreeable.

One idea runs through all of it: the assistant should never be more certain
than its sources. The next section spells that out, and it is the one to read
if you read only one.

It ships as **one Claude Code plugin** (`plugin/`) — skills, agents, hooks,
lint, generators, templates — and it operates on **state that lives in your
repo**: `memory/`, `knowledge/`, `deliverables/`, your governance config,
your `CLAUDE.md`. The mechanism updates like any plugin; the state is yours,
in git, forever. Nothing here is tied to a company or a domain; the synthetic
[Lattice instance](examples/lattice-finance/) just shows what a filled one
looks like. Distilled from a real domain-specific implementation, then
sanitized clean-room. It's a framework you make real by filling it — not an
out-of-the-box product.

## The core — never more certain than its sources

An assistant with memory has one failure that matters more than the rest: it
tells you, fluently, something that used to be true, was only ever planned, or
was never said. Giovanni is arranged so that this is hard to do and visible
when it happens. If there is a moat here, it is not a feature. It is that
arrangement: a memory structure where every file knows how much it may claim,
rules that make every claim show where it came from, and a check at every
point where a falsehood could get in.

### 1. Memory is tiered by authority, not by topic

A single notes file cannot tell what is *true* from what is merely *tracked*.
Giovanni splits state by how much each file is allowed to claim. When two
files disagree, the higher row wins.

| Tier | Where | What it may claim | What keeps it honest |
|---|---|---|---|
| **Canon** | `knowledge/`, the constitution | What is decided. The single source of truth. | Every header carries an anchor; a retired position keeps a `SUPERSEDED →` pointer instead of vanishing; an edit triggers the supersede + changelog check. |
| **Decisions** | `memory/decisions/` | Why canon says what it says. | A record without `trigger_conditions` cannot be committed. A decision that reverses an earlier one must list every place the old state still lives, published pages included. |
| **Working memory** | `memory/CLAUDE_MEMORY.md` (L1), `memory/topics/` (L2) | What is being tracked right now. Expected to be stale within days. | L1 warns at 300 lines and fails at 400; strikethrough as a soft delete is capped; a resolved topic is retired, not left to rot. |
| **Deep storage** | `memory/archive/`, `briefs/`, `stakeholders/`, `audits/` (L3) | What happened. | Stakeholder trajectories are append-only; an archived item carries why it was archived and where the live record is. |
| **Drafts** | `deliverables/` | Nothing. A draft may contradict everything above. | A lifecycle registry (opt-in): a draft is never mistaken for something sent, and it says who it is for and by when it goes. |
| **Indexes** | `memory/MAP.md`, `knowledge/INDEX.md` | Navigation only. | Generated, never edited by hand; lint compares them with a fresh regeneration on every commit. |

Two rules hold the structure up:

- **Classify before you append.** The default destination for a new fact is
  *not* memory. A decision goes to a decision record, a canonical fact becomes
  a constitution patch, history goes to the archive, and only the current
  state of work lands in L1.
- **A conflict with canon is never left standing.** A note that contradicts
  the constitution is either a passing observation or a proposed change to
  canon. If it is a change, the constitution is patched first and memory then
  points at it.

Full model: [`plugin/skeleton/memory/README.md`](plugin/skeleton/memory/README.md),
[`plugin/docs/governance.md`](plugin/docs/governance.md) § Authority hierarchy.

### 2. Every claim shows where it came from

The operating contract the plugin scaffolds into your `CLAUDE.md` treats files
in the repo as **navigation, not evidence**. Evidence is outside the repo: a
message permalink, a calendar event, a commit SHA, code at `file:line`, a
dated statement from you.

- **Fact, analogy or estimate, and labelled as such.** No ground to stand on
  is said out loud as `[ESTIMATE: basis]` or `[TBD: who confirms]`. Numbers
  and sources are never invented.
- **Synthesis is not an input.** Today's digest reads the events since
  yesterday's digest, never yesterday's prose. A summary of a summary is how a
  guess becomes a fact in three steps.
- **The anchor travels with the claim.** Copying a claim between files copies
  its original source. The digest, the shard or the brief that carried it is
  never cited as the source.
- **A target is not a state.** A decision, a proposal or a note says where
  things should be. A claim about today needs the code, the tail of the thread
  or the live record, or it is labelled as a target.
- **A thread has a tail.** Citing one message means naming the thread's last
  message too and saying which of the two stands.
- **A counter is not evidence.** "Nine days of silence" is stamped with the
  date somebody re-read the thread, or it is written as a past fact with no
  counter. Lint enforces this one.
- **Your nod is not grounding.** Agreeing with the assistant's own summary
  does not make the summary true. Only a confirmation that points at something
  outside the conversation counts.

Every one of these exists because its absence caused a specific, dated error
in the implementation Giovanni was distilled from. The rule is one line in
`CLAUDE.md`; what went wrong without it is in
[`plugin/docs/invariants.md`](plugin/docs/invariants.md) § Behavioral rules.

### 3. A check at every point where a falsehood could get in

The first two rows run on their own. The rest are run by you or on a clock
(`/giovanni:schedule`); a session-start hook says so when one is overdue.

| When | What runs | What it catches |
|---|---|---|
| Every commit and every push | 34 lint checks in the git hooks, automatic | A stale index, a decision with no trigger conditions, a reversal with no propagation list, an overgrown L1, an unverified silence counter, a README that omits something runnable. |
| Every edit | Claude Code hooks, automatic | Indexes regenerate; a constitution edit is checked for its supersede pointer; in the autonomy layer, canon cannot be edited without your yes. |
| Every day | `/giovanni:digest` | Where your sources say something the canon does not. A drift counts as seen only when you answered the run that showed it. |
| Every week | `/giovanni:consistency-check`, 8 semantic checks | Memory that contradicts the constitution, a decision that never reached canon, a superseded term back in live text, a published page that canon has left behind. |
| Before a draft goes out | `/giovanni:review`, on your trigger | `SHIP / REWRITE / KILL` with a mandatory strongest counter-case. Agreement has to be earned. |
| Before anything leaves the machine | External write gate, a hook | A confirmation per action that names the destination. A general "go ahead" is not one. |
| Two gates | Promotion into the constitution, shipping a deliverable | Every fact in the diff has a primary source verified in this cycle. |

### What is not enforced, on the record

A system that claims to guard the truth should say where it does not.

- **Some binding rules are checked by no code**, because checking them means
  reading meaning: was the tail of the thread read, is this sentence a target
  or a state. Every one of them is listed with the reason and whatever partial
  guard exists in [`plugin/docs/invariants.md`](plugin/docs/invariants.md)
  § Declared but unenforced. An unenforced rule nobody lists is one bad
  session away from being a former rule.
- **Outside the two gates nothing is continuously re-verified.** That is
  deliberate: working state is allowed to be approximate, as long as it is
  labelled and cannot be promoted without a check.
- **The consistency check starts advisory.** Its findings stay in shadow mode
  for the first 28 days, until their precision has been scored.
- **None of this knows whether the world agrees.** Giovanni cannot verify a
  fact. It makes every claim carry its source and makes a contradiction inside
  the repo hard to miss. With an empty constitution there is nothing to guard.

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

## How it runs — the daily loop

Everything hangs on one loop. The digest pulls from your sources, compares what
it found with what the repo claims, and puts the differences in front of you as
decisions. What you decide goes back into the repo, and the next run starts
from there.

```mermaid
flowchart TB
    sources["Your sources<br/>chat · email · calendar · tracker · git"]
    state["Your repo<br/>memory/ · knowledge/ · item ledger"]
    digest["/giovanni:digest<br/>parallel pull → synthesis → briefs → drift detection"]
    render["Morning render<br/>drift flags · asks · briefs for the next 48 h"]
    you["You answer<br/>confirm · ignore Nd · patch · discuss"]
    sources --> digest
    state --> digest
    digest --> render
    render --> you
    you -->|"verdicts and patches"| state
```

Three rules keep the loop honest:

1. **Rendered is not seen.** A drift or an ask counts as seen only when you
   answered the run that showed it. The item ledger (`memory/digest_items.yaml`,
   one writer: `plugin/scripts/digest-items.py`) tracks that, so a digest that
   ran on a clock while nobody read it does not quietly downgrade its findings
   to "already shown".
2. **Nothing is committed for you by default.** The digest writes state and
   briefs unstaged; you review and commit. The autonomy layer changes that per
   path, never for canon.
3. **A review that cannot say no is not a review.** `/giovanni:review` returns
   `SHIP / REWRITE / KILL` with a mandatory strongest counter-case. There is no
   "overall solid, one concern".

Policy and rationale: [`plugin/docs/digest.md`](plugin/docs/digest.md),
[`plugin/docs/adversarial.md`](plugin/docs/adversarial.md).

### When nobody maintains it — the autonomy layer

The default contract is: the agent proposes, the principal reviews, the
principal commits. Hand that to someone who does not read diffs and it fails in
a predictable order. The autonomy layer is the answer for that principal. It is
opt-in, and a no-op until configured in `docs/governance.config.yaml`.

```mermaid
flowchart TB
    loops["Hooks · digest · audits · scheduled runs"]
    work["A session's edits"]
    inbox["Inbox<br/>one list of what needs you"]
    auto["Committed on its own<br/>reversible · inside the repo · outside canon"]
    ask["Waits for a one-word yes<br/>canon · deletion · anything leaving the machine"]
    learn["Learning loop<br/>repeated workflows → proposed skills<br/>repeated corrections → proposed rules"]
    loops --> inbox
    work --> auto
    work --> ask
    work --> learn
    learn -->|"proposals"| inbox
```

**The rule:** anything reversible inside the repo outside canon happens on its
own. Canon, deletion, and anything that leaves the machine waits for a one-word
yes. Nothing outside the repo is ever done on a yes that was not asked for item
by item.

Layers a domain does not need can be switched off at scaffold time
(`/giovanni:init --without stakeholders,digest`): their files are not
scaffolded, their lint rules no-op, their skills stop in pre-flight. Full
description: [`plugin/docs/autonomy.md`](plugin/docs/autonomy.md).

## Architecture

```mermaid
flowchart TB
    P[Principal / you] --> Skills["Plugin skills<br/>/giovanni:digest · /giovanni:review · /giovanni:consistency-check · /giovanni:inbox · ..."]
    Skills --> Workers["Plugin agents<br/>isolated context, tool-scoped<br/>(giovanni:source-puller, giovanni:researcher, giovanni:adversarial-reviewer, giovanni:consistency-checker, ...)"]
    Workers --> State
    subgraph State["Your repo — commit-tracked state"]
      direction LR
      M["Memory<br/>4-layer:<br/>MAP → shortcut → shards → deep"]
      K["Living constitution<br/>knowledge/<br/>anchored, supersedes-pointer"]
      ST["Stakeholder profiles<br/>per-actor time-series"]
    end
    State --> Procedures["Procedures<br/>daily digest · adversarial review · consistency check · audits"]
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
stakeholder profiles as trajectories, topic shards, decision records, runtime
digest config, and a rendered digest transcript. It exists to prove the templates compose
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
- Builders who want to study **one worked architecture** of memory,
  governance and review discipline before designing their own.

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

Not every domain needs every layer. `/giovanni:init --without stakeholders,digest`
scaffolds without the per-person profiles and the daily digest; see
[`plugin/docs/autonomy.md`](plugin/docs/autonomy.md) § Layers.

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

Either way, filling it with real domain content takes weeks; that's the actual
work, walked through in [`plugin/docs/setup-guide.md`](plugin/docs/setup-guide.md).

## Status

**Structurally validated end-to-end; real-domain use is one small instance.**
7/7 specialist architects shipped; all layers have templates, schemas, agents,
procedures, and lint integration. The bundled [Lattice
instance](examples/lattice-finance/) proves the templates compose into a
lint-clean, digest-ready operational instance, and CI
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) enforces that on
every commit — plus a fresh-clone `init-fork.sh` smoke test that scaffolds,
installs the git gates and re-runs for idempotence. The plugin passes
`claude plugin validate --strict`.

What that does **not** yet include:

- **A live digest on real signal.** The one instance in an actual operational
  domain runs with the digest and stakeholder layers switched off. It exercises
  memory, governance, lint, hooks and the autonomy layer on real work; the
  digest and the profiles are exercised only by the synthetic example.
- **Independent cross-validation.** The same agent built the schemas and filled
  the synthetic examples — confirmation bias is acknowledged and unresolved.
- **A listing in Anthropic's plugin directory.** The directory's policy for
  organizations it has not verified (November 2026) accepts no hooks, no
  scripts and no `allowed-tools` beyond Read/Grep/Glob/LS, which is the
  mechanism this plugin exists to ship, so it is distributed only from this
  repository as a marketplace.

**Removed in 0.3.0: the predictive layer.** Up to 0.2.x Giovanni shipped shadow
hypotheses, branch-out scenario trees and per-actor calibration, and this
README called them its moat. The source implementation ran that layer for six
months and then removed it: it decided nothing in the principal's domain, and
with its quality gate tightened it produced about two testable predictions a
month. One principal's data is evidence, not proof, but a framework should not
sell what its only long-running instance measured as dead weight. If your repo
has `memory/shadow/`, `memory/branch-out/`, `memory/calibration/` or
`memory/triage-heuristic.yaml`, the plugin no longer reads them: move them
under `memory/archive/` or delete them. A `layers.predictive` key in an
existing config is ignored. Record:
[`docs/source-port-log.md`](docs/source-port-log.md).

Hobby project — no commercial support, no roadmap promises. Sanitized
clean-room extraction from a private domain-specific implementation; no
proprietary content carried over. See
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
| **Daily digest** | `plugin/skills/digest/`, `plugin/skeleton/memory/digest-*.template.md`, `plugin/docs/digest.md` | 9-step procedure, parallel source-puller fan-out, drift detection with ack expiry, brief auto-gen ≤48h. Drifts and asks keep their state across runs in an item ledger with one writer (`plugin/scripts/digest-items.py`): an item is "seen" when the principal answered the run, not when a run rendered it. Meeting transcripts have a ledger of their own (`plugin/scripts/transcript-ledger.py`), so an outage leaves no hole. |
| **Agents** | `plugin/agents/` (operational, shipped) · `.claude/agents/` (framework architects, not shipped) | 8 operational workers as `giovanni:<name>` — generic, model-tagged, tool-scoped, isolated context. Roster: `plugin/docs/agent-roster.md`. |
| **Skills** | `plugin/skills/` | `/giovanni:init`, `digest`, `consistency-check`, `consistency-review`, `pulse`, `market-radar`, `review`, `redline`, `inbox`, `learn`, `learn-history`, `schedule`. Procedures sit beside the skill that runs them. |
| **Adversarial-as-default review** | `plugin/agents/adversarial-reviewer.md`, `plugin/skills/review/procedure.md`, `plugin/docs/adversarial.md` | `SHIP / REWRITE / KILL` (no compounds), strongest-counter-case requirement, default-critical. |
| **Autonomy layer** *(opt-in)* | `plugin/docs/autonomy.md`, `plugin/scripts/{inbox,schedule,mine-workflows,gconfig}.py`, `plugin/hooks/lib/{autonomy,learning}.py` | Switchable layers (`init-fork.sh --without …`), project-owned lint rules, one inbox every loop writes to, per-path autocommit vs confirm, headless runs on a clock, a learning loop that proposes skills from repeated workflows and rules from repeated corrections. For instances nobody maintains by hand. |
| **Governance + lint + CI** | `plugin/scripts/lint.{sh,py}`, `plugin/scripts/lint_rules/`, `plugin/scripts/build-*`, `plugin/scripts/init-fork.sh`, `plugin/scripts/install-hooks.sh`, `plugin/hooks/`, `.github/workflows/ci.yml` | Pluggable lint (27 Python rules + 5 bash checks, plus project-owned rules — `bash plugin/scripts/lint.sh --list`) that knows the plugin surface from the project state, INDEX/MAP/REGISTRY auto-regen, hard-limit enforcement, audit cadence, scaffolder, digest-readiness harness, CI. |

## Stats

Loose by design — the live lists are one command away (`bash plugin/scripts/lint.sh --list`, `claude plugin details giovanni`).

- 7 architect agents (framework, `.claude/agents/`) + 8 operational agents (plugin) = 15
- 12 skills · 4 procedures · 34 lint checks (29 Python rules + 5 bash) · 15 hooks
- 9 memory templates + 9 worked Lattice examples · 1 living-constitution template · 1 operating contract (`plugin/templates/CLAUDE.template.md`)
- 11 mechanism docs in `plugin/docs/` + 4 framework docs in `docs/`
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

The next session start re-records the plugin root for the git hooks and, from
0.3.0, reinstalls the project's pre-commit hook when it is no longer the one
the plugin ships, so `install-hooks.sh` does not need to run again. An instance
updating **from 0.2.x** gets that from the first session after the update; a
commit made before that session starts still runs the old hook. Auto-update is off by default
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
