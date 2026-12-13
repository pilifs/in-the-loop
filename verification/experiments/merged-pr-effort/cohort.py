"""Reconstruct brief 09's prior exposures and sample without showing the sampler answers."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(HERE.parent / "merged-pr-discovery")]
import catalog
import earlier_work
import effort_policy
import merge_intake
from merge_provider import digest, instant
import project_pr


FREEZE = "59a0d46b0ca4a8cd2e5399f3fd5521aaa095e2a1"
LOOPS = "llm-dlc/loops/"
EXPERIMENTS = "verification/experiments/"
CORE = "fasterxml/jackson-core"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def _scratch():
    given = os.environ.get("TMPDIR")
    if given and not Path(given).resolve().is_relative_to(Path("/tmp").resolve()):
        base = Path(given)
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / "in-the-loop" / "tmp"
    base.mkdir(parents=True, exist_ok=True)
    return base


def policy_config(plan, arm):
    """Resolve an arm's effort policy against the frozen history revision."""
    cut = plan["historyRevision"]
    policy_path = (plan[arm].get("effortPolicy") or {}).get("config") or effort_policy.DEFAULT_CONFIG
    with tempfile.TemporaryDirectory(prefix="brief09-", dir=_scratch()) as tmp:
        snap = Path(tmp)
        for rel in {policy_path, "llm-dlc/loops/brief-kinds.json"}:
            merge_intake.local(ROOT, rel)
            dst = snap / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(git("show", f"{cut}:{rel}"))
        return effort_policy.for_request(snap, plan[arm])


def protocol():
    """Only the two files first committed before discovery determine sampling and budgets."""
    for filename in ("protocol.json", "protocol.md"):
        path = HERE / filename
        if path.read_bytes() != git("show", f"{FREEZE}:{path.relative_to(ROOT)}"):
            raise ValueError(f"preregistration differs from the freeze: {filename}")
    plan = json.loads((HERE / "protocol.json").read_bytes())
    cut = plan["historyRevision"]
    if git("rev-parse", FREEZE + "^").decode().strip() != cut:
        raise ValueError("the freeze must directly follow the evidence cut")
    for ref in plan["inputs"]:
        merge_intake.local(ROOT, ref["path"])
        if hashlib.sha256(git("show", f"{cut}:{ref['path']}")).hexdigest() != ref["sha256"]:
            raise ValueError(f"intake input changed: {ref['path']}")
    for arm in ("adaptive", "fixed"):
        cfg = policy_config(plan, arm)
        for level in effort_policy.LEVELS:
            resolved = effort_policy.resolve_tier(ROOT, cfg, level)
            if level != "scope" and arm == "fixed" and resolved["invocations"] != plan["baseline"]:
                raise ValueError("fixed wave differs from the frozen proof kinds")
    return plan


