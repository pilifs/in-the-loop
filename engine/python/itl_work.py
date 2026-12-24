"""Shared events, work and commands of a repository, through `itl work`.

Functions build changes as plain data, and Work sends them. A failure to record
always raises. `itl work --help` describes each change and exit code.

An event holds only the facts that its kind allows. Whatever a note or an answer
has to say is an event as well, and the note is its ID.
"""
from contextlib import contextmanager, suppress
from datetime import timezone
import json
import os
from select import PIPE_BUF
import selectors
import subprocess
import time
import uuid


class WorkError(Exception):
    """Nothing was recorded by this request, unless the class says otherwise."""


class Unavailable(WorkError):
    """The journal needs setup or a repair by a person. Never carry on without it."""


class Invalid(WorkError, ValueError):
    """The request is malformed."""


class Conflict(WorkError):
    """This ID already means something else. Never retry it."""


class Refused(WorkError):
    """The present does not allow it. Read again before deciding. `reason` says why:
    headMoved, generationMoved, stateMoved, newerEvent, leaseLost, paused, unknown or undeclared."""

    def __init__(self, reason, message):
        super().__init__(f"{reason}: {message}")
        self.reason = reason


class Unrecorded(WorkError):
    """It may or may not have been recorded. Send `request` again to find out."""

    def __init__(self, message, request=None):
        super().__init__(message)
        self.request = request


def _change(name, body, /, **options):
    """Leave out what was not given, so the program's own defaults apply."""
    return {name: {**body, **{key: value for key, value in options.items() if value is not None}}}


def agent(client, id, known="session"):
    """An agent by its client (claude, codex or agy) and the client's own ID of the session."""
    return {"kind": "agent", "client": client, "id": id, "known": known}


def service(id, known="process"):
    """A program that acts on its own. It knows itself, so `known` says so."""
    return {"kind": "service", "id": id, "known": known}


PERSON, UNKNOWN = {"kind": "person", "known": "terminal"}, {"kind": "unknown"}
AGENT = {"kind": "agent"}  # Only for `by`: the agent that runs this program. itl finds out which one that is


def there(journal, id):
    """An event of another journal, as an input."""
    return {"in": journal, "id": id}


def utc(moment):
    """A datetime with a time zone, in the one form that `occurred` and the type `time` take."""
    if moment.utcoffset() is None:
        raise Invalid("a time needs its time zone")
    moment = moment.astimezone(timezone.utc)
    return f"{moment:%Y-%m-%dT%H:%M:%S}.{moment.microsecond // 1000:03}Z"


def record(id, kind, version, item, data=None, *, actor, inputs, occurred=None, generation=None, consumers=None):
    """Save an event and hand it to its consumers. Name one as {"name": N, "after": SECONDS} to delay it. Files in
    .itl/events say which kinds there are, and `itl work kinds update` copies them into the journal.

    `inputs` are the IDs of the events it is based on, or [] for one from outside. Leave out `occurred` if the
    source does not say when it happened."""
    return _change("record", dict(id=id, kind=kind, version=version, item=item, actor=actor, inputs=list(inputs)),
                   data=data, occurred=occurred, generation=generation, consumers=consumers)


def issue(id, kind, version, item, data=None, *, actor, inputs, occurred=None, consumers=None, expect=None, select=None):
    """Save a command and select it for its item. `expect` is the generation the caller saw."""
    return _change("issue", dict(id=id, kind=kind, version=version, item=item, actor=actor, inputs=list(inputs)),
                   data=data, occurred=occurred, consumers=consumers, expect=expect, select=select)


def answer(command, state, answer=None, *, states=None):
    """Move a command to a state. `answer` is the event that says what came of it. Only from `states`, if given.
    "completed" is final."""
    return _change("answer", dict(command=command, state=state), answer=answer, **{"from": states})


def claim(consumer, seconds, *, limit=None, event=None, group=None):
    """Take due work, oldest first. The request's ID names the claim. `work` in the reply is what it holds, if anything."""
    return _change("claim", dict(consumer=consumer, seconds=seconds), limit=limit, event=event, group=group)


