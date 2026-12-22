"""Lint rule: digest state is a state file, not a journal.

Every digest run rewrites `digest_state.md`. Nothing should accumulate in it.
The failure is gradual and quiet: each run appends one more note about a
connector that misbehaved, none of them expire, and eventually session start
reads tens of kilobytes to learn one timestamp. Measured elsewhere: 68.5 KB,
cut to 24 KB once rotation existed — and none of the deleted text had been
read by anyone in months.

Two caps. The file cap catches many small entries. The entry cap catches one
large one, and in the source that turned out to be the cause: the file cap
fired twice in four days, each time old entries were rotated out, and the file
came straight back, because a single note about one run was 11 KB, a third of
the file. An entry is a top-level line with the indented lines under it.

Durable connector lessons belong in `digest_sources.md`, which is meant to
accumulate. This file holds timestamps, counters, one sentence per source.
"""

CHECK_ID = "digest-state-size"
LAYER = "digest"
SEVERITY = "medium"


def entries(text: str):
    """Yield (line number, first line, size in bytes) per top-level entry, comments skipped."""
    start, first, size, in_comment = 0, "", 0, False
    for n, line in enumerate(text.splitlines(), 1):
        if in_comment or line.lstrip().startswith("<!--"):
            in_comment = "-->" not in line
            continue
        if not line.strip():
            continue
        if line[0] in " \t" and start:
            size += len(line.encode("utf-8")) + 1
            continue
        if start:
            yield start, first, size
        start, first, size = n, line, len(line.encode("utf-8")) + 1
    if start:
        yield start, first, size


def run(ctx) -> None:
    state = ctx.memory_dir() / "digest_state.md"
    if not state.is_file():
        return
    try:
        raw = state.read_bytes()
    except OSError:
        return
    where = f"{ctx.config['memory_dir']}/digest_state.md"
    limit = int(ctx.config["digest_state_limit_bytes"])
    if len(raw) > limit:
        ctx.add(SEVERITY, CHECK_ID,
                f"{where} = {len(raw) // 1024} KB "
                f"(max {limit // 1024} KB) — state file has turned into a journal. Rotate it: "
                "counters and one-sentence source health stay, per-run notes go, durable "
                "connector lessons move to digest_sources.md.")
    entry_limit = int(ctx.config["digest_state_entry_limit_bytes"])
    for line_no, first, size in entries(raw.decode("utf-8", errors="replace")):
        if size > entry_limit:
            ctx.add(SEVERITY, CHECK_ID,
                    f"{where}:{line_no}: one entry is {size} B (max {entry_limit} B): "
                    f"\"{first.strip()[:60]}\". Move its full text to "
                    f"{ctx.config['memory_dir']}/archive/<YYYY-MM>.md word for word, leave a "
                    "sentence and a pointer here.")
