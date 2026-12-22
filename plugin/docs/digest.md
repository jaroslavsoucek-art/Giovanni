# Daily Digest — policy + rationale

The daily digest is the **operational tempo** of Giovanni. Each run pulls from configured sources, detects drift between memory and reality, and generates briefs for upcoming high-prep events. Without the digest, the rest of the framework is a static archive.

This document is the **policy + rationale** for the digest. The 9-step procedure lives in [`skills/digest/procedure.md`](../skills/digest/procedure.md). The state file template is at [`memory/digest-state.template.md`](../memory/digest-state.template.md). The sources config template is at [`memory/digest-sources.template.md`](../memory/digest-sources.template.md).

---

## Why daily cadence

The cadence is daily because the **drift surface** is daily — chats, emails, calendar moves, project tracker updates, commits to canonical artifacts. A weekly digest catches stale drift at the cost of letting wrong canonical state stand for up to seven days.

The cost of catching drift late compounds. A chat decision the principal made on Tuesday but never recorded in memory becomes ambient knowledge by Friday — the team behaves as if the decision exists, but it's not auditable, not in the constitution, not in a topic shard. By the time the weekly digest catches it, the documentation gap has metastasized into a culture problem ("we don't write things down").

Daily cadence is calibrated for **one-principal contexts** where the principal is the sole writer of canonical state. Multi-principal contexts may need different mechanics (concurrent edits, conflict resolution) that this framework does not address.

### Cadence override for low-velocity domains

Some domains run on annual cycles — board governance, compliance audits, year-end planning. A daily digest there produces 6 days/week of "nothing happened" + 1 day/week of "the quarterly governance event". The signal-to-noise inverts.

For these domains:

- Configure **weekly cadence** in the slash command runtime (frequency override).
- Tighten the **brief eligibility** criteria to "board-tier events only".
- Extend the **drift detection** window (a knowledge edit one week ago is still recent in a quarterly cycle).

Don't run a daily digest on a quarterly domain — the noise floor destroys trust in the signal that does come through.

---

## Source configuration discipline

**Quality over quantity. 3-5 well-targeted sources beat 10 noisy ones.**

When tuning `memory/digest_sources.md`, the failure mode is **over-inclusion**: adding sources "in case we miss something". Each added source costs:

- Pull latency (parallel mitigates this, but agent fan-out has limits)
- Synthesis cognitive load (more bullets → more clustering work)
- False-positive drift candidates (more inputs → more candidate contradictions, most spurious)
- Brief auto-gen noise (more calendar events → more briefs to skip past)

Tighter source config produces higher-signal digests. When in doubt: omit. A source can always be added later via decision record — that's a feature, not friction.

### Source priority semantics

The `priority` field on each source is a **synthesis hint**, not a strict ordering:

- `priority: high` — always include in render even if volume is low (e.g. DMs to the principal: low volume, high signal)
- `priority: medium` — include if volume warrants
- `priority: low` — include as cluster bullets if relevant, otherwise summarize

### What counts as a "well-targeted" source

A well-targeted source has:

1. **Known signal density** — the principal can name the type of signal that appears here. "Slack #strategy" is targeted; "all of Slack" is not.
2. **Bounded volume** — the source produces ≤50 items per digest window. Above that, narrow the identifier.
3. **Operational relevance** — items here affect a current blocker, a topic shard, or a stakeholder profile.

If a source fails any of those tests, it's noise. Tighten or remove.

### A channel nobody listed

Leaving a source out should be a decision. For chat channels it often is not: somebody creates a channel and adds the principal, and nothing tells the config. In the source implementation such a channel stayed outside the digest for 25 days. Its messages were addressed to other people, so the direct-message search and the mention search both passed it by, and one of them changed a plan the principal was working on. Another session had even read the channel and quoted it, and had not added it.

The `membership` entry closes this with one call per run: the channels the principal is in, minus the ones the config reads, minus the ones it ignores by name. Whatever remains is reported and read once. The aim is not to read everything. A channel for office announcements goes under `ignored` and is never mentioned again; the difference is that somebody has looked at it.

