"""Lint rule: the files that are read whole have a byte cap.

Two files are never searched, only read from the first line to the last: the
operating file, at the start of every session, and the audit state, by every
audit. Neither had a cap that held, and both grew in a way nobody saw.

Measured in the implementation this framework came from:

  * `CLAUDE.md` met its target of 200 lines (172) and was 34 KB. Rules had
    moved to one line each, as asked, and the lines had grown to 1,200
    characters. That is about 12,000 tokens before the first question.
  * the audit state was 35 KB, and 16 KB of it was old values: each audit
    wrote its new line and left the previous one below it as `_prev`.

`CLAUDE.md` is measured together with the files it imports (`@path` on a line
of its own), because they are loaded with it. An existing project imports the
operating contract that way.

What the rule cannot do is stop somebody from raising the cap. In the source
that was the answer on the very first day. It is a line in a diff, which is
more than the growth ever was.
"""

import re

CHECK_ID = "control-file-size"
SEVERITY = "high"

IMPORT_RE = re.compile(r"^@(?!~|/)(\S+)\s*$", re.M)


def _size(path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def run(ctx) -> None:
    contract = ctx.repo / "CLAUDE.md"
    if contract.is_file():
        limit = int(ctx.config["claude_md_limit_bytes"])
        imported = IMPORT_RE.findall(contract.read_text(encoding="utf-8", errors="replace"))
        size = _size(contract) + sum(_size(ctx.repo / p) for p in set(imported))
        if size > limit:
            shown = "CLAUDE.md" + (f" with {', '.join(sorted(set(imported)))}" if imported else "")
            ctx.add(SEVERITY, CHECK_ID,
                    f"{shown} = {size} bytes (max {limit}), read whole at every session start. Cut each rule "
                    "to one line with a pointer; the reason goes to docs/invariants.md § Behavioral rules.")

    state = ctx.memory_dir() / "audit_state.md"
    limit = int(ctx.config["audit_state_limit_bytes"])
    if _size(state) > limit:
        ctx.add(SEVERITY, CHECK_ID,
                f"{ctx.config['memory_dir']}/audit_state.md = {_size(state)} bytes (max {limit}). One line per key: "
                "when an audit writes a new value, the old line goes to memory/archive/<YYYY-MM>.md.")
