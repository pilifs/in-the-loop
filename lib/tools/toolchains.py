"""Repository tools and native dependency manifests. Only the explicit installer writes a file."""
from __future__ import annotations

import hashlib
from importlib import metadata
import io
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile

MANIFEST = "toolchains.toml"
PLATFORM = "linux-x86_64"
VERSION = re.compile(r"[0-9]+(?:\.[0-9]+)+(?:[-+a-zA-Z][0-9A-Za-z.+-]*)?")
INSTALLERS = {"system", "archive", "source-build", "rustup", "sdkman", "elan", "bundled", "external", "npm", "python-wheel"}
# The manifest is data. Only reviewed probes may run a subprocess.
COMMANDS = {"python", "git", "jj", "bash", "cargo", "rustc", "cc", "cxx", "java", "javac",
            "jbmc", "z3", "cvc5", "node", "bwrap", "systemd-run", "ruff"}
DIGESTS = {"agy", "bitwuzla", "tlc", "lean", "lake"}
METADATA = {"claude", "codex", "npm", "maven", "gradle"}
OFFLINE = {"CARGO_NET_OFFLINE": "true", "RUSTUP_AUTO_INSTALL": "0"}


def require(condition, message):
    if not condition:
        raise ValueError(f"{MANIFEST}: {message}")


def read(root):
    root = root.resolve()
    path = root / MANIFEST
    require(path.resolve() == path, "expected a regular manifest")
    doc = tomllib.loads(path.read_text(encoding="utf-8"))
    require(set(doc) == {"schema", "tools", "groups", "dependencies"} and doc["schema"] == "itl-toolchains/v2",
            "expected schema itl-toolchains/v2, tools, groups and dependencies")
    tools, groups, deps = doc["tools"], doc["groups"], doc["dependencies"]
    require(all(isinstance(x, dict) and x for x in (tools, groups, deps)), "expected nonempty tables")
    for name, spec in tools.items():
        require(isinstance(spec, dict) and set(spec) <= {"installer", "package", "cargo", "distribution", "minimum",
                                                         "exact", "major", "sha256", PLATFORM}, f"unknown fields for {name}")
        require(isinstance(spec.get("installer"), str) and spec["installer"] in INSTALLERS, f"unknown installer for {name}")
        package = spec.get("package", name)
        require(isinstance(package, str) and package.strip() and package.isprintable(), f"invalid package for {name}")
        require(not ("distribution" in spec and "cargo" in spec), f"conflicting probes for {name}")
        if "distribution" in spec:
            require(name == "jsonschema" and spec["distribution"] == name, f"unknown distribution for {name}")
        elif "cargo" in spec:
            require(name in ("clippy", "nextest") and spec["cargo"] == name, f"unknown Cargo component {name}")
        else:
            require(name in COMMANDS | DIGESTS | METADATA, f"no version probe for {name}")
        if name in DIGESTS:
            require(isinstance(spec.get("sha256"), str) and re.fullmatch("[0-9a-f]{64}", spec["sha256"]),
                    f"missing or invalid artifact digest for {name}")
        else:
            require("sha256" not in spec, f"no digest probe for {name}")
        if name != "agy":
            require(isinstance(spec.get("exact"), str) and VERSION.fullmatch(spec["exact"]), f"expected an exact version for {name}")
        else:
            require(not spec.keys() & {"exact", "major", "minimum"}, "agy uses a digest pin only")
        require(not ("major" in spec and "minimum" in spec), f"two compatibility constraints for {name}")
        if "major" in spec:
            require(type(spec["major"]) is int and spec["major"] > 0, f"invalid major for {name}")
        if "minimum" in spec:
            require(isinstance(spec["minimum"], str) and re.fullmatch(r"\d+(?:\.\d+)+", spec["minimum"]), f"invalid minimum for {name}")
        if "exact" in spec:
            require(compatible(spec, spec["exact"]), f"pin outside compatibility range for {name}")
        if name in ("lean", "lake"):
            require(re.fullmatch(r"leanprover/lean4:v[0-9.]+", package), f"invalid elan package for {name}")
        if name == "ruff":
            require(spec["installer"] == "python-wheel", "Ruff requires the python-wheel installer")
        if PLATFORM in spec:
            pin = spec[PLATFORM]
            require(name == "ruff" and isinstance(pin, dict) and set(pin) == {"url", "sha256", "readiness"}
                    and all(isinstance(v, str) for v in pin.values())
                    and pin["url"].startswith("https://files.pythonhosted.org/") and pin["url"].endswith(".whl")
                    and all(re.fullmatch("[0-9a-f]{64}", pin[k]) for k in ("sha256", "readiness")), "invalid Ruff artifact")
    require("ruff" in tools and "exact" in tools["ruff"] and PLATFORM in tools["ruff"], "missing pinned Ruff")
    if "lean" in tools and "lake" in tools:
        require(tools["lean"]["package"] == tools["lake"]["package"] == "leanprover/lean4:v" + tools["lean"]["exact"],
                "Lean and Lake need the same pinned toolchain")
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


def compatible(spec, found):
    if "major" in spec:
        return found.split(".")[0] == str(spec["major"])
    if "minimum" in spec:
        value = tuple(map(int, re.match(r"[0-9.]+", found)[0].split(".")))
        lower = tuple(map(int, spec["minimum"].split(".")))
        return value + (0,) * max(0, len(lower) - len(value)) >= lower
    return True


