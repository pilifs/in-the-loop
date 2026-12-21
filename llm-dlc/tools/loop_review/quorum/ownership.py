"""One local supervisor record. Only a successful remote swap grants a writer."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile

from loop_review import digest, encode, native


FORMAT = "itl-writer/v1"
LIMIT = 384


def _pin(value):
    if type(value) is not str or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("invalid writer stamp")
    return value


def _grant(pair):
    if (type(pair) not in (list, tuple) or len(pair) != 2 or type(pair[0]) is not int
            or not 0 <= pair[0] < 1 << 64):
        raise ValueError("invalid writer generation")
    return pair[0], _pin(pair[1])


def _encode(header, current, pending=None):
    body = encode([FORMAT, header, current, pending])
    return body + b"\n" + digest(body).encode()


def register(header, initial):
    if native.library():
        return native.query({"RegisterWriter": [header, initial]}, binary=True)
    return _encode(_pin(header), (0, _pin(initial)))


class Attempt:
    """Return a settled record only for a fresh acknowledgement on this connection."""

    def __init__(self, source, previous, requested, record, confirm):
        self.source, self.previous, self.requested = source, previous, requested
        self.record = record
        self._confirm = confirm

    def confirm(self, applied):
        confirm, self._confirm = self._confirm, None
        if confirm is None:
            raise ValueError("writer request already used")
        return confirm(_grant(applied))


def prepare(header, saved, observed, fresh):
    if type(saved) is not bytes or len(saved) > LIMIT:
        raise ValueError("invalid writer record")
    _pin(fresh)
    if native.library():
        engine = native.Prepared({"Handoff": [header, saved.decode("ascii"), observed, fresh]})
        source, previous, requested, text = engine.query("WriterRequest")
        return Attempt(source, tuple(previous), tuple(requested), text.encode("ascii"),
                       lambda applied: engine.query({"WriterGranted": applied}, binary=True))

    # Independent source reader for the same two durable states.
    body, _, pin = saved.partition(b"\n")
    if digest(body).encode() != pin:
        raise ValueError("damaged writer record")
    row = json.loads(body)
    if type(row) is not list or len(row) != 4:
        raise ValueError("invalid writer record")
    current = _grant(row[2])
    pending = None if row[3] is None else _grant(row[3])
    if (_encode(_pin(header), current, pending) != saved or pending is not None and (
            pending[0] != current[0] + 1 or pending[1] == current[1])):
        raise ValueError("inconsistent writer record")
    previous = _grant(observed)
    if previous == current and pending:
        source, requested = "Retry", pending
    elif previous in (current, pending):
        source = "Fresh" if previous == current else "LostReply"
        requested = _grant((previous[0] + 1, fresh))
        if requested[1] == previous[1]:
            raise ValueError("expected a new writer stamp")
    else:
        raise ValueError("unrecognized writer generation or stamp")

    def confirm(applied):
        if applied != requested:
            raise ValueError("writer acknowledgement differs from request")
        return _encode(header, applied)

    return Attempt(source, previous, requested, _encode(header, previous, requested), confirm)


@contextmanager
def _exclusive(directory):
    # The lock stays on the directory across record replacements.
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

        def save(data):
            out = tempfile.NamedTemporaryFile(dir=directory, delete=False)
            try:
                with out:
                    out.write(data)
                    out.flush()
                    os.fsync(out.fileno())
                os.replace(out.name, directory / "owner")
            finally:
                Path(out.name).unlink(missing_ok=True)
            os.fsync(fd)

        yield save
    finally:
        os.close(fd)


def install(directory: Path, header):
    """Provision a new namespace once. Never called automatically during recovery."""
    initial = os.urandom(32).hex()
    directory.mkdir(mode=0o700)
    with _exclusive(directory) as save:
        save(register(header, initial))
    fd = os.open(directory.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return initial


def acquire(directory: Path, header, observe, swap):
    """Both callbacks use the same fresh connection. Discard it on any error."""
    with _exclusive(directory) as save:
        with (directory / "owner").open("rb") as stream:
            saved = stream.read(LIMIT + 1)
        attempt = prepare(header, saved, observe(), os.urandom(32).hex())
        save(attempt.record)
        applied = swap(attempt.previous, attempt.requested)
        save(attempt.confirm(applied))
        return attempt.source, attempt.requested
