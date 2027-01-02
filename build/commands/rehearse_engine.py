"""Rehearse the intact Rust workspace move without building or running the selected revision."""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess

from factory import rust_borders
from factory.base import layout
from factory.base.git_pinned import GitPinned
from factory.base.places import scratch

OLD, NEW = layout.places("engine")
INCLUDE = re.compile(r'\binclude_(?:str|bytes)!\s*\(\s*"([^"]+)"\s*\)')


def missing_includes(folder, sources, tracked):
    """Literal Rust inputs, including fixtures above the workspace. Never open a path from a macro."""
    missing = []
    for name, text in sources.items():
        for value in INCLUDE.findall(text):
            path = posixpath.normpath(posixpath.join(folder, posixpath.dirname(name), value))
            if path not in tracked:
                missing.append(f"{name} needs {path}")
    return sorted(missing)


def release_paths(folder, fixture, instructions):
    """Check the literal routes used by the sparse release fixture and the install page as data."""
    tree = ast.parse(fixture)
    pages = [node.value.value for node in tree.body if isinstance(node, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "PAGE" for t in node.targets)
             and isinstance(node.value, ast.Constant)]
    sparse = [[v.value for v in node.elts] for node in ast.walk(tree) if isinstance(node, ast.List)
              and all(isinstance(v, ast.Constant) for v in node.elts)]
    issues = []
    if pages != [f"{folder}/install.md"]:
        issues.append(f"release page must resolve to {folder}/install.md")
    if ["sparse-checkout", "set", folder] not in sparse:
        issues.append(f"release checkout must include {folder}")
    for command in (f"git sparse-checkout set {folder}", f"cargo install --locked --path {folder}/cli"):
        if command not in instructions.splitlines():
            issues.append(f"install page needs {command}")
    return issues


def _metadata(path, *flags):
    # No build scripts, network or shared target. Keep the reader independent of a running Cargo build.
    result = subprocess.run(["cargo", "metadata", "--manifest-path", str(path / "Cargo.toml"),
                             "--format-version=1", "--offline", *flags], cwd=path.parent,
                            env={**os.environ, "RUSTUP_AUTO_INSTALL": "0", "CARGO_TARGET_DIR": str(path / "target"),
                                 "CARGO_BUILD_BUILD_DIR": str(path / "target/build")},
                            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=rust_borders.METADATA_TIMEOUT)
    if result.returncode:
        raise ValueError(f"cargo metadata at {path.name}: {result.stderr[:400]}")
    doc = json.loads(result.stdout)
    if Path(doc["workspace_root"]) != path:
        raise ValueError(f"unexpected workspace at {path.name}")
    return doc


def _workspace(root, folder):
    from rust_test_run import engine_packages

    engine = root / folder
    doc = _metadata(engine, "--locked", "--no-deps")
    problems = list(rust_borders.violations("engine", doc))
    expected = {Path(p["manifest_path"]).parent for p in doc["packages"]}
    found = set(engine_packages(root))
    discovery = [f"missing {p.relative_to(root)}" for p in sorted(expected - found)]
    discovery += [f"unexpected {p.relative_to(root)}" for p in sorted(found - expected)]
    snapshot = json.dumps(doc, sort_keys=True).replace(engine.as_uri(), "file://ENGINE").replace(str(engine), "ENGINE")
    return snapshot, problems, discovery


def _consumer(root):
    project = root / "consumer"
    (project / "src").mkdir(parents=True)
    (project / "src/main.rs").write_text("fn main() { let _ = itl_engine::Event { run: 1, input: 2u32 }; }\n")
    (project / "Cargo.toml").write_text(
        '[package]\nname = "consumer"\nversion = "0.0.0"\nedition = "2021"\n'
        f'[dependencies]\nitl-engine = {{ path = "../{NEW}", default-features = false }}\n')
    doc = _metadata(project)
    expected = {"consumer": project, "itl-engine": root / NEW, "itl-sha": root / NEW / "sha"}
    packages = doc["packages"]
    return (len(packages) == len(expected)
            and {p["name"]: Path(p["manifest_path"]).parent for p in packages} == expected
            and all(not node["features"] for node in doc["resolve"]["nodes"]))


