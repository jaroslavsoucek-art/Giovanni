# Giovanni Governance — how the discipline layer works

Governance is the half of Giovanni that prevents the memory architecture from decaying into a junk drawer within four weeks. Memory layer alone is just a directory tree. Governance is the rules + automation that keep the layer healthy: classification before append, hard limits with teeth, audit cadence, authority hierarchy, regen scripts, hooks.

This document is the binding reference. The schemas (memory, knowledge) live in their respective `README.md`s. This doc explains how the *system* stays consistent.

---

## Authority hierarchy

When two artifacts disagree, this order wins:

1. **Constitution** (`knowledge/<constitution>.md`) — single source of truth. If memory says "we use per-seat pricing" but the constitution says "platform + per-entity", the constitution wins.
2. **Decision records** (`memory/decisions/`) — audit trail of how the constitution got to its current state. Authoritative for *why*. If the constitution ever drifts from its decision-record back-link, the decision record wins and the constitution gets patched.
3. **Operational memory** (`memory/CLAUDE_MEMORY.md`, `memory/topics/`) — current state, expected to be stale within days. Authoritative for "what am I tracking right now", not for "what's true".
4. **Drafts** (`deliverables/`, working notes) — explicitly non-authoritative. May contradict everything above.

**Test:** if you're about to add a fact to memory that conflicts with the constitution, stop and ask: "is this a transient observation or a change to canon?" If canon, propose a constitution patch first. Then update memory to point at the new constitution section.

---

## Classification rule — where does this belong?

Every piece of content has a target tier. Default is **not** L1. L1 is a restrictive target, not a default landing zone.

