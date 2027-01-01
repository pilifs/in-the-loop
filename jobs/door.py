#!/usr/bin/env python3
"""A repository door: the one address a build tool is given in place of its repositories.

A resolution that finds what a task lacks by running it offline starts the tool once for every level of its
dependency graph, and cannot finish at all where the tool names one artifact a failure (a Maven plugin's closure).
A door lets the tool ask as it would online, while the machine decides what it reaches. The tool runs in a network
namespace with loopback alone, where the door listens on one port. Every repository of the build is pointed there
(a Maven `settings.xml` with a mirror of everything, a Gradle init script: jobs/readiness.py lays them), and the
door answers each path from, in order:

  staged    what a resolution fetched and verified, and a bundle then publishes;
  held      what the task's prepared inputs already hold (the view of its base: a Maven-layout folder, or the file
            store of a Gradle cache), served as it is and never copied;
  upstream  the operation's repositories, asked by the resolver that owns the door, under its rules (the sources the
            machine allows, bounded per-host concurrency with dynamic 429/503 backoff, each file against the
            repository's own checksum).
            A file a repository has with nothing to vouch for it reaches the tool that asked, is counted apart
            (`unverified`) and is never staged.

The same door answers in two states. **Open**, in a resolution's fetch run: it has an upstream, and it runs in the
resolver's own process, outside the tool's namespace, on a listening socket made inside it and handed out. **Closed**,
in the offline run that proves readiness and in every step of a job that then runs on the bundle: no upstream, and it
runs inside the namespace with the tool, so that nothing it could ask leaves the machine. What a closed door could
not serve is written down by path, which is what a resolution then asks its repositories for.

    python3 jobs/door.py enter --port N --fd FD -- CMD...        listen inside, hand the socket out, run CMD
    python3 jobs/door.py enter --port N --closed FILE -- CMD...  serve what FILE names here, with no upstream, and run CMD

`enter` is the first thing started in the task's sandbox; it execs CMD, so the task is what it was.

A path is a repository's own. In Maven's layout it is the same in every repository of the build, and the first that
has it answers. An Ivy repository lays its files by a pattern of its own, so its paths mean nothing elsewhere: a
build's Ivy repository is pointed at the door under a folder that names it, `.itl-ivy/SCHEME/HOST/...` (`IVY`), and
such a path is asked of that repository alone (`ivy_address`), when the operation names it.

Some tests ask a repository from their own JVM (Spring Boot's class path overrides resolve modules with Maven's
resolver). No setting of the build tool reaches those, so the door can also stand for repositories **under their own
names** (`names` of an operation's door): it then answers port 443 too, the task's /etc/hosts sends the names there, and
the JDKs the task reads trust the certificate made for that one run. It gives the same files by the same rules.

Standard library only, and nothing of the resolver's: what an open door asks upstream is a function it is given.
"""
from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import threading
import time
from email.utils import formatdate
from pathlib import Path
from urllib.parse import unquote, urlsplit

PORT = 18480                 # where a door listens in a task's namespace, unless the operation names another
NAMES_PORT = 443             # where it answers under repositories' own names
ABOUT = ".itl-door"          # a path no repository has: the door says what it is (a probe asks it)
CHECKSUMS = {".sha1": "sha1", ".md5": "md5", ".sha256": "sha256", ".sha512": "sha512"}
LAYOUTS = ("maven", "gradle-files")
REFUSED = 125                # the exit of `enter` when it could not listen: nothing was run
IVY = ".itl-ivy"             # the folder of a door's paths under which an Ivy repository's own paths are: IVY/SCHEME/HOST[:PORT]/PATH
SIGNATURES = (".asc",)       # a detached signature beside a file: the build that asked for it checks it against its own keys


