"""Join the first transfer study's watcher charges to their original assembly launches."""
from collections import Counter
import json

from . import ROOT, digest
from .capture import LocalTree

FIRST = "verification/experiments/java-pr-proof-transfer-20/first"
ROSTER = FIRST + "/ordinary.json"
ROSTER_SHA256 = "e7da8947806eaa8a7202e314b1a6b27b18690747b981b7d214eae0c6669f5004"
COSTS = FIRST + "/ordinary-costs.json"
SHA256 = "10e5b6a79f4aa83aecbc6d877e207f4106d1af939df30865852d4e8e52518360"


def _base(case, start, stage, info, published):
    """The study's final plan can include work done after launch. Reopen the first leg's tree."""
    tree = LocalTree(ROOT, info["baseCommit"])
    path = f"{case}/plan.json"
    brief = f"{case}/assembly/{start['generation']}/brief.md"
    pair, handoff = f"{case}/comparison.json", f"{case}/handoff.json"
    inputs = tree.read_many([pair] + ([path, brief] if stage != "generate" else [])
                            + ([handoff] if stage == "domain" else []))
    if inputs[pair] != published:
        raise ValueError(f"study comparison changed after launch at {case}")
    if stage == "generate":
        return
    raw = inputs[path]
    comparison = json.loads(published)
    revisions = dict(parent=comparison["before"], fix=comparison["after"])
    if (json.loads(raw)["revisions"] != revisions or digest(inputs[brief]) != start["briefSha256"]
            or stage == "domain" and digest(inputs[handoff]) != start["handoffSha256"]):
        raise ValueError(f"study inputs disagree with first leg of {info['run']}")
    info["planSha256"] = digest(raw)


def read(git, groups):
    """Read one frozen cohort. Its whole-session meters and private prompt files stay out of the join."""
    files = git.read_many([ROSTER, COSTS])
    for path, pin in ((ROSTER, ROSTER_SHA256), (COSTS, SHA256)):
        if path not in files or digest(files[path]) != pin:
            raise ValueError(f"missing or changed transfer study evidence at {path}")
    roster = json.loads(files[ROSTER])["rows"]
    costs = json.loads(files[COSTS])
    if costs["costUnit"] != "USD cents as reported by the watcher":
        raise ValueError("unknown phase charge units")
    cases = [row["report"].removesuffix("/review.md") for row in roster]
    comparisons = git.read_many([f"{case}/comparison.json" for case in cases])
    producers = Counter(e["producer"] for group in groups.values()
                        for (_, action), (_, e) in group.items() if action == "start")
    result = {}
    for case, row, entry in zip(cases, roster, costs["positions"], strict=True):
        generation = row["generation"]
        group = groups.get((case, generation), {})
        stages = {stage for stage, action in group if action == "start"}
        if (row["position"] != entry["position"] or generation in result
                or stages != {p["stage"] for p in entry["phases"]}):
            raise ValueError(f"phase roster differs at position {row['position']}")
        if not stages:  # Position 2 has no recorded phases.
            continue
        path = f"{case}/comparison.json"
        if path not in comparisons or digest(comparisons[path]) != row["files"][path]:
            raise ValueError(f"original comparison differs at {path}")
        by_stage = result[generation] = {}
        for phase in entry["phases"]:
            stage, run, legs = phase["stage"], phase["run"], phase["legs"]
            if (stage in by_stage or producers[run] != 1
                    or any((stage, action) not in group or group[stage, action][1]["producer"] != run
                           for action in ("start", "finish"))
                    or phase["prompt"] != f"llm-dlc/loop-summaries/single-{run}/first.md"
                    or not legs or legs[0]["baseCommit"] != phase["baseCommit"]
                    or phase["costSource"] != "watcher assemblyLedger.phases"
                    or phase["admissions"] != 1 or phase["unknownTurns"] != 0):
                raise ValueError(f"unbound or unsettled phase charge for {run}")
            # first.md precedes feature-loop.sh's added guidance. One charge covers all legs.
            info = {k: phase[k] for k in ("run", "stage", "client", "model", "effort", "promptSha256",
                                          "baseCommit", "reportedCents", "reservedCents")}
            info.update(position=row["position"], legs=len(legs))
            _base(case, group[stage, "start"][1], stage, info, comparisons[path])
            by_stage[stage] = info
    return result