def _files(pin):
    paths = pin.list_paths(OLD, NEW, ".gitignore")
    if set(paths) != pin.regular_paths(paths):
        raise ValueError("need regular files at both locations, including any old entry points")
    files = pin.read_many(paths)
    if set(files) != set(paths) or ".gitignore" not in files:
        raise ValueError("incomplete pinned inputs")
    return files


def _observe(root, pin, files, folder, checks, when):
    for path, body in files.items():
        out = root / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(body)
    nested = {p.removeprefix(folder + "/"): data for p, data in files.items() if p.startswith(folder + "/")}
    if not {"Cargo.toml", "Cargo.lock", "release-test/release_test.py", "install.md"} <= nested.keys():
        raise ValueError(f"incomplete {folder} at {pin.sha}")
    snapshot, violations, discovery = _workspace(root, folder)
    checks[f"crate boundaries {when}"] = violations or True
    checks[f"test discovery {when}"] = discovery or True
    rust = {p: body.decode() for p, body in nested.items() if p.endswith(".rs")}
    tracked = files.keys() | set(pin.list_paths(".itl/events"))
    checks[f"literal Rust includes {when}"] = missing_includes(folder, rust, tracked) or True
    checks[f"release routes {when}"] = release_paths(
        folder, nested["release-test/release_test.py"], nested["install.md"].decode()) or True
    return snapshot, nested


def _visible(root, paths):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
    listed = subprocess.check_output(["git", "ls-files", "-oz", "--exclude-standard", "--", OLD, NEW],
                                     cwd=root, env=env)
    visible = set(filter(None, os.fsdecode(listed).split("\0")))
    return sorted((set(paths) - {".gitignore"}) ^ visible)


def rehearse(repo, rev):
    """Try an unedited move, or recheck a proposed move against its unmoved parent."""
    pin = GitPinned(repo, rev)
    proposed = _files(pin)
    candidate = f"{NEW}/Cargo.toml" in proposed
    if candidate:
        base = GitPinned(repo, pin.sha + "^")
        original = _files(base)
    else:
        base, original = pin, proposed
        proposed = {layout.planned(p) if p.startswith(OLD + "/") else p: data for p, data in original.items()}
    if any(p == NEW or p.startswith(NEW + "/") for p in original) or f"{OLD}/Cargo.toml" in proposed:
        raise ValueError("need one workspace before and one after, without a second manifest")
    checks = {}
    with scratch("rehearse-engine-") as tmp:
        root = Path(tmp).resolve()
        before, old = _observe(root / "before", base, original, OLD, checks, "before")
        moved = root / "after"
        # Ignored build output can survive a checkout. A link replacing the whole directory cannot.
        leftovers = (moved / OLD / "target/kept", moved / OLD / "python/__pycache__/kept.pyc")
        for path in leftovers:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"old")
        after, new = _observe(moved, pin, proposed, NEW, checks, "after")
        checks["same Cargo metadata"] = before == after
        checks["minimal downstream graph"] = _consumer(moved)
        checks["same workspace files"] = sorted(old.keys() ^ new.keys()) or True
        checks["ignored output survives"] = all(p.read_bytes() == b"old" for p in leftovers)
        checks["all source visible and output ignored"] = _visible(moved, proposed) or True
        edits = sorted(p for p in old.keys() & new.keys() if old[p] != new[p])
        checks["lock and Python exports unchanged"] = [
            p for p in edits if p == "Cargo.lock" or p.startswith("python/itl") and p.endswith(".py")] or True
        forwards = sorted(p for p in proposed if p.startswith(OLD + "/"))
    return dict(folder=OLD, place=NEW, rev=pin.sha, base=base.sha, candidate=candidate, files=len(old),
                names=len(forwards), checks=checks, ok=all(v is True for v in checks.values()),
                byHand=[*(f"{NEW}/{p}" for p in edits), *forwards])