def clean(raw: str) -> str | None:
    """A request's path as a repository's own: relative, with no query, and no part that leads out of a folder."""
    # (The path as it was sent, without what follows `?` or `#`: read as an address, `//folder/file` would name a host.)
    path = raw.split("?", 1)[0].split("#", 1)[0]
    if re.match(r"[A-Za-z][A-Za-z0-9+.\-]*://", path):      # a request line with a whole address: its path
        path = urlsplit(path).path
    # A repository's own pattern may begin with a `/` its address already ends with (Gradle joins an Ivy
    # repository's address and its pattern so): a run of them is one, as it is to the server that would be asked.
    path = re.sub(r"/{2,}", "/", unquote(path)).lstrip("/")
    parts = path.split("/")
    # A `%` left after one decoding is a second encoding (`%252e%252e` for `..`), which a repository's own server
    # might decode once more: no path of a repository needs one.
    if not path or "\\" in path or "\0" in path or "%" in path or any(part in ("", ".", "..") for part in parts):
        return None
    return path


def ivy_address(path: str) -> str | None:
    """The address an Ivy repository's path at the door stands for (`IVY/SCHEME/HOST[:PORT]/PATH`), or None for a
    path that is not one."""
    parts = path.split("/", 3)
    if len(parts) < 4 or parts[0] != IVY or parts[1] not in ("https", "http") or not parts[2] or not parts[3]:
        return None
    return f"{parts[1]}://{parts[2]}/{parts[3]}"


def signature(path: str) -> bool:
    """Whether a path is a detached signature's: a file a repository serves beside another, for the build to check."""
    return path.endswith(SIGNATURES)


# What a Maven client asks first to learn which paths a repository holds, to spare itself questions. Maven Central serves
# it with nothing that vouches for it, so it would withhold the whole task. A client without it asks for each file.
HINTS = (".meta/prefixes.txt",)


def mutable(path: str) -> bool:
    """Whether a repository may answer this path differently tomorrow: its index of versions, and a snapshot's files.
    Such a file is verified and staged like any other, and never kept for another resolution."""
    parts = path.split("/")
    return parts[-1].startswith("maven-metadata") or (len(parts) >= 2 and parts[-2].endswith("-SNAPSHOT"))


def held_file(held: dict, path: str) -> Path | None:
    """The file prepared inputs hold for a repository path, or None. In Maven's layout it is the path itself. In
    the file store of a Gradle cache a module's files are GROUP/ARTIFACT/VERSION/SHA1/NAME, one folder a content."""
    root = Path(held["path"])
    if held["layout"] == "maven":
        found = root / path
        return found if found.is_file() else None
    parts = path.split("/")
    if len(parts) < 4:
        return None
    *group, artifact, version, name = parts
    folder = root / ".".join(group) / artifact / version
    try:
        found = [child / name for child in folder.iterdir() if (child / name).is_file()]
    except OSError:
        return None
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def owns(held: dict, path: str) -> bool:
    """Whether a prepared tree answers alone for a path: a tree that says it `owns` what it holds (an input rebuilt
    for the case, laid in Maven's layout) answers for every file of a folder it has, and what it lacks there no
    repository is asked for. A rebuilt snapshot has no index of builds beside it; asked upstream, a repository that
    still serves some build of that version would hand the tool another input than the one the case names."""
    if not held.get("owns") or held["layout"] != "maven" or len(path.split("/")) < 4:
        return False
    version = (Path(held["path"]) / path).parent
    prefix = version.parent.name + "-" + version.name
    return version.is_dir() and any(p.is_file() and p.name.startswith((prefix + ".", prefix + "-")) for p in version.iterdir())


def under_its_name(bases: list[str], host: str | None, raw: str) -> str | None:
    """The path a request to a repository's own name asks this door for, or None where no repository of `bases` has it."""
    path = clean(raw)
    name = (host or "").lower().removesuffix(":443")
    for base in sorted(bases, key=len, reverse=True):
        at = urlsplit(base)
        folder = at.path.strip("/") + "/" if at.path.strip("/") else ""
        if path and at.netloc.lower() == name and path.startswith(folder) and path != folder:
            return path[len(folder):]
    return None


