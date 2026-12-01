# Source port log

Giovanni is distilled from a live implementation (`scripts/source-path.sh`). The source keeps learning — mostly from incidents — and the generic half of each lesson belongs here. This file records **where each port started and stopped**, so the next one is a `git log` range instead of an archaeology project.

One row per port. `Source at` is the source HEAD the port was taken against; that is the lower bound of the next window.

| Port date | Source at | Window ported | Giovanni commits | Notes |
|---|---|---|---|---|
| 2026-09-11 | `e270f19` | source `2026-06-22` → `e270f19` (58 apparatus commits, ~24 portable) | `bca721e` → `f724e5c` | First port after the framework ran three months behind a frozen snapshot. Also replaced the snapshot with live read-only access, which is what made the gap visible. |
| 2026-10-16 | `ba21b61` | source `e270f19` → `ba21b61` (160 apparatus commits; ~20 of them a hosted dashboard, out of scope) | see `git log --grep 'source-port 2026-10-16'` | **Partial.** Ported: six defects the framework still carried (digest window gap, cwd-relative hook paths, swallowed lint exit code, `set -u` in the env loader, index regen bypassed by non-editor edits, shadow-review date never written) + read doctrine for working state + rules register + lane honesty. The rest of the window was evaluated and is listed below under *Open*. The next port takes the *Open* list first, then `ba21b61..HEAD`. |
| 2026-12-01 | `da589a3` | source `ba21b61` → `da589a3` (88 apparatus commits; three audits of the apparatus itself fall in this window) | see `git log --grep 'source-port 2026-12-01'` | **Partial — defects only.** Ported: holes in the external write gate + a decision test for it (`f07aebe`), generated indexes without a timestamp and commit in the header (`1bb3c1e`, header only), the stage-own-changes rule (`e83e97d`; the blocking check was already covered here by the pre-commit lint on HEAD + staged), and six fixes from the source's audit of its own agents and scripts (`e8ff491`). Everything else in the window is evaluated and sorted below. The source **removed its predictive layer** in this window — see *Decision pending*. The next port takes *Open* first, then `da589a3..HEAD`. |

## Open — evaluated, portable, not yet ported

From the 2026-10-16 window. Each row names the source commit to read before porting. Delete a row in the commit that ports it.

