"""Read the pinned lockfiles from a trusted checkout and check every workspace route."""
from collections import deque
from graphlib import TopologicalSorter
from pathlib import Path
import subprocess
import sys
import tomllib

HERE = Path(__file__).resolve().parent
ORIGINALS = {
    "early": ("588bc28914149e97cb13e89d46bba83a05becac1",
              "4233eaae0dfb4b792df62101a09a4933de3d01a45395b134c9d178a215bbead1"),
    "current": ("9f3dff734819ec18d111acd393f806d32ff30f70",
                "ea7d016d786b9e78dd905cedc6c01c430828fd0b45301f579868b24f4c6af1c3"),
}


def shortest(graph, target, through):
    # Independent control. Walk the original package tables from consumer to
    # dependency. The first path found wins ties in dependency-list order.
    todo = deque([(target, [target])])
    seen = set()
    while todo:
        current, path = todo.popleft()
        state = current, "itl-engine" in path
        if state in seen:
            continue
        seen.add(state)
        if current == "serde" and state[1] == through:
            return list(reversed(path[:-1]))
        todo.extend((k, path + [k]) for k in graph[current])
    return []


def verify(root, modules):
    sys.path.insert(0, str(modules))
    from itl_inference import Ledger, decode, pin, require, route_path
    from itl_questions import compare_frequency, evaluate

    config = tomllib.loads((HERE / "project.toml").read_text())["projects"]["deps"]
    project = HERE / "projects/deps"
    spec = decode((project / "questions/versions.json").read_bytes())
    results = []
    for slot, (rev, expected) in ORIGINALS.items():
        raw = subprocess.check_output(["git", "-C", root, "cat-file", "blob", rev + ":engine/Cargo.lock"])
        require(pin(raw) == expected, "lockfile differs from pinned source")
        packages = tomllib.loads(raw.decode())["package"]
        by_name = {p["name"]: p for p in packages}
        require(len(by_name) == len(packages), "multiple versions need a qualified package ID")
        graph = {k: p.get("dependencies", []) for k, p in by_name.items()}
        require(all(dep in graph for ds in graph.values() for dep in ds), "unknown dependency")
        roster = sorted(k for k, p in by_name.items() if "source" not in p)
        require(len(roster) == 7 and roster == spec["roster"], "unexpected workspace")
        history = Ledger()
        order = TopologicalSorter(graph)
        order.prepare()
        while order.is_active():
            batch = sorted(order.get_ready())
            for key in batch:
                package = by_name[key]
                history.add(key, "package", rev + ":engine/Cargo.lock#" + key,
                            facts=dict(name=key, version=package["version"], local="source" not in package),
                            links=[("from", dep, "Cargo.lock dependency") for dep in graph[key]])
            order.done(*batch)
        selection = config if slot == "current" else config["inputs"][slot]
        require(history.revision == selection["sha256"] and
                history.export() == (project / "fixtures" / selection["fixture"]).read_bytes(), "projection changed")
        result = evaluate(history, spec, {})
        results.append(result)
        routes = result["routes"]
        for target in roster:
            require(result["cases"][target]["value"] == by_name[target]["version"] == "0.1.0", "wrong version")
            both = []
            for through in (True, False):
                path = shortest(graph, target, through)
                steps = route_path(routes, target, through=through)
                require(path == [step["id"] for step in steps], f"unexpected path to {target}")
                both.append(bool(path))
                if target == "itl" and not through:
                    print(slot, "serde →", " → ".join(path))
            state = {(True, True): "both", (True, False): "through_only", (False, True): "bypass_only",
                     (False, False): "neither"}[tuple(both)]
            require(routes["targets"][target] == state, f"wrong classification for {target}")
    delta = compare_frequency(*results)
    require(not delta["changed"] and not delta["routes"]["reclassified"]
            and delta["routes"]["witness_changed"] == {"itl": ["bypass"]}
            and len(delta["citation_only"]) == 6, "wrong revision comparison")


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