def commissioned(cut):
    """Index identities across labels, retaining the original sources at the evidence cut."""
    by_case = defaultdict(set)
    sources = {}

    def read(path):
        raw = git("show", f"{cut}:{path}")
        sources[path] = hashlib.sha256(raw).hexdigest()
        return raw

    def add(url, label):
        owner, repo, number = project_pr.identity(url)
        by_case[f"{owner}/{repo}#{number}"].add(label)

    for label, family in (("03", "event-driven-commits-hardening"),
                          ("05", "first-attempt-evidence-hardening"),
                          ("07", "in-the-loop-continuous-merged-pr-verific"),
                          ("08-2", "in-the-loop-merge-intake-hardening-2"),
                          ("transfer", "in-the-loop-concurrency-transfer-10"),
                          ("concurrency", "in-the-loop-concurrency-proof-library")):
        files = git("ls-tree", "-r", "--name-only", cut, "--", LOOPS + "rounds/" + family)
        for name in files.decode().splitlines():
            if "/results/" in name and name.endswith(".json"):
                for member in json.loads(read(name))["members"]:
                    add(member["url"], label)

    for item in json.loads(read(EXPERIMENTS + "pr-first-attempt-evidence/reviews.json")):
        add(item["url"], "04")
    for item in json.loads(read(EXPERIMENTS + "brief-phases/barriers.json"))["historical"]["positions"]:
        add(item["url"], "17")
    forecast = json.loads(read(LOOPS + "rounds/apache-kafka-30-pr-project-affinity/forecast.json"))
    for wave in forecast["rounds"]:
        for item in wave["positions"]:
            add(item["url"], "Kafka")
    for row in earlier_work.cases(read(LOOPS + "proof-follow-ups-brief.md").decode()):
        add(row["url"], "12")

    # Prose-only identifiers and release assignments have no new project registration.
    for name in ("in-the-loop-run-operations-recovery-brief", "02-event-driven-commits",
                 "in-the-loop-lean-kernel-check-brief", "16-durable-brief-records"):
        read(LOOPS + name + "-results.md")
    for key in ("fasterxml/jackson-core#1825", "apache/pulsar#25988",
                "junit-team/junit-framework#6261", "resilience4j/resilience4j#2506"):
        by_case[key].update(("01", "02"))
    by_case["spring-projects/spring-boot#51505"].add("16")
    read(LOOPS + "14-transfer-10-round-3-handoff.md")
    for key in ("reactivex/rxjava#8405", "apache/commons-pool#452", "junit-team/junit-framework#6261"):
        by_case[key].add("14")
    read(LOOPS + "18-jvmcontract-enhancements.md")
    for key in ("google/guava#8921", "stleary/json-java#1078", "apache/commons-codec#434",
                "fasterxml/jackson-core#1698", "fasterxml/jackson-core#1772", "apache/commons-collections#731",
                "apache/commons-codec#455", "apache/commons-cli#443"):
        by_case[key].add("18")
    by_case["fasterxml/jackson-databind#6510"].add("07")
    read(LOOPS + "13-proof-backlog-sweep.md")
    for key in ("fasterxml/jackson-dataformats-binary#905", "gradle/gradle#39630",
                "apache/commons-cli#443", "apache/arrow-java#1459", "junit-team/junit-framework#6046",
                "real-logic/agrona#385", "ben-manes/caffeine#1982", "ben-manes/caffeine#1990",
                "ben-manes/caffeine#2028", "fasterxml/jackson-databind#6048", "apache/commons-lang#1519",
                "reactor/reactor-core#4440", "grpc/grpc-java#13083"):
        by_case[key].add("13")
    cards = read(LOOPS + "in-the-loop-lean-live-hardening-5-brief.md").decode()
    lean = re.findall(r"^## (H[1-5] .+)$", cards, re.M)
    if len(lean) != 5:
        raise ValueError("missing Lean disclosure")
    census = {}
    for repo in ("core", "databind"):
        prior = json.loads(read(EXPERIMENTS + f"merged-pr-discovery/{repo}/catalog.json"))
        census[repo] = sorted(map(int, prior["entries"]))
    return {"sourceSha256": sources, "disclosed": {k: sorted(v) for k, v in by_case.items()},
            "census06and07": census, "lean10and11": lean,
            "generated12": ["Commons Codec 1.13 to 1.14 XXH32 stripe",
                            "lz4-java XXH32 releases, example 649 and PR 181",
                            "Jackson Core 1818 decimal release confirmation"],
            "alsoDisclosed": ["13 example 109", "16 embedded inputs and earlier campaign prompts",
                              "18 example 341 and prior checker inputs"]}


def public_evidence(cut, candidates):
    """Read Git objects, never a mutable prompt or a session log. Keep paths, not excerpts."""
    paths = [p for p in catalog.SURFACES if "queue" not in p] + [
        "verification/projects/fasterxml/jackson-core", "verification/setups/*/input-lock.json",
        "verification/setups/*/setup-record.json", "verification/setups/*/cases/*.json",
        "verification/review-candidates.md", "verification/findings.md",
        "llm-dlc/tools/*prompt*", "jobs/profiles/fasterxml/jackson-core.json"]
    pins = defaultdict(set)
    for row in candidates:
        if row["pin"]:
            pins[row["pin"][1][:12].lower()].add(row["number"])
    terms = ["jackson[-_ ]core", "github:3037907:", "(jackson|core)[[:space:]]+#", *pins]
    match = subprocess.run(["git", "grep", "-I", "-l", "-i", "-E", "|".join(terms), cut, "--", *paths],
                           cwd=ROOT, capture_output=True, check=False)
    if match.returncode not in (0, 1):
        raise ValueError("public exposure scan failed")
    direct = re.compile(r"(?:jackson[-_ ]core(?:/pull/|/issues/|[/#-]|\s+#?)|github:3037907:)(\d{3,})\b", re.I)
    shorthand = re.compile(r"\b(?:jackson|core)\s+(#\d+(?:(?:,\s*|\s+and\s+|\s*/\s*)#\d+)*)", re.I)
    by_source = defaultdict(set)
    evidence = defaultdict(list)
    files = match.stdout.decode().splitlines()
    # Use a single Git reader for the matching blobs and discard each text before the next.
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as reader:
        for object_name in files:
            path = object_name.split(":", 1)[1]
            reader.stdin.write((object_name + "\n").encode())
            reader.stdin.flush()
            oid, kind, size = reader.stdout.readline().decode().split()
            raw = reader.stdout.read(int(size))
            if kind != "blob" or reader.stdout.read(1) != b"\n":
                raise ValueError("incomplete exposure object")
            text = path + "\n" + raw.decode(errors="replace")
            hits = set(map(int, direct.findall(text)))
            for group in shorthand.findall(text):
                hits.update(map(int, re.findall(r"#(\d+)", group)))
            for pin, numbers in pins.items():
                if pin in text.lower():
                    hits.update(numbers)
            surface = path.split("/")[0]
            if path.startswith(("llm-dlc/", ".agents/", ".claude/")):
                surface = "prompt or campaign"
            elif path.startswith("verification/"):
                surface = "/".join(path.split("/")[:2])
            by_source[surface].update(hits)
            for row in candidates:
                if row["number"] in hits:
                    evidence[row["identity"]].append({"path": path, "blob": oid})
        reader.stdin.close()
    if reader.returncode:
        raise ValueError("incomplete Git object scan")
    return {"pathspec": paths, "matchingFiles": len(files), "matchingPathsDigest": digest(sorted(files)),
            "interpretation": "Numbers include ambiguous short references. Adjudicate a hit against its source before admission.",
            "numbersBySurface": {k: sorted(v) for k, v in by_source.items() if v},
            "candidateReferences": dict(evidence)}


