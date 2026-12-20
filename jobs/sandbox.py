#!/usr/bin/env python3
"""Run a command where the network is demonstrably off, and say how that was shown.

A build tool's own offline switch constrains that tool alone: a script beside it, or a nested tool that fetches
its own distribution, still reaches the network. Here the command gets a network namespace of its own with only a
loopback interface in it (bubblewrap, `bwrap --unshare-net`), so nothing it starts can connect anywhere, whatever
flag it was or was not given. It gets a process namespace of its own as well, so that whatever it starts ends when
it does (a build daemon left behind would otherwise live on, in the namespace it was started in), and an empty
/run in place of the host's, where the sockets of the host's own services are (a container engine, the user's
bus, the resolver): a socket file is a way out of a network namespace. The rest of the file system is the host's,
unless the caller asks for a home of its own.

  python3 jobs/sandbox.py probe                       what this host can enforce, as JSON
  python3 jobs/sandbox.py run [--home DIR] -- CMD...  CMD with no network; exit 125 when that cannot be enforced

`probe` runs inside the same sandbox a command would get, and records what it saw there: the interfaces, the
answer to a connection to a public address by number, the answer to a name lookup, how many processes it can see,
and which socket files under /run answer. That record is the evidence a result keeps of the offline condition. It also says so plainly when the host cannot enforce it (no bubblewrap,
or user namespaces refused), since "offline" that nothing enforced is only a flag.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REFUSED = 125      # the exit of `run` when the network could not be taken away: nothing was run


def runner_path() -> str:
    """Host commands plus the machine's provisioned step tools, including for a non-login runner."""
    folder = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "in-the-loop/runner-tools"
    return os.pathsep.join([os.environ.get("PATH", os.defpath), str(folder)])


def search_tool(box: list[str], env: dict) -> None:
    """Expose only these executables from the runner's search path in an empty-home step."""
    tools = [(name, binary) for name in ("rg", "jj") if (binary := shutil.which(name, path=runner_path()))]
    if tools:
        box[-1:-1] = ["--dir", "/run/itl-tools"]
        for name, binary in tools:
            box[-1:-1] = ["--ro-bind", os.path.realpath(binary), f"/run/itl-tools/{name}"]
        env["PATH"] = "/run/itl-tools" + os.pathsep + env.get("PATH", os.defpath)

# What runs inside the sandbox to see what is there. A public address by number (no lookup involved), then a name.
PROBE = r"""
import json, os, socket, stat
# The interfaces of this process's own network namespace, asked of the kernel: /sys/class/net is the host's
# mount and lists the host's interfaces whatever namespace reads it.
seen = {"interfaces": sorted(name for _, name in socket.if_nameindex())}
s = socket.socket()
s.settimeout(3)
try:
    s.connect(("1.1.1.1", 443))
    seen["connect"] = "connected"
except OSError as e:
    seen["connect"] = f"{type(e).__name__}: {e.strerror or e}"
finally:
    s.close()
try:
    socket.getaddrinfo("repo.maven.apache.org", 443)
    seen["lookup"] = "resolved"
except OSError as e:
    seen["lookup"] = f"{type(e).__name__}: {e.strerror or e}"
# What else is here: the processes this one can see (itself and the sandbox's own first process, where it has a
# process namespace of its own), and the socket files under /run that answer (a service of the host's).
seen["processes"] = sum(1 for name in os.listdir("/proc") if name.isdigit())
answering = []
for folder, folders, files in os.walk("/run"):
    if folder.count("/") > 5:
        folders[:] = []
    for name in files:
        path = os.path.join(folder, name)
        try:
            if not stat.S_ISSOCK(os.lstat(path).st_mode):
                continue
            with socket.socket(socket.AF_UNIX) as u:
                u.settimeout(2)
                u.connect(path)
            answering.append(path)
        except OSError:
            pass
seen["sockets"] = sorted(answering)[:20]
print(json.dumps(seen))
"""


def prefix(home: Path | None = None, binds: list[tuple[str, str, str]] | None = None, overlays: list[tuple] | None = None,
           empty: list[str] | None = None, network_isolated: bool = True) -> list[str] | None:
    """The command that puts whatever follows it in a network namespace and a process namespace of its own, with
    an empty /run, or None where this host has no bubblewrap. `home` becomes the command's $HOME directory's
    content (the real home is not visible at that path); `binds` are (kind, source, destination) with kind `ro` or
    `rw`, laid over the host's file system; `overlays` are (folder, upper, work): the folder as it is to read, and
    what the command writes there goes to `upper` instead (`overlays()` says whether this host can); `empty` are
    further folders the command finds empty, in memory."""
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return None
    cmd = [bwrap, *(["--unshare-net"] if network_isolated else []), "--unshare-pid", "--die-with-parent", "--dev-bind", "/", "/", "--proc", "/proc", "--tmpfs", "/run"]
    for folder in empty or []:
        cmd += ["--tmpfs", str(folder)]
    if home is not None:
        cmd += ["--bind", str(home), str(Path.home())]
    for folder, upper, work in overlays or []:
        cmd += ["--overlay-src", str(folder), "--overlay", str(upper), str(work), str(folder)]
    for kind, source, destination in binds or []:
        cmd += ["--ro-bind" if kind == "ro" else "--bind", str(source), str(destination)]
    return cmd + ["--"]


