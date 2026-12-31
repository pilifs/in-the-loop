"""A local stand-in for R2's S3 API.

It checks signatures, deadlines and conditions by itself and shares no code with the adapter. Once started, it is a process
of its own behind a Unix socket. Until then the same handler answers in the client's process. No network address exists.
What it answers is this repository's reading of the protocol, not evidence about R2.
"""
from calendar import timegm
from contextlib import contextmanager
import fcntl
import hashlib
import hmac
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler
from io import BytesIO
import json
import os
from pathlib import Path
import signal
import socket
import socketserver
import ssl
import threading
import time
from urllib.parse import parse_qsl, quote, urlsplit
from xml.sax.saxutils import escape

from factory.services.session_archive_r2 import Key, Origin, Private

START = 1_800_000_000
NO_TLS = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)    # never used, and it holds no certificate
ACCOUNT = "0" * 31 + "7"
HOST = ACCOUNT + ".r2.cloudflarestorage.com"
READ, WRITE = (Key(name + "-" + "invented" * 2, name * 8) for name in ("reader", "writer"))


def _address(folder):
    """A Unix address has at most 107 characters. The folder's descriptor keeps it short."""
    return os.open(folder, os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC)


class _Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def __init__(self, stand_in):
        self.stand_in = stand_in
        folder = _address(stand_in.root)
        try:
            super().__init__(f"/proc/self/fd/{folder}/socket", _Handler)
        finally:
            os.close(folder)

    def handle_error(self, request, address):
        pass


