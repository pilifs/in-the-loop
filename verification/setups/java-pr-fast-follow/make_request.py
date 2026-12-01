#!/usr/bin/env python3
"""make_request.py: write request.json beside this file, the one setup request of
llm-dlc/loops/java-pr-fast-follow-brief.md (the /run-setup skill, jobs/setup.py).

Every revision is copied from the brief by this script, never retyped: each case heading
`## OWNER/REPO#N · ...` and its line `Compare parent `P` with landed `F``. The case label is REPO-N
(a label of this setup, not an example id). Both sides of every pair are pinned (`parent`, `fix`); the
submitted head and the target tip the brief also names are not, since no claim compares them.

    python3 verification/setups/java-pr-fast-follow/make_request.py

Stage 1 (this version) asks for the pins alone: the sources, every pair, the JDKs and Maven this machine
holds. Most of the 100 revisions are not yet in this machine's mirrors (they are older than these pull
requests), so the pin job fetches them from each project's own repository; the tasks and the Gradle
distributions each revision's wrapper names are added once the mirrors hold the trees they are read from.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BRIEF = ROOT / "llm-dlc/loops/java-pr-fast-follow-brief.md"
BATCH = "java-pr-fast-follow"

HEADING = re.compile(r"^## (\S+)/(\S+)#(\d+) · .*?\n\n\*\*Change and revisions\.\*\*(.*?)\n", re.M | re.S)
PAIR = re.compile(r"Compare parent `([0-9a-f]{40})` with landed `([0-9a-f]{40})`")


def cases_of_brief() -> list[dict]:
    found = []
    for owner, repo, number, paragraph in HEADING.findall(BRIEF.read_text()):
        pair = PAIR.search(paragraph)
        if not pair:
            raise SystemExit(f"{owner}/{repo}#{number}: no `Compare parent ... with landed ...` line")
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
    jdks = {"8": "8.0.512.0+9-tem", "11": "11.0.33.0+10-tem", "17": "17.0.21.0+9-tem", "21": "21.0.13.0+9-tem", "25": "25.0.5.0+8-tem"}
    tools = [{"id": f"jdk-{v}", "kind": "jdk", "path": f"~/.sdkman/candidates/java/{name}"} for v, name in jdks.items()]
    tools.append({"id": "maven-3.10.0", "kind": "tree", "path": "~/.sdkman/candidates/maven/3.10.0"})
    cases = []
    for c in brief_cases:
        cases.append({
            "case": f"{c['repo']}-{c['number']}",
            "source": c["repo"],
            "pullRequest": f"https://github.com/{c['owner']}/{c['repo']}/pull/{c['number']}",
            "revisions": {"fix": c["fix"], "parent": c["parent"]},
            "tasks": [],
        })
    request = {
        "schema": "itl-setup-request/v1",
        "batch": BATCH,
        "created": "2026-12-01T04:30:00+00:00",
        "title": "Setup for the Java fast-follow brief: 50 merged pull requests across 14 repositories, both pins of each, "
                 "built with their landed tests run at the fix and at the parent",
        "askedBy": "the setup agent of llm-dlc/loops/java-pr-fast-follow-brief.md (Claude Opus 5.5), following the /run-setup skill's steps",
        "sources": sources,
        "keys": "~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys",
        "resolveFrom": ["file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/",
                        "https://repo.maven.apache.org/maven2/",
                        "https://plugins.gradle.org/m2/"],
        "pinNetwork": "fetch",
        "pinResources": {"cpus": 2, "memory": "4G", "duration": "90m"},
        "tools": tools,
        "cases": cases,
    }
    (HERE / "request.json").write_text(json.dumps(request, indent=1, ensure_ascii=False) + "\n")
    print(f"{HERE / 'request.json'}: {len(cases)} cases, {len(sources)} sources, {len(tools)} tools")


if __name__ == "__main__":
    main()
