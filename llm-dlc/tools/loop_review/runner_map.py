"""Rebuild named runner versions from an explicitly trusted inventory mapping.

Only generation compares two actual trees. On replay an absent original
makes that equality an assumption, even with every byte of its peer checked.
"""
import json
import re

from . import capacity_versions, digest, encode, runner_inventory, worker_version

SCHEMA = "factory-runner-map/v1"


def load(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError("runner map differs from supplied pin")
    document = json.loads(raw)
    if not isinstance(document, dict) or render(document) != raw:
        raise ValueError("expected a canonical runner map")
    return document


def render(document):
    return (json.dumps(document, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def _ancestry(tree):
    return set(tree._git_bytes("rev-list", tree.sha).decode("ascii").splitlines())


def _pins(inventory):
    return dict(core=inventory.core, expanded=inventory.expanded)


def build(tree, commits, index, history_sha):
    """Match complete layouts including all filenames, blob IDs and lengths."""
    outside = set(commits) - _ancestry(tree)
    if set(commits) - index.keys():
        raise ValueError("need every original runner to record a mapping")
    wanted = {}
    for rev in sorted(outside):
        wanted.setdefault(runner_inventory._layout(tree, rev), []).append(rev)
    groups = {}
    # Restrict the search to ancestors where a runner input changed. A
    # missed match stops generation, never weakens the equality check.
    revisions = tree._git_bytes("log", "--format=%H", tree.sha, "--", "jobs/*.py",
                                "jobs/schema", "verification/schema",
                                *runner_inventory._EXTRA, *runner_inventory._VERIFY)
    for rev in revisions.decode("ascii").splitlines():
        if not wanted:
            break
        try:
            layout = runner_inventory._layout(tree, rev)
        except ValueError:
            continue
        originals = wanted.pop(layout, None)
        if originals:
            groups[rev] = dict(originals=originals, **_pins(index[originals[0]][0]))
    if wanted:
        raise ValueError(f"no reachable runner inventory for {next(iter(wanted.values()))[0]}")
    return dict(schema=SCHEMA, revision=tree.sha, historySha256=history_sha, groups=groups)


def resolve(tree, commits, index, document):
    """Fill only missing commits. Never repair a failed check with a peer."""
    ancestors = _ancestry(tree)
    groups = document.get("groups")
    if (set(document) != {"schema", "revision", "historySha256", "groups"}
            or document["schema"] != SCHEMA or document["revision"] != tree.sha
            or not isinstance(groups, dict) or not groups.keys() <= ancestors):
        raise ValueError("runner map does not match this revision and ancestry")
    by_original = {}
    for rev, group in groups.items():
        if (not isinstance(group, dict) or set(group) != {"originals", "core", "expanded"}
                or not isinstance(group["originals"], list) or not group["originals"]):
            raise ValueError("invalid runner map group")
        for key in group["originals"]:
            if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{40}", key) or key in by_original:
                raise ValueError("invalid or repeated original runner")
            by_original[key] = rev
    if by_original.keys() != set(commits) - ancestors:
        raise ValueError("runner map differs from the cohort's original revisions")
    missing = sorted(set(commits) - index.keys())
    if missing:
        checks = tree._git_bytes("cat-file", "--batch-check=%(objectname) %(objecttype)",
                                 input_bytes="".join(k + "\n" for k in missing).encode())
        if checks != "".join(k + " missing\n" for k in missing).encode():
            raise ValueError("cannot replace a present but unreadable runner")
    peers = capacity_versions.inventories(tree, groups, sources=(worker_version.SCHEDULER,))
    for rev, group in groups.items():
        if rev not in peers or dict(originals=group["originals"], **_pins(peers[rev][0])) != group:
            raise ValueError(f"missing or different runner inventory at {rev}")
        for key in group["originals"]:
            if key in index and index[key] != peers[rev]:
                raise ValueError(f"original runner differs from its mapping at {key}")
    for key in missing:
        if key not in by_original:
            raise ValueError(f"missing direct runner {key}")
    return {k: (by_original[k], peers[by_original[k]]) for k in missing}


def report(data, history_sha, index, mapped, document):
    counts = {}
    for job in data["history"]["jobs"]:
        if key := job.get("runnerCommit"):
            counts[key] = counts.get(key, 0) + 1
    rows = {}
    for key, count in counts.items():
        basis = "attested" if key in mapped else "direct" if key in index else "unavailable"
        rows[key] = dict(jobs=count, basis=basis, ancestor=mapped[key][0] if key in mapped else None)
        if key in index:
            rows[key].update(_pins(index[key][0]))
    return dict(schema="factory-runner-sources/v1", revision=data["history"]["revision"],
                historySha256=history_sha, mapSha256=digest(render(document)) if document else None,
                jobsWithoutRevision=len(data["history"]["jobs"]) - sum(counts.values()), revisions=rows)