class _Wire:
    """Both ends of a connection without a socket. The bytes are the ones that a socket would carry."""

    def __init__(self, stand_in=None):
        self.stand_in, self.data = stand_in, b""

    def sendall(self, data):
        self.data += data

    def makefile(self, mode, *_):
        if not self.stand_in:
            return BytesIO(self.data)
        reply, asked = _Wire(), _Wire()
        asked.data, asked.sendall = self.data, reply.sendall
        _Handler(asked, "", self)
        return BytesIO(reply.data)

    def close(self):
        pass


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    length = 0

    def log_message(self, *args):
        pass

    def _answer(self, status, body=b"", headers=(), says=None):
        self.stand_in.note(self.command if self.name else "LIST", self.kind, status, self.length, 0 if self.command == "HEAD" else len(body))
        self.send_response(status)
        for name, value in dict(headers).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body) if says is None else says))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True

    def _refuse(self, status, code, **headers):
        self._answer(status, f"<Error><Code>{code}</Code></Error>".encode(), headers)

    def _allowed(self, url):
        """Signature Version 4 in the query, computed again from what arrived."""
        given = dict(parse_qsl(url.query, keep_blank_values=True))
        signature = given.pop("X-Amz-Signature", "")
        name, day, region, *rest = given.get("X-Amz-Credential", "////").split("/")
        key, role = next(((k, r) for k, r in ((READ, "read"), (WRITE, "write")) if k.name == name), (None, None))
        if key is None or [region, *rest] != ["auto", "s3", "aws4_request"]:
            return None
        signed = given["X-Amz-SignedHeaders"].split(";")
        if not {"host", *(h for h in ("if-match", "if-none-match", "content-md5") if h in self.headers)} <= set(signed):
            return None
        lines = [self.command, url.path, "&".join(sorted(quote(k, safe="-_.~") + "=" + quote(v, safe="-_.~") for k, v in given.items()))]
        lines += [h + ":" + self.headers[h].strip() for h in signed] + ["", ";".join(signed), "UNSIGNED-PAYLOAD"]
        text = "\n".join(["AWS4-HMAC-SHA256", given["X-Amz-Date"], "/".join([day, region, *rest]),
                          hashlib.sha256("\n".join(lines).encode()).hexdigest()])
        secret = b"AWS4" + key.secret.encode()
        for part in (day, region, *rest):
            secret = hmac.digest(secret, part.encode(), "sha256")
        if not hmac.compare_digest(hmac.digest(secret, text.encode(), "sha256").hex(), signature) or self.headers["host"] != HOST:
            return None
        self.made = timegm(time.strptime(given["X-Amz-Date"], "%Y%m%dT%H%M%SZ"))
        self.end = self.made + int(given["X-Amz-Expires"])
        return role if self._in_time() else None

    def _in_time(self):
        return self.stand_in.has("no-deadlines") or self.made - 900 < self.stand_in.clock() < self.end

    def _do(self):
        url = urlsplit(self.path)
        self.stand_in = self.server.stand_in
        _, bucket, self.name = (url.path + "/").split("/")[:3]
        self.kind = self.name.split("-")[0]
        self.length = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(self.length)
        fault = self.stand_in.fault_for(self.command if self.name else "LIST", self.kind)
        if fault == "drop":
            self.close_connection = True
            return
        if fault.isdigit():
            return self._refuse(int(fault), "Invented", **({"Retry-After": "7"} if fault in ("429", "503") else {}))
        role = self._allowed(url)
        if role is None or role == "read" and self.command == "PUT":
            return self._refuse(403, "AccessDenied")
        if bucket != self.stand_in.bucket:
            return self._refuse(404, "NoSuchBucket")
        if not self.name:
            return self._list(dict(parse_qsl(url.query)), fault)
        if self.command == "PUT":
            return self._store(body, fault)
        data = self.stand_in.object(self.name)
        if data is None:
            return self._refuse(404, "NoSuchKey")
        version = self.stand_in.version(data)
        if fault == "swap":
            data = bytes([data[0] ^ 1]) + data[1:]
        if fault == "huge":
            data += b"x" * (2 << 20)
        self._answer(200, data, {} if fault == "unnamed" else {"ETag": ("W/" if fault == "weak" else "") + version},
                     says=len(data) + (5 if fault == "short" else 0))

    do_GET = do_HEAD = do_PUT = _do

    def _store(self, body, fault):
        if fault == "wait":
            self.stand_in.set_clock(self.end)       # the deadline passes after the request was let in
        with self.stand_in.alone():
            # This store asks for the deadline in the same step in which it writes. Whether R2 does is not known.
            in_time, old = self._in_time(), self.stand_in.object(self.name)
            expected = self.headers["if-match"]
            kept = (self.headers["if-none-match"] == "*" and old is not None and not self.stand_in.has("ignores if-none-match")
                    or expected and (old is None or self.stand_in.version(old) != expected) and not self.stand_in.has("ignores if-match"))
            if in_time and not kept:
                self.stand_in.put(self.name, body)
        if not in_time:
            self._refuse(403, "AccessDenied")
        elif kept:
            self._refuse(*(404, "NoSuchKey") if old is None else (412, "PreconditionFailed"))
        elif fault == "lose":
            self.stand_in.note("PUT", self.kind, 0, self.length, 0)
            self.close_connection = True
        else:
            self._answer(200, headers={"ETag": self.stand_in.version(body)})

    def _list(self, query, fault):
        names = [n for n in self.stand_in.names(query.get("prefix", "")) if n > query.get("continuation-token", "")]
        page, more = names[:3], len(names) > 3
        rows = "".join(f"<Contents><Key>{escape(n)}</Key><Size>{len(self.stand_in.object(n))}</Size></Contents>" for n in page)
        token = f"<NextContinuationToken>{page[-1]}</NextContinuationToken>" if more and fault != "cut" else ""
        self._answer(200, f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><KeyCount>{len(page) + (fault == "miscount")}</KeyCount>'
                          f"<IsTruncated>{str(more).lower()}</IsTruncated>{token}{rows}</ListBucketResult>".encode())


