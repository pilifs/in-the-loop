"""Local application events for itl. Only explicit live writes can dispatch."""
import hashlib
from contextlib import closing, contextmanager
from itertools import islice
import json
import math
import os
from pathlib import Path
import re
from select import PIPE_BUF
import selectors
import subprocess
import time


def identity(source, key):
    """The journal checks the same domain-separated source and occurrence pair."""
    raw = b"itl-event/v1\0" + source.encode() + b"\0" + key.encode()
    return hashlib.sha256(raw).hexdigest()[:32]


def event(source, key, kind, data, *, inputs=(), occurred=None, version=1):
    """Build an observation. Use a distinct key for each actual attempt."""
    return dict(source=source, key=key, kind=kind, data=data, inputs=list(inputs),
                occurred=occurred, version=version)


class InvalidPayload(ValueError):
    """The client or CLI rejected the JSON or its size before committing the batch."""


class LaunchUnavailable(ValueError):
    """The target journal lacks this invocation's committed start group."""


class OccurrenceConflict(ValueError):
    """The journal refused this group because one ID has incompatible uses."""

    def __init__(self, ident):
        super().__init__(ident)
        self.ident = ident

    def __str__(self):
        return f"itl: conflicting occurrence {self.ident}"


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


_BATCH_ENCODE = json.JSONEncoder(allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode


def _encode(batch):
    _check_data(batch)
    return _BATCH_ENCODE(batch).encode()


_MAX_ROWS = 4095
_MAX_BYTES = 8 * 1024 * 1024
_MAX_REACTIONS = 256


def _group(rows, label="event batch"):
    # A producer can reuse the row or any nested object on its next yield.
    # Freeze the exact bytes now, counting a separator or closing bracket
    # per row. Return the size without the opening bracket for composition.
    batch = []
    size = 0
    for row in rows:
        if len(batch) == _MAX_ROWS:
            raise ValueError(f"{label} exceeds {_MAX_ROWS} application events per group")
        raw = _encode(row)
        size += len(raw) + 1
        if size + 1 > _MAX_BYTES:
            raise InvalidPayload(f"{label} exceeds 8 MiB")
        batch.append(raw)
    return batch, size


def _pack(batch):
    return b"[" + b",".join(batch) + b"]"


def _label(value, limit=1024):
    return (isinstance(value, str) and bool(value.strip()) and len(value.encode()) <= limit
            and not any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value))


def _revision(value):
    if not isinstance(value, str) or not value or value.startswith("-"):
        raise ValueError("expected a commit revision")
    return value


def _selector(value):
    if type(value) is int and value > 0:
        return str(value)
    if not isinstance(value, str) or not value or value.startswith("-"):
        raise ValueError("expected a session number or ID")
    return value


def _scope(focus, session, commit):
    if sum(v is not None for v in (focus, session, commit)) > 1:
        raise ValueError("choose one of focus, session or commit")
    if focus is not None:
        return ["--from", focus]
    if session is not None:
        return ["--session", _selector(session)]
    if commit is not None:
        return ["--commit", _revision(commit)]
    return []


def _reaction_source(name):
    if not _label(name, 1024 - len("reaction/")):
        raise ValueError("expected a short handler name")
    return "reaction/" + name


class Subscription:
    """A trusted local handler. Only a fresh completion can start its children."""

    def __init__(self, name, handler):
        self._source = _reaction_source(name)
        if not callable(handler):
            raise ValueError("expected a callable handler")
        self._handler = handler
        self._children = {}

    def then(self, name, handler):
        """Install a handler for the committed result of this specific step."""
        child = Subscription(name, handler)
        self._children[name] = child
        return child


def _freeze(handlers):
    # A handler may configure future emits. Snapshot the whole tree for
    # this one, without copying callback objects or their application state.
    frozen = {key: tuple(group.items()) for key, group in handlers.items()}
    pending = [step for group in frozen.values() for _, step in group]
    while pending:
        step = pending.pop()
        if step._children:
            frozen[step] = tuple(step._children.items())
            pending.extend(step._children.values())
    return frozen


