#!/usr/bin/env python3
"""External write gate — the decision half of hooks/block-external-writes.sh.

Reads the PreToolUse JSON on stdin. Emits a permissionDecision for tool calls
on external connectors (mcp__*): `deny` for a write to a demoted (read-only)
channel, `ask` for any other write verb, nothing for reads or local/harness
servers. Unparseable input = no output = defer to the normal permission flow.

Policy source: docs/governance.md § External write gate. Configuration:
  GIOVANNI_READONLY_CHANNELS  comma-separated tool-name prefixes demoted to read-only;
                              falls back to `readonly_channels:` in docs/governance.config.yaml
  GIOVANNI_MCP_EXEMPT_EXTRA   comma-separated extra exempt server prefixes
  GIOVANNI_REPO_ROOT          project root (set by the shell wrapper)
"""
import json
import os
import re
import sys

EXEMPT = [
    "mcp__ccd_", "mcp__visualize__", "mcp__pdf-viewer__", "mcp__mcp-registry__",
    "mcp__Control_Chrome__", "mcp__claude-in-chrome__", "mcp__Claude_Preview__",
    "mcp__Claude_Browser__",
]

# The gate decides on the tool NAME, and connectors rename their tools. It is a heuristic,
# not an enumeration: three lists, each added after a write went through undecided.
# scripts/test-external-write-gate.py holds the table of real names and the decision each
# must get; a new connector means a new row there, and a write tool that passes is a hole.

# 1. Verbs matched as a whole token (between _ or -) OR as a prefix with no boundary.
#    The prefix form is what catches camelCase names (createIssue, addComment).
WRITE_VERBS = (
    "create|update|delete|edit|send|post|publish|schedule|draft|add|remove|set|"
    "transition|upload|move|merge|reply|comment|insert|save|write|assign|invite|"
    "populate|import|commit|cancel|archive|resize|copy|generate|perform|start|"
    "approve|resolve|react"
)
WRITE_RE = re.compile(r"(^|[_-])(" + WRITE_VERBS + r")([_-]|$)|^(" + WRITE_VERBS + r")", re.IGNORECASE)

# 2. Verbs matched ONLY as a whole token. They cannot join the list above, because its
#    prefix form has no boundary: `share` there asks on every read of a file store whose
#    tool names begin with the same five letters, and `use` on every user lookup.
#    Source audit 2026-11: mail forwarding, calendar responses, trashing a thread, label
#    edits, file renames and connector sharing all went through with no decision.
TOKEN_VERBS = "forward|respond|trash|untrash|modify|rename|share|unshare|certify|uncertify|use"
TOKEN_RE = re.compile(r"(^|[_-])(" + TOKEN_VERBS + r")([_-]|$)", re.IGNORECASE)

# 3. Exact names no verb can catch without also catching reads: a generic "execute any
#    write operation" tool, a document tool called just `batch`, a tool that controls a
#    running meeting, tools that run a scheduled task or a terminal command, a review
#    request. `run` and `request` as verbs would ask on reading a run's output or a
#    credential prompt, so these stay exact. Compared lower-case.
WRITE_EXACT = frozenset((
    "executewrite", "executedestructive", "batch", "in_meeting_control",
    "run_scheduled_task", "run_in_terminal", "request-outline-review",
))


def is_write_tool(tool):
    low = tool.lower()
    return low in WRITE_EXACT or bool(WRITE_RE.search(low) or TOKEN_RE.search(low))


def readonly_channels():
    env = os.environ.get("GIOVANNI_READONLY_CHANNELS")
    if env is not None:
        return [c.strip().lower() for c in env.split(",") if c.strip()]
    cfg = os.path.join(os.environ.get("GIOVANNI_REPO_ROOT", "."), "docs", "governance.config.yaml")
    try:
        with open(cfg, encoding="utf-8") as fh:
            body = fh.read()
    except OSError:
        return []
    m = re.search(r"(?m)^readonly_channels:\s*(.*)$", body)
    if not m:
        return []
    inline = m.group(1).strip()
    if inline.startswith("["):
        return [c.strip().strip("'\"").lower() for c in inline.strip("[]").split(",") if c.strip()]
    out = []
    for line in body[m.end():].splitlines():
        if not line.startswith((" ", "\t", "-")):
            break
        item = line.strip()
        if item.startswith("- "):
            out.append(item[2:].strip().strip("'\"").lower())
    return out


def decide(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def main():
    try:
        d = json.load(sys.stdin)
        name = d.get("tool_name", "")
    except Exception:
        return
    if not name.startswith("mcp__"):
        return
    exempt = EXEMPT + [p.strip() for p in os.environ.get("GIOVANNI_MCP_EXEMPT_EXTRA", "").split(",") if p.strip()]
    if name.startswith(tuple(exempt)):
        return
    tool = name.split("__")[-1]
    is_write = is_write_tool(tool)
    for channel in readonly_channels():
        if channel and channel in name.lower():
            if not is_write:
                return
            decide("deny",
                   channel + " is a demoted channel — read-only, absolutely "
                   "(docs/governance.md § Channel demotion). Produce copy-paste text in chat; "
                   "the principal posts it. Re-promotion needs a decision record, not this call.")
    if is_write:
        decide("ask",
               "External write gate (docs/governance.md): a write to an external system needs "
               "explicit confirmation of THIS action, naming destination and action. An ambiguous "
               'instruction ("handle this", "do item 1") is not publish authorization.')


if __name__ == "__main__":
    main()
