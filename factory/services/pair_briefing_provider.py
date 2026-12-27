"""The five briefing operations for a disposable, same-account Unix socket rehearsal."""
from contextlib import ExitStack, contextmanager, suppress
import fcntl
from http import HTTPStatus
import os
from pathlib import Path
import re
import socket
import stat
import struct
from threading import Event, Lock, Thread
import time

from factory.contracts.pairs_briefing_v1 import check as wire

_PEER = struct.Struct("iII")
_HEAD, _BODY = 4096, 8192
_BUDGET = 1.9
_FIXED = {"host": "pairs-briefing", "accept": "application/json", "accept-encoding": "identity", "connection": "close"}


def _error(status, code):
    return status, wire.encode(dict(schema="pairs.briefing-error/1", code=code))


_INVALID = _error(400, "invalid")
_UNAVAILABLE = _error(503, "unavailable")


def _require(ok):
    if not ok:
        raise ValueError("invalid request")


def _remove(directory, name, owned):
    with suppress(FileNotFoundError):
        if os.path.samestat(os.stat(name, dir_fd=directory, follow_symlinks=False), owned):
            os.unlink(name, dir_fd=directory)


def _entries(folder):
    """Give concurrent socket checks independent positions in the pinned directory."""
    directory = os.open(".", os.O_DIRECTORY, dir_fd=folder)
    try:
        return os.listdir(directory)
    finally:
        os.close(directory)


