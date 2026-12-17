"""Single-owner adapter between the delivery rule and an opaque conditional store."""
from copy import deepcopy
from typing import NamedTuple

from loop_review import digest, encode, native, outbox


class Append(NamedTuple):
    position: int
    previous: str
    frame: bytes


def _tip(end):
    count, pin = end
    if type(count) is not int or count < 0 or type(pin) is not str:
        raise ValueError("invalid delivery cut")
    return dict(next=count, sha256=pin)


def _reference(plan, count):
    """Regenerate the unique logical prefix only at an export or a cold audit."""
    reader = outbox.Journal(plan, reference=True)
    for _ in range(count):
        reader.apply(reader.proposal(reader.expected() if reader.pending else None))
    return reader


class Partition:
    """One event per frame. The store hashes whole frames, the engine hashes payloads."""

    def __init__(self, plan):
        self._plan = deepcopy(plan)
        self._attempt = None
        self._engine = None
        if native.library():
            self._engine = native.Prepared({"Replica": [
                plan["reviewSha256"], plan["batch"], outbox.items(plan["requests"])]})
            self.header = self._query("Header", binary=True)
        else:
            self._reader = outbox.Journal(plan, reference=True)
            self.header = outbox.header(plan)
            self._update(self.header)

    def _query(self, command, **options):
        return self._engine.query({"Replicate": command}, **options)

    def _update(self, raw):
        self._pin, self._parent = digest(raw), raw[-64:].decode("ascii")

    @property
    def position(self):
        if self._engine:
            remote, _, _, _ = self._query("Position")
            return remote["next"], remote["sha256"]
        return self._reader.position[0], self._pin

    @property
    def done(self):
        return self._query("Position")[2] if self._engine else self._reader.done

    @property
    def pending(self):
        if self._engine:
            _, _, start, end = self._query("Position")
            return deepcopy(self._plan["requests"][start:end])
        return self._reader.pending

    def missing(self, inventory):
        if self._engine:
            rows = self._query({"Missing": inventory})
            return deepcopy([self._plan["requests"][i] for i in rows])
        return self._reader.missing(inventory)

    def proposal(self, observed=None):
        if self._attempt is not None:
            raise ValueError("unresolved conditional append")
        count, previous = self.position
        if self._engine:
            raw = self._query({"Stage": observed}, binary=True)
        else:
            self._event = self._reader.proposal(observed)
            raw = outbox.frame(self._parent, self._event, self.done)
        self._attempt = Append(count + 1, previous, raw)
        return self._attempt

    def confirm(self, attempted):
        if attempted is not self._attempt or attempted is None:
            raise ValueError("expected confirmation of the exact append")
        if self._engine:
            self._query({"Confirm": _tip((attempted.position, digest(attempted.frame)))})
        else:
            self._reader.apply(self._event)
            self._update(attempted.frame)
        self._attempt = None

    def resolve(self, attempted, records, end, inventory):
        """An empty fenced read leaves the original proposal in flight."""
        tip = _tip(end)
        if attempted is not self._attempt or (records and (
                attempted is None or len(records) != 1 or records[0] != attempted.frame)):
            raise ValueError("unexpected delivery suffix")
        if self._engine:
            found = self._engine.read(records[0] if records else b"", "Delivery", {"Resolve": [tip, inventory]})
        else:
            if not records:
                if end != self.position:
                    raise ValueError("wrong delivery cut")
                self._reader.reconcile(inventory)
                return False
            if end != (attempted.position, digest(attempted.frame)):
                raise ValueError("wrong delivery cut")
            event = self._event
            found = self._reader.resolve(event, [event], (end[0], digest(encode(event))), inventory)
            self._update(attempted.frame)
        if found:
            self._attempt = None
        return found

    @classmethod
    def recover(cls, plan, records, end, inventory):
        """Reopen all committed children and check the independent source reconstruction."""
        state = cls(plan)
        count, pin = end
        tip = _tip(end)
        if count != len(records) or pin != digest(records[-1] if records else state.header):
            raise ValueError("wrong delivery cut")
        if state._engine:
            state._engine.read(b"".join([state.header, *records]), "Delivery",
                               {"Recover": [tip, list(map(len, records)), inventory]})
        reader = _reference(plan, count)
        if [state.header, *records] != list(outbox.frames(plan, reader.events)):
            raise ValueError("delivery frames differ from independent replay")
        reader.reconcile(inventory)
        if state._engine:
            if state.done != reader.done or state.pending != reader.pending or state.position != end:
                raise ValueError("recovered deliveries differ from independent replay")
        else:
            state._reader = reader
            state._update(records[-1] if records else state.header)
        return state

    def packet(self, inventory):
        self.missing(inventory)
        count, pin = self.position
        reader = _reference(self._plan, count)
        frames = outbox.frames(self._plan, reader.events)
        last = next(frames)
        for raw in frames:
            last = raw
        if digest(last) != pin or self.done != reader.done or self.pending != reader.pending:
            raise ValueError("logical inbox differs from engine journal")
        return reader.packet(inventory)
