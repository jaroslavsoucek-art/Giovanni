# Invariants — the contract the repo declares about itself

An invariant is something this repo asserts is always true: a file that must exist, a field that must be filled, a cadence that must not lapse, a channel that must never be written to. They are scattered across `CLAUDE.md`, `docs/governance.md`, the workflows and the hooks. This file is the register that lists them in one place, together with **what enforces each one** — and, just as importantly, which ones nothing enforces.

## Precedence — this file is the contract, code is its implementation

When an implementation and this register disagree, **the implementation is the bug**. Fixing it by editing the register to match the code is how a governance layer quietly becomes a description of whatever the code happens to do.

Changing what an invariant *requires* happens here first, in its own commit, then in code.

Three consequences:

- **An invariant nothing implements is listed as unimplemented**, not assumed covered. Half the value of this file is the honest bottom section.
- **Retired invariants keep their row and a one-line reason.** Identifiers are never reused — a retired id in an old commit message must still resolve to the thing it meant.
- **Waive explicitly or fix.** A knowingly-accepted violation gets a `waived:` note with a reason; silence is not a waiver.

## Identifiers

Invariants are keyed by their **check id** (`l1-size`, `domain-leak`, …), not by a minted number. The check id is already the stable name: it is what `lint.py --check` takes, what the finding prints, and what you grep for. A parallel `INV-nnn` numbering would be a second identifier to keep in sync with the first, and the sync is the part that rots.

Unenforced invariants get an id in the same shape, so promoting one to code is a rename of nothing.

---

## Enforced by lint

`scripts/lint.sh` (bash section — things that need the filesystem or git) and `scripts/lint.py` + `scripts/lint_rules/` (everything else). Run both with `bash scripts/lint.sh`.

| Check id | Invariant | Severity | Where |
|---|---|---|---|
| `index-stale` | `knowledge/INDEX.md` matches what the generator would produce now | high | lint.sh |
| `map-stale` | `memory/MAP.md` matches what the generator would produce now | high | lint.sh |
| `registry-stale` | `deliverables/REGISTRY.md` is fresh against `_registry.yaml` | high | lint.sh |
| `hook-syntax` | every `hooks/*.sh` parses (`bash -n`) | critical | lint.sh |
| `script-syntax` | every `scripts/*.sh` and `scripts/git-hooks/*` parses | critical | lint.sh |
| `adversarial-verdict-format` | review output carries a verdict in the declared shape | medium | lint.py |
| `constitution-anchors` | every H2/H3 in the constitution has a stable `{#anchor}` | medium | lint.py |
| `decision-trigger-conditions` | every decision record has non-empty `trigger_conditions` | high | lint.py |
| `deliverables-registry` | every `deliverables/` item has a lifecycle entry | medium | lint.py |
| `deliverables-consumer` | a draft dated on or after `send_queue_from` names its `consumer` and `ship_by`, or says that it is a working paper and why | high / medium (a note while the date is not set) | lint.py |
| `digest-state-freshness` | `memory/digest_state.md` is not stale beyond threshold | note (reports, does not gate) | lint.py |
| `domain-leak` | no prior-domain proper nouns in the project's `memory/`, `knowledge/`, `.claude/` | high | lint.py |
| `hooks-portable-date` | hooks use no single-platform commands | high | lint.py |
| `l1-size` | L1 operational memory within its line budget | high / critical | lint.py |
| `l1-strikethrough-ratio` | strikethrough in L1 below threshold (soft-delete creep) | medium | lint.py |
| `slash-command-registry` | commands referenced in docs exist, and vice versa | medium | lint.py |
| `stakeholder-frontmatter` | stakeholder profiles carry the required fields | medium | lint.py |
| `stakeholder-slug-exists` | every referenced stakeholder slug resolves to a profile | medium | lint.py |
| `topic-shard-frontmatter` | topic shards carry the required frontmatter | medium | lint.py |
| `workflow-route-table` | route table ↔ `skills/*/procedure.md` + `skills/`, both directions | medium | lint.py |
| `l1-byte-size` | L1 within its byte budget (the cap line count is blind to) | high | lint.py |
| `digest-state-size` | `digest_state.md` is a state file, not a journal: 32 KB for the file, 4 KB for one entry | medium | lint.py |
| `control-file-size` | the files read whole stay within a byte budget: `CLAUDE.md` with its imports 40,000 B, `memory/audit_state.md` 8 KB | high | lint.py |
| `topic-shard-stale` | an active shard must not freeze — refresh or retire | medium | lint.py |
| `resolved-shard-status` | `_resolved/` holds only resolved shards; resolved shards get filed | medium | lint.py |
| `agent-roster-match` | agent files ↔ roster rows ↔ declared model | medium | lint.py |
| `mcp-uuid-pin` | no install-specific MCP server ids in the plugin's agents / skills / hooks or the project's `.claude/` | high | lint.py |
| `silence-counter-verified` | a "N days of silence" claim in L1 / an active shard carries a fresh `[verified YYYY-MM-DD]` stamp, or is written as a past fact without a counter | high / medium | lint.py |
| `rules-register-pointers` | every `docs/invariants.md#<id>` pointer in `CLAUDE.md` / `templates/CLAUDE.template.md` resolves to a Behavioral rules entry | medium | lint.py |
| `inbox-health` | the inbox file is valid (required fields, dates, no closed items, unique keys) and holds ≤ `inbox.max_open` open items | medium / high (a note for too many items) | lint.py |
| `pii-scan` | nothing learned from chat history carries an identifier; the history workspace is never tracked | critical / high | lint.py |
| `decision-propagation` | a decision record with `supersedes:` / `amends:` has a `## Propagation` section with a published-pages line | high | lint.py |
| `readme-surface` | the plugin README names every skill and agent; a project README names every run file and skill of its own | medium | lint.py |
| `digest-items-ledger` | `memory/digest_items.yaml` is valid, and no digest drift ack is kept as a line in `digest_state.md` | high / medium | lint.py |

