# Digest sources config

<!--
============================================================================
THIS IS A TEMPLATE. Copy to memory/digest_sources.md and edit per fork.

Configures which sources the daily digest pulls each run. Edited without
touching the workflow itself — keeps source mechanics decoupled from
procedure logic.

The digest procedure (plugin `skills/digest/procedure.md`) reads this file at
Step 2 and spawns one source-puller agent per entry in Step 4.

============================================================================
SOURCE DISCIPLINE
============================================================================
Quality > quantity. 3-5 well-targeted sources beat 10 noisy ones.

When in doubt: omit. A digest with too many low-signal sources buries the
signal in raw bullets. Sources can always be added later via decision record.

Anti-patterns:
- Adding a chat channel because "we might miss something there" → unspecific
  use case = noise.
- Adding every project tracker board → too many low-signal task moves.
- Adding global "all mentions" filters → unbounded scope, no retention rules.

============================================================================
-->

## Source entries

<!--
Schema per entry:

- source_type: <enum>
  identifier: <platform-specific identifier>
  time_window_override: <optional ISO 8601 duration, e.g. "P7D" — overrides
                        default digest window for this source only>
  tool: <optional: the MCP tool or script that pulls this source, by its bare
        name, never with a generated server id. Two routes to the same source
        (the app's own connector and a named server) = a list, in the order to
        try. First comes the one signed in where the digest runs.>
  priority: <high | medium | low>  — triage hint for synthesis, NOT a strict
                                     ordering. high = always include even if
                                     volume low.
  notes: <one-line context — why this source matters, what to watch for>
  feeds: <optional, project-tracker only — multi-feed list, see that section>
  ignored: <optional, only with `identifier: membership` — channel IDs left out
            on purpose, see chat-platform>

source_type enum (matches source-puller agent):
  chat-platform           — Slack, Teams, Discord, Mattermost
  email                   — Outlook, Gmail, IMAP
  calendar                — Outlook Calendar, Google Calendar
  transcript              — Zoom, Teams, Google Meet (one entry per platform)
  project-tracker         — Asana, Linear, Jira, GitHub Issues
  version-control         — Git, GitHub, GitLab
  crm                     — Salesforce, HubSpot, Pipedrive
  documentation-platform  — Notion, Confluence, Google Drive
-->

### chat-platform

- source_type: chat-platform
  identifier: <channel ID or DM scope>
  priority: <high | medium | low>
  notes: <why this channel matters>

<!--
DMs: typically `identifier: DMs:all` + `priority: high`.
Mentions: typically a separate entry, `identifier: mentions:@<principal>`.
Membership: a separate entry, `identifier: membership` with
`ignored: [<channel ID>, ...]`. Once a run it lists the channels the principal
is in and reports each one that is neither an entry here nor ignored. A channel
where nobody names the principal shows up in no DM search and no mention search.
A session that reads a channel missing here adds it before it ends.
Channels: one entry per channel ID. Resolve IDs to human-readable names in a
comment for legibility.

Suppression list (recurring stand-ups, automated notifications) lives at the
agent level — see source-puller.md `chat-platform` section.
-->

### email

- source_type: email
  identifier: <mailbox query, e.g. "inbox AND from:domain.com" or "inbox">
  priority: <high | medium | low>
  notes: <relevance filtering criteria — e.g. "filter by topic shard slugs">

<!--
Default: pull the principal's primary inbox since last_run. No filter at pull
time — Step 4 source-puller emits all messages; Step 5 synthesizes; Step 9
renders top-relevant + cluster-other.

The "relevance criteria" lives in the synthesis logic. Reasonable default:
domain-relevant messages (mentioning topic shards, named stakeholders, key
keywords) at top of render; other messages clustered into a single trailing
bullet.
-->

### calendar

- source_type: calendar
  identifier: <account or default>
  priority: high
  notes: <fork-specific suppression patterns>
  brief_eligibility:
    include:
      - 1:1 with profiled stakeholder
      - decision meeting
      - external commercial conversation
      - board / exec event
      - negotiation
    exclude:
      - internal stand-ups
      - recurring blocks (focus time, lunch)
      - mechanical scheduling
  suppress_title_matching:
    - 1:1 <-- without named counterparty
    - Standup
    - Daily
    - Place
    - Focus
    - Lunch
    - Cancelled

<!--
suppress_title_matching: applied at pull time (source-puller hides matches).
brief_eligibility: applied at digest Step 6 (which events get briefs).

isCancelled events: suppress from main calendar list, emit separately so drift
detection can see them (an unexpected cancellation IS a signal).
-->

### transcript (optional)

- source_type: transcript
  identifier: <zoom | teams | meet — a short name; it is also the platform's name in the ledger>
  tool: [<tool that lists meetings>, <tool that returns a transcript>]
  priority: medium
  scope: <a rule, not a list: "anything about the SOC 2 audit, pricing or a design partner">
  notes: <who organizes the series that matter; how this platform says "no transcript">

<!--
Omit entirely if meetings are not recorded, or if somebody in them would object:
the other participants have a say in whether an assistant reads what they said.

The digest window does not bound this source, a ledger does
(memory/digest_transcripts.yaml, written only by scripts/transcript-ledger.py):
a meeting missed because the connector was down is still unread the next day.
A series that already has a row in the ledger is in scope without asking again.

A summary or recap written by the platform is not a transcript. Transcripts are
never committed. See docs/digest.md § Transcripts.
-->

### project-tracker

- source_type: project-tracker
  identifier: <project ID + workspace, or repo for issue-only trackers>
  priority: <high | medium | low>
  notes: <filter at synthesis: assignee=principal OR follower=principal>
  feeds:                # OPTIONAL — omit for single-feed behavior (default)
    - identifier: <project or board ID>
      filter_policy: assigned-to-principal
      tag: <short uppercase provenance tag>
    - identifier: <externally-owned decision/risk log project ID>
      filter_policy: wholesale
      tag: <short uppercase provenance tag, e.g. RAID>

<!--
Filter at synthesis (Step 5), not at pull time — the audit trail matters
("why is X showing up?" should be answerable from the bullets).

Multi-feed (optional): one project-tracker source MAY aggregate several feeds.
Each feed is {identifier, filter_policy, tag} with filter_policy one of:

- assigned-to-principal — emit only items where the principal is assignee or
  follower (the single-feed default).
- wholesale — emit ALL items in the window, no assignee filter. Rationale: an
  externally-owned decision/risk log feeds the digest unfiltered and tagged,
  because its items are not assigned to the principal — a project manager's
  risk/decision log entry about the principal's domain would never survive an
  assignee filter, yet it's exactly the input the digest needs (role-boundary
  rule: consume the owner's outputs as inputs — see docs/governance.md
  § Role boundaries).

