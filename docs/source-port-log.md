# Source port log

Giovanni is distilled from a live implementation (`scripts/source-path.sh`). The source keeps learning — mostly from incidents — and the generic half of each lesson belongs here. This file records **where each port started and stopped**, so the next one is a `git log` range instead of an archaeology project.

One row per port. `Source at` is the source HEAD the port was taken against; that is the lower bound of the next window.

| Port date | Source at | Window ported | Giovanni commits | Notes |
|---|---|---|---|---|
| 2026-09-11 | `e270f19` | source `2026-06-22` → `e270f19` (58 apparatus commits, ~24 portable) | `bca721e` → `f724e5c` | First port after the framework ran three months behind a frozen snapshot. Also replaced the snapshot with live read-only access, which is what made the gap visible. |
| 2026-10-16 | `ba21b61` | source `e270f19` → `ba21b61` (160 apparatus commits; ~20 of them a hosted dashboard, out of scope) | see `git log --grep 'source-port 2026-10-16'` | **Partial.** Ported: six defects the framework still carried (digest window gap, cwd-relative hook paths, swallowed lint exit code, `set -u` in the env loader, index regen bypassed by non-editor edits, shadow-review date never written) + read doctrine for working state + rules register + lane honesty. The rest of the window was evaluated and is listed below under *Open*. The next port takes the *Open* list first, then `ba21b61..HEAD`. |
| 2026-12-01 | `da589a3` | source `ba21b61` → `da589a3` (88 apparatus commits; three audits of the apparatus itself fall in this window) | see `git log --grep 'source-port 2026-12-01'` | **Partial — defects only.** Ported: holes in the external write gate + a decision test for it (`f07aebe`), generated indexes without a timestamp and commit in the header (`1bb3c1e`, header only), the stage-own-changes rule (`e83e97d`; the blocking check was already covered here by the pre-commit lint on HEAD + staged), and six fixes from the source's audit of its own agents and scripts (`e8ff491`). Everything else in the window is evaluated and sorted below. The source **removed its predictive layer** in this window — see *Decided 2026-12-10*. The next port takes *Open* first, then `da589a3..HEAD`. |
| 2026-12-01 (batch 2) | `da589a3` | no new window — eight rows of the *Open* list below, from both earlier windows | see `git log --grep 'source-port 2026-12-01, batch 2'` | **Rules that held up in the source.** Ported: a reversed decision lists every copy of the old state, with a lint (`022845e`, `9a5bfae`) · target is not state (`d4cbd86`) · read the tail of every source before a verdict or a draft, and a chat source is the thread, not the channel listing (`e7ceabc`, `bee675f`, `b5014f8`) · question with options, done criteria up front (`41d2f89`, `a1eeac3`) · stakeholder trajectory cap with verbatim overflow to `_history/` (`ff2d498`) · README ↔ what can be run, as a lint (`b4c532d`; it found two drifts here on its first run) · rules for a digest on a clock, including "the run ends at the write" (`1977c1b`, `ffbdadf` item 6) · the digest item ledger with its replay test (`2671e54`; of the six writer defects in `517a21e` none applied, they were in the source's other ledgers). **Changed on the way in:** the ledger takes the principal's reply verbatim plus an explicit reading (`--set`), because here no widget produces a canonical verdict line; it creates itself on the first emit; a drift may have no tier; it takes a file lock, since a headless run and a session can write at once. **Left out:** the prompt-submit guard that enforces the seam (`878647e`), see *Deliberately not ported*. |
| 2026-12-10 | `da589a3` | no new window — the decision parked on 2026-12-01 | see `git log --grep 'remove the predictive layer'` | **Predictive layer removed (0.3.0).** The framework follows the source: three skills, one agent, one architect, three lint rules, three digest steps, the templates and the example artifacts are gone. See *Decided 2026-12-10* below. Same change, found while testing the update on an existing instance: a plugin update that changes what a generator prints leaves the indexes stale with no source change, and the old hook regenerated them only when their sources were staged, so every commit outside those sources was blocked. Now the pre-commit hook regenerates on every commit, and session start reinstalls a Giovanni pre-commit hook that is no longer the shipped one (the copy in the project does not follow a plugin update on its own). |

## Open — evaluated, portable, not yet ported

From the 2026-10-16 window. Each row names the source commit to read before porting. Delete a row in the commit that ports it.

| Item | Source | Note |
|---|---|---|
| Adversarial review pass 5: leakage + hidden ask, for drafts that have a recipient. Reviewers also check reality: a claim about today's state with no anchor from the last 7 days, and an unverified premise behind a commitment, are Critical | `14e7939`, `9c6857c` | |
| Plan-compression drift: start slipped later and further than the end, a gate passed its start date, a dependency is late | `656bf69` | Tracker-specific script in the source; the heuristic is generic. |
| One informed confirmation over an enumerated write set (narrow amendment of the per-action gate), duplicate check before a write that cannot be deleted, and never writing to an artifact another role owns, even when it is assigned to the principal | `518fa01`, `d020b4a` | |
| Context hygiene: MAP lists the N newest briefs + a count; a per-note byte cap inside the digest state; draft deliverables older than 30 d become superseded at light audit (manual, not lint); prompt audit after a model change | `cb2c87d`, `13e042b`, `882a248`, `e2453c8` | |
| Verification routing: before an estimate, query the authoritative knowledge base; content without its own date is cited by index date, never as "current" | `5cfb307` | Mechanism only; the wiring is domain. |
| Interview and respondent data lives outside the repo and its mirrors; only de-identified insights enter | `ba0d219` | |
| Meeting transcripts as a fixed digest lane with its own ledger (a watermark per platform; "unseen" is read from the ledger, not from the digest window; said ≠ decided; the quote is verified before render) | `79512af` | A connector outage left a hole the next run never went back for, because the window had moved on. |
| Size ceiling for the control files (the operating file and the audit state), as a lint | `ffbdadf` (item 8) | The `rules-register` entry here says "audit cadence" for file size; the source stopped trusting cadence for it. |
| Generators: one pass instead of a process per field and per file | `1bb3c1e` | In the source the MAP regen fell from 6.9 s to 0.7 s at ~850 tracked files, against a 10 s hook timeout. Measured here on the example instance: 0.4 s. Port when a fork gets near the timeout, with the byte-for-byte comparison the source ran. |

**Wait before porting** (younger than a month in the source, or not yet evaluated there): principal growth loop (`349e6e3`) · hypothesis register where evidence is appended only by script and status changed only by a human (`93ee9aa`) · tripwire that marks a derived analysis stale when the canon it was computed against changes (`a5c147e`) · one-thought-per-sentence style for asks and drift (`16228ee`, the source's own one-week evaluation pending) · token usage report + session anatomy from local transcripts (`663edcf`, `dd936bd`, `1b54b8c`; harness-specific tooling). **Added 2026-12-01** (all from the source's audit of 2026-11-10, whose own review of the expected outcome is due 2026-12-08, or younger): premise gate — a decision and an outbound draft name what must hold, who knows, and whether it was verified (`9c6857c`) · outbound queue — a draft has a consumer and a ship-by date, and a weekly pass ships it, kills it or re-dates it (`9c6857c`) · one weekly hygiene chain instead of five separate cadences (`9c6857c`) · method files — a skill that is an order of steps with no facts in it, pointers checked by lint (`bb3e559`, `ea8ddad`, `dcc6090`) · a Stop hook that sends an ungrounded project answer back (`ed5c72a`, a pilot in the source; on 2026-12-01 it fired twice in one session on answers that were not about the project at all, so it needs a way to tell before it is portable). **Status of the older entries:** the growth loop is past a month and was amended (`9c6857c`), ready to evaluate · the hypothesis register has not earned its place — the source suspended both lanes that fed it (`ea0098a`, `c4278b0`), do not port until it does.

## Decided 2026-12-10 — the predictive layer is removed

The source removed its whole predictive layer on 2026-11-10 (`9c6857c`): shadow hypotheses, branch-out, calibration of actors, the three commands, the digest steps and ten lint checks. Data went to an archive. Its stated reasons: in six months the layer decided nothing in the principal's domain, and once its gate was tightened it produced two testable points a month. What replaced it there is calibration on decisions (`review_on` + `expected_outcome` on every decision record), which is in the *Wait* list above.

This framework presented that layer as its main differentiator. The decision sat open from 2026-12-01 with three options: keep as is · keep as an opt-in module with the README rewritten · remove. The principal chose **remove** on 2026-12-10. One principal's data over six months is evidence, not proof, and the layer may need volume one program does not produce. But nobody is running it to find out, and a framework should not ship and advertise a mechanism its only long-running instance measured as dead weight.

**Gone in 0.3.0:** skills `branch-out`, `shadow-review`, `calibration-report` · agent `prediction-runtime` · architect `prediction-architect` · `plugin/docs/prediction.md` · lint rules `branch-out-no-recommendation`, `no-percentages-in-predictions`, `shadow-expired-pending` (retired ids, `plugin/docs/invariants.md` § Retired) · digest steps triage classification, shadow lookback and shadow generation (the procedure is 9 steps) · the `predictive` switch in `layers:` · templates, examples and the Lattice artifacts under `memory/{shadow,branch-out,calibration}/` and `memory/triage-heuristic.yaml`.

**Stays:** the "Predicted reactions" section of a stakeholder profile (it belongs to the stakeholder layer: reactions tied to observed patterns) and the adversarial review.

**For a fork that has the layer's data:** the plugin no longer reads `memory/shadow/`, `memory/branch-out/`, `memory/calibration/` or `memory/triage-heuristic.yaml`. Move them under `memory/archive/` or delete them. A `layers.predictive` key left in `docs/governance.config.yaml` is ignored, and `init-fork.sh --without predictive` is accepted with a note.

**Not ported with this decision:** the source's replacement (calibration on decisions). It stays in *Wait* until it has run there long enough to judge.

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
| The prompt-submit guard that refuses a typed prompt in a scheduled run's own session (`878647e`) | It recognises the run by one desktop app's scheduled-task header in the transcript and by one data file. Here a scheduled run is `claude -p`, which ends by construction. The rule itself is ported as prose (`skills/digest/procedure.md` § Unattended run) and listed in `plugin/docs/invariants.md` as unenforced, for forks that schedule through a desktop app. |
| Customer-voice and competitive-position lanes with their registries | Domain tooling. Their one generic idea, a registry only a script may write, is ported as the digest item ledger. |

## How to run a port

1. `git -C "$(bash scripts/source-path.sh)" log --oneline <last source SHA>..HEAD -- .claude/ scripts/ CLAUDE.md`
2. Split **mechanism** (a rule, a gate, a cadence, a failure mode) from **domain** (a vendor, a market, a named system). Roughly a third is portable.
3. Port the mechanism **with its incident attached**. A rule with no story behind it gets relaxed by the first person who finds it inconvenient.
4. Add a row here, and cite the source SHA in the commit message.