## Enforced by hook

Hooks warn or gate in the moment. They are **additive** to lint, never a substitute: a hook only fires if the session is running and the plugin is enabled, and a plugin is something a user can disable. Lint stays the check of record.

| Hook | Invariant | Kind |
|---|---|---|
| `post-knowledge-edit.sh` | `knowledge/INDEX.md` never drifts from `knowledge/` | regenerates |
| `post-memory-edit.sh` | `memory/MAP.md` never drifts from `memory/` | regenerates |
| `post-constitution-edit-check.sh` | constitution amendments follow the supersede + changelog convention | reminds |
| `session-start-audit-check.sh` | audit cadence, L1 size, strikethrough creep, consistency-check cadence + pending triage | warns |
| `session-start-digest.sh` | digest cadence, expired drift acks; records the plugin root for the git gates and reinstalls an outdated Giovanni pre-commit hook after a plugin update | warns |
| `check-decision-records.sh` | no commit with an empty `trigger_conditions` | blocks |
| `git-own-changes-guard.sh` | a session stages, commits and pushes only its own work: no `git add -A`, no `git commit -a`, the main branch moves only to an exact commit | blocks |
| `check-unmerged-claude-branches.sh` | no forgotten unmerged `claude/*` branches | warns |
| `block-external-writes.sh` | external writes gated per action; demoted channels denied | gates |
| `stop-ephemeral-commit-guard.sh` | no unsaved work at the end of an ephemeral session | warns |
| `pre-edit-confirm.sh` | `autonomy.confirm_paths` are edited only with the principal's OK (ask), never in a headless run (deny) | gates |
| `stop-autocommit.sh` | `autonomy.auto_commit_paths` are committed at every Stop; a lint finding is reported and does not stop it, a leak check does; confirm paths never — they become inbox items | commits |
| `session-start-inbox.sh` | the inbox is refreshed (refreshers, lint→inbox, scheduler and backup health, expiry) and shown first | shows |
| `stop-session-record.sh` | the session's generalised shape (no prompt text) is recorded for the learning loop | records |
| `prompt-correction.sh` | a correction is classified (skill-fix / rule / one-off) and logged before work continues | reminds |

Every hook is shell form — `bash "${CLAUDE_PLUGIN_ROOT}/hooks/<file>.sh"` — and sources `hooks/lib/env.sh` first (interpreter + UTF-8 per platform). Shell code reads a setting of the project with `giovanni_config` from that file, never from the environment by itself: a script that did ignored the config, and a renamed folder left its map stale with a clean lint (`test-config.py` holds it). CI asserts the form and runs `scripts/platform-smoke.sh` on Linux and Windows.

