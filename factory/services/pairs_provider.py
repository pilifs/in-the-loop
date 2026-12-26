"""A single read-only HTTP operation over a private Linux Unix socket."""
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
import fcntl
import os
from pathlib import Path
import re
import socket
import stat
import struct
from threading import BoundedSemaphore, Event, Lock
import time

from factory.operational.pairs_wire import Progress


_GUARD = Callable[[], tuple[int, bytes]]
_MARK = ".pairs-provider.sock"
_PEER = struct.Struct("iII")
_HEADER = re.compile(rb"([!#$%&'*+\-.^_\x60|~0-9a-zA-Z]+):([\t -~]*)")
_MAX_REQUEST = 8192
_MAX_BODY = 262144
_CLIENTS = 8
_BUDGET = 1.5
_REFUSED = b'{"schema":"pairs.board/2","state":"withheld"}'
_UNAVAILABLE = b'{"schema":"pairs.board/2","state":"unavailable"}'


def _info(directory, name):
    try:
        return os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return None


def _remove(directory, name, owned):
    current = _info(directory, name)
    if current and stat.S_ISSOCK(current.st_mode) and os.path.samestat(current, owned):
        os.unlink(name, dir_fd=directory)


def _recover(directory, name, address):
    """Only reclaim the provider's own two names, under the exclusive directory lock."""
    mark, public = _info(directory, _MARK), _info(directory, name)
    if public and (not mark or not os.path.samestat(mark, public)):
        raise ValueError("in-use")
    if not mark:
        return
    if not stat.S_ISSOCK(mark.st_mode) or mark.st_uid != os.geteuid():
        raise ValueError("in-use")
    with socket.socket(socket.AF_UNIX) as probe:
        probe.settimeout(.1)
        try:
            probe.connect(address)
        except ConnectionRefusedError:
            _remove(directory, name, mark)
            _remove(directory, _MARK, mark)
        else:
            raise ValueError("in-use")


@contextmanager
def _listen(path):
    if (not path.is_absolute() or path.parent.resolve(strict=True) != path.parent or
            not path.name or path.name in ("..", _MARK) or len(os.fsencode(path)) > 107):
        raise ValueError("bad-socket")
    with ExitStack() as cleanup:
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        cleanup.callback(os.close, directory)
        mode = os.fstat(directory)
        if mode.st_uid != os.geteuid() or mode.st_mode & 0o777 != 0o700:
            raise ValueError("bad-directory")
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Bind relative to the pinned directory. Only publish after chmod and listen.
        # The second name identifies this socket after a crash. Keep the inode
        # pinned until shutdown so a replacement cannot recycle its number.
        address = f"/proc/self/fd/{directory}/{_MARK}"
        _recover(directory, path.name, address)
        server = cleanup.enter_context(socket.socket(socket.AF_UNIX))
        server.bind(address)
        pinned = os.open(_MARK, os.O_PATH | os.O_NOFOLLOW, dir_fd=directory)
        cleanup.callback(os.close, pinned)
        owned = os.fstat(pinned)
        if not stat.S_ISSOCK(owned.st_mode):
            raise ValueError("in-use")
        cleanup.callback(_remove, directory, _MARK, owned)
        os.chmod(_MARK, 0o600, dir_fd=directory, follow_symlinks=False)
        server.listen(32)
        server.settimeout(.05)
        os.link(_MARK, path.name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
        cleanup.callback(_remove, directory, path.name, owned)
        yield server


def _request(client, deadline):
    data = bytearray()
    while b"\r\n\r\n" not in data:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or len(data) == _MAX_REQUEST:
            return False
        client.settimeout(remaining)
        part = client.recv(_MAX_REQUEST - len(data))
        if not part:
            return False
        data.extend(part)
    headers, _, extra = bytes(data).partition(b"\r\n\r\n")
    lines = headers.split(b"\r\n")
    if extra or lines[0] != b"GET /v2/pairs HTTP/1.1" or len(lines) > 65:
        return False
    seen = set()
    for line in lines[1:]:
        match = _HEADER.fullmatch(line)
        if not match:
            return False
        key, value = (s.strip().lower() for s in match.groups())
        if key in (b"transfer-encoding", b"expect", b"upgrade", b"trailer"):
            return False
        if key == b"content-length" and (key in seen or value != b"0"):
            return False
        if key == b"host" and (key in seen or value not in (b"pairs", b"pairs:80")):
            return False
        seen.add(key)
    return b"host" in seen


def _answer(client, read, started):
    try:
        creds = client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, _PEER.size)
        if _PEER.unpack(creds)[1] != os.geteuid():
            return 403, _REFUSED
    except (OSError, struct.error):
        return 403, _REFUSED
    if not _request(client, started + .5):
        return 503, _UNAVAILABLE
    # No cache and no queue of prepared answers. Only the guarded reader can authorize a 200.
    try:
        status, body = read()
    except Exception:
        return 403, _REFUSED
    if status == 403:
        return 403, _REFUSED
    if status is Progress.READING:
        return status, _UNAVAILABLE
    if status == 200 and type(body) is bytes and 0 < len(body) <= _MAX_BODY:
        return 200, body
    return 503, _UNAVAILABLE


