"""Object evidence for the isolated ordinary landing pilot. No working copy, ref selection or subprocess discovery."""
from __future__ import annotations

from graphlib import CycleError, TopologicalSorter

from factory.base import brief_paths
from factory.base.refs import path_scope
from factory.landing import merge_resolution
from factory.rules.watcher_gates import digest, fields, proposal, require, sequence


def ancestors(graph, tip):
    pending, seen = [tip], set()
    while pending:
        oid = pending.pop()
        if oid not in seen:
            require(oid in graph, "git.missing-parent")
            seen.add(oid)
            pending.extend(graph[oid])
    return seen


def introduced(p, graph):
    """Require the incoming revision itself, or a direct join of exactly the writer and that revision."""
    valid = lambda oid: digest(oid, (len(p["revision"]),))
    require(type(graph) is dict and all(valid(k) and sequence(v, valid) for k, v in graph.items()), "git.graph")
    try:
        TopologicalSorter(graph).prepare()
    except CycleError:
        require(False, "git.cycle")
    line, incoming, result = p["expectedLine"], p["revision"], p["candidate"]
    old, new = ancestors(graph, line), ancestors(graph, incoming)
    require(incoming not in old, "revision.included", "wait")
    require(p["base"] in old & new, "git.range")
    if result == incoming:
        require(line in new, "git.not-forward")
    else:
        require(graph.get(result) == [line, incoming], "git.merge-parents")
    ancestry = ancestors(graph, result)
    require(ancestry == graph.keys(), "git.unrelated")
    return ancestry - old


def changes(call, parent, revision):
    """Git's raw no-renames format exposes both endpoints, the old and new modes, and no file text."""
    raw = call("diff-tree", "--no-commit-id", "--raw", "--no-abbrev", "--no-renames", "--no-textconv",
               "--no-ext-diff", "-r", "-z", parent, revision, "--")
    if not raw:
        return {}
    require(raw.endswith(b"\0"), "git.truncated")
    parts = iter(raw[:-1].split(b"\0"))
    paths = {}
    for header, name in zip(parts, parts, strict=True):
        before, after, old, new, status = header.decode("ascii").split()
        path = name.decode("utf-8")
        require(before.startswith(":") and status in ("A", "D", "M", "T") and path not in paths,
                "git.diff")
        paths[path] = [before[1:], after]
    return paths


def inspect(call, p):
    """CALL is the trusted, no-replacement object transport. Tests use an invented bare Git store."""
    proposal(p)
    require(call("rev-parse", "--is-shallow-repository").strip() == b"false", "git.shallow")
    result, line = p["candidate"], p["expectedLine"]
    graph = {}
    for row in call("rev-list", "--parents", result, line, "--").decode("ascii").splitlines():
        revision, *parents = row.split()
        require(revision not in graph, "git.duplicate")
        graph[revision] = parents
    added = introduced(p, graph)
    tree = call("show", "-s", "--no-show-signature", "--format=%T", result, "--").decode("ascii").strip()
    edges = {rev: {parent: changes(call, parent, rev) for parent in graph[rev]} for rev in sorted(added)}
    shared = []
    if result != p["revision"]:
        bases = call("merge-base", "--all", line, p["revision"]).decode("ascii").split()
        require(len(bases) == 1 and bases[0] in graph, "git.merge-base", "review")
        left = changes(call, bases[0], line)
        right = changes(call, bases[0], p["revision"])
        shared = sorted(left.keys() & right.keys())
    return dict(graph=graph, edges=edges, tree=tree, combined=changes(call, line, result), shared=shared)


def coverage(p, objects):
    """Reconcile every edge and the combined result. Keep intervening paths even if the net diff is empty."""
    fields(objects, "graph edges tree combined shared", "git.shape")
    graph, edges = objects["graph"], objects["edges"]
    added = introduced(p, graph)
    require(objects["tree"] == p["tree"] and type(edges) is dict and edges.keys() == added, "git.coverage")
    shared = objects["shared"]
    require(type(shared) is list and path_scope(shared) == shared, "git.shared")
    touched = {}

    def include(delta):
        require(type(delta) is dict, "git.changes")
        path_scope(delta)
        for path, modes in delta.items():
            require(type(modes) is list and len(modes) == 2 and all(type(m) is str for m in modes), "git.modes")
            touched.setdefault(path, set()).add(tuple(modes))

    for rev in added:
        require(graph[rev] and type(edges[rev]) is dict and edges[rev].keys() == set(graph[rev]), "git.edges")
        # A worker may itself merge the line. The diff from the admitted
        # parent exposes every change at that merge, including dropped files.
        # Private parent commits still have their own comparisons.
        admitted = set(graph[rev]) - added
        for parent in admitted or graph[rev]:
            include(edges[rev][parent])
    include(objects["combined"])
    if p["expectedLine"] in edges[p["candidate"]]:
        require(edges[p["candidate"]][p["expectedLine"]] == objects["combined"], "git.combined")
    require(bool(touched), "git.empty", "review")
    return added, touched


def helpers(objects):
    shared = objects["shared"]
    # merge_candidate may combine these inputs even with no textual conflict.
    # A clean merge or a missing helper log cannot establish that no helper ran.
    for path in shared:
        brief = brief_paths.accepted(path) or path.startswith("llm-dlc/loops/") and path.endswith(".md")
        require(not brief and merge_resolution.kind(path) not in ("findings", "journal"),
                "git.implicit-helper", "review")