def matches(spec, found):
    return compatible(spec, found) and spec.get("exact", found) == found


def verdict(spec, version=None, sha256=None):
    """Distinguish a usable version outside the development pin from an unsupported one."""
    if "sha256" in spec:
        if not sha256:
            return "unavailable"
        if spec["sha256"] != sha256:
            return "drift"
        if version is None:
            return "ok"
    if not version or not VERSION.fullmatch(version):
        return "unavailable"
    if not compatible(spec, version):
        return "wrong-version"
    return "ok" if spec.get("exact", version) == version else "drift"


def artifact(name, spec, exe):
    if name == "bitwuzla":
        home = Path(os.environ.get("JVMCONTRACT_BITWUZLA") or "~/tools/bitwuzla/current").expanduser()
        if home.is_file():
            return home
        lib = home / "lib"
        return next((p for p in [lib / "libbitwuzla.so", *sorted(lib.glob("*/libbitwuzla.so"))] if p.is_file()), None)
    if name in ("lean", "lake"):
        # Query the proof toolchain itself. Calling an elan shim can download another release.
        home = Path(os.environ.get("ELAN_HOME") or Path.home() / ".elan")
        folder = spec["package"].replace("/", "--").replace(":", "---")
        return home / "toolchains" / folder / "bin" / name
    if name == "tlc" and exe:
        # The checkout's installer wraps the JAR in a small shell launcher.
        with Path(exe).open() as wrapper:
            words = shlex.split(wrapper.read(4096), comments=True)
        if "-cp" not in words or words.index("-cp") + 1 >= len(words):
            raise ValueError("unknown TLC launcher")
        jar = Path(words[words.index("-cp") + 1])
        if not jar.is_absolute():
            raise ValueError("expected absolute TLC classpath")
        return jar
    return Path(exe) if exe else None


def observed(name, path):
    if name == "claude":
        return path.name if path.parent.name == "versions" else None
    if name in ("npm", "codex"):
        package = json.loads((path.parent.parent / "package.json").read_text())
        if not isinstance(package, dict) or package.get("name") != {"npm": "npm", "codex": "@openai/codex"}[name]:
            raise ValueError("unexpected npm package identity")
        return package.get("version")
    if name in ("gradle", "maven"):
        prefix = "gradle-launcher-" if name == "gradle" else "maven-core-"
        jars = list((path.parent.parent / "lib").glob(prefix + "*.jar"))
        return jars[0].stem[len(prefix):] if len(jars) == 1 else None
    args = {"cc": ["-dumpfullversion"], "cxx": ["-dumpfullversion"],
            "clippy": ["clippy", "--version"], "nextest": ["nextest", "--version"]}
    run = subprocess.run([str(path), *args.get(name, ["--version"])], capture_output=True, stdin=subprocess.DEVNULL,
                         text=True, errors="replace", timeout=10, env={**os.environ, **OFFLINE})
    first = (run.stdout or run.stderr).splitlines()
    match = VERSION.search(first[0]) if first else None
    return match[0] if run.returncode == 0 and match else None


def probe(name, spec):
    """Inspect local evidence without launching a client, resolving packages or installing tools."""
    row = dict(tool=name, requirement=spec, state="missing")
    try:
        if "distribution" in spec:
            version = metadata.version(spec["distribution"])
        else:
            command = {"cxx": "c++", "maven": "mvn", "clippy": "cargo", "nextest": "cargo"}.get(name, name)
            exe = sys.executable if name == "python" else shutil.which(command)
            if name == "ruff" and location(spec).is_file():
                exe = str(location(spec))
            path = artifact(name, spec, exe)
            if not path or not path.is_file() or (name in ("lean", "lake") and not os.access(path, os.X_OK)):
                return row
            row["path"] = str(path)
            if name in DIGESTS:
                with path.open("rb") as handle:
                    digest = hashlib.file_digest(handle, "sha256").hexdigest()
                state = verdict(spec, sha256=digest)
                return dict(row, state=state, sha256=digest, version=spec.get("exact") if state == "ok" else None)
            row["executable"] = exe
            version = observed(name, path.resolve() if name in METADATA else path)
        if not isinstance(version, str) or not VERSION.fullmatch(version):
            return dict(row, state="unavailable", reason="cannot identify installed version")
        return dict(row, version=version, state=verdict(spec, version))
    except metadata.PackageNotFoundError:
        return row
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        return dict(row, state="unavailable", reason=str(exc))


def check(root, group=None, *, tool=None):
    doc = read(root)
    if group is not None and group not in doc["groups"]:
        raise ValueError("choose a group from " + ", ".join(doc["groups"]))
    if tool is not None and tool not in doc["tools"]:
        raise ValueError("unknown tool " + tool)
    names = [tool] if tool is not None else doc["groups"][group] if group is not None else doc["tools"]
    rows = [probe(k, doc["tools"][k]) for k in names]
    return dict(schema="factory-tools/v2", group=group, tools=rows, dependencies=doc["dependencies"],
                groups=doc["groups"], ok=all(row["state"] == "ok" for row in rows))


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