## Enforced by cadence (a human runs it)

| Id | Invariant | Cadence | Trigger |
|---|---|---|---|
| `watch-scan` | every watch-list item is checked at its source; one that needs somebody to act is escalated once, with addressee, date and text | 7 d | due date in L1 § System hygiene, no hook |
| `audit-light` | L1 reconciled against reality (dates, statuses) | 14 d | hook warns |
| `trajectory-cap` | a stakeholder profile keeps its 10 newest trajectory entries; older ones live verbatim in `stakeholders/_history/<slug>.md` | 14 d | light audit, second step |
| `send-queue` | a draft whose `ship_by` has come, or that never said who it is for and when it goes, gets a verdict: send, kill or re-date | 14 d | light audit, third step |
| `audit-full` | section-by-section L1 review, shard graduation, archival | 35 d | hook warns |
| `shard-retirement` | resolved shards move to `topics/_resolved/` | 60 d | full audit |
| `consistency-check` | 8 semantic drift checks the linter cannot reach, incl. knowledge↔knowledge and outbound published pages | weekly | `/giovanni:consistency-check` |
| `re-grounding` | every FACT promoted to canon or shipped in a deliverable has a primary anchor verified this cycle | at the two gates | constitution amendment · deliverable ship |

---

## Declared but unenforced

These are real rules — stated in `CLAUDE.md` or `docs/governance.md`, binding on the agent — that **no code checks**. Listing them is the point: an unenforced rule is one bad session away from being a former rule, and the register is where that risk is visible instead of implied.

| Id | Invariant | Why unenforced | Path to enforcement |
|---|---|---|---|
| `shard-first-write` | updates to a sharded topic go in the shard, not L1 | requires judgement about topic identity | none planned — audit-time review |
| `no-strikethrough-soft-delete` | resolved items are archived in the same commit, not struck through | ratio check catches accumulation, not the individual act | partial: `l1-strikethrough-ratio` |
| `read-doctrine` | synthetic outputs are not inputs; claims carry their original anchor | needs to read meaning, not shape | `consistency-checker` agent, partially |
| `browser-read-only` | UI fallback never types into a composer | the harness cannot distinguish a search box from a composer | none possible — stated in the workflow, held by the agent |
| `subagent-transcript-ban` | never read a subagent's raw transcript | no hook sees the read | none planned |
| `external-write-per-action` | the confirmation names the destination and the action; a procedure with a fixed write set may ask once, over the whole list (`docs/governance.md#listed-set`); a republish also names who can see the page now (`docs/governance.md#republish-audience`) | the gate can force a prompt, not judge the answer | partial: `block-external-writes.sh` |
| `other-seats-artifact` | nothing is written to a log or a plan another seat owns, not even on items assigned to the principal | the gate sees a tool and an item, not whose artifact it is | partial: `block-external-writes.sh` asks on every write, but one yes to "clean up my tasks" covers it |
| `escalate-once` | an escalation names its addressee, its date and the finished text; when the same item comes up again, the principal picks a move instead (`docs/governance.md#watch-scan`) | knowing that it is the same item as last time means reading both | partial: an item with no move is carried as `STUCK` into the light audit. The form of the line could be linted |
| `thread-supersession` | a cited thread message comes with the thread's last message and a supersedes verdict | needs to read meaning | partial: puller contract emits `→ tail:` on every thread bullet |
| `asymmetric-test` | ranked output is checked for corrections that only ever raise urgency | judgement about direction of a correction | partial: digest renders `⚠ asymmetry: N↑ / 0↓` |
| `said-not-decided` | a sentence said in a meeting changes canon only through the owner of the decision, and a quote is checked against the transcript before it is rendered (`docs/digest.md#transcripts`) | needs to know who owns what, and to read the text | partial: the puller types a finding `DECISION` only when an owner said it; the flag offers `verify` |
| `target-not-state` | a claim about today's state carries a primary anchor, or is labelled as a target | needs to read meaning | partial: `deliverable-reviewer` check 0 and `adversarial-reviewer` Pass 1 block a draft on it, when they are run |
| `verified-means-fixed` | a "verified" date moves only in the commit that fixes what the check found, or with a written reason why nothing changed | needs a register of verified claims, and not every project keeps one | a project with a register can lint it: blame the date, then look at what that commit changed |
| `verify-before-estimate` | a claim about the organisation with no anchor in the repo is looked up in its own sources before it becomes an estimate or a question | no hook sees a lookup that did not happen | none planned |
| `source-tail-first` | the tail of every source of an ask is read before a verdict or a draft | no hook sees what was not read | partial: the item ledger keeps each ask's `src`; the digest response sub-flow names the step |
| `people-data-outside-repo` | raw research data and performance figures about named people never enter the repo; findings come in without identities | a path outside the repo cannot be linted, and a name next to a quote takes reading | partial: `pii-scan` covers what is learned from chat history |
| `question-with-options` | uncertainty about what the principal means becomes a question with 2–4 named options | "am I unsure" cannot be measured | none possible |
| `done-criteria` | non-trivial ad-hoc work starts with criteria and ends with a verdict per criterion | a conversation cannot be linted | none possible |
| `decision-propagation` (completeness) | the Propagation list names *every* copy of the old state, and ticked lines were really patched | judgement | lint holds the section and the published line; the consistency check measures completeness afterwards |
| `scheduled-run-seam` | a run on a clock ends at the write; verdicts and follow-up work happen in a new session | a headless run ends by construction, a desktop scheduled task does not | none here — the source guards it with a prompt-submit hook bound to one app's transcript format |

