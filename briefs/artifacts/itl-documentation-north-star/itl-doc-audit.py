#!/usr/bin/env python3
"""Read-only baseline for the in-the-loop documentation renovation.

Run from the checkout with Python 3.10+ and local Git objects.
    python3 /path/to/itl-doc-audit.py HEAD
    python3 /path/to/itl-doc-audit.py BASE TIP --loop-review --json
Each revision is an independent tree. Working copy changes are excluded.
No repository code is imported. No network, rendering, or policy decisions
are needed. Use a full clone. Output contains counts and known path names.
"""
import argparse
from collections import defaultdict
import json
import os
import posixpath
import re
import subprocess

# These are measurements of a few entry points, never an allowed-path list.
PAGES = {
    "CLAUDE.md": ["Verification jobs", "Tests"],
    "GEMINI.md": [],
    "ARCHITECTURE.md": ["The path the project is built around",
                        "How execution changes the next plan", "What is not built yet"],
    "llm-dlc/operating-notes.md": ["A fresh jj workspace"],
    "llm-dlc/README.md": ["Procedure for agents"],
    "jobs/README.md": ["Setup a running case asks for"],
    "engine/cli/README.md": ["Ask a project question"],
}
REGIONS = {"llm-dlc/README.md": ["index"], "examples/README.md": ["examples", "tags"]}

def git(*args):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "--no-replace-objects", *args], env=env)

def page_stats(data, wanted):
    """Source spans for known ATX headings. Ignore ordinary fenced blocks."""
    headings = []
    offset = 0
    fence = None
    for num, line in enumerate(data.splitlines(keepends=True), 1):
        if fence:
            if re.fullmatch(rb" {0,3}" + fence[:1] + rb"{%d,}\s*" % len(fence), line):
                fence = None
        elif m := re.match(rb" {0,3}(`{3,}|~{3,})", line):
            fence = m[1]
        elif m := re.match(rb"^(#{1,6})[ \t]+(.+)", line):
            headings.append((len(m[1]), m[2].strip().decode("utf8", "replace"), num, offset))
        offset += len(line)
    info = {"bytes": len(data), "lines": len(data.splitlines())}
    if wanted:
        info["before_first_h2_bytes"] = next((a[3] for a in headings if a[0] == 2), None)
    for name in wanted:
        hits = [j for j, h in enumerate(headings) if h[1] == name]
        if len(hits) != 1:
            info[name] = {"matches": len(hits)}
            continue
        j = hits[0]
        level, _, num, start = headings[j]
        end = next((h[3] for h in headings[j + 1:] if h[0] <= level), len(data))
        info[name] = {"line": num, "bytes_before": start, "section_bytes": end - start}
    return info

def region_stats(data, names):
    """Probe known full-line markers. A malformed region has no size estimate."""
    spans = []
    for name in names:
        family = b"<!-- " + name.encode() + b":"
        left = family + b"begin"
        right = family + b"end -->"
        start, stop = data.find(left), data.find(right)
        if (data.count(left) != 1 or data.count(right) != 1 or stop <= start
                or (start and data[start - 1:start] != b"\n")
                or data[stop - 1:stop] != b"\n"
                or not data[start:stop].splitlines()[0].endswith(b"-->")
                or data[stop:].splitlines()[0] != right):
            return {"ambiguous": name}
        end = data.find(b"\n", stop)
        spans.append((start, len(data) if end < 0 else end + 1, name))
    spans.sort()
    if any(b > c for (_, b, _), (c, _, _) in zip(spans, spans[1:])):
        return {"ambiguous": "overlap"}
    sizes = {name: b - a for a, b, name in spans}
    return {"marker_inclusive_bytes": sizes, "outside_bytes": len(data) - sum(sizes.values())}

REVIEW = "llm-dlc/tools/loop_review/"
INDEX = REVIEW + "README.md"
FLOW = "How execution changes the next plan"

def references(path, raw, start=1):
    """Match the current front-page check's simple links, limited to one subtree."""
    inside = False
    for n, line in enumerate(raw.decode("utf8", "replace").splitlines(), start):
        if line.lstrip().startswith("```"):
            inside = not inside
        elif not inside:
            for url in re.findall(r"\[[^\]]*\]\(([^)\s]+)\)", line):
                rel = url.partition("#")[0]
                if rel and not re.match(r"^[a-z][a-z0-9+.-]*:", rel):
                    dest = posixpath.normpath(posixpath.join(posixpath.dirname(path), rel))
                    if dest.startswith(REVIEW):
                        yield dest, n

