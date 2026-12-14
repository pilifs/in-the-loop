"""The relation between a consumed byte prefix and a released stream receiver, one transition at a time.

The abstract state is the Lean model's: a seed, four lanes, whether a stripe was folded, the total
length and the ordered live tail. `Shapes` builds the model's words in the form the released
instructions compute them; the Lean bridge proves each form equal to the model's function. A
transition is established when the machine's post-state is the same term, cell by cell.
"""
from stream_machine import Arr, DEAD, J, Machine, Obj, Refuse, Sym, Words

P1, P2, P3, P4, P5 = (Words.signed(p, 32) for p in (0x9e3779b1, 0x85ebca77, 0xc2b2ae3d, 0x27d4eb2f, 0x165667b1))


class Shapes:
    """The model's functions as 32-bit terms, operands in the order the specification writes them."""

    def __init__(self, words):
        self.w = words

    def o(self, op, a, b):
        return self.w.op("bv" + op, 32, a, b)

    def rotl(self, x, r):
        return self.o("or", self.o("shl", x, r), self.o("lshr", x, 32 - r))

    def byte(self, b):
        return self.w.ext("zext", b, 32) if isinstance(b, Sym) else b & 0xff

    def le32(self, a, b, c, d):
        return self.o("or", self.o("or", self.o("or", self.byte(a), self.o("shl", self.byte(b), 8)),
                                   self.o("shl", self.byte(c), 16)), self.o("shl", self.byte(d), 24))

    def round(self, acc, word):
        return self.o("mul", self.rotl(self.o("add", acc, self.o("mul", word, P2)), 13), P1)

    def seeded(self, seed):
        return [self.o("add", self.o("add", seed, P1), P2), self.o("add", seed, P2), seed, self.o("sub", seed, P1)]

    def stripe(self, lanes, xs):
        return [self.round(lanes[i], self.le32(*xs[4 * i:4 * i + 4])) for i in range(4)]

    def stripes(self, lanes, xs):
        """`stripes` of the model: fold while sixteen bytes remain."""
        while len(xs) >= 16:
            lanes, xs = self.stripe(lanes, xs[:16]), xs[16:]
        return lanes, xs

    def converge(self, lanes):
        a, b, c, d = lanes
        return self.o("add", self.o("add", self.o("add", self.rotl(a, 1), self.rotl(b, 7)), self.rotl(c, 12)),
                      self.rotl(d, 18))

    def tail_word(self, h, a, b, c, d):
        return self.o("mul", self.rotl(self.o("add", h, self.o("mul", self.le32(a, b, c, d), P3)), 17), P4)

    def tail_byte(self, h, a):
        return self.o("mul", self.rotl(self.o("add", h, self.o("mul", self.byte(a), P5)), 11), P1)

    def consume(self, h, tail):
        while len(tail) >= 4:
            h, tail = self.tail_word(h, *tail[:4]), tail[4:]
        for b in tail:
            h = self.tail_byte(h, b)
        return h

    def avalanche(self, h):
        x = self.o("mul", self.o("xor", h, self.o("lshr", h, 15)), P2)
        y = self.o("mul", self.o("xor", x, self.o("lshr", x, 13)), P3)
        return self.o("xor", y, self.o("lshr", y, 16))

    def finish(self, start, count, tail):
        return self.avalanche(self.consume(self.o("add", start, count), tail))

    def one_shot(self, xs, seed):
        lanes, tail = self.stripes(self.seeded(seed), xs)
        return self.finish(self.converge(lanes) if len(xs) >= 16 else self.o("add", seed, P5), len(xs), tail)


class State:
    """One abstract state. `total` is the receiver's own count: a 32-bit or a 64-bit word."""

    def __init__(self, seed, lanes, folded, total, tail):
        self.seed, self.lanes, self.folded, self.total, self.tail = seed, list(lanes), folded, total, list(tail)

    def update(self, shapes, chunk, total):
        """`update_scan` of the model: scan the live tail followed by the chunk."""
        lanes, tail = shapes.stripes(self.lanes, self.tail + list(chunk))
        return State(self.seed, lanes, self.folded or len(self.tail) + len(chunk) >= 16, total, tail)


