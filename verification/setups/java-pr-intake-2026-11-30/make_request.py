#!/usr/bin/env python3
"""make_request.py: write request.json beside this file, the one setup request of
llm-dlc/loops/java-pr-intake-2026-11-30-brief.md (the /run-setup skill, jobs/setup.py).

Every revision is copied from the brief by this script, never retyped: each case heading `## OWNER/REPO#N · ...`
and, in its paragraph **Change and revisions.**, the landed pair in one of the brief's four phrasings
(`Before `P`, landed `F``, `Compare `P` with landed `F``, `The landed pair is `P` → `F``, `Landed pair `P` → `F``).
The case label is REPO-N (a label of this setup, not an example id). Both sides of every pair are pinned (`parent`,
`fix`); the submitted head and the target tip the brief also names are not, since no claim compares them (the brief
records them separately).

    python3 verification/setups/java-pr-intake-2026-11-30/make_request.py

Stage 1 (this version) asks for the pins alone: 13 of the 14 distinct revisions were not in this machine's mirrors
of apache/kafka, apache/lucene and google/guava, so the pin job fetches them from each project's own GitHub
repository (both organisations are on the machine's list). The tasks are added once the trees can be read here.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BRIEF = ROOT / "llm-dlc/loops/java-pr-intake-2026-11-30-brief.md"
BATCH = "java-pr-intake-2026-11-30"

HEADING = re.compile(r"^## (\S+)/(\S+)#(\d+) · .*?\n\n\*\*Change and revisions\.\*\*(.*?)\n", re.M | re.S)
C = r"`([0-9a-f]{40})`"
PAIRS = (re.compile(rf"Before {C}, landed {C}"),
         re.compile(rf"Compare {C} with landed {C}"),
         re.compile(rf"[Ll]anded pair (?:is )?{C} → {C}"))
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
    if len(found) != 10:
        raise SystemExit(f"the brief has {len(found)} cases, not 10")
    return found


def main() -> None:
    brief_cases = cases_of_brief()
    owners = {}
    for c in brief_cases:
        owners.setdefault(c["repo"], c["owner"])
    sources = [{"name": repo, "mirror": f"~/.cache/in-the-loop/git-mirrors/{repo}.git", "url": f"https://github.com/{owner}/{repo}.git"}
               for repo, owner in owners.items()]
    jdks = {"11": "11.0.33.0+10-tem", "17": "17.0.21.0+9-tem", "21": "21.0.13.0+9-tem", "25": "25.0.5.0+8-tem"}
    tools = [{"id": f"jdk-{v}", "kind": "jdk", "path": f"~/.sdkman/candidates/java/{name}"} for v, name in jdks.items()]
    tools.append({"id": "maven-3.10.0", "kind": "tree", "path": "~/.sdkman/candidates/maven/3.10.0"})
    cases = [{"case": f"{c['repo']}-{c['number']}", "source": c["repo"],
              "pullRequest": f"https://github.com/{c['owner']}/{c['repo']}/pull/{c['number']}",
              "revisions": {"fix": c["fix"], "parent": c["parent"]}, "tasks": []} for c in brief_cases]
    request = {
        "schema": "itl-setup-request/v1",
        "batch": BATCH,
        "created": "2026-12-01T17:00:00+00:00",
        "title": "Setup for the Java PR intake brief of 30 November 2026: 10 merged pull requests (Kafka, Lucene, Guava), "
                 "both pins of each",
        "askedBy": "the setup agent of llm-dlc/loops/java-pr-intake-2026-11-30-brief.md (Claude Opus 5.5), following the /run-setup skill's steps",
        "sources": sources,
        "keys": "~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys",
        "resolveFrom": RESOLVE,
        "pinNetwork": "fetch",
        "pinResources": {"cpus": 2, "memory": "4G", "duration": "60m"},
        "tools": tools,
        "operation": {
            "base": {"path": "/usr/share/base-files",
                     "why": "No cache of an earlier campaign: each pin's tree comes from the bare mirror by its commit id, every dependency "
                            "through the door (this machine's S-batch mirror first), and each Gradle distribution as a pinned input in the view."},
            "view": {"env": "JPI_VIEW"},
            "rounds": 6,
            "describes": {"platform": "linux-x86_64", "start": "empty dependency caches, the S batch's mirror first"},
        },
        "cases": cases,
    }
    (HERE / "request.json").write_text(json.dumps(request, indent=1, ensure_ascii=False) + "\n")
    print(f"{HERE / 'request.json'}: {len(cases)} cases, {len(sources)} sources, {len(tools)} tools")


if __name__ == "__main__":
    main()