def _send(client, status, body):
    reason = {200: "OK", 403: "Forbidden", 503: "Service Unavailable"}[status]
    progress = "Pairs-Progress: reading\r\n" if status is Progress.READING else ""
    response = (f"HTTP/1.1 {int(status)} {reason}\r\n{progress}Content-Type: application/json\r\n"
                f"Content-Length: {len(body)}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n")
    client.sendall(response.encode("ascii") + body)


class _Outcomes:
    """No per-client records. A slow log sink cannot hold a request or admission slot."""
    def __init__(self):
        self.lock = Lock()
        self.totals = dict(ok=0, withheld=0, unavailable=0, disconnected=0, busy=0, bytes=0, totalUs=0, maxUs=0)

    def record(self, started, outcome, size=0):
        elapsed = round((time.monotonic() - started) * 1_000_000)
        with self.lock:
            self.totals[outcome] += 1
            self.totals["bytes"] += size
            self.totals["totalUs"] += elapsed
            self.totals["maxUs"] = max(self.totals["maxUs"], elapsed)


def _handle(client, read, started, capacity, outcomes):
    outcome, size = "disconnected", 0
    try:
        with client:
            status, body = _answer(client, read, started)
            remaining = started + _BUDGET - time.monotonic()
            if remaining > 0:
                client.settimeout(remaining)
                _send(client, status, body)
                outcome = {200: "ok", 403: "withheld", 503: "unavailable"}[status]
                size = len(body)
    except OSError:
        pass  # Empty connection, timeout or disconnect. Never log a request or an exception.
    finally:
        outcomes.record(started, outcome, size)
        capacity.release()


def _busy(client):
    # Without consuming the small request, close can reset a Unix stream
    # before the viewer sees the refusal. Do not wait behind a slow sender.
    with client:
        try:
            client.settimeout(.01)
            if client.recv(_MAX_REQUEST):
                _send(client, 503, _UNAVAILABLE)
        except OSError:
            pass


def serve(path: Path, read: _GUARD, stop: Event) -> dict:
    """Serve until stopped. The bounded reader returns verified bytes after closing its snapshot."""
    capacity = BoundedSemaphore(_CLIENTS)
    outcomes = _Outcomes()
    try:
        with _listen(path) as listener, ThreadPoolExecutor(max_workers=_CLIENTS) as pool:
            while not stop.is_set():
                try:
                    client, _ = listener.accept()
                except (TimeoutError, ConnectionAbortedError):
                    continue
                started = time.monotonic()
                # A caller can consume Content-Length and reconnect just before
                # its previous worker releases the slot. Allow that handoff.
                if capacity.acquire(timeout=0.015):
                    pool.submit(_handle, client, read, started, capacity, outcomes)
                else:
                    _busy(client)
                    outcomes.record(started, "busy")
        return outcomes.totals
    except (OSError, ValueError, RuntimeError):
        raise ValueError("pairs-socket-unavailable") from None