def same(a, b):
    return a is b if isinstance(a, Sym) or isinstance(b, Sym) else a == b


class Receiver:
    """How one release holds the abstract state. Subclasses name the class, its fields and its read."""
    update = ("update", "([BII)V")
    reset = ("reset", "()V")

    def __init__(self, machine):
        self.m, self.w, self.s = machine, machine.words, Shapes(machine.words)

    def require(self, test, text):
        if not test:
            raise Refuse(f"{self.cls}: {text}")

    def dead(self, obj):
        """The buffer cells past the live tail, for the machine's snapshot."""
        if isinstance(obj, Obj) and obj.cls == self.cls:
            return [(obj.fields[self.buffer], obj.fields[self.live])]
        return []

    def compare(self, obj, want, buffer, frame, where):
        got = self.read(obj)
        self.require(obj.fields[self.buffer] is buffer and len(buffer.cells) == 16, where + ": the buffer was replaced")
        for name, a, b in [("seed", got.seed, want.seed), ("total", got.total, want.total),
                           *[(f"lane {i}", got.lanes[i], want.lanes[i]) for i in range(4)]]:
            if not same(a, b):
                raise Refuse(f"{self.cls} {where}: {name} is {self.w.text(a)}, the model has {self.w.text(b)}")
        # A release without the flag holds no cell for it: its read decides from the total instead.
        self.require(got.folded is None or got.folded == want.folded,
                     f"{where}: folded-stripe flag {got.folded}, the model has {want.folded}")
        self.require(len(got.tail) == len(want.tail), f"{where}: live length {len(got.tail)}, the model has {len(want.tail)}")
        for i, (a, b) in enumerate(zip(got.tail, want.tail)):
            self.require(same(a, b), f"{where}: live cell {i} differs from the model's tail")
        for name, value in frame.items():
            self.require(same(obj.fields[name], value), f"{where}: field {name} changed")

    def symbolic(self, live, folded, tag=""):
        """A receiver in an arbitrary state with `live` tail bytes; every other buffer cell holds its own unknown."""
        w = self.w
        tail = [w.var(f"t{i}", 8) for i in range(live)]
        cells = tail + [w.var(f"dead{i}", 8) for i in range(live, 16)]
        state = State(w.var("seed"), [w.var(n) for n in ("a", "b", "c", "d")], folded, self.total(tag), tail)
        return self.make(state, cells), state

    def check_update(self, live, length, offset, folded, pad=1):
        obj, before = self.symbolic(live, folded)
        w = self.w
        cells = [w.var(f"pad{i}", 8) for i in range(offset)] + [w.var(f"x{i}", 8) for i in range(length)] + \
                [w.var(f"pad{offset + i}", 8) for i in range(pad)]
        data = Arr("B", cells)
        buffer, frame = obj.fields[self.buffer], self.frame(obj)
        self.m.call(self.cls, *self.update, [obj, data, offset, length])
        want = before.update(self.s, cells[offset:offset + length], self.added(before.total, length))
        self.compare(obj, want, buffer, frame, f"update(live {live}, length {length}, offset {offset})")
        self.require(all(a is b for a, b in zip(data.cells, cells)) and len(data.cells) == len(cells),
                     "update wrote its input")
        return want

    def check_value(self, live, case):
        obj, before = self.symbolic(live, case["folded"], case.get("tag", ""))
        buffer, frame, cells = obj.fields[self.buffer], self.frame(obj), list(obj.fields[self.buffer].cells)
        got = self.m.call(self.cls, *self.value, [obj])
        want = self.widen(self.s.finish(self.start(before, case), self.count(before.total), before.tail))
        got = got.v if isinstance(got, J) else got
        if not same(got, want):
            raise Refuse(f"{self.cls} read(live {live}, {case['name']}): {self.w.text(got)} is not the model's "
                         f"{self.w.text(want)}")
        self.compare(obj, before, buffer, frame, f"read(live {live}, {case['name']})")
        self.require(all(a is b for a, b in zip(buffer.cells, cells)), "the read wrote the buffer")

    def check_reset(self, live, folded):
        obj, before = self.symbolic(live, folded)
        buffer, frame = obj.fields[self.buffer], self.frame(obj)
        self.m.call(self.cls, *self.reset, [obj])
        want = State(before.seed, self.s.seeded(before.seed), False, self.zero, [])
        self.compare(obj, want, buffer, frame, f"reset(live {live})")

    def check_new(self):
        seed = self.w.var("seed")
        obj = self.construct(seed)
        want = State(seed, self.s.seeded(seed), False, self.zero, [])
        self.compare(obj, want, obj.fields[self.buffer], {}, "constructor")
        self.require(all(c == 0 for c in obj.fields[self.buffer].cells), "a fresh buffer is not zero")
        return obj

    def relation(self, longest=33):
        """Every transition shape: tail lengths 0..15, chunk lengths 0..`longest`, both flag values."""
        counts = {"constructor": 0, "update": 0, "read": 0, "reset": 0, "emptyUpdate": 0, "fill": 0,
                  "firstStripe": 0, "crossing": 0, "directStripe": 0}
        self.check_new()
        counts["constructor"] += 1
        for live in range(16):
            for folded in self.flags:
                for length in range(longest + 1):
                    for offset in (0, 1):
                        self.check_update(live, length, offset, folded)
                        counts["update"] += 1
                        counts["emptyUpdate"] += length == 0
                        counts["fill"] += 0 < length < 16 - live
                        counts["crossing"] += live > 0 and length >= 16 - live
                        counts["firstStripe"] += not folded and live + length >= 16
                        counts["directStripe"] += length - (16 - live if live and length >= 16 - live else 0) >= 16
                self.check_reset(live, folded)
                counts["reset"] += 1
            for case in self.reads:
                self.check_value(live, case)
                counts["read"] += 1
        return counts


