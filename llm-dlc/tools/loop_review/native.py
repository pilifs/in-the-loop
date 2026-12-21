"""One trusted in-process bridge. A history can never nominate code or a path."""
from functools import cache
import json
import os
import struct
import sys
from weakref import finalize

from . import PORTABLE, ROOT, digest, encode


def _sources(root):
    files = ["../Cargo.lock", "../Cargo.toml", "Cargo.toml", "build.rs"]
    for folder in ("../src", "src"):
        files.extend(str(path.relative_to(root)) for path in (root / folder).rglob("*.rs"))
    return digest("".join(f"{path} {digest((root / path).read_bytes())}\n" for path in sorted(files)).encode())


def _target(mode):
    # Auto discovery remains checkout-local. Loading from another build
    # directory requires the caller to explicitly select the Rust reader.
    target = os.environ.get("CARGO_TARGET_DIR") if mode == "rust" else None
    return ROOT / target if target else ROOT / "engine/target"


def _build_hint(mode):
    # Cargo honors an alternate target even when automatic discovery ignores it.
    command = "cargo build --locked --offline --release --manifest-path engine/Cargo.toml -p itl-bridge"
    if _target(mode) == ROOT / "engine/target":
        command += " --target-dir engine/target"
    return f"from the prepared checkout root run {command}"


@cache
def library():
    if PORTABLE:
        return None
    mode = os.environ.get("ITL_ENGINE", "auto")
    if mode == "python":
        return None
    if mode not in ("auto", "rust"):
        raise ValueError("ITL_ENGINE must be auto, rust or python")
    name = "libitl_bridge.dylib" if sys.platform == "darwin" else "libitl_bridge.so"
    root = ROOT / "engine"
    path = _target(mode) / "release" / name
    if mode == "auto" and not path.exists():
        return None
    if not path.is_file():
        raise ValueError(f"missing engine, {_build_hint(mode)}")
    import ctypes as c

    lib = c.CDLL(str(path))
    lib.itl_sources_v1.restype = c.c_char_p
    if lib.itl_sources_v1().decode() != _sources(root / "bridge"):
        raise ValueError(f"stale engine, {_build_hint(mode)}")
    lib.itl_prepare_v1.argtypes = [c.c_void_p, c.c_size_t]
    lib.itl_prepare_v1.restype = c.c_uint64
    lib.itl_drop_v1.argtypes = [c.c_uint64]
    lib.itl_drop_v1.restype = None
    lib.emit = c.CFUNCTYPE(None, c.c_void_p, c.c_size_t)
    lib.itl_query_v1.argtypes = [c.c_uint64, c.c_void_p, c.c_size_t, lib.emit]
    lib.itl_query_v1.restype = c.c_bool
    lib.itl_header_v1.argtypes = [c.c_void_p, c.c_size_t, lib.emit]
    lib.itl_header_v1.restype = c.c_bool
    lib.itl_read_v1.argtypes = [c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t, lib.emit]
    lib.itl_read_v1.restype = c.c_bool
    return lib


def read(raw, op, *, binary=False):
    """Borrow original bytes separately from the small trusted operation."""
    import ctypes as c

    if type(raw) is not bytes:
        raise ValueError("expected immutable engine input bytes")
    lib = library()
    request = encode(op)
    response = []
    emit = lib.emit(lambda data, size: response.append(c.string_at(data, size)))
    if not lib.itl_read_v1(raw, len(raw), request, len(request), emit) or not response:
        if response and isinstance(op, dict) and "Series" in op:
            raise ValueError(response[0].decode())
        raise ValueError("invalid engine projection")
    return response[0] if binary else json.loads(response[0])


def header(raw):
    """Read only the envelope. A caller must still verify the resulting document."""
    if type(raw) is not bytes:
        raise ValueError("expected immutable header bytes")
    if lib := library():
        import ctypes as c
        response = []
        emit = lib.emit(lambda data, size: response.append(c.string_at(data, size)))
        if lib.itl_header_v1(raw, len(raw), emit) and response:
            return json.loads(response[0])
        # V1 permits headers with escaped values outside the borrowed subset.
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise ValueError("expected an object in a review reference")
    return {key: document.get(key) for key in ("schema", "revision")}


def query(op, handle=0, *, binary=False):
    import ctypes as c

    lib = library()
    request = encode(op)
    response = []
    emit = lib.emit(lambda data, size: response.append(c.string_at(data, size)))
    if not lib.itl_query_v1(handle, request, len(request), emit) or not response:
        raise ValueError("engine rejected " + (op if isinstance(op, str) else next(iter(op))))
    return response[0] if binary else json.loads(response[0])