def disclosures(plan, candidates):
    cut = plan["historyRevision"]
    registry = commissioned(cut)
    index = earlier_work.comparison_index(ROOT, CORE, cut)
    examples = earlier_work.catalog_at(ROOT, CORE, cut)
    public = public_evidence(cut, candidates)
    known = set(registry["census06and07"]["core"])
    labels = {}
    for row in candidates:
        number = row["number"]
        prior = [r["folder"] for r in index if r["number"] == number or
                 (row["pin"] and r["folder"].endswith("/" + "-".join(row["pin"])))]
        explicit = registry["disclosed"].get(f"{CORE}#{number}", [])
        if explicit:
            status = "disclosed"
        elif prior or number in known or public["candidateReferences"].get(row["identity"]):
            status = "preseen"
        else:
            status = "no public hit, isolation pending"
        labels[row["identity"]] = {"status": status, "briefs": explicit, "prior": prior}
    return {"cut": cut, **registry, "coreComparisons": index, "coreExamples": examples,
            "public": public, "exposures": labels}


def sample(plan, rows):
    """Input consists only of identities, frozen routing flags and eligibility decisions."""
    ordered = sorted(rows, key=lambda r: (instant(r["mergedAt"]), r["number"]))
    if len({row["identity"] for row in ordered}) != len(ordered):
        raise ValueError("duplicate sampled merge")
    eligible = {}
    mandatory, other = [], []
    start, end = (instant(t) for t in plan["window"])
    for row in ordered:
        identity = row["identity"]
        if not start <= instant(row["mergedAt"]) < end or identity != f"github:{plan['numericId']}:{row['number']}":
            raise ValueError("identity outside the registered cohort")
        if row["eligible"]:
            if row.get("exposure") in ("disclosed", "preseen", "assisted", "uncertain"):
                raise ValueError("an exposed or uncertain identity cannot be eligible")
            if not row["pin"] or len(row["pin"]) != 2 or row["tier"] not in effort_policy.LEVELS[1:]:
                raise ValueError("an eligible position needs an executable tier and both pins")
            eligible.setdefault(tuple(row["pin"]), row)
        if row["ambiguousOrMixedExclusion"]:
            mandatory.append(identity)
        elif row["cheapOrExcluded"]:
            score = hashlib.sha256(f"{plan['seed']}|{identity}".encode()).hexdigest()
            other.append((score, identity))
    selected = []
    for tier in ("routine", "transfer"):
        first = next((r for r in eligible.values() if r["tier"] == tier), None)
        if first:
            selected.append(first["identity"])
    for row in eligible.values():
        if row["identity"] not in selected:
            selected.append(row["identity"])
    other.sort()
    return {"frame": ordered, "distinctEligible": len(eligible), "selected": selected[:plan["maximumPairs"]],
            "mandatoryAudit": mandatory, "otherAuditFrame": [{"identity": i, "rank": h} for h, i in other],
            "additionalAudit": [i for _, i in other[:plan["additionalAudit"]]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frame", nargs="?", type=Path, help="identity-only sampling frame, omit to reconstruct prior exposures")
    args = parser.parse_args()
    plan = protocol()
    result = sample(plan, json.loads(args.frame.read_bytes())) if args.frame else disclosures(plan, [])
    print(json.dumps(result, sort_keys=True, indent=2))