### A source with no feed and no dates

A help centre or an internal knowledge base has no window to pull: its pages carry no date, so "since the last run" means nothing. Leave it out of the digest. Look things up there when a claim needs an anchor ([`invariants.md`](invariants.md) → `verify-before-estimate`), and if another team writes there about your project, sweep it on its own cadence: a fixed set of short queries, compared with the list of pages the last sweep saw. A page that was not on the list is the finding. A contradiction with canon goes into the next digest as an ask. The sweep itself patches nothing.

---

## Connector discipline — health, budgets, shared backends

The digest is the one workflow that talks to every external system you own, every day. That makes it the workflow where connector behaviour decides cost and truthfulness, and where three failure shapes repeat across forks.

### The pessimistic carry

Tracking per-source failures is right; *trusting the counter* is not. A connector that failed three runs ago is not thereby dead — tokens refresh, outages end, and the session-start banner that said "needs auth" is a guess about a token it cannot see. A counter is a reason to **probe**, never a reason to skip.

Observed cost of skipping on carry alone: three sources written off in one run, all three alive, an entire day's signal missing from a digest that reported itself complete. That last part is what makes it dangerous — a skipped source is invisible in the output unless the workflow says so explicitly.

So: probe every run, one cheap call, and reset the counter on success. And report skips in hygiene with *why* — `skipped (dead 4 runs, probe failed)` is honest; a silently missing section is not.

### Budgets exist because retry loops are invisible

An agent that hits an error and tries a different query is doing something reasonable in the small and catastrophic in the aggregate: three variations × three sources × unbounded results is a context window spent on nothing. The caps are blunt on purpose — retry once, stop after two identical errors, bound every query, keep single results under ~50 KB.

"An unbounded call is a defect regardless of what it returned" is the part worth internalising. Judging the call by its result means you only notice the problem on the day it returns 350 KB.

### One backend, many consumers

Group sources by *backend*, not by the product name in the UI. Two products behind one gateway are one backend, and concurrent requests to it can come back cross-wired — the response to someone else's query, with nothing in the payload to say so. Parallelise across backends, serialise within one, and verify that each response answers the request that was sent.

### The envelope changes, the items do not

A puller detects the shape a response came in and never assumes it. In the source one issue tracker's connector switched shape in October and switched back in December. The puller's instructions knew one of the shapes, and the sources file tied each shape to a server, which measuring disproved. A puller that looks for the items in the wrong place finds none and reports a quiet week.

---

## Asks — questions that arrive with answers

The digest's `Asks` section is for things **only the principal can unblock**: a decision, a fact nobody else holds, an approval. Each one carries four fields — the question, the answer you would give if it were yours to give, what moves once it is answered, and how soon it matters.

The proposed answer is not a courtesy. A bare question moves work from the assistant to the principal, and a digest full of bare questions is a homework list that quietly reverses the point of the thing. With a proposed answer the ask becomes a yes/no: corrected or waved through in seconds, and the assistant stays the one doing the drafting.

`unblocks` is the anti-padding field. Nothing moves on the answer → it is curiosity, not an ask, and it does not go in the digest.

**A choice that a decision record has made is not an ask either.** In the source implementation the digest asked the principal to choose between two options, a month after a record had chosen one. It had found the other option in a later record, among the conditions for changing course, and had not opened the earlier one. It was the second such ask in two days, and the reply was "why are you even asking?" Each of these costs more than the minute it takes to answer: the principal learns that the digest has not read the records they wrote. So the topic is looked up before the ask is written, and when a record answers it, the digest carries the answer.

**A task newly assigned to the principal is one, even when its due date is weeks away.** In the source implementation a colleague assigned the principal a task that asked for a contact. The digest listed it under things to watch, because it was due in a month. The contact had been confirmed two weeks before and was sitting in a topic shard: the reply could have gone out that morning, and the principal found the task on their own. What decides the tier is whether it can be answered now. The digest therefore reads the task, looks for the answer in the repo and, when it finds one, puts the finished reply in the ask.

