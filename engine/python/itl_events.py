"""Local application events for itl. Only emit() dispatches, only on a fresh write."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def identity(source, key):
    """The journal checks the same domain-separated source and occurrence pair."""
    raw = b"itl-event/v1\0" + source.encode() + b"\0" + key.encode()
    return hashlib.sha256(raw).hexdigest()[:32]


def event(source, key, kind, data, *, inputs=(), occurred=None, version=1):
    """Build an observation. Use a distinct key for each actual attempt."""
    return dict(source=source, key=key, kind=kind, data=data, inputs=list(inputs),
                occurred=occurred, version=version)


def _check_numbers(value):
    # An integer outside the wire contract can become a rounded float in
    # storage while the handler still receives the original Python integer.
    if isinstance(value, int) and not -(1 << 63) <= value < (1 << 63):
        raise ValueError("use a string for integers outside the signed 64-bit range")
    if isinstance(value, dict):
        value = value.values()
    elif not isinstance(value, (list, tuple)):
        return
    for item in value:
        _check_numbers(item)


class Events:
    def __init__(self, root=".", executable="itl"):
        self.root = Path(root).resolve()
        self.executable = os.fspath(executable)
        self._handlers = {}

    @classmethod
    def launched(cls, root="."):
        """Return the client and start ID explicitly supplied by itl run --events."""
        cli = os.environ.get("ITL_EVENT_CLI")
        invocation = os.environ.get("ITL_EVENT_INVOCATION")
        if not cli or not Path(cli).is_absolute() or not invocation:
            raise ValueError("launch with itl run --events -- PROGRAM")
        return cls(root, cli), invocation

    def _call(self, *args, batch=None):
        raw = None if batch is None else json.dumps(batch, allow_nan=False).encode()
        result = subprocess.run([self.executable, "events", *args], cwd=self.root,
                                input=raw, capture_output=True)
        if result.returncode:
            raise ValueError(result.stderr.decode(errors="replace").strip())
        return json.loads(result.stdout)

    def read(self, *, offline=None, focus=None):
        """Read the journal or one record's inputs and results. Never run handlers."""
        args = [] if offline is None else ["--offline", str(Path(offline).resolve())]
        if focus is not None:
            args.extend(["--from", focus])
        return self._call("--json", *args)

    def append(self, rows):
        """Import a bounded group. Unchanged observations return no new IDs."""
        batch = list(rows)
        _check_numbers(batch)
        return self._call("append", batch=batch)["added"]

    def subscribe(self, source, kind, name, handler, *, version=1):
        """Install trusted Python code just for future emit calls on this object."""
        self._handlers.setdefault((source, kind, version), {})[name] = handler

    def emit(self, row):
        """Record a live event, then request and observe each enabled reaction once.

        No catch-up or implicit retries. A request without an outcome needs
        reconciliation by the effect owner. Handlers receive the request ID
        for use as an idempotency key at their destination.
        """
        row = json.loads(json.dumps(row, allow_nan=False))
        source, kind = row["source"], row["kind"]
        ident = identity(source, row["key"])
        if not self.append([row]):
            return ident
        for name, handler in self._handlers.get((source, kind, row["version"]), {}).items():
            origin = "reaction/" + name
            request = event(origin, ident, "Requested", {"handler": name}, inputs=[ident])
            if not self.append([request]):
                continue
            token = identity(origin, ident)
            try:
                result = handler(json.loads(json.dumps(row)), token)
            except Exception as error:
                self.append([event(origin, token, "Failed", {"error": type(error).__name__}, inputs=[token])])
                raise
            self.append([event(origin, token, "Completed", result, inputs=[token])])
        return ident