class Prepared:
    """A local table or single-use capture. Keep it alive across each synchronous call."""

    def __init__(self, data):
        lib = library()
        raw = encode(data)
        self._handle = lib.itl_prepare_v1(raw, len(raw))
        if not self._handle:
            raise ValueError("invalid or cyclic engine input for " + next(iter(data)))
        finalize(self, lib.itl_drop_v1, self._handle)

    def read(self, raw, kind, operation):
        return read(raw, {kind: [self._handle, operation]})

    def query(self, operation, *, binary=False):
        return query(operation, self._handle, binary=binary)


class Budget(Prepared):
    def select(self, guards):
        return self.query({"Select": guards})


# Keep the worst-case pair response at or below the bridge's 32 MiB limit.
PAIR_LIMIT = 4 * 1024 * 1024


class Projection(Prepared):
    """A retained set of primary and context inputs on one immutable graph."""

    def __init__(self, graph, outputs, changes, missing):
        super().__init__({"Projection": (graph._handle, outputs, changes, missing)})
        self.width = max(1, PAIR_LIMIT // max(1, len(outputs)))

    def consumers(self, selected):
        for start in range(0, len(selected), self.width):
            raw = self.query({"Causes": selected[start:start + self.width]}, binary=True)
            for i, n in struct.iter_unpack("<II", raw):
                yield selected[start + i], n

    def trial(self, changes, missing):
        return self.query({"Project": (changes, missing)})


class Graph(Prepared):
    def __init__(self, rows):
        super().__init__({"Graph": rows})
        self.order = self._query("Order")

    def _query(self, op, *, binary=False):
        return self.query({"Graph": op}, binary=binary)

    def impact(self, outputs, changes, missing):
        return self._query({"Impact": (outputs, changes, missing)})

    def impacts(self, policies, binding, outputs, changes, missing, edits):
        # One byte per observation per trial. Keep a peer alive throughout
        # each call and bound the temporary table even on large histories.
        width = min(4096, max(1, (32 << 20) // max(1, len(outputs))))
        for i in range(0, len(edits), width):
            yield from self._query({"Impacts": (policies._handle, binding, outputs, changes, missing, edits[i:i+width])})

    def propagate(self, first, second):
        raw = self._query({"Propagate": [first, second]}, binary=True)
        return struct.unpack(f"<{len(self.order)}H", raw)

    def explain(self, changes, marked):
        raw = self._query({"Explain": [changes, marked]}, binary=True)
        absent = (1 << 32) - 1
        for i, (source, via, first) in enumerate(struct.iter_unpack("<III", raw)):
            if source != absent:
                yield i, source, via, None if first == absent else first

    def required(self, roots):
        return self._query({"Required": roots})

    def _pairs(self, op, inputs, outputs):
        if len(inputs) * len(outputs) <= PAIR_LIMIT:
            raw = self._query({op: [inputs, outputs]}, binary=True)
            yield from struct.iter_unpack("<II", raw)
            return
        # Consumers return vertex IDs. A sweep returns positions in its
        # proposal batch, which must be rebased if we split that dimension.
        for i in range(0, len(inputs), PAIR_LIMIT):
            part = inputs[i:i + PAIR_LIMIT]
            width = PAIR_LIMIT // len(part)
            for j in range(0, len(outputs), width):
                for a, b in self._pairs(op, part, outputs[j:j + width]):
                    yield (a + i if op == "Sweep" else a), b + j

    def consumers(self, selected, outputs):
        return self._pairs("Consumers", selected, outputs)

    def sweep(self, changes, outputs):
        return self._pairs("Sweep", changes, outputs)

    def routes(self, sources, targets):
        # A longest route can visit every vertex once.
        width = max(1, PAIR_LIMIT // max(1, len(self.order)))
        for i in range(0, len(targets), width):
            yield from self._query({"Routes": [sources, targets[i:i + width]]})


class Series(Prepared):
    """One encoder. A failed handoff cannot silently skip a member on retry."""

    def __init__(self):
        super().__init__("Series")

    def resume(self, raw, pin):
        return read(raw, {"Series": {"Resume": [self._handle, pin]}})

    def write(self, raw, count, append):
        return read(raw, {"Series": {"Write": [self._handle, count, append]}}, binary=True)
