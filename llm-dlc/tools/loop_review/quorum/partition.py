"""Single-owner adapter between the delivery rule and an opaque conditional store."""
from copy import deepcopy
from functools import cached_property
import json
from typing import NamedTuple

from loop_review import digest, encode, journal, native, outbox


class Append(NamedTuple):
    position: int
    previous: str
    frame: bytes


def _tip(end):
    if not isinstance(end, tuple) or len(end) != 2:
        raise ValueError("invalid delivery cut")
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
            self._engine = native.Prepared({"Replica": self._plan})
        else:
            self._reader = outbox.Journal(self._plan, reference=True)
            self._size = 0
            self._update(self.header)

    @cached_property
    def header(self):
        return self._query("Header", binary=True) if self._engine else outbox.header(self._plan)

    def _query(self, command, **options):
        return self._engine.query({"Replicate": command}, **options)

    def _update(self, raw):
        self._size += len(raw)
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

    def checkpoint(self):
        """Save the returned bytes durably and keep their digest separately."""
        if self._attempt is not None:
            raise ValueError("unresolved conditional append")
        if self._engine:
            return self._query("Checkpoint", binary=True)
        return journal.delivery_checkpoint(self.header, self._size, self.position, self._parent,
                                           self.done, outbox.items(self.pending))

    def _advance(self, frame=None):
        """The independent source reader reconstructs each expected record in order."""
        event = self._reader.proposal(self._reader.expected() if self.pending else None)
        expected = outbox.frame(self._parent, event, self.done)
        if frame is not None and frame != expected:
            raise ValueError("delivery frame differs from independent replay")
        self._reader.apply(event)
        self._update(expected)

    @classmethod
    def restart(cls, plan, stream, inventory, *, checkpoint=b"", pin=None):
        """Read a complete fenced suffix, then inspect the sink.

        stream(count, sha256, accept) must verify the predecessor on
        the registered store, call accept once per complete child, then
        return the fenced (count, sha256). Any transport error must raise.
        Supply checkpoint bytes only with an independent trusted pin.
        """
        state = cls(plan)
        if type(checkpoint) is not bytes or (pin is None and checkpoint) or (
                pin is not None and type(pin) is not str):
            raise ValueError("expected a pinned delivery checkpoint")
        if state._engine:
            start = state._engine.read(checkpoint, "Delivery", {"Begin": pin})
            base = start["next"], start["sha256"]
        else:
            if pin is not None:
                if not checkpoint or digest(checkpoint) != pin:
                    raise ValueError("wrong delivery checkpoint pin")
                try:
                    _, remote, _, _ = json.loads(checkpoint.partition(b"\n")[0])
                    count = remote["next"]
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError("invalid delivery checkpoint") from exc
                if type(count) is not int or not 0 <= count <= 2 * len(plan["requests"]):
                    raise ValueError("invalid checkpoint position")
                for _ in range(count):
                    state._advance()
                if state.checkpoint() != checkpoint:
                    raise ValueError("delivery checkpoint differs from independent replay")
            base = state.position

        # No retained callback may advance the returned writer. A rejected
        # record invalidates the read even if the transport masks the error.
        reading = True

        def accept(raw):
            nonlocal reading
            if not reading:
                raise ValueError("closed delivery stream")
            reading = False
            if type(raw) is not bytes:
                raise ValueError("expected a delivery frame")
            if state._engine:
                state._engine.read(raw, "Delivery", "Frame")
            else:
                state._advance(raw)
            reading = True

        try:
            end = stream(*base, accept)
            if not reading:
                raise ValueError("invalid delivery stream")
        finally:
            reading = False
        tip = _tip(end)
        outputs = inventory()
        if state._engine:
            state._engine.read(b"", "Delivery", {"Finish": [tip, outputs]})
        else:
            if state.position != end:
                raise ValueError("wrong delivery cut")
            state._reader.reconcile(outputs)
        return state

    @classmethod
    def recover(cls, plan, records, end, inventory):
        """Replay a complete sequence of committed records, including one-shot iterators."""
        def stream(after, head, accept):
            for raw in records:
                accept(raw)
            return end

        return cls.restart(plan, stream, lambda: inventory)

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