def _matches(steps, trigger, row):
    for name, step in steps:
        request = event(step._source, trigger, "Requested", {"handler": name}, inputs=[trigger])
        yield request, step, row


def _change_options(after, groups):
    if type(groups) is not int or groups <= 0:
        raise ValueError("expected a positive number of journal groups")
    args = ["--groups", str(groups)]
    if after is not None:
        args.extend(["--after", after])
    return args


class _Filters:
    def __init__(self, sources, prefixes, kinds):
        def labels(values):
            if values is None:
                return ()
            names = (values,) if isinstance(values, str) else tuple(values)
            if not names or not all(map(_label, names)):
                raise ValueError("expected one or more event source names, prefixes or kinds")
            return names

        self.names = labels(sources)
        self.prefixes = labels(prefixes)
        self.kinds = labels(kinds)
        options = (("--source", self.names), ("--source-prefix", self.prefixes), ("--kind", self.kinds))
        self.args = [arg for flag, values in options for name in values for arg in (flag, name)]

    def select(self, page):
        """Keep identical boundaries when an older CLI has to send every row."""
        all_sources = not (self.names or self.prefixes)
        page["events"] = [r for r in page["events"] if (not self.kinds or r["kind"] in self.kinds)
                          and (all_sources or r["source"] in self.names or r["source"].startswith(self.prefixes))]
        return page


class _LegacyChanges(ValueError):
    """An earlier CLI rejected the options before opening a journal."""


def _legacy_changes(status, started, message):
    return status == 2 and not started and message in (
        "itl: expected events changes [--after HEAD] [--at HEAD] [--groups N] [--offline DIRECTORY]",
        "itl: expected events changes [--stream] [--after HEAD] [--at HEAD] [--groups N] [--offline DIRECTORY]",
        "itl: expected events changes [--stream] [--source NAME] [--source-prefix TEXT] "
        "[--after HEAD] [--at HEAD] [--groups N] [--offline DIRECTORY]",
    )


def _refusal(status, message, append):
    if status == 3 and message.startswith("itl: invalid event payload:"):
        return InvalidPayload(message)
    if status == 4 and message == "itl: launch unavailable in this journal":
        return LaunchUnavailable(message)
    if append:
        # Exit 5 identifies a conflict. Older binaries used exit 2
        # for all journal errors, so accept only their exact diagnostic.
        prefix, _, ident = message.rpartition(" ")
        legacy = status == 2 and prefix == "itl: conflicting occurrence"
        if (status == 5 or legacy) and re.fullmatch("[0-9a-f]{32}", ident):
            return OccurrenceConflict(ident)
    return ValueError(message)


