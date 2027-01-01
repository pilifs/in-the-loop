"""Tools for ordinary routed jobs whose steps have an empty home.

Select installations from the runner's environment during preparation. Only the resulting read-only mounts
and in-step paths go into an isolated step. Prepared inputs and resolution services have their own views.
"""
import os
from pathlib import Path
import shutil
import subprocess

import rust_tools


class Tools:
    def __init__(self, rust):
        self.rust = rust
        self.mounts = []
        self.bins = []
        self.variables = {}

    def install(self, box, env, submitted):
        if self.rust:
            # A wrapper or build path from the service can point back into its hidden home or a shared build tree.
            for name in list(env):
                if name.startswith(("CARGO_", "RUSTUP_", "RUSTC", "RUSTDOC")) and name not in submitted and name != "CARGO_NET_OFFLINE":
                    env.pop(name)
        for path, target in self.mounts:
            if "CARGO_HOME" in submitted and target.startswith("/tmp/itl-cargo/"):
                continue
            box[-1:-1] = ["--ro-bind", str(path), target]
        env["PATH"] = os.pathsep.join([*self.bins, env.get("PATH", os.defpath)])
        env.update({k: v for k, v in self.variables.items() if k not in submitted})


def _java_home(commands, search):
    """Find one installation for all requested Java commands. A PATH entry may be a launcher on its own."""
    homes = [Path(found).resolve().parent.parent for name in ("java", "javac")
             if name in commands and (found := shutil.which(name, path=search))]
    if configured := os.environ.get("JAVA_HOME"):
        homes.append(Path(configured).resolve())
    for home in homes:
        # Bind only a Java installation, never the parent of an arbitrary wrapper in ~/bin.
        if Path.home().resolve().is_relative_to(home):
            continue
        if not any((home / marker).is_file() for marker in ("lib/modules", "jre/lib/rt.jar", "lib/rt.jar")):
            continue
        binaries = [home / "bin" / name for name in commands]
        if all(p.is_file() and os.access(p, os.X_OK) and p.resolve().is_relative_to(home) for p in binaries):
            return home
    raise ValueError(f"no Java installation provides {', '.join(sorted(commands))} together on PATH or in JAVA_HOME")


def missing(job, entry, adapter, sandbox):
    """Check the tools a step will actually see. Leave other requirements to the workload."""
    names = job.get("requires", [])
    required = set(names)
    rust = required & {"cargo", "rustc"}
    java = required & {"java", "javac"}
    tla2tools = getattr(adapter, "tla2tools", None)     # only a workload that knows TLC has its jar
    tlc = "tlc" in required and tla2tools is not None
    if tlc:
        java.add("java")  # Its workload runs the jar with this runtime.
    if (not (rust or java) or not entry.get("storageLease")
            or any("readiness" in need for need in job.get("needs") or []) or job.get("purpose") == "resolve"):
        return adapter.missing(names)

    search = sandbox.runner_path()
    tools = Tools(bool(rust))
    try:
        if rust:
            rust_tools.add(tools, rust, search)
        if java:
            tools.mounts.append((_java_home(java, search), "/run/itl-jdk"))
            tools.variables["JAVA_HOME"] = "/run/itl-jdk"
            tools.bins.append("/run/itl-jdk/bin")
        if tlc:
            jar = tla2tools()
            if not jar or not jar.is_file():
                raise ValueError("the declared TLC jar is unavailable")
            tools.mounts.append((jar.resolve(), "/run/itl-tools/tla2tools.jar"))
            tools.variables["TLA2TOOLS_JAR"] = "/run/itl-tools/tla2tools.jar"
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        return [f"tools in an empty-home step ({error}). Install the required tools on the runner or declare them with --needs-readiness"]
    entry["stepTools"] = tools
    return adapter.missing([name for name in names if name not in rust and name not in java])