**A mention is not a question.** In the source implementation a report counted every tracker comment that named the principal as a question waiting for their answer, and listed six. The principal opened the comments: one was the answer to a question of their own, one was a copy for information, one announced a change. In another the author had written an hour later that both questions were closed. The report had counted the mentions and had not read the threads. A list like that is worse than none, because the next one is not believed.

(Not to be confused with the *Asks / decisions needed today* section in a meeting brief, which is what the principal wants **from the counterparty** in that meeting.)

---

## Item ledger — rendered is not seen {#item-ledger}

Every drift and every ask the digest raises has a state that outlives the run: has the principal seen it, how many times, what did they decide. Until that state had a home, it was inferred. A drift's state came from headings in the state file. An ask's age was the number of runs since it first appeared.

Both inferences break the moment the digest runs on a clock. A run nobody reads still renders. In the source implementation, one morning showed both failures:

- A run on a public holiday rendered four new drifts. The next day's run treated them as "shown, no verdict yet" and carried each as one line. The principal had never seen them, and now never would see them in full.
- An ask was escalated to "decide now" on its third run. The principal had seen it twice.

The fix is one file with one writer. `memory/digest_items.yaml` is read and written only by `scripts/digest-items.py`:

| Command | When | What it does |
|---|---|---|
| `open` | Step 1 | sorts items into VERDICT · UNSEEN · ASKS · CARRY · ACK EXPIRED · ACKED · CLOSED |
| `emit` | right after the render | records what this run rendered; creates the ledger on the first run |
| `verdict` | when the principal answers | stores the message verbatim, marks every item of that run as seen once, applies the decisions |
| `stats` | render, System hygiene | one line: waiting, unseen, runs not answered |

Three rules carry the design:

1. **Age is counted in sightings.** A sighting is a run the principal answered. `emit` never marks anything as seen; only `verdict` does. An item is escalated to VERDICT after `verdict_after_seen` sightings (default 3), however many runs rendered it.
2. **An item is its key, not its wording.** `<type>|<anchor>` for a drift, `ask|<anchor>` for an ask. The anchor is what the item is about. A closed or acked key is refused at `emit`, so a drift the principal dismissed cannot come back reworded. If it returns for a new reason, `--reopen` says so explicitly.
3. **The message is evidence, `--set` is interpretation.** The principal's reply goes into the ledger verbatim. Pairs in the canonical form (`#1 = confirm`) are read automatically. Anything else needs the agent to state its reading with `--set`, and an unclear drift answer is refused rather than guessed.

Who closed an item is recorded too: the principal (`verdict`), the source (`emit --close KEY=<anchor>`, when the task was done or the thread answered it), or time (an expired ack whose drift did not recur).

What the ledger does not do: it cannot tell whether the agent emitted everything it rendered, or whether a key is the right fingerprint. The replay test (`scripts/test-digest-items.py`) holds the mechanics, and the lint `digest-items-ledger` holds the schema and the single source of truth. The fingerprint is judgement.

---

## Transcripts — bounded by a ledger, not by a window {#transcripts}

Every other source is read for the window since the last run. A transcript does not fit one. The text appears hours after the meeting, the connector is down for a day, the run reaches its read cap, and the window has moved on by the time the text is there.

In the source implementation the lane was one line in the sources config, with no step in the procedure and no record of what had been read. It ran three times in two months, each time because somebody remembered it. When the connector failed for a day, the next run never went back for that day's meetings.

So "unread" is read from a ledger with one writer, `memory/digest_transcripts.yaml` through `scripts/transcript-ledger.py`:

- **A watermark per platform**: discovery is complete up to here. It moves only when the platform answered in full. After an outage the next run starts before the hole.
- **A row per meeting**: `processed` is final. A meeting without a text is tried again for three days, one that was over the read cap for fourteen. What expires unread is counted out loud in System hygiene.
- **A series with a row stays in scope.** Scope is a judgement ("anything about the SOC 2 audit"), and a judgement made again every morning drifts: in the source the lane skipped three meetings whose series already had rows in the ledger. The puller judges only a series it has never seen.

