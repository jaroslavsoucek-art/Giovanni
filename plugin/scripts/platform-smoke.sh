#!/usr/bin/env bash
# scripts/platform-smoke.sh — run the plugin's hooks the way Claude Code runs them, on this machine.
#
# The self-tests call the Python halves directly. This calls the hooks themselves —
# `bash "<plugin>/hooks/<file>.sh"` with CLAUDE_PLUGIN_ROOT and CLAUDE_PROJECT_DIR set to
# native paths (C:\... on Windows) — against a throwaway project, so what fails here is
# what would fail silently in a session: the interpreter probe, UTF-8, the lock, LF line
# endings, path handling, the background autocommit. CI runs it on Linux and Windows;
# on a principal's machine it is the one-command answer to "do the hooks work here?".
#
# Usage: bash <plugin>/scripts/platform-smoke.sh      (exit 0 = all hooks behave)

set -uo pipefail
unset $(git rev-parse --local-env-vars 2>/dev/null)   # in a hook, GIT_DIR may name the real repository
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PLUGIN_ROOT="$(dirname "${SCRIPT_DIR}")"
# Interpreter + UTF-8 for this platform (python3 on macOS/Linux; probed on Windows).
. "${PLUGIN_ROOT}/hooks/lib/env.sh"

PASS=0
FAIL=0
ok()   { printf '  ok    %s\n' "$1"; PASS=$((PASS + 1)); }
bad()  { printf '  FAIL  %s\n        %s\n' "$1" "${2:-}"; FAIL=$((FAIL + 1)); }
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }

echo "Platform smoke test — $(uname -s 2>/dev/null) · interpreter: ${GIOVANNI_PY}"
echo ""

# 1. interpreter and line endings
if [ "$("${GIOVANNI_PY}" "${PLUGIN_ROOT}/hooks/lib/hookutil.py" ping 2>/dev/null | tr -d '\r')" = "ok" ]; then
    ok "interpreter runs the hook helpers (${GIOVANNI_PY})"
else
    bad "interpreter runs the hook helpers" "set GIOVANNI_PYTHON to a working Python 3 with PyYAML"
