#!/usr/bin/env bash
# hooks/lib/env.sh — sourced by every Giovanni hook and shell script. Plain shell.
#
# Two things differ on native Windows (Git Bash) and fail silently there:
#
#   * The interpreter. `python3` is often missing, or is the Microsoft Store
#     stub that prints a message and exits; a python.org install provides
#     `python` and `py` instead. On Windows the first candidate that actually
#     runs hookutil.py wins. Everywhere else it is `python3`, unprobed, so the
#     hooks cost no extra process start on macOS and Linux.
#   * Text encoding. Python's default there is the ANSI code page, so a config
#     or a memory file with non-ASCII text fails to parse and a hook's JSON
#     with non-ASCII text fails to print. PYTHONUTF8=1 fixes both.
#
# GIOVANNI_PYTHON overrides the probe (a name on PATH or an absolute path).
# Sets and exports GIOVANNI_PY.
#
# Below: giovanni_config, the way shell code reads the project's settings.

export PYTHONUTF8=1
GIOVANNI_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"
if [ -z "${GIOVANNI_PY:-}" ]; then
    if [ -n "${GIOVANNI_PYTHON:-}" ]; then
        GIOVANNI_PY="${GIOVANNI_PYTHON}"
    else
        case "$(uname -s 2>/dev/null)" in
            MINGW*|MSYS*|CYGWIN*)
                for candidate in python3 python py; do
                    if command -v "${candidate}" >/dev/null 2>&1 \
                        && [ "$("${candidate}" "${GIOVANNI_LIB_DIR}/hookutil.py" ping 2>/dev/null | tr -d '\r')" = "ok" ]; then
                        GIOVANNI_PY="${candidate}"
                        break
                    fi
                done
                ;;
        esac
        GIOVANNI_PY="${GIOVANNI_PY:-python3}"
    fi
fi
export GIOVANNI_PY

# giovanni_config <project root> [<NAME>=<default>...]
#
# The project's settings for shell code. Sets KNOWLEDGE_DIR, MEMORY_DIR, DELIVERABLES_DIR,
# CONSTITUTION_FILE and L1_FILE, and each further NAME, a key of docs/governance.config.yaml in
# capitals. The value comes from GIOVANNI_<NAME> in the environment, then from the config, then
# it is the default. Scripts used to read the environment and the default only: a project that
# renamed a folder in its config had a map nobody refreshed and a lint that called it clean.
#
# The file is read by the parser the lint uses. Without PyYAML, or when the file cannot be read,
# the defaults apply. The five names above are exported, so that a generator started from here
# does not read the file again. So call it for the tree the rest of the script works on.
GIOVANNI_LAYOUT="KNOWLEDGE_DIR=knowledge MEMORY_DIR=memory DELIVERABLES_DIR=deliverables CONSTITUTION_FILE=constitution.md L1_FILE=CLAUDE_MEMORY.md"
giovanni_config() {
    local root="$1" pair var ask=""
    shift
    set -- ${GIOVANNI_LAYOUT} "$@"
    for pair in "$@"; do
        var="GIOVANNI_${pair%%=*}"
        [ -n "${!var:-}" ] || ask="${ask} ${pair%%=*}"
    done
    if [ -n "${ask}" ] && [ -f "${root}/docs/governance.config.yaml" ]; then
        giovanni_vars config "${root}" ${ask}
    fi
    for pair in "$@"; do
        var="GIOVANNI_${pair%%=*}"
        printf -v "${pair%%=*}" '%s' "${!var:-${pair#*=}}"
    done
    export GIOVANNI_KNOWLEDGE_DIR GIOVANNI_MEMORY_DIR GIOVANNI_DELIVERABLES_DIR GIOVANNI_CONSTITUTION_FILE GIOVANNI_L1_FILE
}

# giovanni_edited_file <project root>
#
# For the hooks that run after every edit: FILE is the edited file, from the event on stdin, the
# rest is giovanni_config. One Python start does both.
giovanni_edited_file() {
    FILE=""
    giovanni_vars edited-file "$1" ${GIOVANNI_LAYOUT}
    giovanni_config /dev/null       # the file is read; this fills in the defaults
}

# giovanni_now
#
# "Now" for a time check, in epoch seconds. A frozen project names its day (snapshot_date), and
# its age counts to the end of that day, as in the lint. Ask giovanni_config for SNAPSHOT_DATE=
# first.
giovanni_now() {
    [ -n "${SNAPSHOT_DATE:-}" ] \
        && "${GIOVANNI_PY}" "${GIOVANNI_LIB_DIR}/hookutil.py" epoch iso "${SNAPSHOT_DATE}T23:59:59Z" 2>/dev/null \
        || date -u +%s
}

# The NAME=value lines of a hookutil.py subcommand, as shell variables.
giovanni_vars() {
    local lines line
    lines=$("${GIOVANNI_PY}" "${GIOVANNI_LIB_DIR}/hookutil.py" "$@" | tr -d '\r') || true
    while IFS= read -r line; do
        case "${line}" in *=*) printf -v "${line%%=*}" '%s' "${line#*=}" ;; esac
    done <<< "${lines}"
}