Reading what people said is not the same as reading what they wrote, and four rules come with it:

1. **Said is not decided.** A sentence in a meeting changes canon only when the owner of the decision said it. Otherwise the flag offers `verify` (§ Ack flow).
2. **The machine that wrote the transcript mishears.** A number, a date or a name marked `[ASR?]` needs a second source.
3. **A quote is checked against the text before the principal sees it.** The puller is a model; a quote that reads well and is not there is the most expensive mistake this lane can make.
4. **A recap written by the platform is not an input.** It is already a synthesis, and its mistakes carry no anchor.

The transcript itself never enters the repo. The ledger holds titles, organizers and error codes; canon gets a quote with its speaker and time.

Before you switch the lane on: the other people in those meetings have a say in whether an assistant reads what they said. Ask, and if somebody objects, narrow the scope to meetings where everybody agreed.

What to expect: in the source, over the first six weeks, one platform handed over a text for just under half of the meetings and the other for none. A platform that never hands over a text still costs a discovery call every morning. After a month, look at `stats` and decide whether to keep it.

---

## State is state, not a journal

`memory/digest_state.md` is rewritten every run. Nothing accumulates in it.

The failure is gradual: each run appends a note about a connector that misbehaved, nothing expires, and eventually session start reads tens of kilobytes to learn one timestamp. Measured in the implementation this framework came from: 68.5 KB, cut to 24 KB once rotation existed — and none of the deleted text had been read by anyone in months.

A cap on the file alone does not hold. It fired twice in four days there, old entries were rotated out both times, and the file came back, because one note about one run was 11 KB, a third of the file. So a single entry has a cap too (4 KB), and what is over it goes to the archive in the run that wrote it, not at the next rotation.

The split that keeps it honest:

| Where | What | Grows? |
|---|---|---|
| `memory/digest_state.md` | timestamps, counters, one-sentence source health, active acks | no — rewritten each run, soft cap 32 KB |
| `memory/digest_sources.md` | durable connector lessons: auth shape, response shapes seen so far, rate limits, query spellings that fail | yes — deliberately |

---

## Drift detection vs noise

The most common digest-tuning challenge is distinguishing **drift** from **new context**.

**Drift = canonical claim contradicted by reality.** Worth surfacing for the principal to resolve.

**New context = additional information that does not contradict canonical state.** Just goes into the relevant render section, no drift flag.

### Examples

| Signal | Drift? | Why |
|---|---|---|
| Chat: "We decided to push the launch to Q3." Constitution says Q2 launch. | YES | Direct contradiction. Flag #1: confirm or document. |
| Chat: "Sarah seemed less enthusiastic in today's 1:1." Profile says `status: active`, sentiment `supportive`. | YES (sentiment shift) | Sentiment trajectory needs an entry; possibly a profile depth re-read. |
| Email: New competitor X funding round announcement. | NO | New context. Goes into watch list, no canonical contradiction. |
| Calendar: Board meeting moved from Tuesday to Thursday. Topic shard last_touch says Tuesday. | YES (mechanical) | Update topic shard's calendar reference. Low-stakes drift but should be patched. |
| Project tracker: Task "X" moved from "In progress" to "Done". | NO (if X is downstream of canonical state) | Just a status update. Renders as task delta, no drift. |

### The "interesting middle"

Some signals are ambiguous — they could be drift or just elaboration. Default posture: **flag and let the principal choose**. The principal's `confirm | ignore Nd | patch` flow exists precisely for these cases. Over-flagging is recoverable (the principal acks); under-flagging is not (canonical state stays wrong).

### Drift definitions per fork

The fork's `memory/digest_sources.md` defines fork-specific drift patterns. The default set:

