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
BUILD = {
    "early": ("9c742ae6cdab2574e7626e5d8b0eee169c141333",
              "567d614c1b32f00261d6bc6fd3539431b1e56be3f9ad7a06d66020a05e1fc3af"),
    "later": ("d2a7f4f03af3f88a3536eee1b9d283a0431ec1f8",
              "dcc9d322657dd4e58b6f253baac8bdafd632b4c8e22e2eb7c5cb8397431cffd9"),
}


def check_build(root):
    """Check the projected package tables and every path against the pinned lockfiles."""
    from itl_inference import Ledger, decode, pin, require, upstream_path
    from itl_questions import case_targets, compare_frequency, evaluate

    config = tomllib.loads((HERE / "project.toml").read_text())["projects"]["stack"]
    project = HERE / "projects/stack"
    spec = decode((project / "questions/versions.json").read_bytes())
    histories, answers, originals = [], [], []
    for slot, (rev, expected) in BUILD.items():
        raw = subprocess.check_output(["git", "-C", root, "cat-file", "blob", rev + ":lib/Cargo.lock"])
        require(pin(raw) == expected, "changed build lockfile")
        packages = tomllib.loads(raw.decode())["package"]
        graph = {p["name"]: p.get("dependencies", []) for p in packages}
        source = config if slot == "later" else config["inputs"][slot]
        with (project / "fixtures" / source["fixture"]).open("rb") as stream:
            h = Ledger.read(stream, expected=source["sha256"])
        require(len(h) == len(graph) == len(packages), "package IDs must be unique and complete")
        for p in packages:
            key = p["name"]
            require(h[key] == dict(id=key, kind="package", source=rev + ":lib/Cargo.lock#" + key,
                                   mode="external", gaps={}, facts=dict(name=key, version=p["version"]),
                                   links=[["from", k, "Cargo.lock dependency"] for k in graph[key]]),
                    f"wrong projection at {key}")
        # Accumulate sets from the leaves up, independently of the ledger walk.
        closure = {}
        for k in TopologicalSorter(graph).static_order():
            closure[k] = {k}.union(*(closure[dep] for dep in graph[k]))
        originals.append((graph, closure))
        histories.append(h)
        answers.append(evaluate(h, spec, {}))
    require(compare_frequency(*answers)["citation_only"] == ["stacker"], "changed version reading")
    a, b = histories
    (early, x), (late, y) = originals
    for key in early.keys() & late.keys():
        delta = a.compare_upstream(b, [key])
        for side, graph, reached in (("before", early, x[key]), ("after", late, y[key])):
            require(set(delta[side]["nodes"]) == reached, f"wrong ancestry for {key}")
            for parent in reached:
                start = parent
                for hop in upstream_path(delta[side], parent):
                    require(graph[hop["id"]][hop["position"]] == start, "wrong dependency position")
                    start = hop["id"]
                require(start == key, "incomplete path")
        require(set(delta["changed"]) == {p for p in x[key] & y[key] if early[p] != late[p]},
                f"wrong changed packages for {key}")
    # Now use each package's list of direct dependencies as the starts.
    # A new entry can coexist with an edit under a retained entry.
    scan = a.scan_upstream(b, early, later_cases=late)
    for key in early.keys() & late.keys():
        if early[key] == late[key]:
            require(key not in scan["different_targets"], f"same list at {key}")
            continue
        common = set(early[key]) & set(late[key])
        expected = set().union(*(x[k] & y[k] for k in common))
        edited = {k for k in expected if early[k] != late[k]}
        row = scan["target_changes"][key]
        require(row["added"] == len(late[key]) - len(common) and row["shared"] == len(common)
                and row["removed"] == len(early[key]) - len(common)
                and ("changed" in row) == bool(edited), f"wrong retained inputs at {key}")
    require(scan["target_changes"]["jvmcontract"] == dict(shared=7, added=1, removed=0, reordered=False,
                                                         changed=dict(record="cc", distance=1)),
            "adding cadical masked a change under stacker")
    print("jvmcontract gained cadical and still uses stacker with a changed input cc")
    starts = [case_targets(answer, "stacker") for answer in answers]
    delta = a.compare_upstream(b, starts[0], later_targets=starts[1])
    require(delta["entered"] == {"jobserver": "absent", "getrandom": "elsewhere", "r-efi": "elsewhere"}
            and not delta["left"] and set(delta["changed"]) == {"cc"}, "wrong stacker comparison")
    old, new = delta["changed"]["cc"]["links"]
    require(not old and [item["link"][1] for item in new] == ["jobserver", "libc"], "wrong cc interval")
    print("stacker stayed at 0.1.25 · cc added jobserver and libc · 3 newly reached packages")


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
    check_build(Path(sys.argv[1]).resolve())
