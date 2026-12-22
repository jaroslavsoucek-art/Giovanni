#!/usr/bin/env bash
# Giovanni PreToolUse hook (Bash): a session commits and pushes only its own work.
#
# Two sessions in one working tree share its index and its HEAD, so `git add -A`,
# `git commit -a` and `git push origin main` take the other session's work along.
# hooks/lib/git_guard.py decides and says why; this wrapper only finds it.
#
# exit 0 = go ahead, exit 2 = blocked, with the right form of the command on stderr.
# Off: `own_changes_guard: false` in docs/governance.config.yaml.

set +e
[ -n "${CLAUDE_PLUGIN_ROOT:-}" ] || exit 0
INPUT=$(cat)
# Most commands end here, before an interpreter starts.
case "${INPUT}" in *git*) ;; *) exit 0 ;; esac
# Interpreter + UTF-8 for this platform (python3 on macOS/Linux; probed on Windows).
. "${CLAUDE_PLUGIN_ROOT}/hooks/lib/env.sh"
REPO_ROOT="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
export GIOVANNI_REPO_ROOT="${REPO_ROOT}"
printf '%s' "${INPUT}" | "${GIOVANNI_PY}" "${CLAUDE_PLUGIN_ROOT}/hooks/lib/git_guard.py"
# A crash of the helper must not stop the work: only its own verdict blocks.
[ "$?" -eq 2 ] && exit 2
exit 0