class StandIn:
    """All it knows is in named files. They are in memory until it is started, and from then on only in its folder."""

    def __init__(self, root, bucket):
        self.root, self.bucket, self.pid = Path(root), bucket, None
        self.files = dict(clock=str(START).encode(), log=b"")

    def start(self):
        """From here on another process answers. Stop and start it, and only the folder is left."""
        if self.files is not None:
            for folder in ("objects", "faults"):
                (self.root / folder).mkdir(parents=True, mode=0o700)
            files, self.files = self.files, None
            for name, body in files.items():
                self.write(name, body)
        (self.root / "socket").unlink(missing_ok=True)
        server = _Server(self)
        ours, theirs = os.pipe()
        self.pid = os.fork()
        if not self.pid:
            try:
                os.close(theirs)
                threading.Thread(target=server.serve_forever, kwargs=dict(poll_interval=5), daemon=True).start()
                os.read(ours, 1)        # ends with the process that started it
            finally:
                os._exit(0)
        os.close(ours)
        self._life = theirs
        server.server_close()

    def stop(self):
        if self.pid:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
            os.close(self._life)
            self.pid = None

    def restart(self):
        self.stop()
        self.start()

    @contextmanager
    def alone(self):
        if self.files is not None:
            yield
            return
        with open(self.root / "lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def read(self, name):
        if self.files is not None:
            return self.files.get(name)
        try:
            return (self.root / name).read_bytes()
        except FileNotFoundError:
            return None

    def write(self, name, body):
        if self.files is not None:
            self.files[name] = body
            return
        new = self.root / f"new-{os.getpid()}-{threading.get_ident()}"
        new.write_bytes(body)
        new.replace(self.root / name)

    def take(self, name):
        """Read a file and remove it."""
        body = self.read(name)
        if self.files is not None:
            self.files.pop(name, None)
        elif body is not None:
            (self.root / name).unlink()
        return body

    # What a check sets and reads

    def object(self, name):
        return self.read("objects/" + name)

    def put(self, name, body):
        self.write("objects/" + name, body)

    def remove(self, name):
        self.take("objects/" + name)

    def names(self, prefix=""):
        found = (n.partition("/")[2] for n in self.files if n.startswith("objects/")) if self.files is not None else os.listdir(self.root / "objects")
        return sorted(n for n in found if n.startswith(prefix))

    def one(self, kind):
        name, = self.names(kind + "-")
        return name

    @staticmethod
    def version(body):
        """The same bytes have the same version, also after a rollback. The adapter can't compute it."""
        return '"' + hashlib.md5(b"stand-in" + body, usedforsecurity=False).hexdigest() + '"'

    def set_clock(self, now):
        self.write("clock", str(now).encode())

    def clock(self):
        return int(self.read("clock"))

    def set(self, trait):
        self.write(trait, b"")

    def has(self, trait):
        return self.read(trait) is not None

    def fault(self, method, kind, what):
        """For the next such request only."""
        self.write(f"faults/{method} {kind}", what.encode())

    def fault_for(self, method, kind):
        return (self.take(f"faults/{method} {kind}") or b"").decode()

    def note(self, *row):
        with self.alone():
            self.write("log", self.read("log") + json.dumps(row).encode() + b"\n")

    def requests(self):
        """Every request since the last look: method, class, status, bytes received and sent."""
        rows = [tuple(json.loads(line)) for line in self.read("log").splitlines()]
        self.write("log", b"")
        return rows

    # The client's side

    def connect(self, before=lambda method, kind: None):
        """BEFORE is called with a request already signed and not sent yet."""
        stand_in = self

        class Connection(HTTPSConnection):
            """The kind that the adapter demands, with a local wire in place of TLS."""

            def connect(self):
                if not stand_in.pid:
                    self.sock = _Wire(stand_in)
                    return
                folder = _address(stand_in.root)
                self.sock = socket.socket(socket.AF_UNIX)
                self.sock.settimeout(5)
                try:
                    self.sock.connect(f"/proc/self/fd/{folder}/socket")
                finally:
                    os.close(folder)

            def request(self, method, url, body=None, headers={}):  # noqa: B006  Only read.
                before(method, urlsplit(url).path.rpartition("/")[2].split("-")[0])
                super().request(method, url, body=body, headers=headers)

        return Connection(HOST, context=NO_TLS)

    def origin(self, layout, repo, *, reader=READ, writer=WRITE, before=lambda method, kind: None):
        return Origin(Private(layout, repo, HOST, reader, writer), lambda: self.connect(before), clock=self.clock)


@contextmanager
def stand_in(root, layout):
    server = StandIn(root, layout.sessions.bucket)
    try:
        yield server
    finally:
        server.stop()


class Client:
    """Work in a process of its own. It can stop at one place until it is told to go on."""

    def __init__(self, work):
        ready, says = os.pipe()
        waits, self._go = os.pipe()
        self.pid = os.fork()
        if not self.pid:
            def pause():
                os.write(says, b"\n")
                os.read(waits, 1)
            try:
                os.close(ready)
                os.close(self._go)
                try:
                    answer = ["ok", work(pause)]
                except Exception as error:
                    answer = [type(error).__name__, str(error)]
                os.write(says, json.dumps(answer).encode())
            finally:
                os._exit(0)
        os.close(says)
        os.close(waits)
        self._answers = os.fdopen(ready, "rb")

    def paused(self):
        if self._answers.readline() != b"\n":
            raise AssertionError("the client ended before its pause")
        return self

    def go(self):
        os.write(self._go, b"g")
        return self

    def answer(self):
        with self._answers:
            text = self._answers.read()
        os.waitpid(self.pid, 0)
        os.close(self._go)
        return json.loads(text)