- (a) Source claim contradicts canonical claim
- (b) Untracked knowledge / constitution edit since last_run (no CHANGELOG entry)
- (c) Profile sentiment shift not yet recorded
- (d) Cross-file inconsistency inside canonical artifacts
- (e) Calendar / scheduling reality contradicts topic shard state
- (f) A plan got tighter and nobody said so (below; only with a tracker that has start dates, due dates and dependencies)

Fork-specific additions are encouraged. The detection runs over named patterns, not arbitrary semantic comparison — the pattern list is the discipline.

### A plan that gets tighter without anyone saying so {#plan-compression}

A tracker shows an end date that moved. It does not show a start that slid under an end that stayed, or a dependency that now finishes after the item waiting for it. Both leave the milestone where it was, so the plan looks stable while the time inside it disappears. In the source a milestone had not moved for twelve weeks. The fourteen items in front of it had slipped by 357 days between them.

Drift (f) names three shapes, and looks only at what changed since the last run:

| Shape | What happened | What it means |
|---|---|---|
| `LATE-DEP` | an open dependency is due after the item that waits for it | the plan cannot happen as written |
| `SQUEEZE` | since the item's first dates the start slid later, by more than the end did, and it lost 3 days or more | the same work in less time |
| `GATE` | an open dependency is due 7 days or more after the item's start | the work starts later than the plan says |

Example: "SOC 2 report" is due on 13 June and waits for "RBAC documentation", which moved to 23 June. The milestone did not move, nobody wrote a message, and the plan is ten days short. That is a `LATE-DEP`.

An end that was pulled in is not a `SQUEEZE`: somebody decided to deliver sooner, and knows it. The two thresholds are the source's. They kept its first run, over two projects, to five findings.

**It is information, not a task.** The plan belongs to whoever runs the project. The finding is there so that the principal hears about it before the milestone fails. It goes into Asks only when it changes something the principal owns: scope, acceptance, or a date they have promised. The dates in the tracker are not the assistant's to correct ([`governance.md`](governance.md) § Role boundaries).

---

## Ack flow — principal options

When a drift gets flagged, the principal has five options. Each is recorded in the item ledger with the principal's words (`digest-items.py verdict`, § Item ledger); the first three then change something.

### `confirm`

Principal agrees the drift is real. The digest workflow:

1. Traces the statement to whoever said it first, and checks where the work under it stands: the ticket's history and blockers, the sprint, the tail of the thread.
2. Proposes a specific patch (file + line + diff).
3. Waits for the principal's `commit` or refined patch.
4. On `commit`: applies the edit, stages, commits with appropriate prefix (`decision:` or `docs(<canonical>):`), checks whether `CHANGELOG.md` needs an entry.

The commit happens **manually** (the digest workflow proposes; the principal executes). No auto-commits — see § Anti-patterns.

**Why the first step.** A status report is a courier: it carries statements that somebody else made. In the source implementation a project status said "launch without X as the fallback". The digest flagged a change of scope, the principal confirmed, and the constitution said X was out. The fallback was the team's own, written into a ticket six weeks earlier in case X slipped. The author of the status had asked whether it still held and repeated the answer, and X was still in the sprint. The patch was reverted the same day. The principal's `confirm` did not catch it, because they confirmed the digest's summary, not the sentence behind it. When the statement turns out to be our own coming back, the digest says so and proposes `verify` with the owner, or a note on the state of the work in the shard.

### `ignore Nd`

Principal acknowledges the drift but chooses not to resolve it now. The digest workflow:

1. Records it in the ledger: the item becomes `acked` with `until` = today + N. Nothing is written to `memory/digest_state.md`.
2. Default expiry: 7 days. Principal can specify a different N.
3. Next digest respects the ack — the key is not flagged until `until`.

After expiry, if the underlying drift still applies, it's re-flagged in the next digest as unseen (the count of sightings starts again). If it no longer applies, the ledger closes the item on its own. The principal can ack again, patch, or accept the recurring noise (signal that documentation gap should be patched eventually).

### `patch <text>`

Principal supplies the patch directly. Often used when the principal already knows what the canonical state should be and doesn't want the workflow to propose.

Behaves like `confirm` from step 4 onwards.

### `verify`