---

## Behavioral rules — why each one-line rule exists {#behavioral-rules}

`CLAUDE.md` is loaded into every turn, so every byte in it is paid for again on every message. The reason behind a rule is read only when somebody questions the rule. So the two live apart. `CLAUDE.md` holds the rule, one line, with a pointer here. This section holds why the rule exists, what happened when it did not, and what enforces it.

Rules whose full reasoning already lives in another doc (`docs/governance.md` for the write gate, role boundaries and classification) point there directly and are not duplicated here. Lint-enforced rules keep their story in the rule's docstring.

### `rules-register`

- **Rule:** each rule in `CLAUDE.md` is one line plus a pointer. A new rule is one line there and one entry here, in the same commit. `CLAUDE.md` stays under ~200 lines and under its byte cap.
- **Why:** in the source implementation the operating file had grown to 402 lines and 41 KB, most of it incident narrative appended after each failure. Moving the narrative into a register cut it to 155 lines and 22 KB, and no rule was dropped. Later it was back at 34 KB in 172 lines: the line target held, and the lines had grown. The opposite failure is a rule with no reason attached: the first person who finds it inconvenient relaxes it. The register keeps the reason without making every turn pay for it.
- **Enforced by:** lint `rules-register-pointers` (no dangling pointer) and `control-file-size` (bytes, imports included).

### `other-seats-artifact`

- **Rule:** never write to an artifact another seat owns: a risk log, a delivery plan, a decision log. No due date, status, assignee, comment or closing, not even on an item assigned to the principal, and not even inside a cleanup the principal approved. Read it freely. Prepare the change as text for the owner: what to change and why.
- **Why:** in the source the principal approved a cleanup of their own tasks. Two of the items were risks in the project manager's log that happened to be assigned to the principal, and the agent moved their dates with the rest. The yes had been given to the cleanup as a whole, so the write gate stopped nothing. The owner of a log reads its dates as their own. When somebody else moves them, the log stops being a source for anyone.
- **Enforced by:** nothing beyond the write gate, which asks about a tool and an item and cannot say whose log it is.

### `thread-supersession`

- **Rule:** citing message N of a thread? Name the thread's last message too (author + time) and say whether it supersedes N. The newest relevant statement wins.
- **Why:** in the source, a position was cited as current a week after its own author had retracted it in the same thread. Both messages were in one tool result, and the later one had been quoted correctly twenty minutes earlier. Memory was not the failure, because the whole thread was in context. It was motivated retrieval: the item was already ranked high, the thread was searched for support for the rank rather than for its current state, and reading stopped at the most useful sentence.
- **Enforced by:** puller contract (`→ tail: <author> <ts>` on every thread bullet, `agents/source-puller.md`) and digest Step 5. No lint: it needs to read meaning.