fi
# Count CR bytes with tr, not grep: GNU grep on Windows handles CR in text mode by its
# own rules (CI saw it flag every LF file), and a byte count has no heuristics.
CRLF=""
for f in "${PLUGIN_ROOT}"/hooks/*.sh "${PLUGIN_ROOT}"/hooks/lib/*.sh "${PLUGIN_ROOT}"/scripts/*.sh "${PLUGIN_ROOT}"/scripts/git-hooks/*; do
    [ -f "${f}" ] || continue
    [ "$(tr -dc '\r' < "${f}" | wc -c | tr -d ' ')" -gt 0 ] && CRLF="${CRLF} $(basename "${f}")"
done
if [ -z "${CRLF}" ]; then ok "hook scripts have LF line endings"; else bad "hook scripts have LF line endings" "${CRLF}"; fi

# 2. throwaway project with the autonomy layer on
TMP="$(mktemp -d "${TMPDIR:-/tmp}/giovanni-smoke.XXXXXX")"
# Twice: a backup that a Stop hook started in the background may still be writing.
trap 'rm -rf "${TMP}" 2>/dev/null || { sleep 3; rm -rf "${TMP}"; }' EXIT
PROJ="${TMP}/project"
mkdir -p "${PROJ}/docs" "${PROJ}/memory" "${PROJ}/knowledge"
git -C "${PROJ}" init -q
git -C "${PROJ}" config user.email smoke@example.invalid
git -C "${PROJ}" config user.name smoke
cat > "${PROJ}/docs/governance.config.yaml" <<'YAML'
inbox:
  title: "Přehled dne"
autonomy:
  auto_commit_paths: ["memory/*"]
  confirm_paths: ["knowledge/*"]
learning:
  enabled: true
  correction_markers: ['^\s*ne[,.!\s]', '\bpříště\b']
YAML
printf 'memory/.telemetry/\nmemory/.runs/\nmemory/.*.lock\n' > "${PROJ}/.gitignore"
printf '# L1\n' > "${PROJ}/memory/CLAUDE_MEMORY.md"
git -C "${PROJ}" add -A >/dev/null && git -C "${PROJ}" commit -qm init >/dev/null

NPLUGIN="$(native "${PLUGIN_ROOT}")"
NPROJ="$(native "${PROJ}")"
hook() {  # hook <file> <stdin-json>  → stdout; exit code in HOOK_RC
    local out
    out=$(printf '%s' "$2" | CLAUDE_PLUGIN_ROOT="${NPLUGIN}" CLAUDE_PROJECT_DIR="${NPROJ}" \
          bash "${PLUGIN_ROOT}/hooks/$1" 2>"${TMP}/err")
    HOOK_RC=$?
    printf '%s' "${out}"
}

# 3. UTF-8 through the config reader
TITLE=$("${GIOVANNI_PY}" "${PLUGIN_ROOT}/scripts/gconfig.py" --repo "${NPROJ}" get inbox.title 2>/dev/null | tr -d '\r')
if [ "${TITLE}" = "Přehled dne" ]; then ok "config with non-ASCII text reads as UTF-8"; else bad "config with non-ASCII text reads as UTF-8" "got: ${TITLE}"; fi

# 4. every hook exits 0 on an empty event
for h in "${PLUGIN_ROOT}"/hooks/*.sh; do
    name=$(basename "${h}")
    hook "${name}" '{}' >/dev/null
    if [ "${HOOK_RC}" -eq 0 ]; then ok "hook ${name} exits 0"; else bad "hook ${name} exits 0" "rc=${HOOK_RC} $(head -2 "${TMP}/err")"; fi
done

# 5. hooks do their job
"${GIOVANNI_PY}" "${PLUGIN_ROOT}/scripts/inbox.py" --repo "${NPROJ}" add --kind test --text "Ověřit lhůtu" --key smoke:1 >/dev/null 2>&1
OUT=$(hook session-start-inbox.sh '{}')
case "${OUT}" in *INBOX*"Ověřit lhůtu"*) ok "session-start shows the inbox (UTF-8 intact)" ;; *) bad "session-start shows the inbox" "${OUT:0:200}" ;; esac

OUT=$(hook pre-edit-confirm.sh "{\"tool_name\":\"Edit\",\"tool_input\":{\"file_path\":$("${GIOVANNI_PY}" "${PLUGIN_ROOT}/hooks/lib/hookutil.py" system "${NPROJ}/knowledge/k.md" | sed 's/^{"systemMessage": //; s/}$//')}}")
case "${OUT}" in *'"ask"'*) ok "confirm path asks before an edit" ;; *) bad "confirm path asks before an edit" "${OUT:0:200}" ;; esac

hook git-own-changes-guard.sh '{"tool_name":"Bash","tool_input":{"command":"git add -A"}}' >/dev/null
RC_ALL=${HOOK_RC}
hook git-own-changes-guard.sh '{"tool_name":"Bash","tool_input":{"command":"git add memory/x.md"}}' >/dev/null
if [ "${RC_ALL}" -eq 2 ] && [ "${HOOK_RC}" -eq 0 ]; then ok "own-changes guard stops git add -A, not a named path"; else bad "own-changes guard stops git add -A, not a named path" "rc=${RC_ALL}/${HOOK_RC} $(head -2 "${TMP}/err")"; fi

OUT=$(hook prompt-correction.sh '{"prompt":"ne, příště to napiš jinak"}')
case "${OUT}" in *"LEARNING LOOP"*) ok "a correction is noticed (Czech marker)" ;; *) bad "a correction is noticed" "${OUT:0:200}" ;; esac

printf 'změna\n' > "${PROJ}/memory/x.md"
COMMITTED=0
for _ in $(seq 1 20); do
    # As at the end of every turn: a backup that finds the one before it still running leaves
    # the file to the next.
    hook stop-autocommit.sh '{}' >/dev/null
    sleep 1
    if git -C "${PROJ}" cat-file -e HEAD:memory/x.md 2>/dev/null; then COMMITTED=1; break; fi
done
if [ "${COMMITTED}" -eq 1 ]; then ok "background autocommit commits working state"; else bad "background autocommit commits working state" "$(git -C "${PROJ}" status --short | head -3)"; fi

# git hooks follow a plugin update: session start replaces an installed Giovanni
# pre-commit hook that is no longer the shipped one, and leaves a foreign hook alone.
HOOKS_DIR="${PROJ}/.git/hooks"
mkdir -p "${HOOKS_DIR}"
printf '#!/usr/bin/env bash\n# Giovanni pre-commit — installed by scripts/install-hooks.sh.\n# (an older release)\nexit 0\n' > "${HOOKS_DIR}/pre-commit"
hook session-start-digest.sh '{}' >/dev/null
if cmp -s "${HOOKS_DIR}/pre-commit" "${PLUGIN_ROOT}/scripts/git-hooks/pre-commit"; then
    ok "session start refreshes an outdated Giovanni pre-commit hook"
else
    bad "session start refreshes an outdated Giovanni pre-commit hook" "$(head -3 "${HOOKS_DIR}/pre-commit" | tr '\n' ' ')"
fi
printf '#!/usr/bin/env bash\n# a hook from somebody else\nexit 0\n' > "${HOOKS_DIR}/pre-commit"
hook session-start-digest.sh '{}' >/dev/null
if grep -q "from somebody else" "${HOOKS_DIR}/pre-commit"; then
    ok "session start leaves a foreign pre-commit hook alone"
else
    bad "session start leaves a foreign pre-commit hook alone" "the hook was overwritten"
fi

echo ""
echo "Passed: ${PASS}  Failed: ${FAIL}"
[ "${FAIL}" -eq 0 ]