The source may well be right, but whoever owns the decision has not said it: somebody else said it in a meeting. The digest drafts the question to the owner and canon stays as it is. The item stays open until the answer is in. A flag that rests on such a statement offers `verify` in place of `confirm` and `patch`.

### `discuss`

Principal has seen the item and wants to talk about it before deciding. The item stays open and counts as seen. A drift comes back as one carried line, an ask stays in Asks. After `verdict_after_seen` sightings without a decision it is escalated: the render asks for a verdict with fixed options, because an item that has been looked at three times is no longer waiting for information.

### "Permanent" ack — last resort

`ignore 36500d` (or `--set <id>=acked:9999-12-31`) makes an ack effectively permanent. Use sparingly. Almost always a signal that the **documentation should be patched** to remove the recurring drift — the ack is a workaround for a missing canonical statement.

Example pattern: an automated tool regenerates a navigation file but never gets recorded in CHANGELOG. Permanent ack > documentation patch IF the principal genuinely doesn't want that file class in changelog scope. The ack itself becomes the canonical record of "this class of file is exempt".

### Verbal ack (outside drift flow)

When the principal verbally says "X changed" in chat, the workflow auto-acks for 7 days in `memory/digest_state.md` § Active acks. This is the one kind of ack that lives in the state file: it answers no rendered item, so the ledger has no key for it. This catches the common case where the principal knows about a drift before the digest does and wants to pre-empt the flag.

---

## Brief auto-gen — scope discipline

Briefs are **high-value but bounded**. The digest generates briefs for **high-prep events**, not every calendar entry.

### Default eligibility

Generate a brief for events in the next 48 h that match:

- 1:1 with a stakeholder whose profile has `profile_depth: partial` or deeper
- Decision meeting (board, governance, vote)
- External commercial conversation (customer renewal, vendor negotiation, partnership)
- Board / exec event
- Negotiation / counterparty conversation flagged in an active topic shard

### Default exclusions

Skip:

- Internal stand-ups, daily syncs, recurring blocks ("Place", "Focus time", "Lunch")
- 1:1 entries without a named counterparty
- Mechanical scheduling (interview screening prep, coffee chats with no decision content)
- Events where the principal is host of an open invite (different prep dynamic)

### Eligibility override per fork

The fork's `memory/digest_sources.md` `calendar.brief_eligibility` block can add or remove categories. Common adjustments:

- Add: industry events where the principal speaks
- Remove: recurring 1:1s with a deep-profile stakeholder that don't need new prep each time

### Brief refresh, not recreate

If a brief file already exists for an event, the digest **refreshes** rather than recreates:

- Preserve any manual annotations.
- Append new signal to "Counterparty state" rather than overwriting.
- Update talking points only if a material new signal arrived since last generation.

This protects the principal's edits from being clobbered by automation.

### Why conservative scope

A brief takes ~10-20 minutes to write well (even for the agent). A digest that generates 8 briefs every morning eats the principal's review time and degrades the quality bar — they start skimming and miss the high-signal one in the noise.

Tight eligibility = each brief gets the principal's full attention = the brief actually changes meeting outcomes.

---

## Profile refresh trigger — NOT auto-spawn

The digest flags stakeholders with new signal in the window (Step 7). It does **not** auto-spawn the `profile-bootstrap` agent.

### Why no auto-spawn

Three reasons:

1. **Privacy + cadence are principal-controlled.** The principal decides when a profile gets updated, what gets recorded, whether the update applies to a permission-restricted profile (e.g. board members, customers with sensitive context).
2. **Refresh is not free.** It costs agent time + token budget. Automating it on every signal creates churn — most refreshes don't materially change the profile.
3. **Sentiment shifts deserve principal judgment.** A "cooling" signal can be a meeting bad day, a project frustration, or a real relationship deterioration. The principal interprets; the agent should not pre-decide.

### What the digest does

- Lists "Stakeholder updates" with names + signal counts in the render
- Flags sentiment shifts as drift candidates (Step 8)
- Flags `profile bootstrap pending` for stakeholders with ≥3 signals but no profile
- Flags `cooling: <name>` for profiles with no signal in >30 days