### `asymmetric-test`

- **Rule:** before any ranked output, check whether any correction this cycle lowered an item's stakes. If every correction raised urgency, say so.
- **Why:** both errors from the same morning in the source (a rotted silence counter, see `silence-counter-verified`, and the retracted position above) raised urgency. Neither lowered it. Random retrieval noise points both ways. A system whose job is ranking priorities pulls toward overstating stakes, because stakes are what justify a rank.
- **Enforced by:** digest Step 8.6 renders `⚠ asymmetry: <N>↑ / 0↓`. The same flag three runs in a row means the bias belongs to the render step and needs a structural fix, not another reminder.

### `subagent-transcript-ban`

- **Rule:** never read a subagent's raw transcript. Consume its result from the final notification only.
- **Why:** a task's output file is not a log. It is the full raw transcript, and reading it pours every raw tool result back into the main thread. That destroys the one reason the agent ran in isolation.
- **Enforced by:** nothing. No hook sees the read.

### `agent-lane-discipline`

- **Rule:** while an agent runs, work a different lane. Do not redo its source on the main thread. An agent that keeps overrunning gets a cap in its own definition.
- **Why:** redoing the source gives two versions of one fact and throws away the isolation. A main-thread workaround for a slow agent hides the problem the cap would fix, and it comes back next run.
- **Enforced by:** nothing.

### `shared-backend-serialise`

- **Rule:** parallelise across backends, serialise within one. Verify that a response answers the request before trusting it.
- **Why:** concurrent agents on one connector gateway cross-wired their responses. One received another product's data for its own query, and nothing in the payload said "wrong". The full story is in `skills/digest/procedure.md` § 4d.
- **Enforced by:** puller hard rule (verify the response answers the request).

### `branch-landing`

- **Rule:** if the fork adopts branches, it adopts the step that lands them too.
- **Why:** an apparatus can lint, commit and push into a branch for days while the main branch stays frozen, and every workflow will report success.
- **Enforced by:** hook `check-unmerged-claude-branches.sh` (warns).

### `stage-own-changes`

- **Rule:** a commit stages only what this session changed: files by name, never `git add -A` or `.`. In a file another session also edited, only this session's hunks go into the index, and the working copy is left alone. Read `git diff --cached` before committing and check it carries nobody else's entries. A push to the branch everybody shares names an exact commit, `git push origin <sha>:<branch>`, never the branch or `HEAD`. Before it, `git log origin/<branch>..<sha>`; if a commit there is not this session's, stop and tell the principal.
- **Why:** in the source, two sessions shared one working tree. One of them committed the whole deliverables registry, which by then also held the other session's new entry, without that session's file. The committed registry pointed at a file that existed nowhere in history. The pre-push lint stopped the push and a second commit repaired it; without that gate a broken registry would have landed on the main branch. It recurs, because a shared file is where two sessions meet, and the registry changes in nearly every commit that ships a deliverable. A scheduled run plus an interactive session is already two sessions. A month later, with this rule in the operating file, a commit took what a parallel session had staged, because the index is shared too. Two days after that, `git push origin main` carried a commit another session had just added, and the same day it happened the other way round. That is when the hook was written.
- **Enforced by:** partly. The pre-commit lint gate runs on HEAD + staged, which is the tree the commit creates, so a registry entry whose file is not in the commit fails `deliverables-registry` before the commit exists. (The source needed a separate blocking check for this, because its pre-commit only regenerated indexes and left linting to pre-push.) Own hunks in every other shared file are judgment; no hook can tell whose line it is. `hooks/git-own-changes-guard.sh` stops the commands that take everything: `git add -A` / `.`, `git commit -a`, and a push that moves the main branch to anything but an exact commit. It cannot tell whose commit lies in the range, because every session commits under the same name, and it does not see what a plain `git commit` finds in the index. Those two looks stay with the session. `scripts/test-git-own-changes-guard.py` holds the forms and their decisions. Off with `own_changes_guard: false`.
- **Not covered, on purpose:** the autonomy layer's automatic backup (`hooks/lib/autonomy.py`) commits every changed file under `autonomy.auto_commit_paths`, whichever session changed it. That is what a backup of working state is for. It is also one more reason canon lives under `confirm_paths`: a path where a half-finished edit from another session must not be committed does not belong in the automatic list.

