"""The `sync.py regenerate` command."""
from __future__ import annotations

import sys
import json


def run(sync, args: list[str]) -> int:
    """After a merge: rewrite the files generated from the per-session files (index.json,
    traces/README.md, traces/metrics.json, traces/loops.json, traces/loops.md, and README.md's
    index table), whether or not they conflict. Two lines that each committed a session conflict in
    the first four, and in the loops' two when either ran a loop, and a clean textual
    merge of them can still be wrong; every input (a session's manifest and metrics.json) is in a
    directory of its own, so it merges cleanly and regenerating is always the right resolution.
    The decision views (llm-dlc/decisions/*.md) are rewritten from their records the same way.
    One session that both lines committed for is one session still: its manifest is the union of the two
    (trace_publication.union), and its summary.md and metrics.json, which each line rendered from its own snapshot
    when both met the session after they parted, are rendered again from that manifest (rendered_again).
    A conflict anywhere else is left for a person or an agent and listed, and so is one in
    README.md outside its index table: nothing is regenerated then if a session file conflicts,
    since its outputs would be read from conflict markers. A decision record in conflict keeps its
    view as it is, and both are listed. Exits 0 when no conflict is left."""
    if args:
        print("usage: sync.py regenerate", file=sys.stderr)
        return 2
    rollups = {sync.INDEX, sync.TRACES_README, sync.METRICS_ROLLUP, sync.loops_data_path(), sync.loops_page_path()}
    conflicted = sync.conflicted_paths()
    inputs = [p for p in conflicted if (sync.REPO / p).resolve() not in rollups and (sync.REPO / p).resolve() != sync.CHANGES_README
              and (sync.REPO / p).resolve().is_relative_to(sync.TRACES)]
    from trace_publication import merged_manifests
    for path, manifest in merged_manifests(sync.REPO, sync.jj, inputs, sync.log_url):
        sync.write_if_changed(sync.REPO / path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        if path in inputs:
            inputs.remove(path)
    inputs, reasons = sync.rendered_again(inputs)
    if inputs:
        print("not regenerated: these session files are in conflict, and the generated files are read from them:",
              *(f"  {p}" for p in inputs), *reasons, sep="\n", file=sys.stderr)
        return 1
    readme_conflicted = any((sync.REPO / p).resolve() == sync.CHANGES_README for p in conflicted)
    if readme_conflicted:
        text = sync.CHANGES_README.read_text()
        start, end = text.find(sync.INDEX_BEGIN), text.rfind(sync.INDEX_END)
        hunks = [m.start() for m in sync.CONFLICT_MARKER_RE.finditer(text)]
        if 0 <= start < end and all(start < at < end for at in hunks):
            sync.atomic_write(sync.CHANGES_README, text[:start + len(sync.INDEX_BEGIN)] + "\n" + text[end:])  # write_index fills it
    sync.write_index()
    for line in sync.adopt_logs():  # the merged sessions' logs, stored only in the workspace they ran in
        print(f"took {line}")
    left = sync.conflicted_paths()
    resolved = [p for p in conflicted if p not in left]
    for p in resolved:
        print(f"regenerated: {p}")
    if left:
        print("still in conflict (not generated files, or README.md outside its index table):",
              *(f"  {p}" for p in left), sep="\n", file=sys.stderr)
        return 1
    print("no conflict left" if conflicted else "regenerated; there was no conflict")
    return 0