def certify(folder: Path, hosts: list[str]) -> dict:
    """A certificate for `hosts` from an authority made for this one run: {"ca", "cert", "key"}. The authority's own key
    is thrown away here, and only the sandbox of the run is ever told to trust it."""
    folder.mkdir(parents=True, exist_ok=True)
    at = {name: folder / f"{name}.pem" for name in ("ca", "cert", "key")}
    new = ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "30"]
    spare = folder / "authority.key"
    try:
        for cmd in ([*new, "-subj", "/CN=In the Loop repository door", "-addext", "keyUsage=critical,keyCertSign", "-keyout", str(spare), "-out", str(at["ca"])],
                    [*new, "-subj", "/CN=repository door", "-CA", str(at["ca"]), "-CAkey", str(spare), "-addext", "basicConstraints=critical,CA:FALSE",
                     "-addext", "subjectAltName=" + ",".join(f"DNS:{host}" for host in hosts), "-keyout", str(at["key"]), "-out", str(at["cert"])]):
            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60)
    finally:
        spare.unlink(missing_ok=True)
    return {name: str(path) for name, path in at.items()}


class Door:
    """What answers a build tool's requests. `staged`: folders in Maven's layout of verified files (a resolution's
    staging, a bundle). `held`: what the prepared inputs hold, as {"layout", "path"} (with "owns": a tree that
    answers alone for the folders it has, `owns`). `upstream`: None for a closed
    door; else a function of a path that returns {"status": "served", "file", ...}, {"status": "absent"},
    {"status": "unverifiable", "file", ...} or {"status": OUTCOME, "why", "asked"} for a path it may not or could
    not fetch. `log`: a file that gets one line of JSON for each path, the first time it is asked for."""

    def __init__(self, staged: list, held: list | None = None, upstream=None, log: Path | None = None) -> None:
        self.staged = [Path(p) for p in staged]
        self.held = list(held or [])
        self.upstream = upstream
        self.log = Path(log) if log else None
        self.known: dict[str, dict] = {}
        self.digests: dict[tuple, str] = {}
        self.requests = 0
        self.ended = False               # an open door whose run is over asks nobody: `end()`
        self._lock = threading.Condition()
        self._fetching = set()
        self._connections: set = set()

    def find(self, path: str) -> dict:
        """Where a path is, decided once for this door's life: an upstream is asked for a file one time."""
        with self._lock:
            self._lock.wait_for(lambda: path not in self._fetching)
            if path in self.known:
                return self.known[path]
            self._fetching.add(path)
        try:
            started = time.monotonic()
            found = self._find(path)
            found["seconds"] = round(time.monotonic() - started, 3)
            with self._lock:
                self.known[path] = found
                if self.log:
                    with open(self.log, "a") as out:
                        out.write(json.dumps({"path": path, **{k: (str(v) if isinstance(v, Path) else v) for k, v in found.items()}}) + "\n")
            return found
        finally:
            with self._lock:
                self._fetching.remove(path)
                self._lock.notify_all()

    def end(self) -> None:
        """The run this door was opened for is over: nothing more is asked upstream, whoever still holds a connection
        (a process the tool left behind), and what it has not served by now it does not serve. Returns once a
        question that was on its way upstream has been answered: none is, afterwards."""
        with self._lock:
            self.ended = True
            self._lock.wait_for(lambda: not self._fetching)
        self.hang_up()

    def hang_up(self) -> None:
        """Close every connection this door still holds: the command it answered has ended."""
        with self._lock:
            active = list(self._connections)
        for connection in active:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _find(self, path: str) -> dict:
        # What a resolution staged before what the base holds: where a view lays the staged files among the base's
        # (one Maven-layout folder), a staged file is said to be staged.
        for held in self.held:
            if owns(held, path):
                found = held_file(held, path)
                return {"status": 200, "from": "held", "file": found} if found else {"status": 404, "from": "nowhere", "owned": True}
        for root in self.staged:
            if (root / path).is_file():
                return {"status": 200, "from": "staged", "file": root / path}
        for held in self.held:
            found = held_file(held, path)
            if found:
                return {"status": 200, "from": "held", "file": found}
        if self.upstream is None:
            return {"status": 404, "from": "nowhere"}
        if self.ended:
            return {"status": 503, "from": "upstream", "outcome": "door-ended", "why": "the fetch run this door was opened for is over"}
        try:
            said = self.upstream(path)
        except Exception as e:  # noqa: BLE001  (whatever the fetcher could not name is a refusal that is recorded, not a thread that dies)
            said = {"status": "repository-unavailable", "why": f"{type(e).__name__}: {e}"[:300]}
        if said["status"] == "served":
            return {"status": 200, "from": "upstream", "file": Path(said["file"]), "source": said.get("source")}
        if said["status"] == "unverifiable":       # the tool gets it, and it is never staged: nothing vouches for it
            return {"status": 200, "from": "unverified", "file": Path(said["file"]), "source": said.get("source"), "unverifiable": True, "why": said.get("why")}
        if said["status"] == "absent":
            return {"status": 404, "from": "nowhere"}
        code = {"unauthorized-source": 403, "unnamed-repository": 403, "repository-unavailable": 503}.get(said["status"], 502)
        return {"status": code, "from": "upstream", "outcome": said["status"], "why": said.get("why"), "asked": said.get("asked")}

    def digest(self, file: Path, kind: str) -> str:
        stat = file.stat()
        key = (str(file), kind, stat.st_size, stat.st_mtime_ns)
        if key not in self.digests:
            h = hashlib.new(kind)
            with open(file, "rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
            self.digests[key] = h.hexdigest()
        return self.digests[key]

    def answer(self, raw: str) -> tuple[int, bytes | Path]:
        """The status for a request and its body: bytes, or the file to send."""
        path = clean(raw)
        if path == ABOUT:
            return 200, json.dumps({"door": "open" if self.upstream else "closed"}).encode() + b"\n"
        with self._lock:
            self.requests += 1
        if path is None:
            return 400, b"not a path of a repository\n"
        suffix = next((s for s in CHECKSUMS if path.endswith(s)), None)
        found = self.find(path[:-len(suffix)] if suffix else path)
        if found["status"] != 200:
            return found["status"], (found.get("why") or "no source this door may ask has it").encode() + b"\n"
        if suffix:      # of the bytes the door serves, which it verified or was given as prepared
            return 200, self.digest(found["file"], CHECKSUMS[suffix]).encode() + b"\n"
        return 200, found["file"]

    def summary(self) -> dict:
        """What this door did, for a receipt: how many paths came from where, and the ones that need a word."""
        with self._lock:
            rows = dict(self.known)
        by = lambda where: sum(1 for r in rows.values() if r["status"] == 200 and r["from"] == where)      # noqa: E731
        return {"requests": self.requests, "paths": len(rows),
                # `upstream`: fetched, verified and staged. A file nothing vouches for reached the tool and is counted apart.
                "served": {"held": by("held"), "staged": by("staged"), "upstream": by("upstream"), "unverified": by("unverified")},
                "notFound": sorted(p for p, r in rows.items() if r["status"] == 404),
                "unverifiable": sorted(p for p, r in rows.items() if r.get("unverifiable")),
                "refused": [{"path": p, "outcome": r.get("outcome"), "asked": r.get("asked"), "why": r.get("why")}
                            for p, r in sorted(rows.items()) if r["status"] not in (200, 404)]}

    def serve(self, listening: socket.socket, names: dict | None = None) -> http.server.ThreadingHTTPServer:
        """Answer on a socket that already listens (made in the task's namespace). `shutdown()` then `server_close()` ends it.
        With `names` ({"bases", "cert", "key"}) it answers as those repositories do, over TLS and under their own names:
        for a test that asks one from its own JVM, which no setting of the build tool reaches."""
        door = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            timeout = 600

            def log_message(self, *args):
                pass

            def setup(self):
                super().setup()
                with door._lock:
                    door._connections.add(self.connection)

            def finish(self):
                with door._lock:
                    door._connections.discard(self.connection)
                super().finish()

            def reply(self, body: bool) -> None:
                asked = under_its_name(names["bases"], self.headers.get("Host"), self.path) if names else self.path
                status, payload = door.answer(asked) if asked else (404, b"not a path of a repository this door stands for\n")
                size = payload.stat().st_size if isinstance(payload, Path) else len(payload)
                self.send_response(status)
                self.send_header("Content-Length", str(size))
                self.send_header("Content-Type", "application/octet-stream" if isinstance(payload, Path) else "text/plain")
                if isinstance(payload, Path):
                    self.send_header("Last-Modified", formatdate(payload.stat().st_mtime, usegmt=True))
                self.end_headers()
                if not body:
                    return
                if isinstance(payload, Path):
                    with open(payload, "rb") as f:
                        for block in iter(lambda: f.read(1 << 20), b""):
                            self.wfile.write(block)
                else:
                    self.wfile.write(payload)

            def do_GET(self):
                self.reply(True)

            def do_HEAD(self):
                self.reply(False)

        class Server(http.server.ThreadingHTTPServer):
            def handle_error(self, request, client_address):
                if not isinstance(sys.exc_info()[1], OSError):      # a client that hung up, or does not trust the door
                    super().handle_error(request, client_address)

        server = Server(("127.0.0.1", 0), Handler, bind_and_activate=False)
        server.socket.close()
        if names:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(names["cert"], names["key"])
            # (The handshake is the connection's own thread's: a client that never ends it keeps nobody else waiting.)
            listening = context.wrap_socket(listening, server_side=True, do_handshake_on_connect=False)
        server.socket = listening
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        return server


def closed(configs: list[dict]) -> Door:
    """The door a task on prepared inputs gets: what each config's view holds and what its bundle staged, and no upstream."""
    return Door(staged=[p for c in configs for p in c.get("staged") or []], held=[h for c in configs for h in c.get("held") or []],
                log=next((c["log"] for c in configs if c.get("log")), None))


def listen(port: int) -> socket.socket:
    listening = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listening.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listening.bind(("127.0.0.1", port))
    listening.listen(128)
    return listening


def enter(args) -> int:
    cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
    if not cmd:
        print("door.py: give the command after --", file=sys.stderr)
        return 2
    names = json.loads(Path(args.names).read_text()) if args.names else None
    listening = []
    for port in (args.port, *([NAMES_PORT] if names else [])):
        try:
            listening.append(listen(port))
        except OSError as e:
            print(f"door.py: cannot listen on 127.0.0.1:{port} here, so nothing was run: {e}", file=sys.stderr)
            return REFUSED
    if args.fd is not None:
        # Open: whoever started this holds the other end, and answers from outside this namespace on the sockets made in it.
        with socket.socket(fileno=args.fd) as out:
            socket.send_fds(out, [b"L"], [s.fileno() for s in listening])
    else:
        configs = [json.loads(Path(p).read_text()) for p in args.closed]
        task = os.getpid()
        if os.fork() == 0:
            # Closed: answered here, beside the task, for as long as the task lives.
            try:
                door = closed(configs)
                for at, stands_for in zip(listening, (None, names)):
                    door.serve(at, stands_for)
                while os.getppid() == task:
                    time.sleep(0.25)
            finally:
                os._exit(0)
    for at in listening:
        at.close()
    os.execvp(cmd[0], cmd)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="door.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("enter", help="listen in this namespace, then run a command")
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--names", metavar="FILE", help="also answer under these repositories' own names, as JSON: {bases, cert, key}")
    how = p.add_mutually_exclusive_group(required=True)
    how.add_argument("--fd", type=int, help="an inherited socket to hand the listening socket out on (an open door)")
    how.add_argument("--closed", action="append", metavar="FILE", help="what to serve here with no upstream, as JSON: {staged, held, log}; repeatable")
    p.add_argument("cmd", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    return enter(args)


if __name__ == "__main__":
    sys.exit(main())
