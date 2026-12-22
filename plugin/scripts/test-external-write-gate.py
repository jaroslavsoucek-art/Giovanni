#!/usr/bin/env python3
"""Decision test for the external write gate (hooks/block-external-writes.sh + hooks/lib/write_gate.py).

WHY THIS EXISTS. The gate decides on the tool NAME (verb lists + a few exact names) and
connectors rename their tools. Until the source implementation audited its own gate
(2026-11), nothing tested it, and 20 of 68 write tools of the connectors attached that day
went through with no decision: forwarding mail, answering a calendar invite, trashing a
thread, editing labels, renaming a file, sharing a connector, a generic "execute any write"
tool, a document tool called just `batch`, running a scheduled task. A gate that fails
silently is worse than no gate, because everyone believes it is there. A second look a
month later found four more.

The table below is real tool names and the decision each must get:

    ask    a write outside the repo: needs the principal's OK for this action
    deny   a write to a channel demoted to read-only (run with the channel demoted)
    pass   the gate stays out of it: reads, local/harness servers, non-MCP tools

A new connector, a renamed tool or an update that brought new tools = add a row here. A
write tool that lands in `pass` is a hole; fix the lists in write_gate.py, not the
expectation.

Run by scripts/run-lint-fixtures.sh (pre-push + CI). The server segment is a made-up `x`
on purpose: the gate is server-agnostic and connector ids rotate.
"""
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
GATE = PLUGIN / "hooks" / "lib" / "write_gate.py"
WRAPPER = PLUGIN / "hooks" / "block-external-writes.sh"

ASK = [
    # mail, calendar, files
    "outlook_send_mail", "outlook_send_draft", "outlook_create_draft", "outlook_create_reply_draft",
    "outlook_forward_mail", "outlook_respond_to_event", "outlook_trash_thread", "outlook_untrash_thread",
    "outlook_modify_labels", "outlook_batch_modify_labels", "outlook_modify_thread_labels",
    "outlook_batch_delete_messages", "outlook_set_vacation", "outlook_create_filter",
    "sharepoint_rename_item", "sharepoint_move_item", "sharepoint_copy_item", "sharepoint_upload_file",
    "sharepoint_update_file", "sharepoint_delete_item", "sharepoint_create_folder",
    "respond_to_event", "create_event", "update_event", "delete_event",
    # chat (not demoted in this run, so a write asks)
    "teams_send_chat_message", "teams_reply_channel_message", "teams_create_chat",
    "slack_send_message", "slack_schedule_message", "slack_create_canvas",
    # meetings
    "meeting_create", "meeting_delete", "in_meeting_control", "capabilities_invoke_write",
    "canvas_modify_file_collaborator_role", "canvas_add_file_collaborators", "hub_create_file_from_content",
    # task tracker
    "add_comment", "update_tasks", "delete_task", "create_tasks", "create_project_status_update",
    "asana_create_task", "asana_update_task",
    # issue tracker and wiki (camelCase names, plus the generic execute-anything tools)
    "addOrEditJiraIssueComment", "createJiraIssue", "editJiraIssue", "transitionJiraIssue",
    "createConfluenceContent", "updateConfluenceContent", "executeWrite", "executeDestructive",
    # documents, shared queries, design tools, scheduler, terminal
    "batch", "update", "create", "delete",
    "certify_query", "uncertify_query", "share_connector", "share_live_queries", "unshare_connector",
    "comment-on-design", "publish-brand-template", "request-outline-review",
    "use_figma", "send_code_to_figma", "html_to_figma", "autofill-design",
    "weave_build_workflow", "weave_run_tool", "weave_run_model", "run_live_calls",
    "table_sync_rows", "board_restore", "record_ui_feedback",
    # hosted pages and their database
    "publish_version", "publish_files", "edit_version", "db_write", "db_str_replace",
    # code host
    "accept_merge_request", "add_branch", "add_commit", "fork_repository", "link_work_items",
    "save_merge_request", "save_merge_request_review", "save_note", "save_pipeline", "save_work_item",
    "create_scheduled_task", "update_scheduled_task", "run_scheduled_task", "run_in_terminal",
]

# Reads the verb lists must NOT catch. Several are here because an earlier spelling of the
# lists did catch them (a file store whose tool names start like `share`, a `shared_` listing).
PASS = [
    "outlook_email_search", "outlook_calendar_search", "outlook_find_available_time",
    "sharepoint_search", "sharepoint_folder_search", "read_resource",
    "list_events", "suggest_time", "find_meeting_availability",
    "slack_read_channel", "slack_read_thread", "slack_search_public", "slack_list_channel_members",
    "slack_get_reactions", "teams_list_chats", "chat_message_search",
    "get_task", "search_tasks", "get_my_tasks", "get_users", "search_people",
    "searchJiraIssuesUsingJql", "getJiraIssue", "listJiraIssueComments",
    "searchConfluence", "getConfluenceContent", "executeRead", "discover",
    "capabilities_invoke_read", "get_meeting_assets", "get_meeting_transcript", "search",
    "shared_results", "list_certified_queries", "get_certified_query_source",
    "weave_get_tool_run_output", "list_task_runs", "fetch_page", "whoami", "get_me",
    "get_live_results", "weave_get_workflow", "db_get", "db_query", "read_artifact",
    # code host; the first three carry a write verb as a noun (READ_EXACT in write_gate.py)
    "get_merge_request", "list_merge_requests", "get_commit",
    "get_artifact_file", "get_job", "get_pipeline", "get_project", "get_repository_file", "get_work_item",
    "list_branches", "list_commits", "list_pipelines", "list_releases", "list_repository_tree", "list_tags",
    "list_work_items", "search_labels", "semantic_search",
]