@contextmanager
def _listener(path):
    """Never reclaim a busy or stale path. Pin both inodes through cleanup."""
    staging = ".starting"
    if (not path.is_absolute() or path.name in ("", "..", staging) or len(os.fsencode(path)) > 107
            or path.parent.resolve(strict=True) != path.parent):
        raise ValueError("bad socket path")
    with ExitStack() as cleanup:
        folder = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
        cleanup.callback(os.close, folder)
        fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
        parent = os.fstat(folder)
        if parent.st_uid != os.geteuid() or stat.S_IMODE(parent.st_mode) != 0o700 or os.listdir(folder):
            raise ValueError("expected empty private directory")
        server = cleanup.enter_context(socket.socket(socket.AF_UNIX))
        server.bind(f"/proc/self/fd/{folder}/{staging}")
        pinned = os.open(staging, os.O_PATH | os.O_NOFOLLOW, dir_fd=folder)
        cleanup.callback(os.close, pinned)
        owned = os.fstat(pinned)
        if not stat.S_ISSOCK(owned.st_mode) or owned.st_uid != os.geteuid():
            raise ValueError("socket changed")
        cleanup.callback(_remove, folder, staging, owned)
        os.chmod(f"/proc/self/fd/{pinned}", 0o600)
        server.listen(8)
        server.settimeout(.025)
        os.link(staging, path.name, src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
        cleanup.callback(_remove, folder, path.name, owned)
        _remove(folder, staging, owned)

        def stable():
            current = path.parent.lstat()
            node = os.stat(path.name, dir_fd=folder, follow_symlinks=False)
            return (path.parent.resolve(strict=True) == path.parent and os.path.samestat(current, parent)
                    and current.st_uid == os.geteuid() and stat.S_IMODE(current.st_mode) == 0o700
                    and _entries(folder) == [path.name] and os.path.samestat(node, owned)
                    and node.st_uid == os.geteuid() and stat.S_IMODE(node.st_mode) == 0o600 and node.st_nlink == 1)

        if not stable():
            raise ValueError("socket changed")
        yield server, stable


def _receive(client, limit, deadline):
    left = deadline - time.monotonic()
    _require(left > 0 and limit > 0)
    client.settimeout(left)
    part = client.recv(limit)
    _require(part)
    return part


def _request(client, deadline):
    data = bytearray()
    while b"\r\n\r\n" not in data:
        data.extend(_receive(client, _HEAD + _BODY + 1 - len(data), deadline))
        _require(len(data.partition(b"\r\n\r\n")[0]) <= _HEAD)
    header, _, raw = bytes(data).partition(b"\r\n\r\n")
    first, *lines = header.decode("ascii").split("\r\n")
    method, path, protocol = first.split(" ")
    _require(protocol == "HTTP/1.1" and (method, path) in wire.OPERATIONS)
    headers = {}
    for line in lines:
        name, colon, value = line.partition(":")
        name = name.lower()
        _require(colon and name not in headers)
        headers[name] = value.strip(" \t")
    origin = authorization = None
    if method != "GET":
        origin = headers.pop("origin", "")
        port = re.fullmatch(r"http://127[.]0[.]0[.]1:([1-9][0-9]{0,4})", origin)
        _require(port and int(port[1]) <= 65535 and headers.pop("pairs-briefing", "") == "1")
    pairing = wire.OPERATIONS[method, path][0] == "pairing"
    if not pairing:
        auth = re.fullmatch(r"Bearer ([0-9a-f]{64})", headers.pop("authorization", ""))
        if not auth or auth[1] == "0" * 64:
            return _error(401, "unpaired")
        authorization = auth[1]
    length = 0
    if method == "POST":
        if headers.pop("content-type", "") != "application/json":
            return _error(415, "media-type")
        size = headers.pop("content-length", "")
        _require(re.fullmatch(r"[1-9][0-9]*", size))
        if len(size) > 4 or int(size) > _BODY:
            return _error(413, "too-large")
        length = int(size)
    elif method == "DELETE":
        _require(headers.pop("content-length", "0") == "0")
    _require(headers == _FIXED)
    while len(raw) < length:
        raw += _receive(client, length + 1 - len(raw), deadline)
    _require(len(raw) == length)
    client.setblocking(False)
    with suppress(BlockingIOError):
        _require(not client.recv(1, socket.MSG_PEEK))
    intent = wire.body(method, path, raw)
    _require(not pairing or intent["proof"] != "0" * 64)
    return method, path, raw, origin, authorization, intent


def _checked(method, path, intent, reply):
    if reply is None:
        return None  # The rehearsal can lose an answer after accepting a command.
    status, body = reply
    _require(type(status) is int and type(body) is bytes)
    result = wire.body(method, path, body, status=status, now=time.time_ns() // 1_000_000)
    if status in wire.ERRORS:
        return _error(status, result["code"])
    if method == "POST":
        if "proof" in intent:
            _require(result["session"] not in (intent["proof"], "0" * 64))
        else:
            _require(wire.same(intent, result, wire.ID_FIELDS))
            _require(intent["mode"] == "all" or intent["targets"] == result["targets"])
    return status, body


def _answer(client, handle, stable, lanes, deadline):
    try:
        peer = client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, _PEER.size)
        if _PEER.unpack(peer)[1] != os.geteuid():
            return _error(403, "withheld")
    except (OSError, struct.error):
        return _error(403, "withheld")
    try:
        request = _request(client, deadline)
    except ValueError:
        return _INVALID
    if len(request) == 2:
        return request
    method, path, raw, origin, authorization, intent = request
    lane = lanes[method == "GET"]
    # Two tabs can poll together, or repeat one gesture. Give the first
    # exchange time to finish without letting a stalled peer own the budget.
    if not lane.acquire(timeout=max(0, min(.25, deadline - time.monotonic()))):
        return _UNAVAILABLE
    try:
        if time.monotonic() >= deadline or not stable():
            return _UNAVAILABLE
        reply = handle(method, path, raw, origin=origin, authorization=authorization)
        return _checked(method, path, intent, reply)
    except Exception:
        return _UNAVAILABLE
    finally:
        lane.release()


def _exchange(client, handle, stable, lanes, deadline):
    with client:
        try:
            answer = _answer(client, handle, stable, lanes, deadline)
            if answer is None or not stable():
                return
            status, body = answer
            header = f"HTTP/1.1 {status} {HTTPStatus(status).phrase}\r\nCache-Control: no-store\r\nConnection: close\r\n"
            if body:
                header += f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n"
            left = deadline - time.monotonic()
            if left > 0:
                client.settimeout(left)
                client.sendall((header + "\r\n").encode("ascii") + body)
        except (OSError, RuntimeError, ValueError):
            pass  # No request logs or diagnostics on a closed connection.


def _serve(server, stable, handle, stop):
    # A blocked command can finish after its caller leaves. Retire the socket
    # independently and keep its lane occupied until the callback returns.
    lanes = (Lock(), Lock())
    workers = {}
    while not stop.is_set():
        for thread, (peer, end) in list(workers.items()):
            if not thread.is_alive():
                del workers[thread]
            elif time.monotonic() >= end:
                peer.close()
        try:
            client, _ = server.accept()
        except (TimeoutError, ConnectionAbortedError):
            continue
        except OSError:
            break
        if len(workers) >= 8 or stop.is_set():
            client.close()
            continue
        deadline = time.monotonic() + _BUDGET
        worker = Thread(target=_exchange, args=(client, handle, stable, lanes, deadline), daemon=True)
        worker.start()
        workers[worker] = (client, deadline)
    for peer, _ in workers.values():
        with suppress(OSError):
            peer.shutdown(socket.SHUT_RDWR)
        peer.close()
    until = time.monotonic() + 1
    for thread in workers:
        thread.join(max(0, until - time.monotonic()))


@contextmanager
def running(path: Path, handle):
    """Yield only with a ready listener. No TCP, background refresh or shared response."""
    with _listener(path) as (server, stable):
        stop = Event()
        thread = Thread(target=_serve, args=(server, stable, handle, stop), daemon=True)
        thread.start()
        try:
            yield
        finally:
            stop.set()
            thread.join(2)