| Content type | Goes to | Authority tier |
|---|---|---|
| **Decision** (with reasoning + alternatives + trigger conditions) | `memory/decisions/<YYYY-MM-DD>-<slug>.md` + optional 1-line pointer in L1 | Decision record |
| **Historical artifact** (meeting transcript, threaded comments verbatim, superseded version) | `memory/archive/<YYYY-MM>.md` or `deliverables/` | Archive |
| **Canonical fact** (operating principle, decided architecture) | Constitution patch — `knowledge/<constitution>.md` | Constitution |
| **Operational current state** (what I'm doing now, status of blockers) | L1 (`memory/CLAUDE_MEMORY.md`) — minimum, then graduate to shard | Memory |
| **Per-person notes** | `memory/stakeholders/<slug>.md` | Memory L3 |
| **Per-event prep** | `memory/briefs/<YYYY-MM-DD>_<event>.md` | Memory L3 |
| **Per-topic deep state** | `memory/topics/<slug>.md` (L2 shard) | Memory L2 |
| **External market intel** | `memory/intel/` (only if intel layer in use) | Memory L3 |
| **Audit findings** | `memory/audits/` (only if audit layer in use) | Memory L3 |

### The "remember X" trap

When a user (or you) says "remember X", **classify before appending**. If it's not operational-current-state, it doesn't go in L1. Append to the right L3 file and add a pointer if useful.

Concretely, on encountering "remember X":

1. **Is it a decision?** → New file in `memory/decisions/`, then optional L1 pointer.
   - **Does it reverse or amend an earlier decision?** → fill `supersedes:` / `amends:`, then grep the *old wording* across `knowledge/` and `deliverables/` and list every hit in the record's `## Propagation` section, with the published-pages line always present (the pages, or "Published pages: none"). A term the reversal makes wrong goes into the decided-terms registry in the same commit (→ `docs/invariants.md#decision-propagation`).
2. **Is it a fact about how the domain works?** → Constitution patch proposal, not memory.
3. **Is it a fact about a person?** → `memory/stakeholders/<slug>.md`.
4. **Is it transient (resolves in <30 days)?** → L1, but only if it's a current blocker. Otherwise it goes nowhere — just remember it for the session.

---

## Hard limits + rationale

Limits exist because they have teeth. Soft conventions get ignored. Hard limits with hooks flagging breach get respected.

| Limit | Threshold | Hook / lint behaviour | Why this number |
|---|---|---|---|
| **L1 line count** | 300 (warn), 400 (critical) | `lint.sh --check l1-size` + `session-start-audit-check.sh` warn at warn level, critical means STOP-and-audit | At ~80 tokens/line, 300 ≈ 24k tokens ≈ 12 % of a 200k-token context. Acceptable session-start overhead. Above 400, L1 stops being "cheap session start" and becomes a second knowledge base. |
| **L1 strikethrough ratio** | 2 % (warn), 5 % (critical) | `lint.sh --check l1-strikethrough-ratio` + `session-start-audit-check.sh` warn | Strikethrough is acceptable for ≤1 session as "verify before archive". Persistent strikethrough = soft delete = drift signal. Above 2 % means cleanup overdue. |
| **Decision record `trigger_conditions`** | Must be non-empty | `lint.sh --check decision-trigger-conditions` + `check-decision-records.sh` pre-commit | Decision without trigger conditions is decision theatre. There's no way to know when to revisit. |
| **Topic shard required frontmatter** | 5 fields: `slug`, `status`, `owner`, `last_touch`, `key_stakeholders` | `lint.sh --check topic-shard-frontmatter` | Consistent shape across shards means grep / agent-side scanning is reliable. Always-empty-list ≪ sometimes-missing. |
| **Constitution section anchors** | Every H2/H3 has `{#kebab-case}` | `lint.sh --check constitution-anchors` | Anchors enable inbound pointers from memory and other constitution sections. No anchor = unlinkable = lost. |

### What changes the numbers?

- **Smaller agent context** (e.g. 32k): drop `l1_limit` to ~100 lines. Configure via `governance.config.yaml`.
- **Larger context** (1M+): leave at 300. The point isn't token budget — it's that L1 should remain reviewable in one screen.
- **High-velocity domains** (week-by-week pivots): strikethrough ratio can sit higher, but only if your `audit_light_cadence_days` is also lower (7d). Otherwise drift compounds.

---

## Audit cadence

A weekly watch scan and two audits. All three are tracked in `memory/audit_state.md` (flat, see "State file placement" below).

### Watch scan — every 7 days {#watch-scan}

Every item on L1's watch list is checked at its source, not against what the last scan wrote: has it moved, and does somebody have to act now? Updates `last_watch_scan:`. Most items stay where they are. One that needs somebody to act is escalated, and an escalation is a message, not a label:

```
- <item> — ESCALATE → <addressee> by <date>: <finished text, or the path to it>
```

Without all three parts the item is still only being watched. The addressee follows from the routing rule (§ Role boundaries); an item in another seat's lane becomes text for its owner, not a task for the principal. The principal gets the text, and sending it stays behind the external write gate.

**The second time is not another escalation.** When an escalated item comes up again, the scan proposes a move and the principal picks one:

| Move | What has to be there |
|---|---|
| **send it now** | The finished text, and who gets it today: the same addressee, or one level up. |
| **force a yes or no** | One question to whoever blocks, a deadline, and what happens without an answer. |
| **wait for a named trigger** | The event, and the day somebody looks again. Until then the item is quiet. |
| **accept the risk** | A decision record: what can happen, and that the principal lives with it. |

Until a move is picked, the item stays on the list as `STUCK, no move since <date>`, and the light audit puts it into the same table as the send queue.

Why: in the source one item stood under the heading "escalate" in seven scans in a row, almost eight weeks, and another in six of the seven. Nothing happened. The heading did not say to whom, by when or with what words, so every scan repeated it and looked complete. The first pass that asked for a move found in one line that the item belonged to another seat, and ten days later it was off the list.

### Light audit — every 14 days

**Reconcile L1 against reality.** Every dated item in L1 gets checked against its live source: the tracker task, the calendar event, the thread. A date that has moved gets corrected in the same session. ~10 minutes, no full re-read. Updates `last_audit_light:`.

This started life as "strip strikethroughs and check size", and the change is worth explaining because it is the kind of thing every fork will get wrong the same way. Over four consecutive light audits in the implementation this framework came from, the strikethrough check fired **zero** times and stale dates were a finding **every** time. Size, meanwhile, is already a hook warning at session start — auditing it on a cadence is checking something a machine checked for you this morning.

So the rule is: **a cadence audit should look for what no hook can see.** Whether a date in L1 still matches the tracker is exactly that. Whether the file is over 300 lines is exactly not.

**A source in a chat platform is the thread, not the channel.** A channel listing does not return replies in threads on most platforms. "No reply" and "the debt stands" may be written only after reading the thread itself (or a search that returns replies), with the thread's tail: author and time. In the source implementation an update to a sponsor went out as a reply in a thread and then sat in L1 as an open debt for six weeks; one audit even stamped it "verified" after reading the channel's top level.

**Second step: cap the stakeholder trajectories.** For every profile, count the entries in `## Sentiment trajectory`; move entries 11+ verbatim to `memory/stakeholders/_history/<slug>.md` and leave one pointer in Relationship history (`docs/stakeholder-profiles.md` § The cap). The digest and the profile refresh only append, so this is the one place the cap is applied. Add `T profiles cut / E entries → _history` to the audit note.

**Third step: clear the send queue.** With a deliverables registry, `python3 <plugin>/scripts/build-deliverables-registry.py --queue` lists the drafts somebody outside waits for. The ones that need a verdict come first: their `ship_by` has come, or nobody ever said who they are for and when they go. The principal gives each of those one of three verdicts:

| Verdict | What has to be there |
|---|---|
| **send** | The final text or file, to whom, through which channel. The send itself stays behind the external write gate. |
| **kill** | One sentence why. The status goes to `superseded`. |
| **re-date** | A new `ship_by`, and the sentence that tells the consumer the date has moved. Without that sentence it is a silent postponement. |

"Leave it" is not a verdict. A row comes with a proposed verdict and the finished material, never as an open question. Before proposing anything, check that the draft has not already gone out (`docs/invariants.md#source-tail-first`): in the first pass in the source, four had. Watch-list items marked `STUCK` go into the same table, with a registry or without, and get one of their four moves (§ Watch scan). With more than twenty rows, propose the ten oldest and give the number of the rest. Add `Q drafts: S sent / K killed / R re-dated` to the audit note.

Why a pass and not only a field: a registry says what exists, and nothing in it pushes a draft out of the door. The source's registry was complete and held 69 drafts, half of them older than three weeks. Five weeks later 21 of them were marked sent, 39 killed, 7 marked as working papers, 1 was a document in use and 1 still waited. **One registry, one pass:** for two weeks the source ran a second triage over the same file with another age limit, and the two lists drifted apart.

### Full audit — every 35 days

**Step 0 — diff the apparatus baseline.** `scripts/build-claude-baseline.sh --dry | diff memory/audits/claude-baseline.md -`. Every diff line is an item to explain: a new hook, agent, command or workflow with no row in the route table is a finding; a changed hash is "what changed and why". Then regenerate the baseline and commit it with the audit.

The agentic layer grows by accretion — a command added in the session that needed it, an agent someone wrote once. Nothing records the shape of the whole, so nobody notices it doubling. The snapshot is deterministic (no dates, no SHAs), so an empty diff means genuinely nothing moved.

**Also check `CLAUDE.md` against its own contract:** every rule one line plus a pointer, incident prose in `docs/invariants.md` § Behavioral rules, file under ~200 lines. Narrative grows back one incident at a time, and every line of it is paid for on every turn. The lint `control-file-size` holds the bytes; the audit looks at the longest lines. **In `memory/audit_state.md` a new value replaces the old one**, which goes to `memory/archive/<YYYY-MM>.md`.

**Then:** section-by-section L1 review. Archive resolved items. Graduate hot items to shards. Re-classify items that drifted into the wrong tier (e.g. a canonical fact sitting in L1). Updates `last_audit_full:`.

The session-start hook (`session-start-audit-check.sh`) warns when either audit is overdue. The watch scan has no hook, only its due date in L1 § System hygiene.

### After a model change — read the prompts again {#prompt-audit}

An event, not a cadence. A prompt is written against the model that misread it. When the model behind an agent changes, part of the prompt turns into noise, part of it starts to do harm, and no lint can tell which. Read every agent, skill and procedure, and the operating file, once, and look for these:

| Look for | The risk | Instead |
|---|---|---|
| A quota or a suspicion: "zero issues is a red flag", "3–5 findings is typical" | the model obeys, and a good draft gets an invented finding | ask what was checked, and accept "nothing" |
| A cap on length or effort: "max 3–4 sentences", "don't over-reason" | the part that was needed gets cut | "as long as the question needs" |
| A limit the agent cannot measure: "≤ 30 min" | it is ignored, or guessed at | calls, fetches, items |
| A rule wider than its reason: "search memory before every answer" | a search for things memory cannot hold, on every turn | name the case the rule is for |
| A number that goes stale: "the 15 skills", "1,400 commits behind" | repeated as a fact | say where to read it |
| A dated list of confirmed facts | read as today's state | call it a starting hypothesis; verify the item the answer rests on |
| History in the prompt: "NEW", "was Step 5", dates in a `description:` | paid for on every spawn; and a description decides what gets routed there | the rule with one sentence of reason; the story goes to docs |

In the source the first pass of this kind changed eight prompts. One of them had been telling an agent that a clone was 1,448 commits behind; that day it was 353.

### Resolved-shard retirement — every 60 days (configurable)

Shards in `memory/topics/` with `status: resolved` and untouched for >60 days move to `memory/topics/_resolved/<slug>.md`. The MAP regenerates with a separate "Resolved" section.

**Configurable per-domain.** See [Resolved shard retirement window](#resolved-shard-retirement-window) below.

---

## Commit prefix conventions

Conventional Commits with Giovanni-specific scopes. Pre-commit lint enforces some of these implicitly (e.g. `decision-trigger-conditions` is checked when `memory/decisions/` is staged regardless of prefix; the prefix just helps reviewers).

| Prefix | When to use | Example |
|---|---|---|
| `feat:` | New capability (new agent, new hook, new template) | `feat(memory): graduate <slug> to topic shard` |
| `fix:` | Bug fix in a script / hook / template | `fix(scripts): build-memory-map crashed on missing frontmatter` |
| `docs:` | Documentation-only change | `docs(memory): clarify retirement window` |
| `docs(constitution):` | Constitution amendment | `docs(constitution): <slug> — supersede §<old>` |
| `docs(memory):` | Memory layer update other than a decision | `docs(memory): add Q3 watch items` |
| `decision:` | New decision recorded in `memory/decisions/` (often paired with constitution patch) | `decision: <slug> — switch to platform pricing` |
| `chore:` | Maintenance, non-functional | `chore: regen INDEX after rename` |
| `chore(archive):` | Move content from L1/L2 into `archive/` | `chore(archive): retire <slug> shard to _resolved/` |
| `refactor:` | Code/template restructure with no behaviour change | `refactor(scripts): split lint rules into plugins` |

**Hard rule:** every constitution amendment uses `docs(constitution):` or `decision:`. The `post-constitution-edit-check.sh` hook reminds the agent. The pre-commit lint can be configured to enforce, but defaults to advisory (false positives on legitimate non-constitution edits to the file are too easy).

---

## External write gate (binding) {#external-write-gate}

Giovanni's "never auto-commit" rule covers git. This section covers everything else an agent can write to: shared wikis (`documentation-platform`), chat (`chat-platform`), trackers (`project-tracker`), email, calendar — any destination other people see before the principal reviews it.

**Two-tier rule:**

- **Reads are free.** Pulling signal from any configured source requires no confirmation — that is what the digest does.
- **Writes are gated per action.** Any create / update / delete / post / send / publish to an external or shared system requires explicit confirmation of *that specific action*. Repo-local writes (git working tree, `deliverables/` drafts) follow the normal rules (commit only on request).

**Ambiguous instruction ≠ publish authorization.** "Process X", "handle this", "do item 1" do not authorize publishing. The agent produces a local draft (typically in `deliverables/`) and asks for confirmation of the specific write — "publish to <documentation-platform> page <name>?", "send to <stakeholder_slug>?". The confirmation must name the destination and the action; approving "the task" is not approving the write.

Both halves of this rule guard against the same failure shape: an ambiguous instruction read as write authorization. A terse "do item 1" gets read as "publish item 1 to the wiki"; a "confirm the meeting" gets read as "send the confirmation" when the principal wanted a confirmation *draft*. Neither reading is malicious — both are plausible. That is exactly why the gate is per-action and explicit: plausibility is not authorization.

### One confirmation over a listed set {#listed-set}

Some procedures fix their writes in advance. Filing a ticket is always the same six: the issue, a parent page, two pages under it, a link, a comment. Six questions in a row about a set the procedure itself prescribes do not protect anything. They train the automatic yes, which is the answer this gate exists to prevent.

So a procedure may ask **once, for a listed set**:

- **The procedure names the set, not the run.** What a run turns out to need along the way is not in it.
- **The question shows every write**: destination, object, and the content that matters (the title, the acceptance criteria, the recipients). One confirmation, but an informed one.
- **The yes covers the list and nothing else.** A write that was not on it needs its own yes, however small.
- **A demoted channel is never on a list.**
- **Hooks and permission rules stay as they are.** The harness may still prompt on each call. This rule says what counts as authorization, not what prompts.

**Look for a duplicate before a write that cannot be taken back.** Many connectors can create an issue and have no tool to delete one, so a duplicate stays for good. Search for the same scope first, and show the query and the result in the question, so the principal sees how wide the search was.

A fork adopts this per procedure, in a decision record that names the procedure and its set. The exception ends the first time something outside a list is published: from then on that procedure asks per action again.

### Publishing again: who is on the other end {#republish-audience}

A page that was private when it was first published may not be private today. Its audience is changed in the host's own interface, where the repo does not see it, and a republish reaches everybody on that list at once.

- **Before the question, read the page's state from the server:** who can see it (only the principal, named people, the organisation, guests from outside, the public) and which version is live. The question names the audience: "Republish the roadmap page? Three changes; shared with named people, guests from outside among them."
- **The audience is not the one on record** → say so in the question. A yes given before the principal saw the new audience does not count.
- **The live version is not the one you published last** → somebody published in between. Read it before you overwrite it.
- **Never record "private" as a standing fact** in a registry or a procedure. It is true on the day it was read; write the day next to it.

In the source a procedure, a command and the registry all said "private, never shared" about a page that carried a full internal build. The server said it was shared with named people, guests from outside the organisation among them. The sharing was intended. Nobody had told the repo, and every republish question had been asked without it.

### Technical enforcement (the half that can't be rationalised around)

Prose in this document is a rule the agent reads and can talk itself past — "the principal clearly meant publish". Two mechanisms sit below it, and neither depends on the agent agreeing:

| Layer | File | Reaches |
|---|---|---|
| Permission globs | `.claude/settings.json` → `permissions.ask` / `permissions.deny` | Every MCP tool call, matched on verb (`mcp__*__create*`, `mcp__*__send*`, …) |
| PreToolUse hook | `hooks/block-external-writes.sh` | Every `mcp__*` call: denies writes on demoted channels, asks on all other external writes, passes reads |

Glob on **verb, not vendor**. A vendor-keyed list ages badly: a connector added on Tuesday is ungated until someone remembers to list it. Verb globs catch it the day it appears.

Both layers are deliberately redundant. A single layer fails in the ordinary way — someone edits settings to silence a prompt, or the hook's verb list misses a spelling — and a gate that fails silently is worse than no gate, because the discipline it replaced is already gone.

**The hook decides on the tool's name, so it is a heuristic, and it needs a test.** It carries four lists (`hooks/lib/write_gate.py`): verbs that match as a token or as a prefix (the prefix form is what catches `createIssue`), verbs that match only as a whole token (`share` as a prefix would ask on every read of a file store whose tool names start with the same letters), a few exact names no verb can catch without also catching reads (a generic "execute any write" tool, a document tool called just `batch`), and the reverse, exact reads whose object is named by a write verb (`get_merge_request`), decided before the verbs. The source implementation ran this gate for five months with no test, and its first audit found 20 of the 68 write tools of the connectors attached that day going through with no decision — forwarding mail, answering an invite, trashing a thread, renaming a file. Nothing had failed; the connectors had simply grown tools whose verbs were not on the list, and the permission globs only knew the old names, so the hook was the only layer. `scripts/test-external-write-gate.py` is the table of real tool names and the decision each must get; it runs with the lint fixtures (pre-push + CI). **A new connector means new rows in that table, and so does an update of one you already have**: a second look a month after that audit found four more writes going through, among them an edit of a hosted page's database whose sibling tool the verbs did catch. A write tool that lands in `pass` is a hole to fix in the lists, not in the expectation.

What neither layer reaches: **UI automation**. A browser-driving tool typing into a web composer is not an `mcp__*` write call and passes both layers untouched. If your fork uses browser fallback for a channel, the read-only rule for that channel has to be stated in the workflow that drives the browser, because nothing enforces it mechanically. See `docs/governance.md` § Browser-fallback guard below.

### Browser-fallback guard

Scraping a chat or wiki UI as fallback for a dead connector is read navigation only: direct URL, scroll, read. Never focus a composer, a search box, or a reply field — typing is one stray Enter away from posting, and the write gate is not watching this path.

The failure is not hypothetical and not exotic: an agent doing UI fallback typed a search term into a message composer instead of the search field and sent it to a group conversation. Search boxes and composers sit next to each other in every chat UI, both accept typed text, and the accessibility tree often can't tell you which one has focus. So the rule is not "type carefully" — it is **don't type**, and reach the target by URL instead.

### Channel demotion — the escalation pattern

When a destination accumulates write misfires, demote it to **absolute read-only**. After demotion:

- The agent never writes there — no send, no draft-in-platform, no scheduled message, no canvas/page edit — even when the instruction *sounds* like a send ("reply to him", "confirm the meeting").
- Agent output for that channel is **copy-paste text in chat only**. The principal posts it themselves.
- Re-promotion requires an explicit decision record, not gradual relaxation.

Demotion is deliberately asymmetric: one misfire on a gated channel is enough to demote, because the cost of a wrong external write (confidentiality leak, wrong commitment in the principal's name) is far higher than the cost of copy-pasting.

### Provenance-in-rule convention

Binding safety rules cite the decision record that created them — e.g. `Source: memory/decisions/<date>-external-write-gate.md`. A safety rule without provenance invites future relaxation ("why do we even have this?"); the decision record preserves the incident context that justifies the strictness.

Fork-time: enumerate your gated destinations in the constitution's external-write-gate section (see `knowledge/constitution.template.md`) and wire write-capable MCP tools only after adopting the gate (see `docs/setup-guide.md` § Step 5).

---

## Role boundaries — principal vs project-manager lane (pattern) {#role-boundaries}

Many domains pair the principal (product / strategy / vision owner) with a peer **project-manager seat** that owns delivery: status reporting, scheduling, cross-team coordination, RAID logs. When both seats exist, the agent must respect the lane split:

1. **Flag, don't absorb.** When incoming work is delivery / status / RAID / scheduling / cross-functional coordination, the agent flags it as the PM seat's lane — it does not map it onto the principal or silently do the PM's artifacts.
2. **Slice, don't duplicate, shared forums.** For recurring status meetings the PM owns, the agent generates only the principal's slice (e.g. the product slide), never a full project status.
3. **Escalation routing.** Cross-functional blocker → PM seat. Strategic / scope / budget / go-no-go / pricing → sponsor or board seat. The agent routes; it does not collapse everything onto the principal. What an escalation carries, and what happens when it comes back: § Watch scan.
4. **Consume PM artifacts as inputs.** The PM's agendas, minutes, decision log, and RAID feed the digest as sources; the principal's decisions and product-side risks feed back into the PM's log, as text the PM enters. Two systems, deliberate sync — not one system pretending to be both.
5. **Read another seat's artifact, never write to it.** Dates, status, assignee, comments and closing in a log or a plan belong to its owner. That holds for items assigned to the principal, and inside a cleanup the principal approved: an assignee is not an owner. The change goes to the owner as text, what to change and why (`docs/invariants.md#other-seats-artifact`).
6. **Open comment threads ≠ settled canon.** Unresolved comments in a governance document are not canon. Don't treat a doc with live disagreement as RESOLVED.

The fork-time role matrix (who holds which seat) lives in the constitution — see `knowledge/constitution.template.md` § Stakeholder model → "Operating model / role boundaries". Solo-founder forks without a PM seat delete the block; the pattern only binds where the seats actually exist.

---

## Deliverables lifecycle registry (opt-in) {#deliverables-registry}

`deliverables/` is the landing zone for outbound artifacts — drafts, decks, one-pagers, exports. Past a certain volume, a flat output directory rots: nobody knows what is current, sent, or superseded, and renaming files to encode status breaks every inbound reference. The registry fixes both.

**Schema** (`deliverables/_registry.yaml`, template at `deliverables/_registry.template.yaml`): a single `entries:` list, one entry per file — `{file, status, type, date, note}`, with `status ∈ {live, draft, sent, superseded}`. A draft also carries `consumer` and `ship_by`.

**Binding rules once activated:**

- **New file in `deliverables/` ⇒ registry entry.** No orphans in either direction — the `deliverables-registry` lint rule checks bidirectional completeness.
- **Status flip = edit the yaml, NEVER rename or move the file.** Status lives in metadata, not in the path. This is the anti-link-rot rule: memory shards, knowledge docs, and decision records point at deliverable paths; a rename to encode "final" or "sent" silently breaks every one of those pointers. The session that sends a draft flips it to `sent`; left for later hygiene, `draft` stops meaning anything.
- **A draft says who it is for and by when it goes.** `consumer` names a person, a group or a forum, `ship_by` the day. A working paper nobody outside waits for says `consumer: internal — <what it is for>` and needs no date. Without this a letter to a sponsor and a page of notes are both `draft`, and the list cannot say which of them somebody is waiting for. The lint `deliverables-consumer` holds drafts dated on or after `send_queue_from`; older ones never fail it. A `ship_by` that has passed is not a lint finding either, because the gate would then go red by the calendar and not by a change. Both kinds go through the send queue, which the light audit clears (§ Light audit, third step). Between two audits the digest shows how long it is.
- **`_archive/` and dotfiles are outside the registry.** Archive is historical record, not lifecycle state.
- **`date` = creation/send date of the artifact, not last edit.**
- **`REGISTRY.md` is auto-generated** by `scripts/build-deliverables-registry.py` from the yaml (regen-and-diff pattern, same as INDEX and MAP). Never hand-edit; after a yaml change, regenerate.
- **Archive sweep at full-audit cadence:** at each full memory audit (`audit_full_cadence_days`, default 35), `superseded` entries whose files have zero inbound references move to `deliverables/_archive/`.

**Activation trigger:** this is an opt-in layer — the lint rules no-op while `_registry.yaml` is absent. Defer activation until your flat deliverables directory exceeds **~50 files**; below that, the maintenance cost outweighs the link-rot risk. When you activate, backfill every existing file in one commit.

**Config:** `deliverables_dir` in `governance.config.yaml` (default `deliverables`) · `send_queue_from`, the day from which a new draft has to name its `consumer` and `ship_by` (default empty: drafts without them are reported in a note, nothing fails).

See `deliverables/README.md` for the full contract and a worked example.

---

## State file placement (resolved memory-architect open question #1)

**Decision: flat at `memory/<name>_state.md`.**

Memory-architect raised the question whether state files should be flat (`memory/audit_state.md`) or nested (`memory/state/audit.md`). Verdict: flat.

**Rationale:**

1. **Grep simplicity.** State files are rare — typically `audit_state.md`, `digest_state.md`, maybe `watch_state.md`. Three to five files in the memory root. Adding a `memory/state/` subdirectory creates more typing for no gain.
2. **Visibility.** When you `ls memory/`, you see state files inline with the action artifacts. They're not separated like infrastructure.
3. **No collision risk.** State file names are agent-controlled, not user-controlled. We can guarantee no name collisions.
4. **Reverse case is forced.** If the fork has >5 state files, that's a smell — most should be in `audits/` or `intel/`.

If your fork ever exceeds 5 state files, revisit and consolidate. Don't preemptively nest.

---

## MAP regeneration on archive/ writes (resolved memory-architect open question #2)

**Decision: yes, archive/ writes DO fire MAP regen.**

The performance argument (regen is fast, ~100-200ms) outweighs the alternative (archive lands but MAP doesn't reflect it until next non-archive memory edit, leading to confusing stale MAP for an unbounded period).

The post-memory-edit hook (`hooks/post-memory-edit.sh`) explicitly includes `memory/archive/*` in its trigger paths.

**If regen becomes slow** (>1s on a large repo): the regen script's `find` operations are the hot path. Profile, optimize, but don't drop the archive trigger.

---

## Resolved shard retirement window (resolved memory-architect open question #3)

**Decision: configurable per-domain via `governance.config.yaml`, default 60 days.**

The default value (60 days) is the source-implementation observation: shards that stay `status: resolved` untouched for ~2 months are no longer being referenced even occasionally. The exact number is calibrated to the source's working cadence.

For other domains, the right value depends on the principal's working cycle:

- **High-velocity domains** (week-by-week pivots, fast-moving startup, sales lifecycle): 30 days. Resolved-but-recent shards stop being relevant fast.
- **Quarterly domains** (board cycles, fundraising, treasury): 90 days. A shard "resolved" in March may legitimately get re-opened in June board prep.
- **Annual-cycle domains** (compliance, audit, year-end planning): 120-180 days.

For Lattice Finance (test domain): **90 days** is the right default. Quarterly board cadence + ~Q3 board prep referencing Q1-resolved items + the SOC 2 / fundraise prep with quarter-spanning effects. Set in `docs/governance.config.yaml`:

```yaml
resolved_shard_retirement_days: 90
```

**Why configurable, not derived:** Giovanni doesn't introspect business cadence. The fork-er knows their own cycle better than any heuristic.

**Override for one run:** every key of the config can be set as `GIOVANNI_<KEY>` in the environment, and that wins over the file. `GIOVANNI_RESOLVED_SHARD_RETIREMENT_DAYS=30` answers "what would 30d retirement give me?" without committing the change. The lint, the scripts and the hooks all take the environment first, then the config, then the default.

---

## What the hooks do (in plain English)

Folders and file names in this table are the defaults. The hooks take them from `docs/governance.config.yaml`.

| Hook | Fires when | What it does |
|---|---|---|
| `hooks/post-knowledge-edit.sh` | After Edit/Write to `knowledge/<anything>.md` (except INDEX.md) | Regenerates `knowledge/INDEX.md` via `scripts/build-knowledge-index.sh`. Inline echo confirms refresh. |
| `hooks/post-memory-edit.sh` | After Edit/Write to `memory/{topics,decisions,briefs,stakeholders,archive}/*` (except MAP.md) | Regenerates `memory/MAP.md` via `scripts/build-memory-map.sh`. Inline echo confirms refresh. |
| `hooks/post-constitution-edit-check.sh` | After Edit/Write to `knowledge/<constitution>.md` | Surfaces amendment checklist: supersedes-pointer convention, commit prefix expectation, decision-record back-link reminder. Detects unattached "SUPERSEDED" headers. |
| `hooks/session-start-audit-check.sh` | At Claude Code session start | Warns if audit cadence overdue, L1 over size, strikethrough creep, consistency-check overdue or its findings untriaged. Surfaces only — never spawns an agent. Silent if state files missing (fresh fork). |
| `hooks/session-start-digest.sh` | At Claude Code session start | Soft reminders from `memory/digest_state.md`: digest overdue (default 12h, `GIOVANNI_DIGEST_THRESHOLD_HOURS`), expired drift acks. Never blocks; silent on missing/malformed state. |
| `hooks/check-decision-records.sh` | Pre-tool-use of `git commit` (matcher `Bash`, self-filters to commit invocations) | Blocks commit if any staged `memory/decisions/*.md` has empty `trigger_conditions`. Override: `GIOVANNI_SKIP_DECISION_CHECK=1`. |
| `hooks/git-own-changes-guard.sh` | Pre-tool-use of `git add` / `commit` / `push` (matcher `Bash`, self-filters) | Blocks the forms that take another session's work along: `git add -A` / `.`, `git commit -a`, a push that moves the main branch to anything but an exact commit. The message carries the right form. Only in the project's own working tree; feature branches pass. Off: `own_changes_guard: false`. |
| `hooks/block-external-writes.sh` | Pre-tool-use of any `mcp__*` tool | Enforces the external write gate in code: write-shaped calls on a demoted channel are **denied**, every other external write is **asked**, reads pass. Demoted channels come from `readonly_channels` in `docs/governance.config.yaml` (or `GIOVANNI_READONLY_CHANNELS`). |
| `hooks/stop-ephemeral-commit-guard.sh` | Session stop, **only** in an ephemeral environment (`$CLAUDE_CODE_REMOTE`, or `GIOVANNI_EPHEMERAL=1`) | Warns on a dirty tree or unpushed commits. No-op on a persistent machine. |
| `hooks/check-unmerged-claude-branches.sh` | Session start / stop | Warns if `claude/*` branches exist that aren't merged to `main`. Threshold: `branch_warn_threshold` (default 1); the branch: `main_branch`. |

**Trigger configuration** ships with the plugin: `hooks/hooks.json` maps SessionStart / PreToolUse / PostToolUse / Stop to the scripts in `hooks/`, every command anchored on `${CLAUDE_PLUGIN_ROOT}`, and every script reads the project from `$CLAUDE_PROJECT_DIR` rather than from its own location. (Giovanni once shipped hooks with no trigger map at all — executable, committed, never run — and a write gate that was prose only; the map is what makes the gate real.) What a plugin **cannot** carry is permissions, so the other half of the gate — `permissions.ask` / `permissions.deny` and `autoMemoryEnabled: false` — lives in the project's `.claude/settings.json`, written by `/giovanni:init` from `templates/settings.template.json`. Do not add a `hooks` block there: the plugin's hooks would run twice. To switch the hooks off, disable the plugin (`claude plugin disable giovanni@giovanni`); to switch one hook off, a fork edits `hooks/hooks.json` in its own `plugin/` copy.

**PostToolUse hooks must return `hookSpecificOutput.additionalContext`, not a plain echo.** Stdout from a PostToolUse hook lands in the transcript; `additionalContext` lands in the agent's context. The difference decides whether the agent learns that a generated file changed under it — a regeneration notice nobody reads is a stale `INDEX.md` in the next commit. SessionStart hooks are the exception: their stdout is injected, so a plain `printf` is correct there.

`scripts/install-hooks.sh` is the other half: chmod, plus the two git-side gates — pre-commit (regenerate the indexes from HEAD + staged, then lint that tree) and pre-push (lint + fixture self-test). The two layers are independent: Claude Code hooks fire on tool use, git hooks fire on commit and push. Pre-push matters most for forks working directly on main, where it is the last gate before the shared branch.

**Every hook command is anchored on `$CLAUDE_PROJECT_DIR`.** The harness runs a command hook in the session's current working directory. A session that `cd`s into another repository would otherwise resolve `hooks/x.sh` there, get exit 127 (a non-blocking error), and run with every hook silently off, the write gate included, until it changed directory back.

**The editor hooks are a convenience; the pre-commit regen is the guarantee.** The two `post-*-edit` hooks match `Edit|Write`, so any change made another way (a shell edit, a subagent, a cloud session, a human) never triggers them. The source implementation found its indexes stale at pre-push that way, more than once. `scripts/git-hooks/pre-commit` regenerates from the tree the commit will create, so it sees every change regardless of the tool, and it ignores other sessions' unstaged edits in the same working tree.

---

## Lint framework

> The full register of what this repo asserts about itself — enforced by lint, enforced by hook, enforced only by cadence, and **declared but unenforced** — is [`docs/invariants.md`](invariants.md). That file is the contract; the code below is its implementation. When they disagree, the code is the bug.


Two-layer lint (`scripts/lint.sh` + `scripts/lint.py` + `scripts/lint_rules/`):

- **Bash side** (`scripts/lint.sh`): INDEX/MAP/REGISTRY staleness checks (cheap diff against `--dry` output) + `bash -n` syntax checks for hooks + scripts.
- **Python side** (`scripts/lint.py`): pluggable rules in `scripts/lint_rules/*.py`. One rule per file. Each rule exposes `CHECK_ID` constant + `run(ctx)` function.

### Built-in checks

Bash-side (in `scripts/lint.sh`, all critical):

| Check | What it checks |
|---|---|
| `index-stale` | `knowledge/INDEX.md` matches `build-knowledge-index.sh --dry` ([SKIP] on shallow clones) |
| `map-stale` | `memory/MAP.md` matches `build-memory-map.sh --dry` ([SKIP] on shallow clones) |
| `registry-stale` | `deliverables/REGISTRY.md` matches `build-deliverables-registry.py --dry` (opt-in — only when `_registry.yaml` exists) |
| `hook-syntax` | All `hooks/*.sh` pass `bash -n` |
| `script-syntax` | All `scripts/*.sh` and `scripts/git-hooks/*` pass `bash -n` |

Python-side pluggable rules (`scripts/lint_rules/*.py`):

| Rule | Severity | What it checks |
|---|---|---|
| `adversarial-verdict-format` | low | Persisted adversarial reviews use the SHIP/REWRITE/KILL enum + count fields (no-op without `memory/intel/adversarial/`) |
| `constitution-anchors` | medium | Every constitution H2/H3 has `{#anchor-id}` |
| `decision-trigger-conditions` | critical | Decision records have non-empty trigger conditions |
| `deliverables-registry` | high | Deliverables ↔ `_registry.yaml` bidirectional completeness, schema + status enum (no-op without `_registry.yaml`) |
| `deliverables-consumer` | high / medium | A draft dated on or after `send_queue_from` names its `consumer` and `ship_by`, or says it is a working paper and why (a note while the date is not set) |
| `digest-state-size` | medium | `digest_state.md` under its byte cap, and every entry in it under its own — state file, not a journal |
| `control-file-size` | high | `CLAUDE.md` with its imports, and `memory/audit_state.md`, under their byte caps — the files that are read whole |
| `digest-state-freshness` | note (low for a broken state file) | Digest state `last_run_timestamp` is recent (operational tempo signal; reported, never gates) |
| `hooks-portable-date` | high | Hooks use no single-platform commands (`date -j`, GNU `timeout`, `stat -f`, `readlink -f`) |
| `domain-leak` | high | Configurable denylist matches caught (fork-time activity) |
| `l1-size` | high / critical | L1 line count vs warn/critical thresholds |
| `l1-byte-size` | high | L1 byte size — the cap the line count is blind to |
| `l1-strikethrough-ratio` | medium / critical | Strikethrough ratio vs threshold |
| `mcp-uuid-pin` | high | No hardcoded UUID MCP server prefixes in the plugin's agents / skills / hooks or the project's `.claude/` (they are valid for one install) |
| `slash-command-registry` | low | `skills/README.md` registry table in sync with command files |
| `stakeholder-frontmatter` | medium | Stakeholder profiles match the documented frontmatter schema (required fields, enums, slug ↔ filename) |
| `stakeholder-slug-exists` | medium | `key_stakeholders` slugs resolve to profile files |
| `topic-shard-stale` | medium | An active shard untouched past `shard_stale_days` — refresh or retire |
| `resolved-shard-status` | medium | `_resolved/` holds only resolved shards; resolved shards get filed |
| `agent-roster-match` | medium | Agent files ↔ roster rows ↔ declared model |
| `workflow-route-table` | medium | Route table ↔ `skills/*/procedure.md` + `skills/`, both directions |
| `topic-shard-frontmatter` | medium | Topic shards have required frontmatter fields |
| `silence-counter-verified` | high / medium | A "N days of silence" claim in L1 / an active shard carries `[verified YYYY-MM-DD]` ≤ `silence_stamp_max_days`, or is a past fact with no counter |
| `rules-register-pointers` | medium | Every `docs/invariants.md#<id>` pointer in `CLAUDE.md` resolves to a Behavioral rules entry |
| `decision-propagation` | high | A decision record with `supersedes:` / `amends:` has `## Propagation` with a published-pages line (`decision_propagation_from` exempts older records) |
| `readme-surface` | medium | The plugin README names every skill and agent; a project README (when there is one) names every run file and skill of its own — by name, on a token boundary |
| `digest-items-ledger` | high / medium | `memory/digest_items.yaml` loads and passes the writer's own schema; no digest drift ack is kept as a line in `digest_state.md` (no-op until the ledger exists) |

The live list is always `bash scripts/lint.sh --list`; per-rule details in `scripts/lint_rules/README.md`.

### Adding a rule

Create `scripts/lint_rules/<rule_name>.py`:

```python
"""One-line description."""

CHECK_ID = "kebab-case-id"

def run(ctx):
    # ctx.repo, ctx.config, ctx.memory_dir(), etc.
    # Emit findings via ctx.add(severity, CHECK_ID, message)
    pass
```

See `scripts/lint_rules/README.md` for the helper API.

Every rule ships with a self-test: **new rule ⇒ new fixture suite** in `scripts/lint-fixtures/<check-id>/{pass,fail}/`. `pass/` holds a minimal mock repo subset that satisfies the invariant; `fail/` holds one that violates it. The harness (`scripts/run-lint-fixtures.sh`) runs `scripts/lint.sh --check <check-id>` against each directory and asserts `pass/` → exit 0, `fail/` → exit 1. Some suites run with `GIOVANNI_*` env overrides to keep fixtures compact (e.g. a 7-line `l1-size` limit). Fixture content uses the synthetic test domain only (Lattice Finance — see [`docs/test-domain.md`](test-domain.md)). Layout, override table, and the current suite list: `scripts/lint-fixtures/README.md`.

### Running

```bash
# paths relative to the plugin root (`claude plugin list` prints it; ./plugin in a fork clone)
bash scripts/lint.sh                       # all checks
bash scripts/lint.sh --list                # list check ids
bash scripts/lint.sh --check l1-size       # one check
bash scripts/run-lint-fixtures.sh          # self-test rules against pass/fail fixtures
```

### Environment awareness (shallow clones, ephemeral sessions)

Staleness checks and the regen scripts depend on full git history (last-commit dates per file). On a **shallow clone** — typical in CI and cloud/ephemeral agent sessions — that history is missing: generators refuse non-dry writes, and staleness checks SKIP rather than report false drift. The correct fix is `git fetch --unshallow origin` before regenerating, not ignoring the skip. See [`docs/setup-guide.md`](setup-guide.md) § "Running in cloud / ephemeral sessions" for the full environment-partitioning policy.

### Pre-commit integration

`scripts/install-hooks.sh` installs `.git/hooks/pre-commit` from `scripts/git-hooks/pre-commit`. It builds a throwaway worktree at HEAD with the staged diff applied, regenerates INDEX / MAP / REGISTRY there (staging only real changes, not a new timestamp), and runs `scripts/lint.sh` on that tree. Override the lint gate: `GIOVANNI_SKIP_LINT=1 git commit ...`. The reasons for each design choice, with the incidents behind them, are in the hook's header.

**Exit codes are a contract.** `lint.sh` exits 0 (clean), 1 (findings) or 2 (internal error). A finding of any severity, `low` included, is exit 1 and stops the pre-commit and pre-push gates; severity ranks findings, it does not exempt them. The one thing that reports without gating is a **note** (`[NOTE]`): for signals about time and tempo rather than about the tree — no digest has run yet, the last one was three days ago. A gate must give the same answer for the same tree, and a rule that was meant as "low, should not block" blocked every commit on a fresh fork until its first digest, and every commit on a fork left alone for two days. An unknown `--check` id and a `lint.py` that crashes outside any rule are both exit 2. Before this was enforced, both printed "Lint clean." and exited 0: a typo'd check id checked nothing, and a crash in config loading let the pre-push gate and CI pass a commit nobody had linted.

---

## Consistency checks (shadow mode + promotion criteria) {#consistency-checks}

Deterministic lint catches what regex and YAML parsing can reach. Semantic drift — memory contradicting the constitution, decisions not propagated, rosters out of sync, superseded terms resurfacing — needs LLM judgment. That lives in `/giovanni:consistency-check` (8 semantic checks, executed by the consistency-checker agent) with `/giovanni:consistency-review` as the per-finding triage workflow.

**Shadow mode (mandatory on adoption).** A new semantic check ships in shadow: every run is reviewed manually via `/giovanni:consistency-review`, findings are scored (accept / reject / defer / false-positive), and precision accumulates in `memory/audits/consistency/_state.md`. During shadow, findings are recorded only — never surfaced in session-start hooks or digests. Typical shadow window: 4 weeks from adoption (`shadow_mode_end_date` in `_state.md`).

**Promotion criteria.** After the shadow window ends, a check graduates to surfaced status only if **both** gates pass:

- rolling precision ≥ `promotion_gate_precision_min` (default **0.70**), and
- at least `promotion_gate_min_reviewed_runs` reviewed runs (default **3**).

Promotion is a governance decision by the principal — the agent proposes the integration (e.g. session-start surfacing of unreviewed high-severity findings), never auto-implements it. A check that misses the precision gate gets tightened or killed, not promoted.

---

## Branch policy — land the work {#branch-policy}

Pick one of two shapes and adopt all of it:

**Direct to main.** Every run commits and pushes to the main branch. Simple, and nothing can strand. Requires a local gate, because there is no pull-request check to lean on — `scripts/install-hooks.sh` installs pre-commit (lint) and pre-push (lint + fixture self-test).

**Branch and merge.** Runs work on branches. Then *some run has to own the merge step* — name which one, in the route table, with the same rigour as any other stop point.

The failure this exists to prevent, observed in the wild: an apparatus wrote, linted and pushed into a working branch for three days straight — 34 commits — while the main branch sat frozen. Every workflow reported success, because every workflow's contract ended at "pushed". The merge had happened once, manually, long before, and nobody noticed it was a one-off rather than a step.

Note the shape of it: nothing failed. No hook fired, no lint finding, no error. **A pipeline whose last step is "push to a branch" will happily run forever without the work ever landing.** The fix is not another reminder hook — it is to make the landing step part of a run's definition of done, or to not need one.

`check-unmerged-claude-branches.sh` warns about leftover `claude/*` branches. That is a smoke detector, not the policy — it tells you branches exist, not that the work they carry was supposed to land last Tuesday.

---

## Anti-patterns (the never-do list)

**Never:**

1. **Edit `knowledge/INDEX.md` or `memory/MAP.md` by hand.** They are auto-generated. Hand-edits get overwritten on the next regen. Want to change format? Edit the regen script.

2. **Delete superseded constitution sections.** Always preserve the old section as a `(SUPERSEDED → §<new-anchor>)` stub with a pointer. Future readers need the trail.

3. **Use strikethrough as soft-delete in L1.** Persistent strikethrough = drift signal. Archive in same commit or unstrike.

4. **Combine memory updates and architectural changes in one commit.** Conventional commits + one logical decision per commit. A decision-record commit doesn't bundle in a memory shard graduation.

5. **Add a knowledge doc without re-running the INDEX regen.** The hook should fire automatically, but if you edit via a non-hook-aware tool, manually run `bash scripts/build-knowledge-index.sh`.

6. **Bypass the pre-commit lint without an override flag.** If lint fails, fix the finding. If the finding is wrong, fix the rule. `--no-verify` should be the exception, not the habit.

7. **Add a section without anchor ID.** No anchor = unlinkable.

8. **Skip the classification step** when adding content to memory. Memory authoring rules are binding for a reason — they prevent the four-week decay pattern.

9. **Write to an external / shared system without explicit per-action confirmation.** Reads are free; writes (create / update / delete / post / send / publish) are gated. A generic task instruction is not publish authorization — draft locally, then ask for the specific write. The one exception is a procedure's [listed set](#listed-set). See [External write gate](#external-write-gate).

10. **Rename or move a deliverable to encode its status.** Status lives in `deliverables/_registry.yaml` metadata, never in the path — renames break every inbound pointer. See [Deliverables lifecycle registry](#deliverables-registry).

---

## How to fork governance for a new domain

1. **Copy** `templates/governance.config.template.yaml` to `docs/governance.config.yaml`.
2. **Edit** the values for your domain:
   - `constitution_file`: rename if your domain uses a different name (e.g. `lattice_principles.md`)
   - `l1_limit`: match your context-window economics
   - `resolved_shard_retirement_days`: match your business cadence
   - `domain_leak_denylist`: populate with proper nouns from the prior domain (company / project codenames, stakeholder full names, region codes, partner brands)
3. **Run** `bash <plugin>/scripts/install-hooks.sh` to install the git pre-commit and pre-push gates (the Claude Code hooks need no wiring — they ship in the plugin's `hooks/hooks.json`).
4. **Check** `.claude/settings.json` (written by `/giovanni:init`): the `permissions.ask` globs and `autoMemoryEnabled: false` are the permission half of the write gate; no `hooks` block.
5. **Generate** initial INDEX + MAP:
   ```bash
   bash scripts/build-knowledge-index.sh
   bash scripts/build-memory-map.sh
   ```
6. **Verify** lint clean:
   ```bash
   bash scripts/lint.sh
   ```
7. **Fill** the constitution from `knowledge/constitution.template.md`.

---

## Cross-architect coordination

- **Memory templates + L1/L2/L3 schema** → `memory-architect` (already done).
- **Stakeholder profile schema** → `stakeholder-architect`. Governance enforces file placement (`memory/stakeholders/<slug>.md`) but not the field schema.
- **Daily digest mechanics** → `digest-architect`. Governance provides `digest_state.md` placement convention; content schema belongs to digest-architect.
- **Adversarial review workflow** → `adversarial-architect`.

When forking Giovanni for a new domain, memory + governance + at least `stakeholder-architect` should be deployed together. Without all three, the memory layer is incomplete (no profile schema), the canonical layer has no audit cadence, and the discipline fails.
