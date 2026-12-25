"""Rust for ordinary steps with an empty home. Only the runner chooses host paths.

A rustup proxy without its home is not a compiler. Select the installed toolchain once, before any step,
then mount it read-only. Keep the registry sources, build outputs and Cargo's locks private to the job.
A job with readiness declares its own complete input view instead.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess


def _executable(path):
    return path.is_file() and os.access(path, os.X_OK)


def _toolchain(search, cargo_home, rustup_home):
    """Use the runner's rustup selection, or system programs already visible outside its home."""
    path = os.pathsep.join((search, str(cargo_home / "bin")))
    rustc = shutil.which("rustc", path=path)
    if not rustc:
        raise ValueError("rustc is required for Rust jobs")
    compiler = Path(rustc).resolve()
    rustup = shutil.which("rustup", path=path)
    proxy = rustup and compiler.samefile(rustup)
    if proxy:
        # Never ask rustup from the submitted working tree or with a job-supplied environment.
        found = subprocess.run([rustup, "which", "rustc"], cwd=Path.home(), capture_output=True, text=True, timeout=10)
        if found.returncode:
            raise ValueError("rustup could not select an installed compiler")
        compiler = Path(found.stdout.strip()).resolve()
    root = compiler.parent.parent
    if compiler == root / "bin/rustc" and root.parent == (rustup_home / "toolchains").resolve() and _executable(compiler):
        return root
    if proxy:
        raise ValueError("rustup did not select a toolchain in the installed toolchains directory")
    return None


class Tools:
    def __init__(self):
        self.mounts = []
        self.bins = []
        self.variables = {}

    def install(self, box, env, submitted):
        # A build path or compiler wrapper from the service can point back into the hidden home or
        # a shared build tree. Keep the step's own choices, including a job that brings its own cache.
        for name in list(env):
            if name.startswith(("CARGO_", "RUSTUP_", "RUSTC", "RUSTDOC")) and name not in submitted and name != "CARGO_NET_OFFLINE":
                env.pop(name)
        for path, target in self.mounts:
            if "CARGO_HOME" in submitted and target.startswith("/tmp/itl-cargo/"):
                continue
            box[-1:-1] = ["--ro-bind", str(path), target]
        env["PATH"] = os.pathsep.join([*self.bins, env.get("PATH", os.defpath)])
        env.update({k: v for k, v in self.variables.items() if k not in submitted})


def _registry(tools, home):
    """Only public crates.io downloads. Cargo extracts sources into the step's own writable temporary space."""
    # The runner may keep its registry on a separate volume. Never bind the registry itself.
    registry = (home / "registry").resolve()
    tools.variables["CARGO_HOME"] = "/tmp/itl-cargo"
    for part in ("index", "cache"):
        folder = registry / part
        if folder.resolve() != folder or not folder.is_dir():
            continue
        for source in folder.iterdir():
            if re.fullmatch(r"index\.crates\.io-[0-9a-f]{16}", source.name) and not source.is_symlink() and source.is_dir():
                tools.mounts.append((source, f"/tmp/itl-cargo/registry/{part}/{source.name}"))


def _companions(tools, requires, search, adapter):
    """The Rust integration tests call the declared JDK and load TLC by its configured jar."""
    if requires.intersection(("java", "javac")):
        java = shutil.which("java", path=search)
        if not java and not os.environ.get("JAVA_HOME"):
            raise ValueError("the declared JDK is unavailable")
        home = Path(java).resolve().parent.parent if java else Path(os.environ["JAVA_HOME"]).resolve()
        if not (home / "lib/modules").is_file() or not all(_executable(home / "bin" / name) for name in requires & {"java", "javac"}):
            raise ValueError("the declared JDK needs a complete Java installation")
        tools.mounts.append((home, "/run/itl-jdk"))
        tools.variables["JAVA_HOME"] = "/run/itl-jdk"
        tools.bins.append("/run/itl-jdk/bin")
    if "tlc" in requires and adapter.NAME == "verification":
        jar = adapter.tla2tools()
        if not jar or not jar.is_file():
            raise ValueError("the declared TLC jar is unavailable")
        tools.mounts.append((jar.resolve(), "/run/itl-tools/tla2tools.jar"))
        tools.variables["TLA2TOOLS_JAR"] = "/run/itl-tools/tla2tools.jar"


def missing(job, entry, adapter, sandbox):
    """Check a Rust requirement against what the step will receive, before any job command runs."""
    names = job.get("requires", [])
    required = set(names)
    if (not required.intersection(("cargo", "rustc")) or not entry.get("storageLease")
            or any("readiness" in need for need in job.get("needs") or []) or job.get("purpose") == "resolve"):
        return adapter.missing(names)

    search = sandbox.runner_path()
    tools = Tools()
    try:
        home = Path.home()
        cargo_home = Path(os.environ.get("CARGO_HOME") or home / ".cargo").resolve()
        rustup_home = Path(os.environ.get("RUSTUP_HOME") or home / ".rustup").resolve()
        root = _toolchain(search, cargo_home, rustup_home)
        commands = ["rustc", "cargo"] if "cargo" in required else ["rustc"]
        if root:
            for name in commands:
                tool = root / "bin" / name
                if not _executable(tool) or not tool.resolve().is_relative_to(root):
                    raise ValueError(f"the selected Rust toolchain lacks {name}")
            tools.mounts.append((root, "/run/itl-rust"))
            tools.bins.append("/run/itl-rust/bin")
        else:
            for command in commands:
                path = shutil.which(command, path=search)
                masked = (home, Path("/run"), Path("/tmp"), Path("/var/tmp"), Path("/dev/shm"))
                if (not path or not Path(path).is_absolute()
                        or any(p.is_relative_to(parent) for p in (Path(path), Path(path).resolve()) for parent in masked)):
                    raise ValueError(f"{command} needs a system installation or an installed rustup toolchain")
        if "cargo" in required:
            _registry(tools, cargo_home)
        _companions(tools, required, search, adapter)
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        return [f"Rust in an empty-home step ({error}). Install the required tools on the runner or declare them with --needs-readiness"]
    entry["rustTools"] = tools
    return adapter.missing([name for name in names if name not in commands and name not in ("java", "javac")])
