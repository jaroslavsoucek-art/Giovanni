#!/usr/bin/env bash
# scripts/generator-lib.sh — what build-memory-map.sh and build-knowledge-index.sh share.
# Sourced, not run. Expects REPO_ROOT and the cwd to be the project root.
#
# WHY ONE PASS. Both generators used to start several processes per file: two git calls for a
# date, one awk per frontmatter field. On a tree of 811 files that took 22.7 s for the MAP and
# 16.5 s for the INDEX (154 docs). The hook that refreshes them after an edit is killed after
# 10 s, so at about a hundred docs the INDEX would quietly stop refreshing. Now git is asked once
# per directory and one awk reads all the frontmatter: 0.4 s and 3.9 s on the same tree.

# giovanni_config (the project's settings) and the interpreter behind it.
. "$(dirname "${BASH_SOURCE[0]}")/../hooks/lib/env.sh"

# Field separator in the rows below: not whitespace, so `read` keeps empty fields.
GEN_SEP=$'\037'

# up_from <dir>   the way from a folder back to the project root: notes → .. · docs/notes → ../..
up_from() { printf '%s' "$1" | sed 's,[^/][^/]*,..,g'; }

# with_dates <dir>   stdin: absolute paths of files under <dir> (relative to REPO_ROOT)
#                    stdout: path SEP date of the last commit, in the same order
#
# A file with uncommitted changes (staged, working tree, untracked) gets TODAY: it is about to
# be committed, and the generated file has to match what git will say AFTER that commit. Without
# this a pre-commit regen runs one commit behind, and the index is stale the moment it lands.
#
# `log -c` lists a file under a merge only when the merge changed it against every parent, which
# is the commit `git log -1 -- <file>` finds. The date is empty when the pass does not know the
# file (ignored, outside git, a name git has to quote): see last_commit_date.
with_dates() {
    local prefix
    prefix=$(git rev-parse --show-prefix 2>/dev/null || true)
    {
        git -c core.quotepath=off log -c --format='@%ad' --date=short --name-only -- "$1" 2>/dev/null || true
        echo "@uncommitted"
        git status --porcelain -z --no-renames --untracked-files=all -- "$1" 2>/dev/null | tr '\0' '\n'
        echo "@files"
        cat
    } | awk -v prefix="${prefix}" -v skip="$((${#REPO_ROOT} + 2))" -v today="$(date +%F)" -v sep="${GEN_SEP}" '
        function rel(p) { return index(p, prefix) == 1 ? substr(p, length(prefix) + 1) : p }
        $0 == "@uncommitted" { part = 1; next }
        $0 == "@files"       { part = 2; next }
        part == 2            { p = substr($0, skip); print $0 sep ((p in dates) ? dates[p] : ""); next }
        part == 1            { dates[rel(substr($0, 4))] = today; next }
        /^@/                 { date = substr($0, 2); next }
        NF && !(rel($0) in dates) { dates[rel($0)] = date }
    '
}

# last_commit_date <path relative to REPO_ROOT>   the one-file way, for what the pass did not know.
last_commit_date() {
    git log -1 --format='%ad' --date=short -- "$1" 2>/dev/null || echo "-"
}

# frontmatter_rows <field,field,…>   stdin: absolute paths; stdout: path SEP value SEP value …,
#                                    a row per file in the same order, empty for a missing field
#
# The frontmatter is what stands between the first two `---` lines; the first occurrence wins.
frontmatter_rows() {
    local -a files=()
    local f
    while IFS= read -r f; do files+=("${f}"); done
    [ "${#files[@]}" -gt 0 ] || return 0
    awk -v fields="$1" -v sep="${GEN_SEP}" '
        BEGIN { n = split(fields, name, ",") }
        FNR == 1 { fences = 0 }
        fences == 2 { next }
        /^---$/ { fences++; next }
        fences == 1 {
            for (i = 1; i <= n; i++) if ($0 ~ "^" name[i] ":" && !((FILENAME, i) in value)) {
                v = $0
                sub("^" name[i] ":[ \t]*", "", v)
                sub("[ \t]+$", "", v)
                value[FILENAME, i] = v
            }
        }
        END {
            for (a = 1; a < ARGC; a++) {
                row = ARGV[a]
                for (i = 1; i <= n; i++) row = row sep value[ARGV[a], i]
                print row
            }
        }
    ' "${files[@]}"
}
