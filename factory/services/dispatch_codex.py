"""Control an idle thread on the existing shared Codex daemon. Never start or resume one."""
from __future__ import annotations

import base64
import hashlib
import http.client
import os
import re
import socket
import struct
import time
import uuid

from factory.base.problem import Problem
from factory.rules.pair_dispatch import canonical, decode, require
from factory.rules.dispatch_settings import settings
from factory.services.dispatch_installation import home


class Connection:
    """The isolated dispatcher has only the standard library. One local WebSocket, small text requests."""

    def __init__(self, sock):
        self.sock = sock
        self.until = time.monotonic() + 5
        sock.settimeout(5)
        nonce = base64.b64encode(os.urandom(16))
        sock.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                     b"Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: " + nonce + b"\r\n\r\n")
        self.response = http.client.HTTPResponse(sock)
        try:
            self.response.begin()
            accept = hashlib.sha1(nonce + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest()
            require(self.response.status == 101 and self.response.getheader("Sec-WebSocket-Accept") == base64.b64encode(accept).decode(),
                    "Codex control connection refused.")
        except BaseException:
            self.response.close()
            raise

    def send(self, data, opcode=1):
        require(len(data) < 65536)
        size = bytes([128 + len(data)]) if len(data) < 126 else struct.pack("!BH", 254, len(data))
        mask = os.urandom(4)
        self.sock.sendall(bytes([128 + opcode]) + size + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def read(self, size):
        left = self.until - time.monotonic()
        require(left > 0, "Codex did not answer in time.")
        self.sock.settimeout(left)
        data = self.response.fp.read(size)
        require(len(data) == size, "Codex connection closed.")
        return data

    def request(self, number, method, **params):
        self.send(canonical(dict(id=number, method=method, params=params)))
        fragments = None
        while True:
            header, size = self.read(2)
            opcode = header & 0x0f
            require(not header & 0x70 and size < 128, "Unexpected Codex frame.")
            if opcode in (9, 10):
                require(header & 0x80 and size <= 125, "Unexpected Codex control frame.")
                data = self.read(size)
                if opcode == 9:
                    self.send(data, 10)
                continue
            require(opcode == (1 if fragments is None else 0), "Unexpected Codex text frame.")
            if fragments is None:
                fragments = bytearray()
            if size >= 126:
                size = int.from_bytes(self.read(2 if size == 126 else 8), "big")
            require(len(fragments) + size <= 2**20, "Oversize Codex response.")
            fragments.extend(self.read(size))
            if not header & 0x80:
                continue
            reply = decode(fragments)
            fragments = None
            require(isinstance(reply, dict), "Invalid Codex response.")
            if "id" not in reply:
                continue
            require(type(reply["id"]) is int and reply["id"] == number and "error" not in reply and isinstance(reply.get("result"), dict),
                    "Codex refused the request.")
            return reply["result"]


def compact(thread, check, dry_run):
    return submit(thread, check, dry_run, None)


def submit(thread, check, dry_run, change):
    method, params, action = "thread/compact/start", {}, "compact"
    if change is not None:
        name, value = change
        params = settings("codex", {name: value})
        method, action = "thread/settings/update", "effort " + params["effort"]
    try:
        valid = isinstance(thread, str) and str(uuid.UUID(thread)) == thread
    except ValueError:
        valid = False
    require(valid, "Expected a registered Codex thread.")
    path = home() / ".codex/app-server-control/app-server-control.sock"
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(5)
        try:
            sock.connect(str(path))
            _, uid, _ = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            require(uid == os.getuid(), "Unexpected Codex server owner.")
            client = Connection(sock)
        except (OSError, http.client.HTTPException, LookupError, ValueError):
            raise Problem("Cannot reach the running Codex daemon.") from None
        with client.response:
            try:
                options = dict(clientInfo=dict(name="itl_pairs", title="Pairs", version="1"),
                               capabilities={"experimentalApi": True})
                client.request(1, "initialize", **options)
                client.send(canonical(dict(method="initialized")))
                check()
                info = client.request(2, "thread/read", threadId=thread, includeTurns=False)["thread"]
            except (OSError, http.client.HTTPException, LookupError, ValueError):
                raise Problem("Cannot check the running Codex daemon.") from None
            require(isinstance(info, dict) and info.get("id") == thread and info.get("status") == {"type": "idle"},
                    "Expected the exact idle thread on the running Codex daemon.")
            # A thread can be idle with a queued Pairs notice. Never print queued content.
            try:
                queue = client.request(3, "thread/queue/list", threadId=thread, limit=1)
            except (Problem, OSError, http.client.HTTPException, ValueError):
                raise Problem("Cannot check the Codex queue. Nothing was sent.") from None
            require(isinstance(queue, dict) and queue.get("data") == [] and queue.get("nextCursor") is None,
                    "Expected an empty Codex queue. Check pending work.")
            check()
            if dry_run:
                details = ""
                if change is not None:
                    for field in ("model", "reasoningEffort"):
                        value = info.get(field)
                        if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value):
                            details += f" · {field} {value}"
                return f"idle on Codex daemon · queue empty{details} · no {action} sent"
            try:
                require(client.request(4, method, threadId=thread, **params) == {}, "Unexpected Codex reply.")
            except (Problem, OSError, http.client.HTTPException, LookupError, ValueError):
                raise Problem("Request unconfirmed. Inspect the Codex thread before any further request.") from None
    return f"Codex daemon accepted {action} · check the result in the client"