def pilot(blobs, pages, baseline):
    """Which targets would cease to be signposted via the local guide alone?"""
    arch = "ARCHITECTURE.md"
    part = pages.get(arch, {}).get(FLOW, {})
    if baseline is None:
        if "bytes_before" not in part:
            raise SystemExit("Use a first revision with the original architecture section.")
        i = part["bytes_before"]
        rows = references(arch, blobs[arch][i:i + part["section_bytes"]], part["line"])
        baseline = defaultdict(list)
        for target, n in rows:
            baseline[target].append(n)
        if not baseline:
            raise SystemExit("First revision has no loop review targets. Choose an earlier baseline.")
    found = {INDEX} if INDEX in blobs else set()
    for _ in range(2):
        for path in sorted(found):
            if path in blobs:
                found.update(d for d, _ in references(path, blobs[path]))
    return baseline, {
        "guide_present": INDEX in blobs,
        "original_link_occurrences": sum(map(len, baseline.values())),
        "original_distinct_paths": len(baseline),
        "linked_from_guide_within_two_hops_including_self": len(found.intersection(baseline)),
        "unreached_paths_with_original_lines": {d: baseline[d] for d in sorted(set(baseline) - found)},
    }

def audit(ref, review=False, baseline=None):
    tree = git("rev-parse", "--verify", "--end-of-options", ref + "^{tree}").decode().strip()
    families = defaultdict(lambda: {"files": 0, "bytes": 0})
    pages = {}
    blobs = {}
    count = size = links = 0
    for entry in git("ls-tree", "-rlz", "--full-tree", tree).split(b"\0"):
        if not entry:
            continue
        fields, raw = entry.split(b"\t", 1)
        mode, kind, oid, num = fields.split()
        if kind != b"blob" or not raw.lower().endswith(b".md"):
            continue
        if mode == b"120000":
            links += 1
            continue
        path = os.fsdecode(raw)
        parts = path.split("/")
        depth = 2 if parts[0] in {"llm-dlc", "itl", "verification"} else 1
        key = "/".join(parts[:min(depth, len(parts)-1)]) or "(root)"
        if key == "examples" and len(parts) > 2 and re.match(r"^\d+-", parts[1]):
            key = "examples (numbered)"
        families[key]["files"] += 1
        families[key]["bytes"] += int(num)
        count += 1
        size += int(num)
        selected = path in PAGES or path in REGIONS
        if selected or (review and path.startswith(REVIEW)):
            data = git("cat-file", "blob", oid.decode())
            if review and (path == "ARCHITECTURE.md" or path.startswith(REVIEW)):
                blobs[path] = data
            if not selected:
                continue
            pages[path] = page_stats(data, PAGES.get(path, []))
            if path in REGIONS:
                pages[path]["regions"] = region_stats(data, REGIONS[path])
    report = {"ref": ref, "tree": tree, "md_files": count, "bytes": size,
            "excluded_md_symlinks": links, "groups": dict(families), "pages": pages,
            "absent": sorted((PAGES.keys() | REGIONS.keys()) - pages.keys())}
    if review:
        baseline, report["loop_review"] = pilot(blobs, pages, baseline)
    return report, baseline

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("refs", nargs="*", default=["HEAD"])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--loop-review", action="store_true",
                        help="compare links from the first revision's architecture section with each local guide")
    args = parser.parse_args()
    reports = []
    baseline = None
    for ref in args.refs:
        report, baseline = audit(ref, args.loop_review, baseline)
        reports.append(report)
    if args.json:
        print(json.dumps(reports, indent=2, sort_keys=True))
        return
    for report in reports:
        print(f"\n{report['ref']}  tree {report['tree']}")
        print(f"{report['md_files']:,} Markdown files, {report['bytes']:,} bytes, "
              f"{report['excluded_md_symlinks']:,} excluded .md symlinks")
        for group, v in sorted(report["groups"].items(), key=lambda row: -row[1]["bytes"]):
            print(f"  {v['files']:>7,} {v['bytes']:>13,}  {ascii(group)}")
        for path, v in sorted(report["pages"].items()):
            print(f"{path}  {v['bytes']:,} bytes, {v['lines']:,} lines")
            for k, value in v.items():
                if k not in ("bytes", "lines"):
                    print(f"  {k}  {json.dumps(value)}")
        if report["absent"]:
            print("Absent named pages", ", ".join(report["absent"]))
        if "loop_review" in report:
            print("Loop review signposts, paths only. Inspect missing targets individually.")
            print(json.dumps(report["loop_review"], indent=2))

if __name__ == "__main__":
    main()
