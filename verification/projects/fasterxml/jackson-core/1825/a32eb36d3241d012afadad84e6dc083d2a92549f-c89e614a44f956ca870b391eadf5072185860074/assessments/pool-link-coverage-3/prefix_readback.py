"""Join original JVM instruction traces to the labelled edges in the collected TLC dump."""
import json
import os
from pathlib import Path
import sys

CASE = Path(__file__).resolve().parent
ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "lib/python"), str(ROOT / "examples/tools")]
from project_evidence import digest, load, within, write
from project_protocol import scalar_states
from slot_permission import ACTIONS, State


def graph_of(dump):
    graph = {}
    for row in scalar_states(dump):
        if row["action"] >= 0:
            key = (row["previous"], row["action"])
            if key in graph:
                raise ValueError(f"ambiguous labelled successor {key}")
            graph[key] = State(*(row[k] for k in State._fields))
    return graph


def prefix(lines, graph, selected, witnesses):
    bind = next(s for s in lines if s.startswith("bind ")).split()
    ids = dict(word.split("=") for word in bind[1:])
    pools = [0, int(ids["A"]), int(ids["B"])]
    state = State()
    installation = 0
    history = []
    marks = iter(w["mark"] for w in witnesses if w["operation"] == "entry")
    for line in lines:
        if not line.startswith(("step ", "exit ")):
            continue
        kind, who, op, pc, *fields = line.split()
        data = {k: int(v) for k, v in (f.split("=") for f in fields)}
        actor = 0 if who == "L" else 1
        local = state.left if actor == 0 else state.right
        action = None
        if op == "link" and pc == "21":
            if state.slot:
                raise ValueError("this sample expected a successful original CAS")
            installation += 1
            action = pools.index(data["arg"]) - 1 + (2 if installation == selected else 0)
        elif op == "release" and pc == "15":
            action = 4
        elif op == "entry":
            attributed = next(marks)
            if (not local or pools[abs(local)] != data["local"] or data["local"] != data["this"]
                    or data["arg"] != int(ids["r"]) or data["dispatch"] != 22
                    or (local < 0) != (attributed == selected)):
                raise ValueError(f"{who} typed entry disagrees with the selected installation {selected}: {line}")
            action = 5
        elif kind == "exit":
            action = {"return": 6, "throw": 7}[op]
        if action is not None:
            label = actor * len(ACTIONS) + action
            key = state.number(), label
            if key not in graph:
                raise ValueError(f"no collected abstract successor for {key} at {line}")
            state = graph[key]
            history.append([key[0], label, state.number()])
        if data["cell"] != pools[abs(state.slot)] or not state.conserved():
            raise ValueError(f"projected cell or permission count differs at {line}")
    if (installation != 2 or state.entries != 1 or state.slot or state.left or state.right
            or next(marks, None) is not None):
        raise ValueError("the projected history did not spend exactly the selected installation")
    return history


def main(seal):
    specfile = CASE / "prefix-inputs.json"
    if digest(specfile.read_bytes()) != seal:
        raise ValueError("the two collected inputs changed")
    spec = load(specfile)
    for name, sha in spec["inputs"].items():
        if digest(within(CASE, name).read_bytes()) != sha:
            raise ValueError("collected input digest differs: " + name)
    check = load(CASE / "protocol-question.json")
    plan = load(CASE / "plan.json")
    if (digest((CASE / "protocol-question.json").read_bytes()) != spec["protocolRegistrationSha256"]
            or spec["revisions"] != check["revisions"] or spec["revisions"] != plan["revisions"]):
        raise ValueError("different model registration or original comparison")
    for name in ("lib/python/slot_permission.py", "llm-dlc/tools/project_protocol.py"):
        if digest((ROOT / name).read_bytes()) != check["inputs"][name]:
            raise ValueError("registered model reader differs: " + name)
    model = CASE / "runs" / spec["model"]["job"] / "protocol"
    java = CASE / "runs" / spec["java"]["job"] / "schedules"
    result = load(java.parent / "execution.json")
    if (result["planSha256"] != digest((CASE / "plan.json").read_bytes())
            or result["handoffSha256"] != digest((CASE / "handoff.json").read_bytes())):
        raise ValueError("original schedules used another plan or setup")
    sites = load(java.parent / "sites.json")
    if (sites["sides"]["fix"]["classSha256"] != plan["registration"]["strictBindings"]["classSha256"]["fix"]
            or sites["sides"]["fix"]["classpath"] != result["classpath"]["pins"]["fix"]):
        raise ValueError("original class or launch order differs")
    actual = {(r["id"], r["side"]): r["outcome"] for r in
              load(java.parent / "observations.json")["deployments"]["pins"]["observations"]}
    for claim in plan["claims"]:
        if claim["id"] in ("q3", "q4", "q7"):
            if any(actual[claim["id"], s] != expected for s, expected in claim["expected"].items()):
                raise ValueError(f"unchanged control {claim['id']} differs")
    graph = graph_of((model / "states.txt").read_text())
    qualified = load(model / "result.json")["exploration"]["successorCover"]
    if len(graph) != qualified["enabledTransitions"]:
        raise ValueError("incomplete collected model graph")
    index = load(java / "index.json")
    if not index["complete"]:
        raise ValueError("the original instruction schedule ledger is incomplete")
    rows = []
    edges = set()
    for row in index["schedules"]:
        if not row["id"].startswith("fix-"):
            continue
        path = within(java, row["trace"])
        if digest(path.read_bytes()) != row["sha256"]:
            raise ValueError("original trace differs from the job index")
        for selected in (1, 2):
            history = prefix(path.read_text().splitlines(), graph, selected, row["witnesses"])
            rows.append({"trace": row["trace"], "sha256": row["sha256"], "select": selected, "edges": history})
            edges.update(map(tuple, history))
    if not rows:
        raise ValueError("no original JVM schedule was joined")
    out = CASE / "runs" / os.environ["VERIFY_JOB_ID"]
    out.mkdir(parents=True, exist_ok=False)
    write(out / "prefixes.json", {"inputSha256": seal, "java": spec["java"], "model": spec["model"],
                                  "revisions": spec["revisions"], "implementationSides": ["fix"],
                                  "unchangedControls": ["q3", "q4", "q7"], "originalSchedules": len(rows) // 2, "selectedHistories": len(rows),
                                  "distinctObservedEdges": len(edges), "abstractEnabledEdges": len(graph),
                                  "distinctObservedStates": len({n for a, _, b in edges for n in (a, b)}),
                                  "abstractSemanticStates": qualified["semanticStates"], "prefixes": rows,
                                  "limit": "These observed original schedules traverse a subset of the abstract graph. "
                                           "No denominator for arbitrary Java instruction interleavings is established."})
    print(f"{len(rows)} original marked histories traverse {len(edges)} of {len(graph)} abstract edges")


if __name__ == "__main__":
    main(sys.argv[1])