def renew(consumer, claim, seconds, events=None):
    """Keep claimed work for longer, all of it unless `events` names some. `events` in the reply is what it still holds.
    That can be nothing if the request is repeated later."""
    return _change("renew", dict(consumer=consumer, claim=claim, seconds=seconds), events=events)


def settle(consumer, event, claim, outcome, note=None, *, after=None):
    """Leave claimed work as done, retry, blocked or waiting. `after` is when to retry, in seconds. `note` is the event
    that says more, and the next worker gets it as `previous`."""
    return _change("settle", dict(consumer=consumer, event=event, claim=claim, outcome=outcome), note=note, after=after)


def release(consumer, event, claim):
    """Give back work that was never tried."""
    return _change("release", dict(consumer=consumer, event=event, claim=claim))


def retry(consumer, event, *, note=None, leased=None):
    """Make unfinished work due now, unless somebody holds it. `leased` takes it from its worker."""
    return _change("retry", dict(consumer=consumer, event=event), note=note, leased=leased)


def cover(consumer, event, note=None):
    """Finish work that nobody holds, because something else already did it."""
    return _change("cover", dict(consumer=consumer, event=event), note=note)


def put(name, value, expect):
    """Set a named value to None, a bool, an int or a name. `expect` is the generation the caller saw, or 0."""
    return _change("put", dict(name=name, value=value, expect=expect))


def check(*, item=None, name=None, generation=None, command=None, event=None, consumer=None, state=None, tries=None,
          keys=None, after=None):
    """Go on only if something is still as the caller read it. Put it before the changes that rely on it.

    check(item=, generation=) and check(name=, generation=) hold until the next one, check(command=, state=[...]) and
    check(event=, consumer=, state=[...], tries=) while the state is one of these, and check(keys={NAME: VALUE}, after=)
    until another event with all these keys is recorded."""
    return _change("check", {}, item=item, name=name, generation=generation, command=command, event=event, consumer=consumer,
                   state=state, keys=keys, after=after, **{"try": tries})


PAUSE, ACTIVATE = {"pause": {}}, {"activate": {}}


def _encode(value):
    # Let the encoder reject cycles before walking the input ourselves.
    try:
        text = json.dumps(value, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError, RecursionError) as error:
        raise Invalid(str(error)) from error
    # json.dumps turns other keys into strings, which can merge two of them.
    stack = [value]
    while stack:
        part = stack.pop()
        if isinstance(part, dict):
            if not all(isinstance(key, str) for key in part):
                raise Invalid("object keys must be strings")
            stack.extend(part.values())
        elif isinstance(part, (list, tuple)):
            stack.extend(part)
    return text.encode()


def _run(args, text, directory, timeout):
    """Run one command. Returns its exit code, output and message."""
    done = subprocess.run(args, input=text, cwd=directory, timeout=timeout, capture_output=True)
    return done.returncode, done.stdout, done.stderr.decode(errors="replace")