The principal then chooses: invoke `profile-bootstrap` (refresh mode), invoke for bootstrap, ignore for now. The decision authority stays with the principal.

---

## Anti-patterns

Patterns to recognize and refuse.

### Running the digest >1×/day

Symptom: principal triggers `/giovanni:digest` multiple times in the same day. Each run pollutes state (window calculation shifts), eats agent budget, and surfaces the same drift candidates redundantly.

Fix: the workflow's Step 0 cadence guard refuses to run if `last_run_timestamp` is < 4h ago. Override exists (`--force`) for the rare case of "I changed source config, want to verify it works" — but the override should never become routine.

### Auto-committing digest output

Symptom: the workflow stages and commits files (briefs, state updates, profile edits) without principal review.

Fix: NEVER auto-commit. The principal reviews + commits in batch. Briefs sit unstaged. State updates sit unstaged. The principal's commit is the audit trail — the agent's edits are proposals.

Lint can partially detect this (a brief committed by the agent rather than the principal would show up in `git log --author`), but the discipline is fundamentally procedural.

### Auto-spawning profile-bootstrap

Symptom: the digest detects a sentiment shift and spawns `profile-bootstrap` (refresh mode) without asking.

Fix: never. The digest **flags** candidates. The principal **invokes**. See § Profile refresh trigger.

### Source config bloat

Symptom: `memory/digest_sources.md` grows to 10+ sources over time. Each source individually defensible; collectively the digest becomes noise.

Fix: quarterly source-config audit. Drop any source whose recent contributions are <10% of the digest's flagged signals. Tightening is reversible; bloat compounds.

### Drift ignore-then-forget

Symptom: principal acks "ignore 7d", forgets, drift recurs, acks again, repeats. Drift becomes permanent ambient state.

Fix: the digest re-flags after ack expiry. If the same drift is acked >2 times, the agent SHOULD propose a documentation patch ("this drift keeps recurring — should we add to constitution / topic shard?") rather than just re-ack. This proposal is part of the drift response flow's escalation.

### Brief over-generation

Symptom: digest generates briefs for every calendar entry including low-prep events. Principal stops reading briefs in detail.

Fix: tighten `calendar.brief_eligibility`. Better: fewer high-signal briefs than many low-signal ones.

---

## Constitution integration

The constitution should include a binding section on digest cadence + drift handling. The proposed section text is owned by `governance-architect` (see this architect's report for proposed wording).

Key bindings to encode in constitution:

- Daily digest is the operational tempo (cadence override only via decision record)
- Drift acks have default 7-day expiry; permanent acks (`9999-12-31`) require explicit rationale
- Briefs auto-generate for ≤48 h high-prep events, NOT all calendar entries
- Profile refresh is principal-invoked, never auto-spawned by digest
- Digest output is NEVER auto-committed; principal reviews state changes in batch

---

## Cross-references

- **Workflow:** [`skills/digest/procedure.md`](../skills/digest/procedure.md)
- **State template:** [`memory/digest-state.template.md`](../memory/digest-state.template.md)
- **Sources template:** [`memory/digest-sources.template.md`](../memory/digest-sources.template.md)
- **Session-start hook:** [`hooks/session-start-digest.sh`](../hooks/session-start-digest.sh)
- **Source-puller agent:** [`agents/source-puller.md`](../agents/source-puller.md)
- **Profile-bootstrap agent:** [`agents/profile-bootstrap.md`](../agents/profile-bootstrap.md)
- **Brief template:** [`memory/templates/brief.template.md`](../memory/templates/brief.template.md)
- **Governance:** [`docs/governance.md`](governance.md)
- **Lint rule (state freshness):** [`scripts/lint_rules/digest_state_freshness.py`](../scripts/lint_rules/digest_state_freshness.py)
- **Example output (Lattice):** [`memory/examples/digest.example.md`](../memory/examples/digest.example.md)
