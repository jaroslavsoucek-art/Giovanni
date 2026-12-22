#!/usr/bin/env bash
# Giovanni SessionStart hook: surface digest cadence + ack expiry reminders.
#
# Reads memory/digest_state.md and emits soft warnings (additionalContext)
# when:
#   1. last_run_timestamp is older than $GIOVANNI_DIGEST_THRESHOLD_HOURS
#      (default 12h) → digest reminder
#   2. one or more active acks are past expires_at → expired-drift flag
#
# All warnings are SOFT — the hook never blocks the session start. It exits 0
# in all paths.
#
# Silent when:
#   - State file missing (fresh fork, no signal to give yet)
#   - State file malformed (don't pretend; let lint catch the malformation)
#   - All checks pass (a clean state should produce no noise)
#
# The folder is `memory_dir` of docs/governance.config.yaml. From the environment only:
#   GIOVANNI_DIGEST_STATE_FILE           default "digest_state.md"
#   GIOVANNI_DIGEST_THRESHOLD_HOURS      default 12

set +e
# Run only under Claude Code: the helpers live at a literal path under the plugin root.
[ -n "${CLAUDE_PLUGIN_ROOT:-}" ] || exit 0
# Interpreter + UTF-8 for this platform (python3 on macOS/Linux; probed on Windows).
. "${CLAUDE_PLUGIN_ROOT}/hooks/lib/env.sh"
REPO_ROOT="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
# Record where the plugin lives so the git gates (which run outside any Claude
# session) can find lint.sh and the generators again.
GIT_DIR_PATH=$(git -C "${REPO_ROOT}" rev-parse --git-common-dir 2>/dev/null)
if [ -n "${GIT_DIR_PATH}" ]; then
    case "${GIT_DIR_PATH}" in /*) ;; *) GIT_DIR_PATH="${REPO_ROOT}/${GIT_DIR_PATH}" ;; esac
    printf '%s\n' "${CLAUDE_PLUGIN_ROOT}" > "${GIT_DIR_PATH}/giovanni-plugin-root" 2>/dev/null || true
    # A plugin update replaces the plugin, not the copy of its pre-commit hook that
    # install-hooks.sh left in the project. The marker above then points the old hook
    # at the new generators and the new lint: an old hook that regenerates the indexes
    # only when their sources are staged, next to a generator whose output changed,
    # blocks every commit outside those sources with `index-stale`. So when the
    # installed hook is ours and no longer the one this plugin ships, install again.
    # A hook that is not ours is left alone.
    GIT_HOOK="$(git -C "${REPO_ROOT}" rev-parse --git-path hooks 2>/dev/null)/pre-commit"
    case "${GIT_HOOK}" in /*|[A-Za-z]:*) ;; *) GIT_HOOK="${REPO_ROOT}/${GIT_HOOK}" ;; esac
    SHIPPED_HOOK="${CLAUDE_PLUGIN_ROOT}/scripts/git-hooks/pre-commit"
    if [ -f "${GIT_HOOK}" ] && [ -f "${SHIPPED_HOOK}" ] \
        && grep -q 'Giovanni pre-commit' "${GIT_HOOK}" 2>/dev/null \
        && ! cmp -s "${GIT_HOOK}" "${SHIPPED_HOOK}"; then
        bash "${CLAUDE_PLUGIN_ROOT}/scripts/install-hooks.sh" --project-root "${REPO_ROOT}" >/dev/null 2>&1 || true
        # install-hooks.sh records the plugin root in its own form; keep the session's.
        printf '%s\n' "${CLAUDE_PLUGIN_ROOT}" > "${GIT_DIR_PATH}/giovanni-plugin-root" 2>/dev/null || true
    fi
fi

giovanni_config "${REPO_ROOT}" SNAPSHOT_DATE=
STATE_FILENAME="${GIOVANNI_DIGEST_STATE_FILE:-digest_state.md}"
STATE_FILE="${REPO_ROOT}/${MEMORY_DIR}/${STATE_FILENAME}"
THRESHOLD_HOURS=${GIOVANNI_DIGEST_THRESHOLD_HOURS:-12}
THRESHOLD_SECONDS=$((THRESHOLD_HOURS * 3600))
[ -f "${STATE_FILE}" ] || exit 0
WARNINGS=""

iso_to_epoch() {
    [ -z "$1" ] && return 1
    "${GIOVANNI_PY}" "${CLAUDE_PLUGIN_ROOT}/hooks/lib/hookutil.py" epoch iso "$1" 2>/dev/null || return 1
}

NOW_EPOCH=$(giovanni_now)
TS=$("${GIOVANNI_PY}" "${CLAUDE_PLUGIN_ROOT}/hooks/lib/hookutil.py" field "${STATE_FILE}" '^- timestamp:' first)
if [ -n "${TS}" ]; then
    if TS_EPOCH=$(iso_to_epoch "${TS}"); then
        AGE=$((NOW_EPOCH - TS_EPOCH))
        if [ "${AGE}" -ge "${THRESHOLD_SECONDS}" ]; then
            AGE_HOURS=$((AGE / 3600))
            WARNINGS="${WARNINGS}🔄 Digest stale: last run ${AGE_HOURS}h ago (cutoff ${THRESHOLD_HOURS}h). Consider running \`/giovanni:digest\` — pulls sources, drift detection, briefs for ≤48h events. Skip with one word if you're already mid-task.\n"
        fi
    else
        # Not a timestamp. On a fresh scaffold it is the template placeholder: no digest
        # has run yet. The lint reports that as a note and does not gate on it, so this
        # line is the prompt. It used to be silence here and a blocked commit there.
        case "${TS}" in
            *YYYY*) WARNINGS="${WARNINGS}🔄 No digest has run in this repo yet. \`/giovanni:digest\` bootstraps the state (sources, first drift pass). Skip with one word if you are still setting up.\n" ;;
        esac
    fi
fi

EXPIRED_COUNT=$("${GIOVANNI_PY}" "${CLAUDE_PLUGIN_ROOT}/hooks/lib/hookutil.py" ack-expired "${STATE_FILE}" "${NOW_EPOCH}")
if [ "${EXPIRED_COUNT:-0}" -gt 0 ]; then
    WARNINGS="${WARNINGS}⚠ ${EXPIRED_COUNT} active ack(s) past expiry in ${MEMORY_DIR}/${STATE_FILENAME}. Next \`/giovanni:digest\` will re-evaluate the underlying drift; either patch canonical state or extend the ack consciously.\n"
fi

[ -z "${WARNINGS}" ] && exit 0
"${GIOVANNI_PY}" "${CLAUDE_PLUGIN_ROOT}/hooks/lib/hookutil.py" context SessionStart "$(printf '%b' "${WARNINGS}")"
exit 0