| Item | Source | Note |
|---|---|---|
| Calibration integrity: a source that was blind during a hypothesis window cannot turn its silence into "did not happen" (void, condition not met). The source also reversed "matched with caveat counts as matched". | `64a35b6`, `fe86db2` | The caveat reversal contradicts `prediction-runtime.md` today. Read the source decision before porting it: a policy flip made on one principal's calibration data may be taste, not mechanism. |
| Shadow generation cadence as a knob (monthly once daily volume stopped earning; lookback stays per run) | `2beaed8` | Port as a knob with the criterion for turning it, not as a new default. A new fork needs volume to calibrate at all. |
| Adversarial review pass 5: leakage + hidden ask, for drafts that have a recipient. Reviewers also check reality: a claim about today's state with no anchor from the last 7 days, and an unverified premise behind a commitment, are Critical | `14e7939`, `9c6857c` | |
| Stakeholder trajectory cap (10 entries; overflow moves verbatim to `_history/`) | `ff2d498` | Profiles are append-only today with no cap. |
| Rules for an unattended scheduled run (allow-list of reads + named memory paths; commit, push and external writes stay gated). **A scheduled run ends at the write**: rendering and verdicts belong to a new session, and a prompt-submit guard refuses a typed prompt in the routine's own session | `1977c1b`, seam `ffbdadf` (item 6) + guard `878647e` | On the first day after the seam was decided, 60 % of the routine session's cost was work done after it. Relevant to `scripts/schedule.py` here. |
| Asks **and drifts** carry state across runs in a ledger only a script writes (open · emit · verdict). "Seen" means the principal answered that run, not "it was in the render"; a verdict is demanded after three sightings, not three runs | `2671e54` (supersedes `b27d728`), writer defects + replay tests `517a21e` | The first version aged asks by runs: items the principal never saw were carried as seen, and one ask was escalated after two sightings. Port the ledger, not the `## Open asks` section it replaced. |
| Plan-compression drift: start slipped later and further than the end, a gate passed its start date, a dependency is late | `656bf69` | Tracker-specific script in the source; the heuristic is generic. |
| One informed confirmation over an enumerated write set (narrow amendment of the per-action gate), duplicate check before a write that cannot be deleted, and never writing to an artifact another role owns, even when it is assigned to the principal | `518fa01`, `d020b4a` | |
| README ↔ operating surface lint (every workflow, command and skill named in the README) | `b4c532d` | |
| Uncertainty = a question with 2–4 named options and a recommendation; non-trivial ad-hoc work starts with done criteria | `41d2f89`, `a1eeac3` | Two one-line rules + register entries. |
| Context hygiene: MAP lists the N newest briefs + a count; a per-note byte cap inside the digest state; draft deliverables older than 30 d become superseded at light audit (manual, not lint); prompt audit after a model change | `cb2c87d`, `13e042b`, `882a248`, `e2453c8` | |
| Verification routing: before an estimate, query the authoritative knowledge base; content without its own date is cited by index date, never as "current" | `5cfb307` | Mechanism only; the wiring is domain. |
| Interview and respondent data lives outside the repo and its mirrors; only de-identified insights enter | `ba0d219` | |
| A reversed decision lists every projection of the old state (grep of knowledge and deliverables, the published-pages row mandatory, a newly banned term goes to the decided-terms registry), with a lint | `022845e`, `9a5bfae` | Three consistency runs in a row had the same root: the reversal reached the decision record and the first document, never the sibling copies. |
| Read doctrine amendment — **target is not state**: a decision, a proposal, a topic shard or a field in an API is not today's reality. A claim about now needs code at `path:line`, the tail of the thread or a live record; otherwise it is labelled as a target | `d4cbd86` | Four one-off corrections with the same cause in two days. One line + a register entry. |
| Before proposing a verdict or a draft on an ask, read the tail of **every** source of that ask (chat thread including replies, tracker comments, attachments) | `e7ceabc`, `bee675f`, `b5014f8` | Three separate incidents: four queued drafts had been sent long ago, a debt check missed threaded replies, a reply was drafted to a question already answered elsewhere. |
| Meeting transcripts as a fixed digest lane with its own ledger (a watermark per platform; "unseen" is read from the ledger, not from the digest window; said ≠ decided; the quote is verified before render) | `79512af` | A connector outage left a hole the next run never went back for, because the window had moved on. |
| Size ceiling for the control files (the operating file and the audit state), as a lint | `ffbdadf` (item 8) | The `rules-register` entry here says "audit cadence" for file size; the source stopped trusting cadence for it. |
| Generators: one pass instead of a process per field and per file | `1bb3c1e` | In the source the MAP regen fell from 6.9 s to 0.7 s at ~850 tracked files, against a 10 s hook timeout. Measured here on the example instance: 0.4 s. Port when a fork gets near the timeout, with the byte-for-byte comparison the source ran. |

**Wait before porting** (younger than a month in the source, or not yet evaluated there): principal growth loop (`349e6e3`) · hypothesis register where evidence is appended only by script and status changed only by a human (`93ee9aa`) · tripwire that marks a derived analysis stale when the canon it was computed against changes (`a5c147e`) · one-thought-per-sentence style for asks and drift (`16228ee`, the source's own one-week evaluation pending) · token usage report + session anatomy from local transcripts (`663edcf`, `dd936bd`, `1b54b8c`; harness-specific tooling). **Added 2026-12-01** (all from the source's audit of 2026-11-10, whose own review of the expected outcome is due 2026-12-08, or younger): premise gate — a decision and an outbound draft name what must hold, who knows, and whether it was verified (`9c6857c`) · outbound queue — a draft has a consumer and a ship-by date, and a weekly pass ships it, kills it or re-dates it (`9c6857c`) · one weekly hygiene chain instead of five separate cadences (`9c6857c`) · method files — a skill that is an order of steps with no facts in it, pointers checked by lint (`bb3e559`, `ea8ddad`, `dcc6090`) · a Stop hook that sends an ungrounded project answer back (`ed5c72a`, a pilot in the source; on 2026-12-01 it fired twice in one session on answers that were not about the project at all, so it needs a way to tell before it is portable). **Status of the older entries:** the growth loop is past a month and was amended (`9c6857c`), ready to evaluate · the hypothesis register has not earned its place — the source suspended both lanes that fed it (`ea0098a`, `c4278b0`), do not port until it does.