class _Stream:
    """Takes the place of `_run` and sends all requests to one `itl work apply --stream`."""

    def __init__(self, run):
        self.run, self.process, self.older = run, None, False
        self.pending, self.said = bytearray(), bytearray()  # what follows the last answer, and what stands on the other pipe

    def __call__(self, args, text, directory, timeout):
        if args[-1] != "apply" or self.older:
            return self.run(args, text, directory, timeout)
        first = self.process is None
        if first:
            self.process = subprocess.Popen([*args, "--stream"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=directory)
        self.said.clear()
        try:
            line = self._line(args, text + b"\n", timeout)
        except BaseException:
            # After a lost reply the next one would belong to another request.
            self.stop(0)
            raise
        if line is None:
            code, message = self.stop(timeout)
            if first and code == 2 and "apply reads its request from stdin" in message:
                self.older = True  # it has not read anything
                return self.run(args, text, directory, timeout)
            return code or -1, b"", message
        with suppress(ValueError, RecursionError):
            answer = json.loads(line)
            if isinstance(answer, dict):
                if "error" not in answer:
                    return 0, line, ""  # send() checks success against the original request
                request = json.loads(text)
                expected = request.get("id") if isinstance(request, dict) else None
                status = answer.get("status")
                if ("request" in answer and isinstance(answer["error"], str)
                        and type(status) is int and status in (2, 3, 5, 6, 7)):
                    # Invalid JSON can stop the CLI before it reads an ID. It explicitly sends null in that case.
                    if answer["request"] == expected or (status == 3 and answer["request"] is None):
                        return status, b"", f"itl: {answer['error']}"
        self.stop(0)  # nobody can say what the next line would answer
        return -1, b"", "itl work apply returned an unreadable or mismatched reply"

    def _line(self, args, text, timeout):
        """Send one request and read the reply under one deadline. None if the program ended."""
        sending = memoryview(text)
        end = None if timeout is None else time.monotonic() + timeout
        with selectors.DefaultSelector() as pipes:
            pipes.register(self.process.stdin, selectors.EVENT_WRITE)
            pipes.register(self.process.stdout, selectors.EVENT_READ, self.pending)
            # itl would stop at a full pipe. A long session can bring that many warnings.
            pipes.register(self.process.stderr, selectors.EVENT_READ, self.said)
            while sending or b"\n" not in self.pending:
                left = None if end is None else end - time.monotonic()
                if left is not None and left <= 0:
                    raise subprocess.TimeoutExpired(args, timeout)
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
        return bytes(line)

    def stop(self, timeout):
        process, self.process, self.pending = self.process, None, bytearray()
        if process is None:
            return 0, ""
        with process:
            try:
                _, rest = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                _, rest = process.communicate()
        return process.returncode, (self.said + rest).decode(errors="replace")


def _matches(request, answer):
    """A successful exit and readable JSON alone do not identify this write."""
    if not isinstance(answer, dict) or not isinstance(request, dict):
        return False
    changes, replies = request.get("changes"), answer.get("replies")
    return (isinstance(request.get("id"), str) and answer.get("request") == request["id"]
            and isinstance(answer.get("head"), str) and bool(answer["head"])
            and isinstance(answer.get("repeated"), bool)
            and isinstance(changes, (list, tuple)) and isinstance(replies, list) and len(replies) == len(changes)
            and all(isinstance(reply, dict) and isinstance(reply.get("changed"), bool) for reply in replies))


class Work:
    """The shared journal of the repository around `directory`.

    `by` says who asks, as in service("maintenance"), and `code` which version of the program does. Without `by`,
    itl looks for the agent that it runs for and refuses to record anything if there is none. With ITL_HOOKS=off
    it does not look. Say AGENT there if the program runs for that agent.

    A request that may not have been recorded is sent up to `attempts` times with
    the same ID, which is always safe, and `wait` seconds longer apart each time.
    `run` replaces the subprocess in a test.
    """

    def __init__(self, directory=".", *, program="itl", by=None, code=None, timeout=60, attempts=3, wait=0.2, run=_run):
        if type(attempts) is not int or attempts < 1:
            raise ValueError("attempts must be a positive integer")
        self._directory, self._program, self._by, self._code = directory, program, by, code
        self._timeout, self._attempts, self._wait, self._run = timeout, attempts, wait, run

    def _call(self, *args, text=b""):
        try:
            code, output, message = self._run([self._program, "work", *args], text, self._directory, self._timeout)
        except subprocess.TimeoutExpired:
            raise Unrecorded(f"itl work {args[0]} did not finish in {self._timeout} seconds") from None
        except OSError as error:
            raise Unavailable(f"cannot run {self._program}: {error}") from error
        if code == 0:
            try:
                return json.loads(output)
            except (ValueError, RecursionError) as error:
                raise Unrecorded(f"itl work {args[0]} returned an unreadable reply") from error
        lines = [line.removeprefix("itl: ") for line in message.splitlines() if not line.startswith("itl: warning: ")]
        message = "\n".join(lines) or f"itl work {args[0]} exited with {code}"
        if code == 6:
            raise Refused(*(message.split(": ", 1) if ": " in message else ("unknown", message)))
        # A signal or an unknown code says nothing about whether it was recorded.
        raise {2: Unavailable, 3: Invalid, 5: Conflict}.get(code, Unrecorded)(message)

    def apply(self, *changes, id=None, expect=None):
        """Make all changes or none. Returns the request's ID, the head it left behind,
        whether it was `repeated`, and one reply per change."""
        request = {"id": uuid.uuid4().hex if id is None else id, "changes": list(changes)}
        for name, value in (("by", self._by), ("code", self._code)):
            if value is not None:
                request[name] = value
        if expect is not None:
            request["expect"] = expect
        return self.send(request)

    def send(self, request):
        """Send a whole request, such as one that raised Unrecorded."""
        text = _encode(request)
        for attempt in range(self._attempts):
            if attempt:
                time.sleep(self._wait * attempt)
            try:
                answer = self._call("apply", text=text)
                if not _matches(request, answer):
                    raise Unrecorded("itl work apply returned an incomplete or mismatched reply")
                return answer
            except Unrecorded as error:
                failure = error
            except Unavailable as error:
                if not attempt:
                    raise
                # The first attempt may have committed. Keep its ID even
                # when the journal is no longer reachable to check.
                raise Unrecorded(str(error), request) from error
        raise Unrecorded(str(failure), request)

    @contextmanager
    def writer(self):
        """The same journal for many requests, with one program instead of one for each. Leave it when they are done:

            with work.writer() as writer:
                writer.apply(...)

        Others can write in between."""
        stream = _Stream(self._run)
        try:
            yield Work(self._directory, program=self._program, by=self._by, code=self._code, timeout=self._timeout,
                       attempts=self._attempts, wait=self._wait, run=stream)
        finally:
            stream.stop(self._timeout)

    def one(self, change, id=None):
        """Make one change and return its reply."""
        return self.apply(change, id=id)["replies"][0]

    def ask(self, *questions):
        """Answer several questions about one moment. Returns its `head`, the number of its last event as `seq`, and the
        `answers` in the same order. `itl work ask --help` lists the questions, such as {"item": ITEM} or {"list": {...}}."""
        return self._call("ask", text=_encode({"questions": list(questions)}))

    def show(self, event):
        """An event with its answer and consumers, or None."""
        try:
            return self._call("show", "--", event)
        except Refused as error:
            if error.reason != "unknown":
                raise
            return None

    def item(self, item):
        """The selected command, its generation and the latest event."""
        return self._call("show", "--item", item)

    def value(self, name):
        """A named value and its generation, which is 0 if it was never set."""
        found = self._call("show", "--name", name)
        return found["value"], found["generation"]

    def events(self, *, consumer=None, state=None, open=False, command_state=None, newest=False, data=True, after=0, limit=None, **keys):
        """Events in recorded order, or the last one first, across all pages. Each page is about its own moment.

        `open` is what the consumer has not done. One state or a list of them can be given. Without `data` the answer
        leaves out what the events say. Any other name is a key, and so are `kind`, `item`, `input` for what is based on
        an event with this ID, here or in another journal, and `actor` for what an agent or a service did."""
        if missing := [name for name, value in keys.items() if value is None]:
            raise Invalid(f"no value for {', '.join(missing)}")  # Neither the text "None" nor every event is meant.
        words = {"--consumer": consumer, "--state": state, "--command-state": command_state}
        args = [word for option, value in words.items() if value is not None
                for word in (option, value if isinstance(value, str) else ",".join(value))]
        args += [option for option, given in (("--open", open), ("--newest", newest), ("--no-data", not data)) if given]
        args += [word for name, value in keys.items() for word in ("--key", f"{name}={value}")]
        yield from self._pages("events", ["list", *args], after, limit)

    def items(self, prefix="", *, data=True, limit=None):
        """Items by name, with their selected commands and latest events."""
        yield from self._pages("items", ["list", "--items", *([] if data else ["--no-data"])], None, limit, "--", prefix)

    def _pages(self, name, args, after, limit, *words):
        left = limit
        while left is None or left > 0:
            size = 500 if left is None else min(left, 500)
            page = self._call(*args, "--limit", str(size), *(["--after", str(after)] if after else []), *words)
            yield from page[name]
            after = page["after"]
            if after is None:
                return
            left = None if left is None else left - size

    def status(self):
        """The head, whether work is paused, and how far each consumer is."""
        return self._call("status")