class CodecStream(Receiver):
    """org.apache.commons.codec.digest.XXHash32: an int total, an int[4] of lanes and, from 1.14, a flag."""
    cls = "org/apache/commons/codec/digest/XXHash32"
    buffer, live = "buffer", "pos"
    value = ("getValue", "()J")
    zero = 0

    def __init__(self, machine):
        super().__init__(machine)
        fields = machine.deployment.find(self.cls).fields
        self.flagged = "stateUpdated" in fields
        self.flags = (False, True) if self.flagged else (None,)
        if self.flagged:
            self.reads = [{"name": "no stripe folded", "folded": False, "read": "laneValue"},
                          {"name": "a stripe folded", "folded": True, "read": "laneValue"}]
        else:
            self.reads = [{"name": "total at most 16", "folded": None, "tag": "low", "read": "lengthValue"},
                          {"name": "total above 16", "folded": None, "tag": "high", "read": "lengthValue"}]

    def total(self, tag):
        bounds = {"low": (-(1 << 31), 16), "high": (17, (1 << 31) - 1)}.get(tag, (None, None))
        return self.w.var("total" + tag, 32, *bounds)

    def added(self, total, n):
        return self.w.op("bvadd", 32, total, n)

    def count(self, total):
        return total

    def widen(self, h):
        return self.w.ext("zext", h, 64) if isinstance(h, Sym) else h & 0xffffffff

    def start(self, state, case):
        folded = state.folded if self.flagged else case["tag"] == "high"
        return self.s.converge(state.lanes) if folded else self.s.o("add", state.lanes[2], P5)

    def make(self, state, cells):
        obj = Obj(self.cls)
        obj.fields.update(seed=state.seed, totalLen=state.total, pos=len(state.tail), oneByte=Arr("B", [0]),
                          state=Arr("I", state.lanes), buffer=Arr("B", cells))
        if self.flagged:
            obj.fields["stateUpdated"] = int(state.folded)
        return obj

    def frame(self, obj):
        return {"state": obj.fields["state"], "oneByte": obj.fields["oneByte"]}

    def read(self, obj):
        f = obj.fields
        self.require(type(f["pos"]) is int and 0 <= f["pos"] < 16, f"live length {f['pos']}")
        self.require(len(f["state"].cells) == 4 and f["oneByte"].cells == [0], "the lane array or the one-byte buffer changed")
        return State(f["seed"], f["state"].cells, bool(f["stateUpdated"]) if self.flagged else None, f["totalLen"],
                     f["buffer"].cells[:f["pos"]])

    def construct(self, seed):
        obj = Obj(self.cls)
        for name, (flags, desc, _) in self.m.deployment.find(self.cls).fields.items():
            if not flags & 8:
                obj.fields[name] = Machine.default(desc)
        self.m.call(self.cls, "<init>", "(I)V", [obj, seed])
        return obj