## Decision pending — the predictive layer

The source removed its whole predictive layer on 2026-11-10 (`9c6857c`): shadow hypotheses, branch-out, calibration of actors, the three commands, the digest steps and ten lint checks. Data went to an archive. Its stated reasons: in six months the layer decided nothing in the principal's domain, and once its gate was tightened it produced two testable points a month. What replaced it is calibration on decisions (`review_on` + `expected_outcome` on every decision record), which is in the *Wait* list above.

This framework presents that layer as its main differentiator. One principal's data over six months is evidence, not proof: the layer may need volume that one program does not produce. But the README should not claim more than the only running instance measured. Until the principal decides (keep as is · keep as an opt-in module with the README rewritten · remove), the two *Open* rows about calibration integrity and shadow cadence stay parked: porting refinements to a layer the source has left is work on the wrong side of the decision.

## Why this file exists

The porting rule says "cite the source commit in the commit message", and the commit that introduced that rule did not cite one. That is the honest version of why a log is needed: a convention that lives only in commit messages is one forgotten commit away from being unrecoverable, and the recovery cost is re-deriving three months of history by hand.

## Deliberately not ported

Recorded so the next port does not re-litigate them. These are decisions, not backlog.

| Item | Why not |
|---|---|
| Code-claim anchors (every claim derived from a code repo carries the commit it was verified against, and its age) | Portable in principle, but needs a per-fork registry of anchored claims. That is a feature, not a port — revisit when a fork actually has claims rotting against a codebase. |
| Domain drift checks (roadmap membership audit, wiki discovery ledger, wiki comment layer) | Each is a good idea welded to one organisation's tooling. The generic residue — "watch the layer nobody reads" — is already in the outbound published-pages check. |
| Mirrored upstream skill library + its sync cadence | Entirely specific to a fork that mirrors another repo's skills. |
| Domain content of every kind: markets, vendors, named systems, compliance maps, pricing | Out of scope by construction. See `docs/origin.md`. |
| Private dashboard on a hosted page runtime (queue that starts a session, commit-trailer reconciliation, repo state sync) | Bound to one vendor's page runtime and to the source's domain. The generic residue, "a commit trailer closes the ask it resolves", is worth a line if a fork ever builds a dashboard. |
| A ticket-writing chain on a specific tracker and wiki | Domain tooling. Its generic part (one informed confirmation, duplicate check before an undeletable write) is in *Open*. |
| Session naming and sidebar grouping in a desktop app | Harness-specific. |
| Dashboards of any kind (numbers page, program map) | The source built three and retired all three within a month (`b30247b`, `138e1d7`), together with the standing write exception they needed. The lesson is the port: a dashboard nobody opens is a mirror without a reader. |
| A rendered view of the build state, a desktop app for the morning routine, interface themes | Harness- and domain-bound; the themes moved to their own repository (`ecd0b65`). |
| Rules about one domain's regimes and numbers (who is the obliged entity under a fiscal regime; figures from the business case leave only with a live source; "how will the new unit do X" starts from how the existing unit does it) | Domain. The generic residue is already the read doctrine: a number, a capability and an obligation are claims that need an anchor. |
| Customer-voice and competitive-position lanes with their registries | Domain tooling. Their one generic idea, a registry only a script may write, is in *Open* as the item ledger. |

## How to run a port

1. `git -C "$(bash scripts/source-path.sh)" log --oneline <last source SHA>..HEAD -- .claude/ scripts/ CLAUDE.md`
2. Split **mechanism** (a rule, a gate, a cadence, a failure mode) from **domain** (a vendor, a market, a named system). Roughly a third is portable.
3. Port the mechanism **with its incident attached**. A rule with no story behind it gets relaxed by the first person who finds it inconvenient.
4. Add a row here, and cite the source SHA in the commit message.
