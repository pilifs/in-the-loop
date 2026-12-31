"""Check the product crate boundaries in Cargo's declarations, without building or resolving a dependency graph."""
import json
import os
from pathlib import Path
import subprocess
import tomllib

from .base import layout

# Direct internal dependencies. Keep the loop independent of clients, tools and verification.
ENGINE = {
    "itl-engine": {"itl-sha"},
    "itl-sha": set(),
    "itl-adapters": set(),
    "itl-standard": {"itl-engine"},
    "itl-work": {"itl-engine"},
    "itl-local": {"itl-engine", "itl-standard", "itl-work"},
    "itl-swarm": {"itl-engine"},
    "itl-bridge": {"itl-engine", "itl-sha"},
    "itl": {"itl-engine", "itl-adapters", "itl-standard", "itl-work", "itl-local", "itl-swarm"},
}
WORKSPACES = {"engine": ENGINE, "lib": {"jvmcontract": set()}}
INTERNAL = set().union(*WORKSPACES.values())

# Maximum directly requested capabilities. Cargo's defaults on these two dependencies
# would include more than a consumer asked for, even if its own feature list is empty.
EXPLICIT = {
    "itl-engine": {
        "itl-standard": {"journal"}, "itl-work": {"journal"}, "itl-local": {"journal"},
        "itl-swarm": set(), "itl-bridge": {"factory", "series", "delivery"}, "itl": {"journal", "graph"},
    },
    "itl-adapters": {"itl": {"git", "harness"}},
}

# Feature edges that may widen the dependency surface. New edges need review here.
FEATURES = {
    "itl-engine": {
        "default": {"factory", "delivery", "series"}, "journal": {"dep:serde", "dep:serde_json"},
        "graph": {"dep:serde"}, "analysis": {"journal", "graph"}, "factory": {"analysis"},
        "delivery": {"journal"}, "series": {"journal"},
    },
    "itl-adapters": {"default": {"git", "jj", "harness"}, "git": set(), "jj": {"git", "dep:libc"}, "harness": {"dep:libc"}},
    "itl": {"default": {"jj", "swarm"}, "jj": {"itl-adapters/jj"}, "swarm": {"dep:itl-swarm"},
            "inbox-lab": {"itl-local/inbox-lab"}},
    "itl-local": {"inbox-lab": set()},
}


def dependency_errors(name, dep, allowed, packages):
    """Use Cargo's underlying package name even when the import is renamed."""
    target = dep["name"]
    edge = f"{name} -> {target} ({dep['kind'] or 'normal'}, {dep['target'] or 'all targets'})"
    if not dep.get("path") and target not in INTERNAL:
        if name in ("itl-engine", "itl-sha") and dep["kind"] != "dev":
            if name == "itl-sha" or not dep["optional"] or target not in ("serde", "serde_json"):
                yield f"{edge}: keep the minimal engine independent of external packages"
        return

    if target not in allowed or target not in packages:
        yield f"{edge}: dependency outside the allowed crate boundary"
        return
    expected = Path(packages[target]["manifest_path"]).parent
    if not dep.get("path") or Path(dep["path"]) != expected:
        yield f"{edge}: expected the local workspace member"
    if target in EXPLICIT and dep["uses_default_features"]:
        yield f"{edge}: disable default features"
    extra = set(dep["features"]) - EXPLICIT.get(target, {}).get(name, set())
    if extra:
        yield f"{edge}: unexpected features {sorted(extra)}"
    if name == "itl" and target == "itl-swarm" and not dep["optional"]:
        yield f"{edge}: swarm must stay optional"


def violations(workspace, document):
    """Compare member identities and every declared edge, including optional, dev, build and cfg targets."""
    allowed = WORKSPACES[workspace]
    members = set(document["workspace_members"])
    packages = {p["name"]: p for p in document["packages"] if p["id"] in members}
    if len(packages) != len(members):
        yield f"{workspace}: incomplete or duplicate crate identities"
    for name in sorted(allowed.keys() - packages.keys()):
        yield f"{workspace}: missing crate {name}"
    directory = Path(document["workspace_root"])
    for name, package in sorted(packages.items()):
        if name not in allowed:
            yield f"{workspace}: unclassified crate {name}"
            continue
        if not Path(package["manifest_path"]).is_relative_to(directory):
            yield f"{name}: member outside {workspace}"
        for dep in package["dependencies"]:
            yield from dependency_errors(name, dep, allowed[name], packages)

        contract = FEATURES.get(name, {})
        features = package["features"]
        for feature in sorted(features.keys() | contract.keys()):
            if feature not in contract or feature not in features or set(features[feature]) != contract[feature]:
                yield f"{name}/{feature}: unreviewed feature definition {features.get(feature)}"


METADATA_TIMEOUT = 30


def checker_shim(old, new):
    """Recognize A3's virtual workspace pointing only to the relocated checker."""
    try:
        with (old / "Cargo.toml").open("rb") as stream:
            manifest = tomllib.load(stream)
    except (OSError, ValueError):
        # A damaged manifest must not silently resolve an ambiguous pair.
        return False
    workspace = manifest.get("workspace")
    if set(manifest) != {"workspace"} or not isinstance(workspace, dict):
        return False
    members = workspace.get("members")
    return (isinstance(members, list) and len(members) == 1 and isinstance(members[0], str)
            and Path(os.path.normpath(old / members[0])) == new)


def roots(root, workspace):
    """Only a real workspace owns declarations. A legacy link or shim is not another owner."""
    places = [root / name for name in layout.places(workspace)]
    candidates = [path for path in places if (path / "Cargo.toml").is_file()]
    if workspace == "lib" and places[0] in candidates:
        old, new = places
        if old.is_symlink() or checker_shim(old, new):
            candidates.remove(old)
    return candidates


def check(root):
    """Read each workspace at exactly one location. No network, build scripts or target compilation."""
    problems = []
    for workspace in WORKSPACES:
        paths = roots(root, workspace)
        if len(paths) != 1:
            problems.append(f"{workspace}: expected one Cargo workspace, found {len(paths)}")
            continue
        path = paths[0]
        try:
            result = subprocess.run(["cargo", "metadata", "--offline", "--locked", "--no-deps", "--format-version", "1"],
                                    cwd=path, capture_output=True, text=True, timeout=METADATA_TIMEOUT, stdin=subprocess.DEVNULL,
                                    env={**os.environ, "RUSTUP_AUTO_INSTALL": "0"})
        except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
            problems.append(f"{path}/Cargo.toml: cargo metadata failed ({type(exc).__name__}): {str(exc)[:300]}")
            continue
        if result.returncode:
            problems.append(f"{path}/Cargo.toml: cargo metadata failed: {result.stderr[:300]}")
            continue
        try:
            doc = json.loads(result.stdout)
            if Path(doc["workspace_root"]) != path.resolve():
                problems.append(f"{path}: unexpected Cargo workspace root")
                continue
            problems.extend(violations(workspace, doc))
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            problems.append(f"{path}/Cargo.toml: malformed cargo metadata ({type(exc).__name__})")
    return problems
