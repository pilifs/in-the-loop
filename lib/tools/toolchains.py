"""Repository tools and native dependency manifests. Only the explicit installer writes a file."""
from __future__ import annotations

import hashlib
from importlib import metadata
import io
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile

MANIFEST = "toolchains.toml"
PLATFORM = "linux-x86_64"
VERSION = re.compile(r"[0-9]+(?:\.[0-9]+)+")
OFFLINE = {"CARGO_NET_OFFLINE": "true", "RUSTUP_AUTO_INSTALL": "0"}


def require(condition, message):
    if not condition:
        raise ValueError(f"{MANIFEST}: {message}")


def read(root):
    root = root.resolve()
    path = root / MANIFEST
    require(path.resolve() == path, "expected a regular manifest")
    doc = tomllib.loads(path.read_text(encoding="utf-8"))
    require(set(doc) == {"schema", "tools", "groups", "dependencies"} and doc["schema"] == "itl-toolchains/v1",
            "expected schema itl-toolchains/v1, tools, groups and dependencies")
    tools, groups, deps = doc["tools"], doc["groups"], doc["dependencies"]
    require(all(isinstance(x, dict) and x for x in (tools, groups, deps)), "expected nonempty tables")
    for name, spec in tools.items():
        if isinstance(spec, dict) and "library" in spec:
            require(set(spec) == {"library", "home", "env"} and all(isinstance(v, str) and v for v in spec.values())
                    and Path(spec["library"]).name == spec["library"] and re.fullmatch(r"[A-Z_]+", spec["env"]),
                    f"invalid shared library for {name}")
            continue
        require(isinstance(spec, dict) and set(spec) <= {"command", "cargo", "distribution", "minimum", "exact", "major", PLATFORM},
                f"unknown fields for {name}")
        require(len(set(spec) & {"command", "cargo", "distribution"}) <= 1, f"several providers for {name}")
        for value in [name, *(spec[k] for k in ("command", "cargo", "distribution") if k in spec)]:
            require(isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_+.-]*", value), f"invalid tool name for {name}")
        require(len(set(spec) & {"minimum", "exact", "major"}) <= 1, f"several versions for {name}")
        for field in ("minimum", "exact"):
            if field in spec:
                require(isinstance(spec[field], str) and VERSION.fullmatch(spec[field]), f"invalid {field} for {name}")
        if "major" in spec:
            require(type(spec["major"]) is int and spec["major"] > 0, f"invalid major for {name}")
        if "cargo" in spec:
            require(spec["cargo"] in ("clippy", "nextest"), f"unknown Cargo version probe for {name}")
        elif set(spec).intersection(("minimum", "exact", "major")) and "distribution" not in spec:
            require(spec.get("command", name) in ("python3", "git", "cargo", "rustc", "java", "javac", "jbmc", "ruff"),
                    f"no version probe for {name}")
        if PLATFORM in spec:
            pin = spec[PLATFORM]
            require(name == "ruff" and isinstance(pin, dict) and set(pin) == {"url", "sha256", "readiness"}
                    and all(isinstance(v, str) for v in pin.values())
                    and pin["url"].startswith("https://files.pythonhosted.org/") and pin["url"].endswith(".whl")
                    and all(re.fullmatch("[0-9a-f]{64}", pin[k]) for k in ("sha256", "readiness")), "invalid Ruff artifact")
    require("ruff" in tools and "exact" in tools["ruff"] and PLATFORM in tools["ruff"], "missing pinned Ruff")
    require(set(deps) <= groups.keys(), "unknown dependency group")
    for group, names in groups.items():
        require(isinstance(names, list) and names and all(isinstance(n, str) and n in tools for n in names)
                and len(set(names)) == len(names), f"invalid or duplicated tools in {group}")
        files = deps.get(group, [])
        require(isinstance(files, list), f"expected a file list for {group}")
        for file in files:
            require(isinstance(file, str) and not Path(file).is_absolute() and ".." not in Path(file).parts
                    and (root / file).resolve() == root / file and (root / file).is_file(), f"missing dependency file {file}")
    return doc


def location(spec):
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return base / "in-the-loop" / "toolchains" / spec[PLATFORM]["sha256"] / "ruff"


