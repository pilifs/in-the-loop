"""Local application events for itl. Only explicit live writes can dispatch."""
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


class InvalidPayload(ValueError):
    """The CLI rejected the JSON or its size before committing the batch."""


def _check_data(value):
    # An integer outside the wire contract can become a rounded float in
    # storage while the handler still receives the original Python integer.
    if isinstance(value, int) and not -(1 << 63) <= value < (1 << 63):
        raise ValueError("use a string for integers outside the signed 64-bit range")
    if isinstance(value, dict):
        # json.dumps coerces other keys to strings, which can silently
        # collapse distinct entries before the journal sees the batch.
        if any(not isinstance(k, str) for k in value):
            raise TypeError("event object keys must be strings")
        value = value.values()
    elif not isinstance(value, (list, tuple)):
        return
    for item in value:
        _check_data(item)


def _encode(batch):
    _check_data(batch)
    return json.dumps(batch, allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode()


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

    def _call(self, *args, raw=None):
        result = subprocess.run([self.executable, "events", *args], cwd=self.root,
                                input=raw, capture_output=True)
        if result.returncode:
            message = result.stderr.decode(errors="replace").strip()
            if result.returncode == 3 and message.startswith("itl: invalid event payload:"):
                raise InvalidPayload(message)
            raise ValueError(message)
        return json.loads(result.stdout)

    def read(self, *, offline=None, focus=None):
        """Read the journal or one record's inputs and results. Never run handlers."""
        args = [] if offline is None else ["--offline", str(Path(offline).resolve())]
        if focus is not None:
            args.extend(["--from", focus])
        return self._call("--json", *args)

    def inspect(self, ident, *, offline=None):
        """Read one application event by ID, checking only its pack against the journal."""
        args = [] if offline is None else ["--offline", str(Path(offline).resolve())]
        return self._call("inspect", ident, "--json", *args)

    def changes(self, after=None, *, at=None, groups=32, offline=None):
        """Return a page of events, its inclusive cursor (through) and the selected head.

        Save through together with your projection. A page can be empty even
        while through advances. Use pages() for a complete bounded traversal.
        """
        if type(groups) is not int or groups <= 0:
            raise ValueError("expected a positive number of journal groups")
        args = ["changes", "--groups", str(groups)]
        if after is not None:
            args.extend(["--after", after])
        if at is not None:
            args.extend(["--at", at])
        if offline is not None:
            args.extend(["--offline", str(Path(offline).resolve())])
        return self._call(*args)

    def pages(self, after=None, *, at=None, groups=32, offline=None):
        """Read through one verified head, excluding later appends. Never dispatch."""
        while True:
            page = self.changes(after, at=at, groups=groups, offline=offline)
            after, at = page["through"], page["head"]
            yield page
            if after == at:
                return

    def append(self, rows):
        """Import a bounded group. Unchanged observations return no new IDs."""
        return self._call("append", raw=_encode(list(rows)))["added"]

    def subscribe(self, source, kind, name, handler, *, version=1):
        """Install trusted Python code just for future live writes on this object."""
        if (not isinstance(name, str) or not name.strip() or len(("reaction/" + name).encode()) > 1024
                or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in name) or not callable(handler)):
            raise ValueError("expected a short handler name and a callable")
        self._handlers.setdefault((source, kind, version), {})[name] = handler

    def emit(self, row):
        """Record one live occurrence. Return its ID even on an unchanged retry."""
        ident = identity(row["source"], row["key"])
        self.emit_many([row])
        return ident

    def emit_many(self, rows):
        """Commit a live group, dispatch once per fresh ID and return the new IDs.

        Freeze the subscriptions for this call. Ordinary handler exceptions
        are recorded and raised after independent handlers have run. A journal
        failure stops dispatch. Reconcile missing outcomes at the destination.
        """
        batch = list(rows)
        if not batch:
            return []
        handlers = {key: tuple(group.items()) for key, group in self._handlers.items()}
        raw = _encode(batch)
        added = self._call("append", raw=raw)["added"]
        if not handlers or not added:
            return added
        fresh = set(added)
        pending, errors = [], []
        for row in json.loads(raw):
            source = row["source"]
            ident = identity(source, row["key"])
            if ident not in fresh:
                continue
            fresh.remove(ident)
            for name, handler in handlers.get((source, row["kind"], row["version"]), ()):
                request = event("reaction/" + name, ident, "Requested", {"handler": name}, inputs=[ident])
                pending.append((request, handler, row))
                # Bound request bytes even with JSON-escaped 1 KiB names.
                if len(pending) == 256:
                    self._dispatch(pending, errors)
                    pending.clear()
        if pending:
            self._dispatch(pending, errors)
        if len(errors) == 1:
            raise errors[0]
        if errors:
            raise ExceptionGroup("event handlers failed", errors)
        return added

    def _dispatch(self, pending, errors):
        requested = set(self.append(request for request, _, _ in pending))
        for request, handler, row in pending:
            origin = request["source"]
            token = identity(origin, request["key"])
            if token not in requested:
                continue
            requested.remove(token)
            try:
                result = handler(json.loads(json.dumps(row)), token)
                if not isinstance(result, dict):
                    raise TypeError("a handler must return a JSON object")
                raw = _encode([event(origin, token, "Completed", result, inputs=[token])])
            except Exception as error:
                errors.append(error)
            else:
                try:
                    self._call("append", raw=raw)
                    continue
                except InvalidPayload as error:
                    errors.append(error)
            self.append([event(origin, token, "Failed", {"error": type(errors[-1]).__name__}, inputs=[token])])