# With the chat channel demoted: every write is denied, the first step of a file upload
# included (its name starts like a read), and reads still pass.
DEMOTED = "slack"
DENY_WHEN_DEMOTED = [
    "slack_send_message", "slack_send_message_draft", "slack_schedule_message", "slack_create_canvas",
    "slack_update_canvas", "slack_complete_file_upload", "slack_get_file_upload_url",
]
PASS_WHEN_DEMOTED = ["slack_read_channel", "slack_search_public", "slack_get_reactions"]
ASK_WHEN_DEMOTED = ["outlook_send_mail", "createJiraIssue"]  # other connectors are unaffected

# Local / harness servers are exempt whole, whatever the verb.
EXEMPT_FULL = [
    "mcp__ccd_turn__update_plan", "mcp__ccd_session_mgmt__delete_session", "mcp__Claude_Browser__tabs_create",
    "mcp__claude-in-chrome__request_credentials", "mcp__visualize__show_widget",
]


def parse(stdout):
    out = stdout.strip()
    if not out:
        return "pass"
    try:
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"]
    except (ValueError, KeyError, TypeError):
        # Output that is not a decision is a failed case with its text shown, not a traceback.
        return "<not a decision: " + " ".join(out.split())[:120] + ">"


def find_bash():
    """The bash that runs the hooks, or None.

    On Windows a bare "bash" handed to CreateProcess resolves in the system directory
    before PATH, and that one is the WSL launcher: with no distribution installed it
    prints an error and exits, and it is not the shell the hooks run in anyway (Git
    Bash). So resolve through PATH, and refuse the launcher if PATH leads there too.
    """
    path = shutil.which("bash")
    if not path:
        return None
    if os.name == "nt" and "system32" in path.lower():
        return None
    return path


def decide(full_name, demoted=""):
    env = dict(os.environ, GIOVANNI_READONLY_CHANNELS=demoted, PYTHONUTF8="1")
    env.pop("GIOVANNI_MCP_EXEMPT_EXTRA", None)
    payload = json.dumps({"tool_name": full_name, "tool_input": {}})
    run = subprocess.run([sys.executable, str(GATE)], input=payload, capture_output=True,
                         text=True, timeout=30, env=env)
    return parse(run.stdout)


def decide_via_wrapper(bash, full_name, demoted=""):
    """The way Claude Code runs it: the shell wrapper, anchored on CLAUDE_PLUGIN_ROOT."""
    env = dict(os.environ, GIOVANNI_READONLY_CHANNELS=demoted, CLAUDE_PLUGIN_ROOT=PLUGIN.as_posix(),
               CLAUDE_PROJECT_DIR=PLUGIN.as_posix(), GIOVANNI_PYTHON=Path(sys.executable).as_posix())
    env.pop("GIOVANNI_PY", None)
    payload = json.dumps({"tool_name": full_name, "tool_input": {}})
    run = subprocess.run([bash, WRAPPER.as_posix()], input=payload, capture_output=True,
                         text=True, timeout=30, env=env)
    return parse(run.stdout)


def main():
    if not GATE.is_file():
        print(f"external-write gate: {GATE} not found")
        return 1

    jobs = [(f"mcp__x__{t}", "", "ask") for t in ASK]
    jobs += [(f"mcp__x__{t}", "", "pass") for t in PASS]
    jobs += [(f"mcp__x__{t}", DEMOTED, "deny") for t in DENY_WHEN_DEMOTED]
    jobs += [(f"mcp__x__{t}", DEMOTED, "pass") for t in PASS_WHEN_DEMOTED]
    jobs += [(f"mcp__x__{t}", DEMOTED, "ask") for t in ASK_WHEN_DEMOTED]
    jobs += [(name, "", "pass") for name in EXEMPT_FULL]
    jobs.append(("Bash", "", "pass"))  # not an MCP tool: not the gate's business

    with ThreadPoolExecutor(max_workers=8) as pool:
        got = list(pool.map(lambda j: decide(j[0], j[1]), jobs))
    bad = [(n, d, want, g) for (n, d, want), g in zip(jobs, got) if g != want]

    # Unparseable input defers to the normal permission flow (documented behaviour).
    garbage = subprocess.run([sys.executable, str(GATE)], input="not json", capture_output=True,
                             text=True, timeout=30)
    if garbage.stdout.strip():
        bad.append(("<unparseable stdin>", "", "pass", garbage.stdout.strip()[:60]))

    # Through the wrapper: a gate that is correct in Python and open in shell is still open.
    wrapper_cases = 0
    bash = find_bash()
    if not bash:
        print("  note: no usable bash on PATH — the three wrapper cases were skipped")
    if bash and WRAPPER.is_file():
        for name, demoted, want in (("mcp__x__outlook_forward_mail", "", "ask"),
                                    ("mcp__x__sharepoint_search", "", "pass"),
                                    ("mcp__x__slack_send_message", DEMOTED, "deny")):
            g = decide_via_wrapper(bash, name, demoted)
            wrapper_cases += 1
            if g != want:
                bad.append((name + " (via wrapper)", demoted, want, g))

    for name, demoted, want, g in bad:
        note = f" [demoted: {demoted}]" if demoted else ""
        print(f"  FAIL  {name}{note}: expected {want}, gate returned {g}")
    total = len(jobs) + 1 + wrapper_cases
    if bad:
        print(f"external-write gate: {len(bad)} of {total} cases failed")
        return 1
    print(f"external-write gate: ok ({total} cases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