class _Writer:
    """One `itl events append --stream`, which answers each line that it gets with one line."""

    def __init__(self, history):
        self.history, self.process, self.older = history, None, False
        self.pending, self.said = bytearray(), bytearray()  # what follows the last answer, and what stands on the other pipe

    def __call__(self, rows):
        batch, _ = _group(rows)
        if self.older:
            return self.history.append(map(json.loads, batch))
        if self.process is None:
            (cli, command, *args), options = self.history._command("events", ("append",), None, None)
            args.insert(1, "--stream")
            self.process = subprocess.Popen([cli, command, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, **options)
            first = True
        else:
            first = False
        self.said.clear()
        try:
            answer = self._answer(_pack(batch) + b"\n")
        except BaseException:
            # After a lost reply the next line would belong to another request.
            self.process.kill()
            self._stop()
            raise
        if answer is None:
            status, message = self._stop()
            if first and status == 2 and message == "itl: expected events append [--launch INVOCATION HEAD]":
                self.older = True  # it has not read anything
                return self.history.append(map(json.loads, batch))
            raise ValueError(message or "ITL ended without an answer, outcome unknown")
        if "error" in answer:
            raise _refusal(answer["status"], f"itl: {answer['error']}", True)
        return answer["added"]

    def _answer(self, text):
        """Send one request and read the reply under one deadline. None if the program ended."""
        sending = memoryview(text)
        end = None if self.history.timeout is None else time.monotonic() + self.history.timeout
        with selectors.DefaultSelector() as pipes:
            pipes.register(self.process.stdin, selectors.EVENT_WRITE)
            pipes.register(self.process.stdout, selectors.EVENT_READ, self.pending)
            # ITL would stop at a full pipe. A long session can bring that many warnings.
            pipes.register(self.process.stderr, selectors.EVENT_READ, self.said)
            while sending or b"\n" not in self.pending:
                left = None if end is None else end - time.monotonic()
                if left is not None and left <= 0:
                    raise TimeoutError("ITL command timed out, outcome unknown")
                for key, _ in pipes.select(left):
                    if key.fileobj is self.process.stdin:
                        # A writable pipe can take PIPE_BUF bytes without blocking, even if the reader stops.
                        try:
                            sending = sending[os.write(key.fd, sending[:PIPE_BUF]):]
                        except BrokenPipeError:
                            sending = b""  # the reason can still be on stderr
                        if not sending:
                            pipes.unregister(key.fileobj)
                    elif chunk := os.read(key.fd, 65536):
                        key.data.extend(chunk)
                    elif key.data is self.pending:
                        return None
                    else:
                        pipes.unregister(key.fileobj)
                if len(self.said) > 65536:
                    del self.said[:-65536]
                    del self.said[:self.said.find(b"\n") + 1]  # only whole lines
        line, _, self.pending = self.pending.partition(b"\n")
        answer = json.loads(line)
        if isinstance(answer, dict):
            if "error" in answer:
                if isinstance(answer["error"], str) and type(answer.get("status")) is int:
                    return answer
            elif isinstance(answer.get("added"), list) and all(isinstance(item, str) for item in answer["added"]):
                return answer
        raise ValueError("ITL returned an unreadable answer")

    def _stop(self):
        process, self.process, self.pending = self.process, None, bytearray()
        if process is None:
            return 0, ""
        with process:
            try:
                _, rest = process.communicate(timeout=self.history.timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                _, rest = process.communicate()
        return process.returncode, (self.said + rest).decode(errors="replace").strip()


def _stream_pages(process, at, timeout):
    """Yield complete intermediate pages. Return the final page only after a clean exit."""
    def deadline():
        return None if timeout is None else time.monotonic() + timeout

    def remaining():
        if end is None:
            return None
        left = end - time.monotonic()
        if left <= 0:
            raise TimeoutError("ITL page timed out")
        return left

    end = deadline()
    pending, errors = bytearray(), bytearray()
    final = None
    started = False
    # A partial line or a full diagnostic pipe must not defeat the timeout.
    with selectors.DefaultSelector() as pipes:
        pipes.register(process.stdout, selectors.EVENT_READ)
        pipes.register(process.stderr, selectors.EVENT_READ)
        while pipes.get_map():
            for key, _ in pipes.select(remaining()):
                chunk = os.read(key.fd, 65536)
                if not chunk:
                    pipes.unregister(key.fd)
                    continue
                if key.fileobj is process.stderr:
                    errors.extend(chunk)
                    continue
                started = True
                parts = chunk.split(b"\n")
                pending.extend(parts[0])
                for rest in parts[1:]:
                    page = json.loads(pending)
                    pending = bytearray(rest)
                    if final is not None or (at is not None and page["head"] != at):
                        raise ValueError("inconsistent ITL page boundary")
                    at = page["head"]
                    if page["through"] == at:
                        final = page
                    else:
                        yield page
                        end = deadline()  # exclude time spent in the application
    try:
        status = process.wait(timeout=remaining())
    except subprocess.TimeoutExpired:
        raise TimeoutError("ITL page timed out") from None
    if status:
        message = errors.decode(errors="replace").strip()
        if _legacy_changes(status, started, message):
            return None
        raise ValueError(message)
    if pending or final is None:
        raise ValueError("incomplete ITL page stream")
    return final


class Events:
    def __init__(self, root=".", executable="itl", *, timeout=None):
        """Optionally limit each CLI call in seconds. A timed out write may have committed."""
        if timeout is not None and (type(timeout) not in (int, float) or timeout <= 0 or not math.isfinite(timeout)):
            raise ValueError("expected a finite positive timeout in seconds")
        self.root = Path(root).resolve()
        self.executable = os.fspath(executable)
        self.timeout = timeout
        self._handlers = {}
        self._launch = None

    @classmethod
    def launched(cls, root=".", *, timeout=None):
        """Return the client and start ID explicitly supplied by itl run --events."""
        cli = os.environ.get("ITL_EVENT_CLI")
        invocation = os.environ.get("ITL_EVENT_INVOCATION")
        if not cli or not Path(cli).is_absolute() or not invocation:
            raise ValueError("launch with itl run --events -- PROGRAM")
        history = cls(root, cli, timeout=timeout)
        # Wrappers predating the launch guard supply only the invocation.
        if start := os.environ.get("ITL_EVENT_START"):
            history._launch = invocation, start
        return history, invocation

    def _offline_launcher(self):
        # Keep executable lookup relative to the configured root. Never
        # switch to searching the caller's directory or the snapshot.
        if os.path.dirname(self.executable):
            return os.path.join(self.root, os.fsdecode(self.executable)), {}
        path = os.get_exec_path()
        if all(map(os.path.isabs, path)):
            return self.executable, {}
        if os.pathsep in str(self.root):
            # This root cannot be represented in PATH.
            return self.executable, {"cwd": self.root}
        search = os.pathsep.join(os.path.join(self.root, p) for p in path)
        return self.executable, {"env": dict(os.environ, PATH=search)}

    def _command(self, command, args, at, offline):
        if command == "events" and args == ("append",) and self._launch:
            args = (*args, "--launch", *self._launch)
        if at is not None:
            args = (*args, "--at", at)
        if offline is None:
            cli, options = self.executable, {"cwd": self.root}
        else:
            args = (*args, "--offline", str(Path(offline).resolve()))
            cli, options = self._offline_launcher()
        return [cli, command, *args], options

    def _call(self, *args, raw=None, command="events", at=None, offline=None):
        argv, options = self._command(command, args, at, offline)
        try:
            result = subprocess.run(argv, input=raw,
                                    capture_output=True, timeout=self.timeout, **options)
        except subprocess.TimeoutExpired:
            # A lost reply leaves the outcome unknown. Keep private arguments
            # and partial CLI output out of the caller's diagnostic.
            raise TimeoutError("ITL command timed out, outcome unknown") from None
        if result.returncode:
            message = result.stderr.decode(errors="replace").strip()
            if args[:1] == ("changes",) and _legacy_changes(result.returncode, result.stdout, message):
                raise _LegacyChanges(message)
            raise _refusal(result.returncode, message, command == "events" and args == ("append",) and not result.stdout)
        return json.loads(result.stdout)

    def sessions(self, *, offline=None, at=None):
        """List sessions by most recent start, with steps and active commit IDs.

        Keep the returned head for follow-up reads. Session numbers are
        one-based positions at that head and can change after a new start.
        """
        return self._call("--json", command="sessions", at=at, offline=offline)

    def contributions(self, revision="HEAD", *, offline=None, at=None, tools=False):
        """Read one commit's assertions and the invocations they currently cover.

        Use a full commit ID with offline or at. Pass the returned head to
        other reads to keep them at this same revision of the journal.
        Set tools=True to include turns and capture failures for every
        covered invocation in one pass over the application events.
        """
        args = ("--tools", "--json") if tools else ("--json",)
        return self._call(_revision(revision), *args, command="why", at=at, offline=offline)

    def provenance(self, revision="HEAD", *, tools=False, as_of=None):
        """Pin private and shared evidence together, or replay a saved v2 report.

        Use a full commit ID and the report's file path for as_of. A later
        withdrawal can prevent reproduction of a formerly active assertion.
        """
        args = [_revision(revision), "--json=v2"]
        if tools:
            args.append("--tools")
        if as_of is not None:
            args.extend(("--as-of", str(Path(as_of).resolve())))
        return self._call(*args, command="why")

    def job_provenance(self, job, *, as_of=None):
        """Return worker submission receipts for this returned job ID, or replay a pinned answer."""
        if not isinstance(job, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,254}", job):
            raise ValueError("expected a job ID")
        args = ["--job", job, "--json=v2"]
        if as_of is not None:
            args.extend(("--as-of", str(Path(as_of).resolve())))
        return self._call(*args, command="why")

    def tools(self, selector=None, *, offline=None, at=None):
        """Read recorded tool calls for a session number, session ID or invocation ID.

        The default selects the most recent session. Pass the returned head
        to inspect or lookup to follow tool links at the same revision.
        """
        args = [] if selector is None else [_selector(selector)]
        return self._call(*args, "--tools", "--json", command="show", at=at, offline=offline)

    def read(self, *, offline=None, focus=None, session=None, commit=None, at=None,
             sources=None, source_prefixes=None, kinds=None):
        """Read events in journal order. Never run handlers.

        Follow a session (number or ID) or a commit's active links forward.
        Use focus for one record's inputs and results. All three trace
        through all sources and kinds before limiting the result.
        """
        scope = _scope(focus, session, commit)
        if scope:
            filters = _Filters(sources, source_prefixes, kinds)
            return self._call("--json", *scope, *filters.args, at=at, offline=offline)
        if sources is None and source_prefixes is None and kinds is None:
            return self._call("--json", at=at, offline=offline)
        pages = self.pages(offline=offline, at=at, sources=sources, source_prefixes=source_prefixes, kinds=kinds)
        return [row for page in pages for row in page["events"]]

    def inspect(self, ident, *, offline=None, at=None):
        """Read one application event by ID, checking only its pack against the journal."""
        return self._call("inspect", ident, "--json", at=at, offline=offline)

    def inputs(self, ident, *, offline=None, at=None):
        """List one event's direct input references in declaration order.

        Pass event references to lookup and the returned head to at.
        Other references name standard observations, such as invocations.
        """
        return self._call("inputs", ident, at=at, offline=offline)

    def lookup(self, ids, *, offline=None, at=None):
        """Read a set of application events at one head. Absent IDs have no entry."""
        rows = self._call("lookup", raw=_encode(list(ids)), at=at, offline=offline)
        return {row["id"]: row for row in rows}

    def reactions(self, *, focus=None, session=None, commit=None, offline=None, at=None):
        """List requests downstream of one ID, a session, a commit or the whole journal.

        A commit selects its active assertions and the work they cover.
        Use a full commit ID with offline or at.
        """
        args = _scope(focus, session, commit)
        return self._call("reactions", "--json", *args, at=at, offline=offline)

    def reaction(self, trigger, name, *, offline=None, at=None):
        """Read a v1 request with its optional outcome. None means no request."""
        source = _reaction_source(name)
        token = identity(source, trigger)
        result = identity(source, token)
        rows = self.lookup([trigger, token, result], offline=offline, at=at)
        if trigger not in rows:
            raise ValueError("unknown triggering event")
        request, outcome = rows.get(token), rows.get(result)
        if request is None and outcome is None:
            return None
        # A deterministic ID alone says nothing about the record's meaning.
        if (not request or request["version"] != 1 or request["kind"] != "Requested"
                or request["source"] != source or request["key"] != trigger
                or request["inputs"] != [trigger] or request["data"].get("handler") != name):
            raise ValueError("expected a matching reaction request")
        if outcome and (outcome["version"] != 1 or outcome["kind"] not in ("Completed", "Failed")
                        or outcome["source"] != source or outcome["key"] != token
                        or outcome["inputs"] != [token]):
            raise ValueError("expected a matching reaction outcome")
        return {"request": request, "outcome": outcome}

    def changes(self, after=None, *, at=None, groups=32, offline=None, sources=None, source_prefixes=None, kinds=None):
        """Return a page of events, its inclusive cursor (through) and the selected head.

        Save through together with your projection. A page can be empty even
        while through advances. Use pages() for a complete bounded traversal.
        """
        args = _change_options(after, groups)
        selection = _Filters(sources, source_prefixes, kinds)
        try:
            return self._call("changes", *args, *selection.args, at=at, offline=offline)
        except _LegacyChanges:
            if not selection.args:
                raise
        return selection.select(self._call("changes", *args, at=at, offline=offline))

    def pages(self, after=None, *, at=None, groups=32, offline=None, sources=None, source_prefixes=None, kinds=None):
        """Read through one verified head, excluding later appends. Never dispatch.

        Select any of the exact sources or literal source prefixes and
        any of the exact kinds. Each accepts a string or several strings.
        Empty pages still advance.
        """
        if at is not None:
            # A pin read from a command's stdout can still be bytes.
            at = os.fsdecode(at)
        selection = _Filters(sources, source_prefixes, kinds)
        args = ("changes", "--stream", *_change_options(after, groups), *selection.args)
        argv, options = self._command("events", args, at, offline)
        with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, **options) as process:
            try:
                final = yield from _stream_pages(process, at, self.timeout)
            finally:
                if process.returncode is None:
                    process.kill()
        if final is not None:
            yield final
            return
        if selection.args:
            with closing(self.pages(after, at=at, groups=groups, offline=offline)) as pages:
                for page in pages:
                    yield selection.select(page)
            return
        # Compatibility with the original single-page command.
        while True:
            page = self.changes(after, at=at, groups=groups, offline=offline)
            after, at = page["through"], page["head"]
            yield page
            if after == at:
                return

    def append(self, rows):
        """Import a bounded group. Unchanged observations return no new IDs."""
        batch, _ = _group(rows)
        return self._call("append", raw=_pack(batch))["added"]

    @contextmanager
    def writer(self):
        """Keep one ITL open for many small appends. `with history.writer() as append` gives a function like `append`.

        Each group is committed when its call returns. Without the start of a program for each, that takes little
        more than the syncs. Call it from one thread. After an error it goes on with a new process.
        """
        append = _Writer(self)
        try:
            yield append
        finally:
            append._stop()

    def append_batches(self, rows, *, final=()):
        """Import an ordered stream and append its closing records together.

        Each append commits independently. Failure can leave a prefix
        visible. Retry with the same keys and content. Never dispatch.
        """
        closing, closing_size = _group(final, "closing events")
        added = []
        def send(batch):
            added.extend(self._call("append", raw=_pack(batch))["added"])

        batch = []
        size = 1  # one bracket plus a separator or closing bracket per row
        for row in rows:
            raw = _encode(row)
            cost = len(raw) + 1
            if cost + 1 > _MAX_BYTES:
                raise ValueError("single event exceeds the journal batch limit")
            if len(batch) == _MAX_ROWS or size + cost > _MAX_BYTES:
                send(batch)
                batch, size = [], 1
            batch.append(raw)
            size += cost
        if len(batch) + len(closing) > _MAX_ROWS or size + closing_size > _MAX_BYTES:
            send(batch)
            batch = []
        if batch or closing:
            send(batch + closing)
        return added

    def subscribe(self, source, kind, name, handler, *, version=1):
        """Install trusted Python code just for future live writes on this object."""
        # Dictionary keys would otherwise treat True and 1.0 as version 1.
        if not _label(source) or not _label(kind) or type(version) is not int or not 0 < version < 2**32:
            raise ValueError("expected a valid event source, kind and positive integer version")
        step = Subscription(name, handler)
        self._handlers.setdefault((source, kind, version), {})[name] = step
        return step

    def emit(self, row):
        """Record one live occurrence. Return its ID even on an unchanged retry."""
        ident = identity(row["source"], row["key"])
        self.emit_many([row])
        return ident

    def emit_many(self, rows, *, reaction_batch_size=None):
        """Commit a live group, dispatch once per fresh ID and return the new IDs.

        Freeze the subscriptions for this call. Ordinary handler exceptions
        are recorded and raised after independent handlers have run. A journal
        failure stops dispatch. Reconcile missing outcomes at the destination.
        For independent handlers, opt into groups of 1 to 256 requests and
        outcomes. Each group may run before any of its results are saved.
        """
        if reaction_batch_size is not None and (
                type(reaction_batch_size) is not int or not 1 <= reaction_batch_size <= _MAX_REACTIONS):
            raise ValueError(f"expected a reaction batch size from 1 to {_MAX_REACTIONS}")
        handlers = _freeze(self._handlers)
        batch, _ = _group(rows)
        if not batch:
            return []
        raw = _pack(batch)
        del batch
        added = self._call("append", raw=raw)["added"]
        if not handlers or not added:
            return added

        def roots():
            fresh = set(added)
            for row in json.loads(raw):
                source = row["source"]
                ident = identity(source, row["key"])
                if ident in fresh:
                    fresh.remove(ident)
                    key = source, row["kind"], row["version"]
                    yield from _matches(handlers.get(key, ()), ident, row)

        def follow(completions):
            for step, trigger, raw in completions:
                yield from _matches(handlers[step], trigger, json.loads(raw))

        errors = []
        def dispatch(matches):
            return self._dispatch(matches, handlers, reaction_batch_size, errors)

        # Finish the children of each committed group before requesting
        # another. By default each handler still commits its own outcome.
        stack = [dispatch(roots())]
        while stack:
            completed = next(stack[-1], None)
            if completed is None:
                stack.pop()
            elif completed:
                stack.append(dispatch(follow(completed)))
        if len(errors) == 1:
            raise errors[0]
        if errors:
            raise ExceptionGroup("event handlers failed", errors)
        return added

    def _dispatch(self, matches, handlers, limit, errors):
        # Even 256 requests with escaped 1 KiB names fit in one append.
        while pending := list(islice(matches, limit or _MAX_REACTIONS)):
            requested = set(self.append(request for request, _, _ in pending))
            outcomes = []
            size = 1
            for request, step, row in pending:
                token = identity(step._source, request["key"])
                if token not in requested:
                    continue
                requested.remove(token)
                raw, error = _invoke(token, step, row)
                outcomes.append((token, step, raw, error))
                size += len(raw) + 1
                # Flush before collecting another large handler result.
                if limit is None or size >= 1024 * 1024:
                    yield self._save_outcomes(outcomes, handlers, errors)
                    outcomes = []
                    size = 1
            if outcomes:
                yield self._save_outcomes(outcomes, handlers, errors)

    def _save_outcomes(self, outcomes, handlers, errors):
        try:
            if sum(len(payload) + 1 for _, _, payload, _ in outcomes) + 1 > _MAX_BYTES:
                raise InvalidPayload("event batch exceeds 8 MiB")
            raw = _pack(payload for _, _, payload, _ in outcomes)
            added = set(self._call("append", raw=raw)["added"])
        except InvalidPayload as error:
            # Only definite pre-commit refusals can be split safely. Reuse
            # the frozen results without calling any handler again.
            if len(outcomes) > 1:
                middle = len(outcomes) // 2
                left = self._save_outcomes(outcomes[:middle], handlers, errors)
                return left + self._save_outcomes(outcomes[middle:], handlers, errors)
            (token, step, _, failure), = outcomes
            if failure is not None:
                raise
            errors.append(error)
            self.append([_failed(step, token, error)])
            return []

        completed = []
        for token, step, payload, error in outcomes:
            if error is not None:
                errors.append(error)
            elif step in handlers and (trigger := identity(step._source, token)) in added:
                completed.append((step, trigger, payload))
        return completed


def _failed(step, token, error):
    return event(step._source, token, "Failed", {"error": type(error).__name__}, inputs=[token])


def _invoke(token, step, row):
    try:
        result = step._handler(json.loads(json.dumps(row)), token)
        if not isinstance(result, dict):
            raise TypeError("a handler must return a JSON object")
        raw = _encode(event(step._source, token, "Completed", result, inputs=[token]))
    except Exception as error:
        return _encode(_failed(step, token, error)), error
    if len(raw) + 2 > _MAX_BYTES:
        error = InvalidPayload("event batch exceeds 8 MiB")
        return _encode(_failed(step, token, error)), error
    return raw, None