_OVERLAYS: list[dict] = []


def overlays() -> dict:
    """Whether this host can lay a folder of a command's writes over a folder it reads (bubblewrap's `--overlay`,
    from 0.11, and a kernel that lets a user mount an overlay): `{"can": bool, "why": ...}`, asked once."""
    if not _OVERLAYS:
        bwrap, said = shutil.which("bwrap"), {"can": False, "why": "bubblewrap (bwrap) is not installed"}
        if bwrap:
            with tempfile.TemporaryDirectory(prefix="itl-overlay-", ignore_cleanup_errors=True) as scratch:
                lower, upper, work = (Path(scratch) / name for name in ("lower", "upper", "work"))
                for folder in (lower, upper, work):
                    folder.mkdir()
                try:
                    proc = subprocess.run([bwrap, "--dev-bind", "/", "/", "--overlay-src", str(lower), "--overlay", str(upper), str(work), str(lower),
                                           "--", sys.executable, "-c", f"open({str(lower / 'written')!r}, 'w').close()"],
                                          capture_output=True, text=True, timeout=60)
                    kept = proc.returncode == 0 and (upper / "written").exists() and not (lower / "written").exists()
                    said = {"can": True} if kept else {"can": False, "why": f"bwrap --overlay did not keep a write apart (exit {proc.returncode}): "
                                                                             f"{(proc.stderr or proc.stdout).strip()[-200:]}"}
                except (OSError, subprocess.TimeoutExpired) as e:
                    said = {"can": False, "why": f"bwrap --overlay did not start: {type(e).__name__}: {e}"}
                discard(Path(scratch))
        _OVERLAYS.append(said)
    return _OVERLAYS[0]


def discard(folder: Path) -> None:
    """Remove a folder a sandboxed command wrote in, whatever modes it left there (an overlay's work folder has none)."""
    for root, folders, _ in os.walk(folder):
        for name in folders:
            try:
                os.chmod(Path(root) / name, 0o700)
            except OSError:
                pass
    shutil.rmtree(folder, ignore_errors=True)


# What points a build tool at a cache, a home or options of its own, wherever the runner happens to have them set: a
# task that is to run on prepared inputs alone is not given them. It sets its own (a Gradle home under its work).
CACHE_VARIABLES = ("GRADLE_USER_HOME", "GRADLE_RO_DEP_CACHE", "GRADLE_OPTS", "MAVEN_OPTS", "MAVEN_ARGS", "MAVEN_HOME", "M2_HOME", "M2_REPO",
                   "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CARGO_HOME", "RUSTUP_HOME", "GOPATH", "GOMODCACHE", "GOCACHE",
                   "PIP_CACHE_DIR", "PIP_INDEX_URL", "PYTHONUSERBASE", "PYTHONPATH", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
                   "IVY_HOME", "SBT_OPTS", "COURSIER_CACHE", "YARN_CACHE_FOLDER")


def clean(env: dict, tmp: Path | None = None) -> dict:
    """An environment for a task that runs on prepared inputs alone: the caller's, without the variables that
    point a build tool at a cache or a home of its own, and with the temporary folder the sandbox gives it."""
    kept = {k: v for k, v in env.items() if k not in CACHE_VARIABLES and not k.lower().startswith("npm_config_")}
    if tmp is not None:
        kept["TMPDIR"] = str(tmp)
    return kept


def alone(box: Path, writable: list, readable: list, discarded: dict | None = None, hidden=(), network_isolated=True,
          empty_effective_home=False) -> tuple[list[str] | None, Path]:
    """The command prefix for a task that is to see prepared inputs and nothing a machine has gathered since: no
    network, an empty home directory, an empty /tmp and /var/tmp of its own (under `box`) and an empty /dev/shm,
    `writable` files and folders (its work), and `readable` ones bound read-only (the prepared inputs, the bundle,
    the tools it declares it reads). What is under the real home is not there unless it is one of those: no
    ~/.m2, no ~/.gradle, no settings of the user's. `discarded`: folders the task reads as they are and may write
    in, each with the folder its writes go to instead (an overlay: the folder itself is left as it was). The rest
    of the machine (/usr, /etc) is as it is. Returns the prefix and the /tmp folder's source."""
    home, tmp, var = Path(box) / "home", Path(box) / "tmp", Path(box) / "var-tmp"
    for folder in (home, tmp, var):
        folder.mkdir(parents=True, exist_ok=True)
    over = []
    for folder, kept in (discarded or {}).items():
        for part in ("upper", "work"):
            (Path(kept) / part).mkdir(parents=True, exist_ok=True)
        over.append((str(folder), str(Path(kept) / "upper"), str(Path(kept) / "work")))
    binds = [("rw", str(tmp), "/tmp"), ("rw", str(var), "/var/tmp")] + [("rw", str(p), str(p)) for p in writable] + \
        [("ro", str(p), str(p)) for p in readable if Path(p).exists()]
    box = prefix(home=home, binds=binds, overlays=over, empty=["/dev/shm", *(p for p in hidden if not p.is_relative_to(Path.home()))], network_isolated=network_isolated)
    if box and empty_effective_home:
        # A second mount of the masked home would share the directories bwrap creates for
        # work beneath it. An unseeded step gets a separate filesystem for its effective home.
        box[-1:-1] = ["--tmpfs", "/run/itl-home", "--setenv", "HOME", "/run/itl-home"]
    return box, tmp


