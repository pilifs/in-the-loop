"""The `sync.py regenerate` command."""
from __future__ import annotations

import sys
import json


def run(args: list[str], *, CHANGES_README, CONFLICT_MARKER_RE, INDEX, INDEX_BEGIN, INDEX_END, METRICS_ROLLUP, REPO,
        TRACES, TRACES_README, adopt_logs, atomic_write, conflicted_paths, jj, log_url, loops_data_path,
        loops_page_path, rendered_again, write_if_changed, write_index) -> int:
    if args:
        print("usage: sync.py regenerate", file=sys.stderr)
        return 2
    rollups = {INDEX, TRACES_README, METRICS_ROLLUP, loops_data_path(), loops_page_path()}
    conflicted = conflicted_paths()
    inputs = [p for p in conflicted if (REPO / p).resolve() not in rollups and (REPO / p).resolve() != CHANGES_README
              and (REPO / p).resolve().is_relative_to(TRACES)]
    from trace_publication import merged_manifests
    for path, manifest in merged_manifests(REPO, jj, inputs, log_url):
        write_if_changed(REPO / path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        if path in inputs:
            inputs.remove(path)
    inputs, reasons = rendered_again(inputs)
    if inputs:
        print("not regenerated: these session files are in conflict, and the generated files are read from them:",
              *(f"  {p}" for p in inputs), *reasons, sep="\n", file=sys.stderr)
        return 1
    readme_conflicted = any((REPO / p).resolve() == CHANGES_README for p in conflicted)
    if readme_conflicted:
        text = CHANGES_README.read_text()
        start, end = text.find(INDEX_BEGIN), text.rfind(INDEX_END)
        hunks = [m.start() for m in CONFLICT_MARKER_RE.finditer(text)]
        if 0 <= start < end and all(start < at < end for at in hunks):
            atomic_write(CHANGES_README, text[:start + len(INDEX_BEGIN)] + "\n" + text[end:])  # write_index fills it
    write_index()
    for line in adopt_logs():  # the merged sessions' logs, stored only in the workspace they ran in
        print(f"took {line}")
    left = conflicted_paths()
    resolved = [p for p in conflicted if p not in left]
    for p in resolved:
        print(f"regenerated: {p}")
    if left:
        print("still in conflict (not generated files, or README.md outside its index table):",
              *(f"  {p}" for p in left), sep="\n", file=sys.stderr)
        return 1
    print("no conflict left" if conflicted else "regenerated; there was no conflict")
    return 0