class Lz4Stream(Receiver):
    """net.jpountz.xxhash.StreamingXXHash32JavaSafe: four int lanes, a long total and no flag."""
    cls = "net/jpountz/xxhash/StreamingXXHash32JavaSafe"
    buffer, live = "memory", "memSize"
    value = ("getValue", "()I")
    zero = J(0)
    flags = (None,)
    # Below sixteen bytes no stripe was folded and the live tail holds every byte: the total is the live length.
    reads = [{"name": "total below 16", "folded": None, "tag": "short", "read": "totalValue"},
             {"name": "total at least 16", "folded": None, "tag": "long", "read": "totalValue"}]

    def total(self, tag):
        bounds = {"short": (0, 15), "long": (16, (1 << 62))}.get(tag, (0, 1 << 62))
        return J(self.w.var("total" + tag, 64, *bounds))

    def added(self, total, n):
        return J(self.w.op("bvadd", 64, total.v, n))

    def count(self, total):
        return self.w.low(total.v, 32)

    def widen(self, h):
        return h

    def start(self, state, case):
        return self.s.converge(state.lanes) if case["tag"] == "long" else self.s.o("add", state.seed, P5)

    def make(self, state, cells):
        obj = Obj(self.cls)
        a, b, c, d = state.lanes
        obj.fields.update(seed=state.seed, v1=a, v2=b, v3=c, v4=d, totalLen=state.total, memSize=len(state.tail),
                          memory=Arr("B", cells))
        return obj

    def frame(self, obj):
        return {}

    def read(self, obj):
        f = obj.fields
        self.require(type(f["memSize"]) is int and 0 <= f["memSize"] < 16, f"live length {f['memSize']}")
        return State(f["seed"], [f["v1"], f["v2"], f["v3"], f["v4"]], None, f["totalLen"], f["memory"].cells[:f["memSize"]])

    def compare(self, obj, want, buffer, frame, where):
        got = self.read(obj).total
        expected = want.total
        self.require(isinstance(got, J) and same(got.v, expected.v), f"{where}: the long total differs from the model's")
        want = State(want.seed, want.lanes, None, got, want.tail)
        super().compare(obj, want, buffer, frame, where)

    def construct(self, seed):
        obj = Obj(self.cls)
        for cls in self.m.deployment.chain(self.cls):
            for name, (flags, desc, _) in cls.fields.items():
                if not flags & 8:
                    obj.fields[name] = Machine.default(desc)
        self.m.call(self.cls, "<init>", "(I)V", [obj, seed])
        return obj


def check_scalar(machine, owner="streams/Scalar32", longest=33):
    """The caller's scalar against the model's `oneShot`, for every length and two offsets, over unknown bytes."""
    w, s = machine.words, Shapes(machine.words)
    seed = w.var("seed")
    for n in range(longest + 1):
        for offset in (0, 1):
            cells = [w.var(f"pad{i}", 8) for i in range(offset)] + [w.var(f"x{i}", 8) for i in range(n)] + [w.var("padEnd", 8)]
            data = Arr("B", cells)
            got = machine.call(owner, "digest", "([BIII)I", [data, offset, n, seed])
            want = s.one_shot(cells[offset:offset + n], seed)
            if not same(got, want):
                raise Refuse(f"{owner}.digest(length {n}, offset {offset}): {w.text(got)} is not the model's {w.text(want)}")
            if not all(a is b for a, b in zip(data.cells, cells)):
                raise Refuse(f"{owner}.digest wrote its input")
    return 2 * (longest + 1)