Each feed's `tag` becomes a bullet prefix (e.g. `[RAID]`) so synthesis and
drift detection can attribute provenance. The source-puller applies the filter
policy per feed and splits the 50-item cap across feeds proportionally to
window volume — see the plugin's `agents/source-puller.md` § project-tracker.

If the tracker has a CLI script (e.g. `scripts/<tracker>-pull.sh`), prefer
that for stability. Mention the script path in `notes`.
-->

### version-control

- source_type: version-control
  identifier: <repo path or remote URL>
  priority: high
  notes: <which directories matter — typically knowledge/, memory/, deliverables/>
  extra_context:
    - track_changelog: true
    - watch_paths: [knowledge/, memory/, deliverables/]

<!--
The version-control source is the drift-detection backbone. It catches:
- Knowledge / constitution edits since last_run that haven't been recorded
- CHANGELOG.md edits matched against commits
- Untracked decisions

The `extra_context.watch_paths` narrows the diff to paths that matter for
drift. Code-only commits typically don't trigger drift; knowledge / decision
commits do.
-->

### crm (optional)

- source_type: crm
  identifier: <pipeline name or owner=principal>
  priority: medium
  notes: <pipeline-specific filtering>

<!--
Omit entirely if the fork doesn't use a CRM. crm signal tends to be high-noise
unless filtered tightly to the principal's owned accounts.
-->

### documentation-platform (optional)

- source_type: documentation-platform
  identifier: <workspace or specific page tree>
  priority: low
  notes: <substantive edits only, not cosmetic>

<!--
Omit if not relevant. documentation-platform signals tend to be useful for
cross-team coordination but are low-signal for daily ops in a one-principal
context.
-->

## Drift definition (active set)

<!--
Drift = canonical claim contradicted by reality. NOT: new information that
doesn't contradict. Distinguishing these is the most common digest-tuning
challenge.

Definitions appear here so the synthesis step (Step 8) has a fork-specific
checklist. The list below is the source's default — adapt to the fork's
canonical artifacts.
-->

- (a) Source claim X contradicts canonical claim Y (constitution or active topic shard).
- (b) Commits to canonical directories (`knowledge/`, `memory/decisions/`) since `last_run` not reflected in `CHANGELOG.md`. **Exempt:** auto-generated navigation files (`knowledge/INDEX.md`, `memory/MAP.md`) — they regenerate from the underlying content, not authored independently.
- (c) Profile sentiment trajectory shift detected by digest but not reflected in stakeholder profile.
- (d) Cross-file inconsistency inside `knowledge/` (decision record contradicts constitution).
- (e) Calendar / scheduling reality contradicts state recorded in topic shards.
- (f) A plan got tighter and nobody said so. Needs a project-tracker feed that sees the whole plan (`filter_policy: wholesale`), in a tracker with start dates, due dates and dependencies; without one, delete this line. Three shapes: **LATE-DEP**, an open dependency is due after the item that waits for it · **SQUEEZE**, since the first recorded dates the start slid later, by more than the end did, and the item lost 3 days or more · **GATE**, an open dependency is due 7 days or more after the item's start. Key: `f|<item id>` for SQUEEZE, `f|<item id>+<dependency id>` for the other two.

## Memory ack policy

<!--
Governs the ack flow (Step 8 drift response + verbal ack).
-->

- Default expiry: 7 days
- "Permanent" ack: `expires = 9999-12-31` — use sparingly, signals documentation gap
- Auto-archive: expired acks → `## Expired acks` in `digest_state.md` at next digest run
- Re-flag: if drift still applies after expiry, re-flag at next drift detection

## Source pull failure handling

<!--
Source failures are common (auth expires, MCP connector down, rate limits).
The digest must degrade gracefully without fabricating data.

Rules:
1. Failed sources surface as system-hygiene flags, not silent drops.
2. One failed source does NOT abort the digest.
3. Failed source bullets MAY be retried by the principal manually (re-run the
   specific source-puller agent with same params); the digest itself doesn't
   auto-retry.
-->

- On source failure: emit `ERROR: <source-type>:<identifier> — <error>` bullet, flag in Step 9 system hygiene, continue with other sources.
- No fabricated data. Honest "source unavailable" > coverage theater.
