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
import stat
import tarfile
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


# Only these tools have reviewed executable names and archive layouts.
MANAGED = {"ruff": ("python-wheel", "ruff"), "nextest": ("archive", "cargo-nextest")}


def nextest_url(version):
    release = "cargo-nextest-" + version
    return f"https://github.com/nextest-rs/nextest/releases/download/{release}/{release}-x86_64-unknown-linux-gnu.tar.gz"


def validate_pin(name, spec):
    installer, _ = MANAGED[name]
    pin = spec.get(PLATFORM)
    keys = {"url", "sha256", "readiness"}
    require(spec["installer"] == installer and isinstance(pin, dict) and set(pin) == keys
            and isinstance(pin["url"], str)
            and all(isinstance(pin[k], str) and re.fullmatch("[0-9a-f]{64}", pin[k]) for k in keys - {"url"}),
            f"invalid {name} artifact or installer")
    if name == "ruff":
        require(pin["url"].startswith("https://files.pythonhosted.org/") and pin["url"].endswith(".whl"),
                "invalid Ruff artifact")
    else:
        require(pin["url"] == nextest_url(spec["exact"]), "invalid nextest release URL")


def read(root):
    return snapshot(root)[0]


def snapshot(root):
    """Bind evidence to the same bytes that passed manifest validation."""
    root = root.resolve()
    path = root / MANIFEST
    require(path.resolve() == path, "expected a regular manifest")
    raw = path.read_bytes()
    doc = tomllib.loads(raw.decode("utf-8"))
    require(set(doc) - {"scripts"} == {"schema", "tools", "groups", "dependencies"} and doc["schema"] == "itl-toolchains/v2",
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
        if name in MANAGED:
            validate_pin(name, spec)
        else:
            require(PLATFORM not in spec, f"no managed installation for {name}")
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
        if group == "engine" and files:
            # Resolve the pair together. A leftover lock in the other tree
            # cannot supply a missing file, even when its name still exists.
            from build.checks.rust_test_run import engine_workspace

            workspace = engine_workspace(root)
            if workspace:
                for index, file in enumerate(files):
                    if file in ("engine/Cargo.toml", "engine/Cargo.lock"):
                        files[index] = (workspace / Path(file).name).relative_to(root).as_posix()
        for file in files:
            require(isinstance(file, str) and not Path(file).is_absolute() and ".." not in Path(file).parts
                    and (root / file).resolve() == root / file and (root / file).is_file(), f"missing dependency file {file}")
    if "scripts" in doc:
        from build.checks import script_targets
        script_targets.validate(doc["scripts"], tools)
    return doc, dict(path=MANIFEST, sha256=hashlib.sha256(raw).hexdigest())


def store():
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    if not base.is_absolute():
        raise ValueError("XDG_DATA_HOME must be absolute")
    return base / "in-the-loop" / "toolchains"


def relative_path(name, spec):
    return Path(name) / spec["exact"] / PLATFORM / spec[PLATFORM]["sha256"] / MANAGED[name][1]


def supported():
    return sys.platform == "linux" and platform.machine() == "x86_64"


def verify(path):
    receipt = path.parent / "executable.sha256"
    if (path.parent.is_symlink() or path.is_symlink() or receipt.is_symlink()
            or not path.is_file() or not os.access(path, os.X_OK) or not receipt.is_file()):
        raise ValueError(f"incomplete managed installation at {path}")
    with path.open("rb") as binary:
        if hashlib.file_digest(binary, "sha256").hexdigest() != receipt.read_text().strip():
            raise ValueError(f"managed executable digest mismatch at {path}")


def managed(name, spec):
    if name not in MANAGED or not supported():
        return None
    path = store() / relative_path(name, spec)
    if path.parent.exists() or path.parent.is_symlink():
        verify(path)
        return path
    if name == "ruff":
        legacy = store() / spec[PLATFORM]["sha256"] / "ruff"
        if legacy.is_file():
            return legacy
    return None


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
    if name in MANAGED and first:
        fields = first[0].split()
        if len(fields) < 2 or fields[0] != MANAGED[name][1]:
            return None
        return fields[1] if run.returncode == 0 else None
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
            if selected := managed(name, spec):
                exe = str(selected)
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


VIEWS = {"ruff": ("RUFF_VIEW", "ruff.whl"), "nextest": ("NEXTEST_VIEW", "nextest.tar.gz")}


def readiness_store():
    import pipeline

    runner = pipeline.load_config()["runner"]
    local = pipeline.readiness.Store(runner["readiness_dir"], pipeline.storage.Router.from_runner(runner))
    local.readonly_checks = True
    return local


def request_file(root, key):
    require(isinstance(key, str) and re.fullmatch("[0-9a-f]{64}", key), "expected a full readiness key")
    path = root.resolve() / "verification/readiness" / (key + ".json")
    require(path.resolve() == path, "expected a regular readiness request")
    return path


def request(root, key):
    import readiness

    operation = json.loads(request_file(root, key).read_text())
    try:
        valid = isinstance(operation, dict) and not readiness.problems(operation) and readiness.key(operation) == key
    except (KeyError, TypeError, AttributeError):
        valid = False
    require(valid, f"readiness operation does not match its key {key}")
    return operation


def pinned_request(root, info):
    name = info["tool"]
    variable, filename = VIEWS[name]
    operation = request(root, info["readiness"])
    expected = dict(path=filename, url=info["url"], sha256=info["sha256"])
    if (operation.get("view") != {"env": variable} or operation.get("pinned") != [expected]
            or operation["describes"].get("version") != info["version"]
            or operation["describes"].get("platform") != info["platform"]):
        raise ValueError(f"{name} readiness operation does not match its pin")
    return operation


def prepared(root, info):
    """Accept a job view or a locally satisfied request. Never start a resolver."""
    pinned_request(root, info)
    key = info["readiness"]
    variable, filename = VIEWS[info["tool"]]
    if view := os.environ.get(variable):
        source = Path(view) / filename
    else:
        local = readiness_store()
        status = local.check(key)
        if status["state"] != "satisfied":
            return status, None
        source = local.bundle(key) / filename
    if not source.is_file():
        raise ValueError(f"missing {filename} in prepared {variable}")
    return {"state": "satisfied"}, source


def ruff(root):
    spec = read(root)["tools"]["ruff"]
    row = probe("ruff", spec)
    if row["state"] != "ok":
        raise OSError(f"Ruff {spec['exact']} needed ({row['state']}). Use python3 factory tools install ruff")
    return row["executable"]


def plan(root, name):
    spec = read(root)["tools"].get(name)
    if spec is None:
        raise ValueError("unknown tool " + name)
    return installation(name, spec)


def installation(name, spec):
    if name not in MANAGED:
        raise ValueError(f"{name} uses {spec['installer']} outside Factory. See tools show {name}")
    if not supported():
        raise OSError(f"the pinned {name} artifact requires Linux x86-64")
    pin = spec[PLATFORM]
    return dict(tool=name, version=spec["exact"], installer=spec["installer"], platform=PLATFORM,
                path=str(store() / relative_path(name, spec)), **pin)


def wheel_binary(data, version):
    member = f"ruff-{version}.data/scripts/ruff"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = [f for f in archive.infolist() if f.filename == member]
        if len(files) != 1 or stat.S_IFMT(files[0].external_attr >> 16) not in (0, stat.S_IFREG):
            raise ValueError("expected one regular Ruff executable")
        return archive.read(files[0])


def nextest_binary(data, version):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        files = [f for f in archive if f.name in ("cargo-nextest", "./cargo-nextest")]
        if len(files) != 1 or not files[0].isfile():
            raise ValueError("expected one regular cargo-nextest executable")
        return archive.extractfile(files[0]).read()


EXTRACT = {"python-wheel": wheel_binary, "archive": nextest_binary}


def check_version(name, path, version):
    try:
        if observed(name, path) != version:
            raise ValueError(f"{name} executable failed its version check for {version}")
    except subprocess.TimeoutExpired as exc:
        raise OSError(f"{name} version check timed out") from exc


def install(root, wheel=None, *, name="ruff", archive=None, dry_run=False):
    """Publish an immutable directory, including its integrity check, in one rename."""
    info = plan(root, name)
    if (wheel and name != "ruff") or (archive and name != "nextest"):
        raise ValueError("use --wheel for Ruff or --archive for Nextest")
    source = wheel or archive
    if dry_run:
        return dict(info, state="preview", source=str(source) if source else None)
    return publish(root, info, source)


def publish(root, info, source):
    name = info["tool"]
    destination = Path(info["path"])
    exists = destination.parent.exists() or destination.parent.is_symlink()
    if exists:
        verify(destination)
        check_version(name, destination, info["version"])
        if not source:
            return dict(info, state="verified")
    if not source:
        status, source = prepared(root, info)
        if source is None:
            flag = "--wheel" if name == "ruff" else "--archive"
            raise OSError(f"{status['why']}. Supply prepared bytes with {flag} FILE")
    data = Path(source).read_bytes()
    if hashlib.sha256(data).hexdigest() != info["sha256"]:
        raise ValueError(f"{name} archive does not match the SHA-256 in toolchains.toml")
    try:
        binary = EXTRACT[info["installer"]](data, info["version"])
    except (tarfile.TarError, zipfile.BadZipFile, EOFError) as exc:
        raise ValueError(f"invalid {name} archive") from exc
    digest = hashlib.sha256(binary).hexdigest()
    parent = destination.parent.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as folder:
        stage = Path(folder) / "install"
        stage.mkdir()
        staged = stage / destination.name
        staged.write_bytes(binary)
        staged.chmod(0o755)
        (stage / "executable.sha256").write_text(digest + "\n")
        check_version(name, staged, info["version"])
        verify(staged)
        try:
            stage.rename(destination.parent)
        except OSError:
            # Another workspace may have published this exact pin first.
            if not destination.is_file():
                raise
            verify(destination)
            if hashlib.sha256(destination.read_bytes()).hexdigest() != digest:
                raise ValueError(f"conflicting installation at {destination}") from None
            return dict(info, state="verified")
    return dict(info, state="installed")


def sync_action(name, state, readiness=None):
    if state == "ok":
        return "keep"
    if name not in MANAGED:
        return "manual"
    return {None: "inspect", "satisfied": "install", "waiting": "wait"}.get(readiness, "blocked")


def sync_tool(root, name, spec, dry_run):
    row = probe(name, spec)
    row["action"] = sync_action(name, row["state"])
    if row["action"] != "inspect":
        return row
    try:
        info = installation(name, spec)
        row.update(destination=info["path"], readiness=info["readiness"])
        if os.path.lexists(Path(info["path"]).parent):
            raise ValueError(row.get("reason", "managed executable no longer matches its pin"))
        status, source = prepared(root, info)
        row["action"] = sync_action(name, row["state"], status["state"])
        if source is None:
            row["reason"] = status["why"]
            return row
        row["source"] = str(source)
        if dry_run:
            with source.open("rb") as handle:
                if hashlib.file_digest(handle, "sha256").hexdigest() != info["sha256"]:
                    raise ValueError(f"{name} archive does not match the pinned SHA-256")
            return row
        result = publish(root, info, source)
        after = probe(name, spec)
        if after["state"] != "ok" or after.get("path") != result["path"]:
            raise ValueError(f"could not verify selected {name} after installation")
        return dict(after, action=result["state"], previous=row["state"], readiness=info["readiness"])
    except (OSError, ValueError) as error:
        return dict(row, action="blocked", reason=str(error))


def sync(root, groups, *, dry_run=False):
    """Resolve each tool once against one manifest snapshot. Keep unrelated groups untouched."""
    doc = read(root)
    groups = list(dict.fromkeys(groups))
    if not groups or not set(groups) <= doc["groups"].keys():
        raise ValueError("choose groups from " + ", ".join(doc["groups"]))
    names = dict.fromkeys(name for group in groups for name in doc["groups"][group])
    rows = [sync_tool(root, name, doc["tools"][name], dry_run) for name in names]
    return dict(schema="factory-tools-sync/v1", groups=groups, dryRun=dry_run, tools=rows,
                ok=all(r["state"] == "ok" for r in rows),
                blocked=any(r["action"] in ("manual", "wait", "blocked") for r in rows))
