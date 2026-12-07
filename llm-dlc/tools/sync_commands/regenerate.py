"""The `sync.py regenerate` command."""
from __future__ import annotations

from sync_interfaces import Services

import sys
import json


def run(services: Services, args: list[str]) -> int:
    if args:
        print("usage: sync.py regenerate", file=sys.stderr)
        return 2
    rollups = {services.traces.INDEX, services.traces.TRACES_README, services.traces.METRICS_ROLLUP, services.traces.loops_data_path(), services.traces.loops_page_path()}
    conflicted = services.repo.conflicted_paths()
    inputs = [p for p in conflicted if (services.repo.REPO / p).resolve() not in rollups and (services.repo.REPO / p).resolve() != services.traces.CHANGES_README
              and (services.repo.REPO / p).resolve().is_relative_to(services.traces.TRACES)]
    from trace_publication import merged_manifests
    for path, manifest in merged_manifests(services.repo.REPO, services.repo.jj, inputs, services.traces.log_url):
        services.state.write_if_changed(services.repo.REPO / path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        if path in inputs:
            inputs.remove(path)
    inputs, reasons = services.traces.rendered_again(inputs)
    if inputs:
        print("not regenerated: these session files are in conflict, and the generated files are read from them:",
              *(f"  {p}" for p in inputs), *reasons, sep="\n", file=sys.stderr)
        return 1
    readme_conflicted = any((services.repo.REPO / p).resolve() == services.traces.CHANGES_README for p in conflicted)
    if readme_conflicted:
        text = services.traces.CHANGES_README.read_text()
        start, end = text.find(services.traces.INDEX_BEGIN), text.rfind(services.traces.INDEX_END)
        hunks = [m.start() for m in services.traces.CONFLICT_MARKER_RE.finditer(text)]
        if 0 <= start < end and all(start < at < end for at in hunks):
            services.state.atomic_write(services.traces.CHANGES_README, text[:start + len(services.traces.INDEX_BEGIN)] + "\n" + text[end:])  # write_index fills it
    services.traces.write_index()
    for line in services.operations.adopt_logs():  # the merged sessions' logs, stored only in the workspace they ran in
        print(f"took {line}")
    left = services.repo.conflicted_paths()
    resolved = [p for p in conflicted if p not in left]
    for p in resolved:
        print(f"regenerated: {p}")
    if left:
        print("still in conflict (not generated files, or README.md outside its index table):",
              *(f"  {p}" for p in left), sep="\n", file=sys.stderr)
        return 1
    print("no conflict left" if conflicted else "regenerated; there was no conflict")
    return 0