### `question-with-options`

- **Rule:** when it is unclear what the principal means, ask, and offer 2–4 concrete readings with a recommendation. Does not apply to routine judgment calls: make those and state the assumption. A blocking question (nothing is delivered until it is answered) is reserved for cases where proceeding under any assumption would be unsafe or would throw the work away.
- **Why:** "no context → ask, don't guess" was already a rule. What it lacked is the options. An open question ("what do you mean?") hands the work back to the principal and costs a round. A question with named options and a recommendation is answered in one word. The boundary matters as much as the rule: without it, asking becomes an alibi for not deciding. Ask where different readings lead to materially different work, not where an obvious default exists.
- **Scope:** conversation. The format of digest asks does not change: there, one proposed answer per ask, not a matrix. The source's principal decided that explicitly, against a variant that would have turned every ask into two or three options (a longer digest, fewer take-it-or-leave-it answers).
- **Enforced by:** nothing. The trigger is "I am unsure", and a fixture could only test the form.

### `done-criteria`

- **Rule:** non-trivial ad-hoc work outside the route table (a tooling change, a deliverable with no template, an analysis written to a file) starts with 2–5 criteria for done, written in chat, each checkable by something observable: a file at a path, lint and fixtures green, `file:line`, a command's output. Then the work starts; no waiting for an OK, the principal may correct the criteria. It ends with a verdict per criterion (`met` / `not met` / `not verified`) with the evidence. A criterion that turns out wrong mid-way is named and a change proposed. **The bar is never lowered quietly so that the work passes.** No checklist file: criteria and verdict live in chat, and in the commit message when they carry a decision.
- **Why:** runs in the route table have a stop point and a check written into their procedure. Ad-hoc work had neither. It ended when it felt finished, and review arrived only after the output existed, measuring it against the repo and not against what was asked. The source added this after comparing its own apparatus with a published harness prompt: of that prompt's seven layers it already covered six more strictly, and the one gap was completion criteria stated before the start.
- **Does not apply to:** runs from the route table, answers in chat, trivial edits (one file, obvious target). If different readings of the request lead to materially different criteria, that is uncertainty: `question-with-options`, not criteria written blind.
- **Enforced by:** nothing.

### `target-not-state`

- **Rule:** a decision record, a proposal, a topic shard, a digest line and a field in an API describe a target or a navigation state. None of them is today's reality. A claim about the current state (how the code behaves, who sends what, what an event is called, where a ticket stands) carries a primary anchor: code at `path:line` on the main branch, the live tail of the thread read through its parent message, or the live tracker record. Without one it is labelled as what it is: `[target: decision <date>]` or `[DERIVED: <path>]`.
- **Why:** an amendment to the read doctrine, added in the source after four one-off corrections with the same cause in two days. A data source was inferred from the name of a data-transfer object. A sender identity was taken from a decision record that said who *should* send. An event name was quoted from a taxonomy proposal that was never built. A ticket's state was read from a shard, and from a thread opened through a reply instead of its parent, which hid the later messages. Each time the repo was read as evidence of the world. The repo is navigation: it says where to look.
- **Enforced by:** the two reviewers, when they are run: an unanchored claim about today blocks the draft (`agents/deliverable-reviewer.md` check 0, `agents/adversarial-reviewer.md` Pass 1). Nothing outside a review.

### `verified-means-fixed`

- **Rule:** when a check finds a false claim, the correction goes into the document that makes the claim, in the same commit as the new "verified" date. A check that found nothing says so next to the date. A list of corrections kept anywhere else is a to-do, and is called that.
- **Why:** in the source a re-verification of two sections of the constitution found four of five claims false. The corrections were written into the register of verifications and nowhere else. For 91 days the register said "verified" while the constitution said the false thing, and one patch in that time brought invented names back. A lint watched the age of the last check all along and was satisfied. It measured whether somebody had looked, not whether the result had arrived.
- **Enforced by:** nothing here. The source now has a lint for it: it blames the line with the date, finds the commit, and checks that the same commit changed the document. That takes a register of verified claims. A project that keeps one can add the lint to its own `scripts/lint_rules/`.

