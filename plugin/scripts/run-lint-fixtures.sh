#!/usr/bin/env bash
# scripts/run-lint-fixtures.sh — self-test for scripts/lint.sh + lint.py
#
# Iterates every scripts/lint-fixtures/<check-id>/{pass,fail}*/ directory,
# runs lint with that fixture as LINT_REPO_ROOT scoped to the matching check,
# asserts: pass → exit 0, fail → exit 1. A check that can fail in a second way
# has a second directory, fail-<what>/.
#
# Per-check env overrides (GIOVANNI_*) keep fixtures compact — e.g. l1-size
# runs with a 7-line warn / 9-line critical limit so the fixture doesn't need
# 400 lines of filler.
#
# Returns 0 if all fixtures behave as expected, 1 otherwise.
#
# New rule ⇒ new fixture suite: see scripts/lint-fixtures/README.md.

set -uo pipefail

# A push from a linked worktree hands its hooks GIT_DIR. A test that makes a repository of its own
# would then write into the one being pushed, so git's variables end here.
unset $(git rev-parse --local-env-vars 2>/dev/null)

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
REPO_ROOT="$(dirname "${SCRIPT_DIR}")"
FIXTURES="${SCRIPT_DIR}/lint-fixtures"

PASS_COUNT=0
FAIL_COUNT=0

run_one() {
    local check_id="$1"
    local variant="$2"   # pass | fail | fail-<what>
    local target="${FIXTURES}/${check_id}/${variant}"
    [ -d "${target}" ] || return 0

    # Per-check env overrides so fixtures can stay compact.
    local -a env_overrides=()
    case "${check_id}" in
        l1-size)
            env_overrides=(GIOVANNI_L1_LIMIT=7 GIOVANNI_L1_LIMIT_CRITICAL=9)
            ;;
        l1-strikethrough-ratio)
            env_overrides=(GIOVANNI_STRIKE_RATIO_MAX=0.10)
            ;;
        l1-byte-size)
            env_overrides=(GIOVANNI_L1_LIMIT_BYTES=200)
            ;;
        digest-state-size)
            env_overrides=(GIOVANNI_DIGEST_STATE_LIMIT_BYTES=600 GIOVANNI_DIGEST_STATE_ENTRY_LIMIT_BYTES=200)
            ;;
        control-file-size)
            env_overrides=(GIOVANNI_CLAUDE_MD_LIMIT_BYTES=300 GIOVANNI_AUDIT_STATE_LIMIT_BYTES=150)
            ;;
        silence-counter-verified)
            # Pinned clock: the pass fixture's stamps are fresh only relative to this date.
            env_overrides=(GIOVANNI_SNAPSHOT_DATE=2026-05-20)
            ;;
        topic-shard-stale)
            # Pinned clock: the pass shard's last_touch (2026-09-11) is fresh only relative
            # to this date; the fail shard (2020-01-01) is stale against any date.
            env_overrides=(GIOVANNI_SNAPSHOT_DATE=2026-09-20)
            ;;
    esac

    local exit_code=0
    if [ "${#env_overrides[@]}" -gt 0 ]; then
        env "${env_overrides[@]}" LINT_REPO_ROOT="${target}" \
            bash "${REPO_ROOT}/scripts/lint.sh" --check "${check_id}" > /dev/null 2>&1 \
            || exit_code=$?
    else
        LINT_REPO_ROOT="${target}" \
            bash "${REPO_ROOT}/scripts/lint.sh" --check "${check_id}" > /dev/null 2>&1 \
            || exit_code=$?
    fi

    local expected
    case "${variant}" in
        pass*) expected=0 ;;
        *)     expected=1 ;;
    esac

    if [ "${exit_code}" -eq "${expected}" ]; then
        printf "  ok    %s/%s\n" "${check_id}" "${variant}"
        PASS_COUNT=$((PASS_COUNT + 1))
    else
        printf "  FAIL  %s/%s — expected exit %d, got %d\n" \
            "${check_id}" "${variant}" "${expected}" "${exit_code}"
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
}

echo "Lint fixture self-test"
echo ""

for fixture_dir in "${FIXTURES}"/*/; do
    [ -d "${fixture_dir}" ] || continue
    check_id=$(basename "${fixture_dir}")
    for variant_dir in "${fixture_dir}"pass*/ "${fixture_dir}"fail*/; do
        [ -d "${variant_dir}" ] && run_one "${check_id}" "$(basename "${variant_dir}")"
    done
done

# Decision and replay tests. Not lint fixtures, but they ride the same gate (pre-push + CI):
# a hook that decides on names or on the text of a command has to be re-checked when they move, and a
# script that is the only writer of a ledger has to replay the sequence it was written for.
echo ""
echo "Decision and replay tests"
echo ""
. "${REPO_ROOT}/hooks/lib/env.sh"
HOOK_TESTS="test-external-write-gate.py test-git-own-changes-guard.py test-digest-items.py test-transcript-ledger.py test-send-queue.py test-config.py"
RESULTS=$(mktemp -d)
# Every test gets a decoy as GIT_DIR: one that forgets to clear its environment shows here and not
# in somebody's repository.
git init -q "${RESULTS}/decoy"
decoy() { find "${RESULTS}/decoy" -type f -exec cksum {} + | sort; }
DECOY=$(decoy)
for hook_test in ${HOOK_TESTS}; do      # side by side: they share nothing, and this runs at every push
    ( GIT_DIR="${RESULTS}/decoy/.git" "${GIOVANNI_PY}" "${SCRIPT_DIR}/${hook_test}" > "${RESULTS}/${hook_test}.out" 2>&1; echo $? > "${RESULTS}/${hook_test}.exit" ) &
done
wait
for hook_test in ${HOOK_TESTS}; do
    sed 's/^/  /' "${RESULTS}/${hook_test}.out"
    if [ "$(cat "${RESULTS}/${hook_test}.exit")" = "0" ]; then
        PASS_COUNT=$((PASS_COUNT + 1))
    else
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
done
if [ "$(decoy)" != "${DECOY}" ]; then
    echo "  a test wrote into the repository that GIT_DIR names: it has to drop GIT_* before it calls git"
    FAIL_COUNT=$((FAIL_COUNT + 1))
fi
rm -rf "${RESULTS}"

echo ""
echo "Passed: ${PASS_COUNT}  Failed: ${FAIL_COUNT}"
[ "${FAIL_COUNT}" -gt 0 ] && exit 1
exit 0