def probe(home: Path | None = None) -> dict:
    """What a command would find in the sandbox: `enforced` only when the sandbox started, shows no interface
    but loopback, and refused both the connection and the lookup."""
    box = prefix(home)
    if box is None:
        return {"mode": "none", "enforced": False, "why": "bubblewrap (bwrap) is not installed: nothing here can take the network away"}
    try:
        proc = subprocess.run(box + [sys.executable, "-c", PROBE], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"mode": "none", "enforced": False, "why": f"the sandbox did not start: {type(e).__name__}: {e}"}
    if proc.returncode != 0:
        return {"mode": "none", "enforced": False,
                "why": f"the sandbox did not start (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[-300:]}"}
    try:
        seen = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"mode": "none", "enforced": False, "why": "the probe inside the sandbox said nothing readable"}
    off = (seen.get("interfaces") in (["lo"], []) and seen.get("connect") != "connected" and seen.get("lookup") != "resolved"
           and not seen.get("sockets"))
    return {"mode": "none", "enforced": off,
            "how": "bwrap --unshare-net --unshare-pid, and an empty /run: a network namespace with a loopback interface alone, a process "
                   "namespace that ends with the command, and no socket file of a service of the host's",
            "probe": seen, **({} if off else {"why": "the sandbox started, and the probe inside it found an interface besides "
                                                    "loopback, a connection or a name lookup that worked, or a socket of the host's that answers"})}


def wait(process: subprocess.Popen, timeout: float | None) -> int:
    """`process.wait(timeout)`, told of the end by the kernel (a pidfd) where it can be. Python's own wait with a
    time limit looks, and then sleeps twice as long as before, up to 50 ms (`subprocess.Popen._wait`): it sees an
    end 1, 3, 7, 15, 31, 63 or 113 ms after it began to wait and then every 50, so a command of 70 ms is over at
    113. A short step behind a door is of that length, and a round is several."""
    if timeout is None or process.returncode is not None:
        return process.wait(timeout)
    try:
        fd = os.pidfd_open(process.pid)
    except (AttributeError, OSError):      # no such call here, or no descriptor to spare: Python's wait
        return process.wait(timeout)
    deadline = time.monotonic() + timeout
    try:
        ended = select.poll()
        ended.register(fd, select.POLLIN)
        # One call waits a million seconds at most (it counts in milliseconds, in 31 bits), and never less than none.
        while not ended.poll(min(max(deadline - time.monotonic(), 0), 1_000_000) * 1000):
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(process.args, timeout)
    finally:
        os.close(fd)
    return process.wait()


def run(argv: list[str], timeout: float | None, **popen) -> int:
    """A command's exit code, as `subprocess.run(argv, timeout=timeout, **popen).returncode` gives it for a command
    with no pipe to read, waited for with `wait`. A command whose time is up is killed and waited for before
    `subprocess.TimeoutExpired` leaves here, and so is one whose wait was interrupted."""
    with subprocess.Popen(argv, **popen) as process:
        try:
            return wait(process, timeout)
        except BaseException:
            process.kill()
            raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="sandbox.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("probe", help="what this host can enforce, and what a command would see")
    p.add_argument("--home", help="a folder to be the command's home directory")
    p = sub.add_parser("run", help="run a command with no network")
    p.add_argument("--home", help="a folder to be the command's home directory, in place of the real one")
    p.add_argument("--ro", action="append", default=[], metavar="SRC[:DEST]", help="lay SRC over DEST read-only; repeatable")
    p.add_argument("--rw", action="append", default=[], metavar="SRC[:DEST]", help="lay SRC over DEST writable; repeatable")
    p.add_argument("--evidence", help="write the probe's record to this file before the command runs")
    p.add_argument("cmd", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    home = Path(args.home) if args.home else None
    if args.command == "probe":
        seen = probe(home)
        print(json.dumps(seen, indent=2))
        return 0 if seen["enforced"] else 1
    cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
    if not cmd:
        parser.error("run: give the command after --")
    seen = probe(home)
    if args.evidence:
        Path(args.evidence).write_text(json.dumps(seen, indent=2) + "\n")
    if not seen["enforced"]:
        print(f"sandbox.py: the network cannot be taken away here, so nothing was run: {seen.get('why')}", file=sys.stderr)
        return REFUSED
    binds = [(kind, *(spec.split(":", 1) if ":" in spec else (spec, spec))) for kind, specs in (("ro", args.ro), ("rw", args.rw)) for spec in specs]
    os.execvp(prefix(home, binds)[0], prefix(home, binds) + cmd)


if __name__ == "__main__":
    sys.exit(main())