### `verify-before-estimate`

- **Rule:** a claim about how the organisation or its product works, with no anchor in the repo, goes first to the source that would know: the help centre, the internal knowledge base, the dated changelog, the developer docs, a public register. Only then does it become `[ESTIMATE]` or a question to a person. Text that carries no date of its own is cited by the date its index was built, `[FACT: <source>, index built <date>, <path>]`, and never called current; only an entry that shows its own date may be quoted with it. A page behind a sign-in you do not have is handed over as a link. You do not summarise it from a search snippet.
- **Why:** in the source the first three queries to the company's own knowledge bases found what five months of digests had not: who already owned a piece of the launch, and a gap in the product that another team had already written down. The digest hears what people say in channels it follows. It does not hear what a team wrote into its own documentation.
- **Enforced by:** nothing.

### `people-data-outside-repo`

- **Rule:** two kinds of data about people stay outside git, outside every mirror of it and outside `deliverables/`.
  - **What people told you in research:** recordings, transcripts, notes, the study file with their names. The repo gets a pointer to the folder and the findings without identities: a segment, or "respondent 3". Never a name and a quote together.
  - **How named people perform:** nothing comes in. No figure about a named person in memory, a deliverable, a commit message, a brief, a chat channel or the tracker. The measurement itself does not rank people and has no single score; each person is compared with their own past. Whoever leads them knows about it before anybody uses it.

  The folder is named in `CLAUDE.local.md`, which is gitignored.
- **Why:** git keeps what it was given. A file deleted tomorrow stays in the history, and the history goes along when the repo is cloned, moved or shared. Without a rule the default wins: in the source fifteen profiles of named colleagues stood in the repo with no classification until an audit found them. Interview transcripts were next: by default the first analysis would have gone into `deliverables/`, which is both tracked and mirrored.
- **Does not apply to:** stakeholder profiles. They are in the repo by design and carry their own rules (`memory/stakeholders/README.md`).
- **Enforced by:** nothing. `/giovanni:init` puts `CLAUDE.local.md` into `.gitignore`; a folder outside the repo cannot be linted.

### `source-tail-first`

- **Rule:** before proposing a verdict on an open item, and before drafting anything on an ask, read the tail of **every** source of that item from the day it was raised: the thread including replies, the tracker task's comments and attachments, the published page's version. If it has already been sent or answered, the item gets `sent` / closed with the anchor, and no draft is written. "Not sent" and "no reply" are written only with the thread's tail (author and time).
- **Why:** three separate incidents in the source in two weeks. The first pass through a queue of outbound drafts found four that had been sent long before; neither the registry nor L1 knew. A debt to a sponsor was stamped "verified, not sent" after reading a channel listing, which does not return thread replies; the update had gone out as a thread reply six weeks earlier. And a reply was drafted to a question the principal had answered the day before in the tracker, where the digest does not see their actions reliably. The common cause: the system knows its own drafts and not what the principal did outside the chat channel.
- **Enforced by:** partly. The item ledger keeps each ask's `src`, and the digest's response sub-flow names the step. Whether the sources were read, no hook can see.

## Retired

| Id | Retired | Reason |
|---|---|---|
| `branch-out-no-recommendation` | 0.3.0 (2026-12-10) | Lint rule of the removed predictive layer (branch-out artifacts stayed generative, no recommended move). |
| `no-percentages-in-predictions` | 0.3.0 (2026-12-10) | Lint rule of the removed predictive layer (three likelihood tiers, never numeric probabilities). |
| `shadow-expired-pending` | 0.3.0 (2026-12-10) | Lint rule of the removed predictive layer (no shadow hypothesis pending past its horizon). |
| `shadow-review` | 0.3.0 (2026-12-10) | 90-day cadence of the removed predictive layer (adversarial lookback over shadow hypotheses). |
| `calibration-report` | 0.3.0 (2026-12-10) | Monthly cadence of the removed predictive layer (per-actor calibration report). |

All five went with one decision: the predictive layer was removed after the source implementation ran it for six months and it decided nothing in the principal's domain. A row stays here forever and its id is never reused.
