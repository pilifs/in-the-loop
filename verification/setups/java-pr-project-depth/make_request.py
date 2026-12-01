#!/usr/bin/env python3
"""make_request.py: write request.json beside this file, the one setup request of
llm-dlc/loops/java-pr-project-depth-brief.md (the /run-setup skill, jobs/setup.py).

Every revision is copied from the brief by this script, never retyped: each case heading `## OWNER/REPO#N · ...`
and, in its paragraph **Change and revisions.**, either `Compare parent `P` with landed `F`` or
`Landed comparison [P → F](...)`. The case label is REPO-N (a label of this setup, not an example id). Both sides
of every pair are pinned (`parent`, `fix`); the submitted head and the target tip the brief also names are not,
since no claim compares them (the brief records them separately).

    python3 verification/setups/java-pr-project-depth/make_request.py

Stage 1 (this version) asks for the pins alone: 82 of the 100 revisions are not in this machine's mirrors, so the
pin job fetches them from each project's own GitHub repository, and the build files the tasks depend on can then
be read from the mirrors.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BRIEF = ROOT / "llm-dlc/loops/java-pr-project-depth-brief.md"
BATCH = "java-pr-project-depth"

HEADING = re.compile(r"^## (\S+)/(\S+)#(\d+) · .*?\n\n\*\*Change and revisions\.\*\*(.*?)\n", re.M | re.S)
PAIRS = (re.compile(r"Compare parent `([0-9a-f]{40})` with landed `([0-9a-f]{40})`"),
         re.compile(r"Landed comparison \[([0-9a-f]{40}) → ([0-9a-f]{40})\]"))
RESOLVE = ["file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/",
           "https://repo.maven.apache.org/maven2/",
           "https://plugins.gradle.org/m2/"]


def cases_of_brief() -> list[dict]:
    found = []
    for owner, repo, number, paragraph in HEADING.findall(BRIEF.read_text()):
        pair = next((m for m in (p.search(paragraph) for p in PAIRS) if m), None)
        if not pair:
            raise SystemExit(f"{owner}/{repo}#{number}: no parent and landed commit in its paragraph")
        found.append({"owner": owner, "repo": repo, "number": int(number), "parent": pair.group(1), "fix": pair.group(2)})
    if len(found) != 50:
        raise SystemExit(f"the brief has {len(found)} cases, not 50")
    return found


def main() -> None:
    brief_cases = cases_of_brief()
    owners = {}
    for c in brief_cases:
        owners.setdefault(c["repo"], c["owner"])
    sources = [{"name": repo, "mirror": f"~/.cache/in-the-loop/git-mirrors/{repo}.git", "url": f"https://github.com/{owner}/{repo}.git"}
               for repo, owner in owners.items()]
    cases = [{"case": f"{c['repo']}-{c['number']}", "source": c["repo"],
              "pullRequest": f"https://github.com/{c['owner']}/{c['repo']}/pull/{c['number']}",
              "revisions": {"fix": c["fix"], "parent": c["parent"]}, "tasks": []} for c in brief_cases]
    request = {
        "schema": "itl-setup-request/v1",
        "batch": BATCH,
        "created": "2026-12-01T10:00:00+00:00",
        "title": "Setup for the Java project-depth brief: 50 merged pull requests across 8 repositories, both pins of each, "
                 "built with their landed tests run at the fix and at the parent",
        "askedBy": "the setup agent of llm-dlc/loops/java-pr-project-depth-brief.md (Claude Opus 5.5), following the /run-setup skill's steps",
        "sources": sources,
        "keys": "~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys",
        "resolveFrom": RESOLVE,
        "pinNetwork": "fetch",
        "pinResources": {"cpus": 2, "memory": "4G", "duration": "90m"},
        "tools": [],
        "operation": {
            "base": {"path": "/usr/share/base-files",
                     "why": "No cache of an earlier campaign: each pin's tree comes from the bare mirror by its commit id and every "
                            "dependency through the door (this machine's S-batch mirror first)."},
            "view": {"env": "JPPD_VIEW"},
            "rounds": 6,
            "describes": {"platform": "linux-x86_64", "start": "empty dependency caches, the S batch's mirror first"},
        },
        "cases": cases,
    }
    (HERE / "request.json").write_text(json.dumps(request, indent=1, ensure_ascii=False) + "\n")
    print(f"{HERE / 'request.json'}: {len(cases)} cases, {len(sources)} sources")


if __name__ == "__main__":
    main()