def matches(spec, found):
    if "major" in spec:
        return found.split(".")[0] == str(spec["major"])
    if "exact" in spec:
        return found == spec["exact"]
    if "minimum" in spec:
        value = tuple(map(int, found.split(".")))
        lower = tuple(map(int, spec["minimum"].split(".")))
        return value + (0,) * max(0, len(lower) - len(value)) >= lower
    return True


def probe(name, spec):
    """Presence checks never launch agents, proof tools or package managers."""
    row = dict(tool=name, requirement=spec, state="missing")
    try:
        if "library" in spec:
            home = Path(os.environ.get(spec["env"]) or spec["home"]).expanduser()
            candidates = [home, home / "lib" / spec["library"], *sorted((home / "lib").glob("*/" + spec["library"]))]
            return dict(row, state="present") if any(p.is_file() for p in candidates) else row
        if "distribution" in spec:
            version = metadata.version(spec["distribution"])
        else:
            command = spec.get("command", name)
            if "cargo" in spec:
                command = "cargo"
            exe = sys.executable if name == "python" else shutil.which(command)
            if name == "ruff" and location(spec).is_file():
                exe = str(location(spec))
            if not exe:
                return row
            row["executable"] = exe
            if not set(spec).intersection(("minimum", "exact", "major", "cargo")):
                return dict(row, state="present")
            argv = [exe, *([spec["cargo"]] if "cargo" in spec else []), "--version"]
            run = subprocess.run(argv, capture_output=True, stdin=subprocess.DEVNULL, text=True, errors="replace",
                                 timeout=10, env={**os.environ, **OFFLINE})
            first = (run.stdout or run.stderr).splitlines()
            match = VERSION.search(first[0]) if first else None
            if run.returncode or not match:
                return dict(row, state="unavailable", reason=f"{command} version check failed")
            version = match[0]
        return dict(row, version=version, state="ok" if matches(spec, version) else "wrong-version")
    except metadata.PackageNotFoundError:
        return row
    except (OSError, subprocess.TimeoutExpired) as exc:
        return dict(row, state="unavailable", reason=str(exc))


def check(root, group):
    doc = read(root)
    if group and group not in doc["groups"]:
        raise ValueError("choose a group from " + ", ".join(doc["groups"]))
    names = doc["groups"][group] if group else doc["tools"]
    rows = [probe(k, doc["tools"][k]) for k in names]
    return dict(schema="factory-tools/v1", group=group, tools=rows, dependencies=doc["dependencies"],
                groups=doc["groups"], ok=all(row["state"] in ("ok", "present") for row in rows))


def wheel_path(pin):
    if view := os.environ.get("RUFF_VIEW"):
        return Path(view) / "ruff.whl"
    import pipeline

    runner = pipeline.load_config()["runner"]
    store = pipeline.readiness.Store(runner["readiness_dir"], pipeline.storage.Router.from_runner(runner))
    return store.bundle(pin["readiness"]) / "ruff.whl"


def ruff(root):
    spec = read(root)["tools"]["ruff"]
    row = probe("ruff", spec)
    if row["state"] != "ok":
        raise OSError(f"Ruff {spec['exact']} needed ({row['state']}). Use python3 factory tools install ruff")
    return row["executable"]


def install(root, wheel=None):
    """Publish just the verified executable under a digest-specific user path."""
    spec = read(root)["tools"]["ruff"]
    pin, destination = spec[PLATFORM], location(spec)
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("the pinned Ruff wheel requires Linux x86-64")
    source = Path(wheel) if wheel else wheel_path(pin)
    if not source.is_file():
        raise OSError(f"Ruff wheel unavailable. Waiting for readiness {pin['readiness']} or pass --wheel FILE")
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError("Ruff wheel does not match the SHA-256 in toolchains.toml")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            binary = archive.read(f"ruff-{spec['exact']}.data/scripts/ruff")
    except (KeyError, zipfile.BadZipFile) as exc:
        raise ValueError("pinned wheel lacks the expected Ruff binary") from exc
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        staged = Path(folder) / "ruff"
        staged.write_bytes(binary)
        staged.chmod(0o755)
        try:
            checked = subprocess.run([str(staged), "--version"], capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Ruff version check timed out") from exc
        if checked.returncode or checked.stdout.strip() != "ruff " + spec["exact"]:
            raise ValueError("wheel executable failed its version check")
        os.replace(staged, destination)
    return dict(path=str(destination), version=spec["exact"], sha256=pin["sha256"])
