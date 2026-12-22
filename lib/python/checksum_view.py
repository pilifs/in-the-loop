"""Live `java.util.zip.Checksum` view adapter check over the XXH32 stripe stream receiver relation.

Reuses `stream_machine`, `stripe_relation`, and `warm_premise` without modifying the sealed experiment
files. Checks wrapper class and live backing-receiver identity (`asChecksum()`), exact 28-bit versus
32-bit `getValue()` masking, non-mutating reads, single-byte (`update(int)`) and slice
(`update(byte[], int, int)`) updates, live stream/view interleaving, bidirectional resets, seed-zero
vectors, four negative bytecode controls, and the five-archive compatibility-matrix join.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
FOLLOW_UPS = ROOT / "verification/experiments/proof-follow-ups"
if str(FOLLOW_UPS) not in sys.path:
    sys.path.insert(0, str(FOLLOW_UPS))

from stream_machine import Arr, Deployment, J, Machine, Obj, Refuse, Sym  # noqa: E402
from stripe_relation import Lz4Stream, P5, Shapes, State, check_scalar, same  # noqa: E402
import warm_premise  # noqa: E402

STREAM_ABSTRACT = "net/jpountz/xxhash/StreamingXXHash32"
STREAM_SAFE = Lz4Stream.cls
FACTORY_CLASS = warm_premise.FACTORY
CHECKSUM_IFACE = "java/util/zip/Checksum"
WRAPPER = STREAM_ABSTRACT + "$1"
VIEW_ENTRY = f"{STREAM_ABSTRACT}#asChecksum()L{CHECKSUM_IFACE};"
VIEW_MEMBER = f"{VIEW_ENTRY} -> {WRAPPER}#getValue()J, update(I)V, update([BII)V, reset()V"
MASK28_CONST = 0x0FFFFFFF
MASK32_CONST = 0xFFFFFFFF

MASK_PROPOSITIONS = {
    "mask28": [
        "StripeStream.total_digest",
        "StripeWords.total_read",
        "ChecksumView.low_sext32",
        "ChecksumView.mask28_widening",
        "ChecksumView.view28_digest",
        "ChecksumView.high_nibble_preserved_iff",
        "ChecksumView.update_int_low_byte",
        "ChecksumView.view_reset_digest",
        "ChecksumView.vector_seed0_byte00",
        "ChecksumView.vector_seed0_byte07",
    ],
    "mask32": [
        "StripeStream.total_digest",
        "StripeWords.total_read",
        "StripeWords.unsigned_widening",
        "ChecksumView.low_sext32",
        "ChecksumView.view32_widening",
        "ChecksumView.view32_digest",
        "ChecksumView.high_nibble_preserved_iff",
        "ChecksumView.update_int_low_byte",
        "ChecksumView.view_reset_digest",
        "ChecksumView.vector_seed0_byte00",
        "ChecksumView.vector_seed0_byte07",
    ],
}


def sha256_file(path: Path) -> str:
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _u32(val: int) -> int:
    return val & 0xFFFFFFFF


def _u64(val: int) -> int:
    return val & 0xFFFFFFFFFFFFFFFF


def _live_wrapper(machine: Machine, stream: Obj) -> Obj:
    wrapper = machine.call(stream.cls, "asChecksum", "()Ljava/util/zip/Checksum;", [stream])
    if not isinstance(wrapper, Obj) or wrapper.cls != WRAPPER:
        raise Refuse(f"asChecksum did not return {WRAPPER}")
    if wrapper.fields.get("this$0") is not stream:
        raise Refuse("detached copy: wrapper is not backed by the live stream")
    if set(wrapper.fields) != {"this$0"}:
        raise Refuse("stale wrapper state: unexpected wrapper fields")
    return wrapper


def _bind_wrapper(machine: Machine, receiver: Lz4Stream):
    """Execute `asChecksum()` on a symbolic receiver and verify live backing-reference identity."""
    stream, before = receiver.symbolic(5, None)
    buffer = stream.fields[receiver.buffer]
    cells = list(buffer.cells)
    entry = machine.deployment.method(stream.cls, "asChecksum", "()Ljava/util/zip/Checksum;")
    if entry.owner.name != STREAM_ABSTRACT:
        raise Refuse(f"{stream.cls} overrides the registered asChecksum member")
    wrapper = _live_wrapper(machine, stream)
    if not machine.deployment.subtype(wrapper.cls, CHECKSUM_IFACE):
        raise Refuse(f"wrapper {wrapper.cls} does not implement {CHECKSUM_IFACE}")
    receiver.compare(stream, before, buffer, {}, "asChecksum")
    if not all(a is b for a, b in zip(buffer.cells, cells)):
        raise Refuse("asChecksum mutated the receiver buffer")

    wrapper_cf = machine.deployment.find(wrapper.cls)
    flags, desc, _ = wrapper_cf.fields["this$0"]
    if flags & 0x18 != 0x10 or desc != f"L{STREAM_ABSTRACT};":
        raise Refuse("wrapper needs a final instance field this$0 of the stream type")
    return {
        "wrapperClass": wrapper.cls,
        "wrapperSha256": wrapper_cf.sha256,
        "wrapperOrigin": wrapper_cf.origin,
        "backingField": "this$0",
        "receiverClass": receiver.cls,
        "receiverSha256": machine.deployment.find(receiver.cls).sha256,
    }


def _check_view_reads(machine: Machine, receiver: Lz4Stream, wrapper_info: dict) -> tuple[str, int]:
    """Check `view.getValue()J` across all 16 tail lengths and both total-length branches."""
    w, s = machine.words, receiver.s
    wrapper_cls = wrapper_info["wrapperClass"]
    backing = wrapper_info["backingField"]
    observed_mask = None
    checks = 0
    for live in range(16):
        for case in receiver.reads:
            stream, before = receiver.symbolic(live, case["folded"], case.get("tag", ""))
            buffer = stream.fields[receiver.buffer]
            cells = list(buffer.cells)
            wrapper = _live_wrapper(machine, stream)
            reads = []
            for _ in range(2):
                reads.append(machine.call(wrapper_cls, "getValue", "()J", [wrapper]))
                # Check after each call. A second read could restore a mutated first snapshot.
                receiver.compare(stream, before, buffer, {}, f"view.getValue(live {live}, {case['name']})")
                if not all(a is b for a, b in zip(buffer.cells, cells)):
                    raise Refuse(f"view.getValue(live {live}, {case['name']}) mutated stream buffer")
                if wrapper.fields != {backing: stream}:
                    raise Refuse(f"view.getValue(live {live}, {case['name']}) mutated wrapper fields")
            got1, got2 = reads
            if not isinstance(got1, J) or not isinstance(got2, J) or not same(got1.v, got2.v):
                raise Refuse(f"view.getValue(live {live}, {case['name']}) did not return repeatable long")

            h = s.finish(receiver.start(before, case), receiver.count(before.total), before.tail)
            want32 = w.ext("zext", h, 64) if isinstance(h, Sym) else (h & MASK32_CONST)
            sext64 = w.ext("sext", h, 64) if isinstance(h, Sym) else h
            want28 = w.op("bvand", 64, sext64, MASK28_CONST)

            if same(got1.v, want32):
                kind = "mask32"
            elif same(got1.v, want28):
                kind = "mask28"
            elif same(got1.v, sext64):
                raise Refuse(
                    f"signed 32->64 widening without unsigned mask at view.getValue(live {live}, {case['name']})"
                )
            else:
                raise Refuse(
                    f"view.getValue(live {live}, {case['name']}): term {w.text(got1.v)} matches neither "
                    f"32-bit unsigned widening nor 28-bit masking"
                )
            if observed_mask is None:
                observed_mask = kind
            elif observed_mask != kind:
                raise Refuse(f"inconsistent view mask across branches: {observed_mask} vs {kind}")

            checks += 1
    assert observed_mask is not None
    return observed_mask, checks


def _expected_view_term(words, h, mask_kind: str):
    if mask_kind == "mask32":
        return words.ext("zext", h, 64) if isinstance(h, Sym) else (h & MASK32_CONST)
    sext64 = words.ext("sext", h, 64) if isinstance(h, Sym) else h
    return words.op("bvand", 64, sext64, MASK28_CONST)


def _check_view_updates_and_resets(machine: Machine, receiver: Lz4Stream, wrapper_info: dict, mask_kind: str,
                                   longest: int) -> dict:
    w, s = machine.words, receiver.s
    wrapper_cls = wrapper_info["wrapperClass"]
    backing = wrapper_info["backingField"]
    counts = {
        "singleByteUpdates": 0,
        "sliceUpdates": 0,
        "interleavedHistories": 0,
        "viewResets": 0,
        "streamResets": 0,
    }

    # 1. Single-byte view.update(int) with full 32-bit symbolic argument (high 24 bits arbitrary).
    for live in range(16):
        stream, before = receiver.symbolic(live, None)
        buffer = stream.fields[receiver.buffer]
        wrapper = _live_wrapper(machine, stream)
        arg32 = w.var(f"viewArg_{live}", 32)
        low_byte = w.low(arg32, 8)
        machine.call(wrapper_cls, "update", "(I)V", [wrapper, arg32])
        want = before.update(s, [low_byte], receiver.added(before.total, 1))
        receiver.compare(stream, want, buffer, {}, f"view.update(int)(live {live})")
        if list(wrapper.fields) != [backing] or wrapper.fields[backing] is not stream:
            raise Refuse(f"stale wrapper state after view.update(int)(live {live})")
        counts["singleByteUpdates"] += 1

    # 2. Slice view.update(byte[], int, int) across live 0..15, length 0..longest, offset 0..1.
    for live in range(16):
        for length in range(longest + 1):
            for offset in (0, 1):
                stream, before = receiver.symbolic(live, None)
                buffer = stream.fields[receiver.buffer]
                wrapper = _live_wrapper(machine, stream)
                cells = (
                    [w.var(f"vpad{i}", 8) for i in range(offset)]
                    + [w.var(f"vx{i}", 8) for i in range(length)]
                    + [w.var("vpadEnd", 8)]
                )
                data = Arr("B", list(cells))
                machine.call(wrapper_cls, "update", "([BII)V", [wrapper, data, offset, length])
                want = before.update(s, cells[offset:offset + length], receiver.added(before.total, length))
                receiver.compare(
                    stream, want, buffer, {}, f"view.update([BII)(live {live}, length {length}, offset {offset})"
                )
                if not all(a is b for a, b in zip(data.cells, cells)) or len(data.cells) != len(cells):
                    raise Refuse("view.update([BII) mutated caller input array")
                if list(wrapper.fields) != [backing] or wrapper.fields[backing] is not stream:
                    raise Refuse("stale wrapper state after view.update([BII)")
                counts["sliceUpdates"] += 1

    # 3. Interleaved stream.update -> view.update(int) -> stream.update -> view.getValue across live 0..15.
    for live in range(16):
        stream, before = receiver.symbolic(live, None, "short")
        # Concrete total == live on a short prefix so total < 16 vs >= 16 is exact after 18 added bytes.
        stream.fields["totalLen"] = J(live)
        before = State(before.seed, before.lanes, None, J(live), before.tail)
        buffer = stream.fields[receiver.buffer]
        wrapper = _live_wrapper(machine, stream)

        chunk_a = [w.var(f"ia{i}", 8) for i in range(7)]
        arg32 = w.var(f"imid_{live}", 32)
        chunk_b = [w.var(f"ib{i}", 8) for i in range(10)]

        machine.call(receiver.cls, "update", "([BII)V", [stream, Arr("B", list(chunk_a)), 0, len(chunk_a)])
        machine.call(wrapper_cls, "update", "(I)V", [wrapper, arg32])
        machine.call(receiver.cls, "update", "([BII)V", [stream, Arr("B", list(chunk_b)), 0, len(chunk_b)])

        expected_state = (
            before
            .update(s, chunk_a, J(live + 7))
            .update(s, [w.low(arg32, 8)], J(live + 8))
            .update(s, chunk_b, J(live + 18))
        )
        receiver.compare(stream, expected_state, buffer, {}, f"interleaved(live {live})")
        got = machine.call(wrapper_cls, "getValue", "()J", [wrapper])
        # live + 18 >= 16, so totalValue uses converge(lanes).
        h = s.finish(s.converge(expected_state.lanes), live + 18, expected_state.tail)
        want_view = _expected_view_term(w, h, mask_kind)
        if not isinstance(got, J) or not same(got.v, want_view):
            raise Refuse(f"interleaved(live {live}): view read {w.text(got.v)} disagreed with backing stream")
        counts["interleavedHistories"] += 1

    # 4. Bidirectional resets: view.reset() -> stream AND stream.reset() -> view (after view.update).
    for live in range(16):
        # Direction A: view.reset() resets the backing stream.
        stream, before = receiver.symbolic(live, None)
        buffer = stream.fields[receiver.buffer]
        wrapper = _live_wrapper(machine, stream)
        machine.call(wrapper_cls, "reset", "()V", [wrapper])
        reset_state = State(before.seed, s.seeded(before.seed), False, J(0), [])
        try:
            receiver.compare(stream, reset_state, buffer, {}, f"view.reset(live {live})")
        except Refuse as exc:
            raise Refuse(f"wrong reset receiver at view.reset(live {live}): {exc}") from exc
        got_after_view_reset = machine.call(wrapper_cls, "getValue", "()J", [wrapper])
        empty_h = s.avalanche(w.low(w.ext("sext", s.o("add", before.seed, P5), 64), 32))
        if not isinstance(got_after_view_reset, J) or not same(
            got_after_view_reset.v, _expected_view_term(w, empty_h, mask_kind)
        ):
            raise Refuse(f"view.getValue after view.reset(live {live}) disagreed with empty digest")
        counts["viewResets"] += 1

        # Direction B: view.update(int) followed by direct stream.reset() is immediately observed by view.getValue().
        stream2, before2 = receiver.symbolic(live, None)
        buffer2 = stream2.fields[receiver.buffer]
        wrapper2 = _live_wrapper(machine, stream2)
        machine.call(wrapper_cls, "update", "(I)V", [wrapper2, w.var(f"dirty_{live}", 32)])
        machine.call(receiver.cls, "reset", "()V", [stream2])
        reset_state2 = State(before2.seed, s.seeded(before2.seed), False, J(0), [])
        receiver.compare(stream2, reset_state2, buffer2, {}, f"stream.reset(live {live})")
        got_after_stream_reset = machine.call(wrapper_cls, "getValue", "()J", [wrapper2])
        empty_h2 = s.avalanche(w.low(w.ext("sext", s.o("add", before2.seed, P5), 64), 32))
        if not isinstance(got_after_stream_reset, J) or not same(
            got_after_stream_reset.v, _expected_view_term(w, empty_h2, mask_kind)
        ):
            raise Refuse(
                f"stale wrapper bytes: view.getValue after direct stream.reset(live {live}) disagreed with empty digest"
            )
        counts["streamResets"] += 1

    return counts


def _check_concrete_vectors(machine: Machine, receiver: Lz4Stream, wrapper_info: dict, mask_kind: str) -> dict:
    """Execute concrete seed=0 vectors [], [0x00] (including high-bits 0x12345600), and [0x07]."""
    wrapper_cls = wrapper_info["wrapperClass"]

    def run_vector(payload_bytes: list[int], use_int_arg: int | None = None) -> tuple[str, str]:
        stream = receiver.construct(0)
        wrapper = _live_wrapper(machine, stream)
        if use_int_arg is not None:
            machine.call(wrapper_cls, "update", "(I)V", [wrapper, use_int_arg])
        elif payload_bytes:
            arr = Arr("B", [((b & 0xFF) - 256 if (b & 0x80) else (b & 0xFF)) for b in payload_bytes])
            machine.call(wrapper_cls, "update", "([BII)V", [wrapper, arr, 0, len(payload_bytes)])
        s_val = _u32(machine.call(receiver.cls, "getValue", "()I", [stream]))
        v_raw = machine.call(wrapper_cls, "getValue", "()J", [wrapper])
        assert isinstance(v_raw, J) and isinstance(v_raw.v, int)
        v_val = _u64(v_raw.v)
        return f"{s_val:08x}", f"{v_val:08x}"

    empty_s, empty_v = run_vector([])
    b00_int_s, b00_int_v = run_vector([0x00], use_int_arg=0x00)
    b00_hi_s, b00_hi_v = run_vector([0x00], use_int_arg=0x12345600)
    b00_arr_s, b00_arr_v = run_vector([0x00])
    b07_int_s, b07_int_v = run_vector([0x07], use_int_arg=0x07)

    expected_b00_view = "0f65b03e" if mask_kind == "mask28" else "cf65b03e"
    if (
        (empty_s, empty_v) != ("02cc5d05", "02cc5d05")
        or (b00_int_s, b00_int_v) != ("cf65b03e", expected_b00_view)
        or (b00_hi_s, b00_hi_v) != ("cf65b03e", expected_b00_view)
        or (b00_arr_s, b00_arr_v) != ("cf65b03e", expected_b00_view)
        or (b07_int_s, b07_int_v) != ("002e0d32", "002e0d32")
    ):
        raise Refuse(
            f"concrete vector mismatch under {mask_kind}: empty={(empty_s, empty_v)}, "
            f"byte00={(b00_int_s, b00_int_v)}, byte07={(b07_int_s, b07_int_v)}"
        )
    return {
        "empty": {"stream": empty_s, "view": empty_v},
        "byte00": {"stream": b00_int_s, "view": b00_int_v, "highBitsIgnored": b00_hi_v == b00_int_v},
        "byte07": {"stream": b07_int_s, "view": b07_int_v},
    }


def _requalify_warm_factory(deployment: Deployment) -> dict:
    """Requalify `XXHashFactory.safeInstance()` and `newStreamingHash32(seed)` on this archive."""
    derived, warm_machines = warm_premise.derive(deployment)
    if not warm_machines or [p["outcome"] for p in derived["paths"]] != ["returns"]:
        raise Refuse(f"XXHashFactory.safeInstance() did not qualify cleanly: {derived['paths']}")
    warm = warm_machines[0].clone()
    singleton = warm.statics.get((FACTORY_CLASS, "JAVA_SAFE_INSTANCE"))
    if not isinstance(singleton, Obj) or singleton.cls != FACTORY_CLASS:
        raise Refuse("warm premise lacks JAVA_SAFE_INSTANCE singleton")
    seed = warm.words.var("factorySeed", 32)
    allocated = warm.call(FACTORY_CLASS, "newStreamingHash32", "(I)Lnet/jpountz/xxhash/StreamingXXHash32;",
                          [singleton, seed])
    if not isinstance(allocated, Obj) or allocated.cls != STREAM_SAFE:
        raise Refuse(f"safeInstance().newStreamingHash32 returned unexpected receiver {allocated!r}")
    rx = Lz4Stream(warm)
    rx.compare(
        allocated,
        State(seed, rx.s.seeded(seed), False, J(0), []),
        allocated.fields[rx.buffer],
        {},
        "safeInstance().newStreamingHash32(seed)",
    )
    return {
        "status": "qualified",
        "entry": derived["entry"],
        "paths": derived["paths"],
        "environment": derived["environment"],
        "lookups": derived["lookups"],
        "singletonClass": derived["states"][0]["singleton"]["class"],
        "allocatedReceiverClass": allocated.cls,
    }


def check_archive(jar_path: Path, jdk_home: Path, expected_mask: str | None = None, longest: int = 33,
                  caller_dir: Path | None = None) -> dict:
    """Run the complete initialization, receiver-relation, and live checksum-view check on one archive."""
    jar_path = Path(jar_path)
    jdk_home = Path(jdk_home)
    paths = [caller_dir, jar_path] if caller_dir is not None else [jar_path]
    premise = _requalify_warm_factory(Deployment([jar_path], jdk_home))

    deployment = Deployment(paths, jdk_home)
    machine = Machine(deployment)
    receiver = Lz4Stream(machine)
    relation_counts = receiver.relation(longest=longest)
    if caller_dir is not None and deployment.has("streams/Scalar32"):
        relation_counts["scalar"] = check_scalar(machine, longest=longest)

    wrapper_info = _bind_wrapper(machine, receiver)
    mask_kind, read_checks = _check_view_reads(machine, receiver, wrapper_info)
    if expected_mask is not None and mask_kind != expected_mask:
        raise Refuse(f"{jar_path.name}: expected {expected_mask}, observed {mask_kind}")
    delegation_counts = _check_view_updates_and_resets(machine, receiver, wrapper_info, mask_kind, longest=longest)
    vectors = _check_concrete_vectors(machine, receiver, wrapper_info, mask_kind)

    classes = {
        name: {"sha256": cls.sha256, "origin": cls.origin}
        for name, cls in sorted(deployment.loaded.items())
        if cls.origin != "jdk:java.base"
    }
    return {
        "jarName": jar_path.name,
        "jarSha256": sha256_file(jar_path),
        "maskKind": mask_kind,
        "maskConstantHex": "0x0fffffffL" if mask_kind == "mask28" else "0xffffffffL",
        "highNibblePreserved": mask_kind == "mask32",
        "warmPremise": premise,
        "wrapper": wrapper_info,
        "receiverRelation": relation_counts,
        "viewChecks": {"reads": read_checks, **delegation_counts},
        "vectors": vectors,
        "classes": classes,
        "methods": dict(sorted(machine.methods.items())),
        "visitedInstructions": len(machine.sites),
        "executedInstructions": machine.steps,
        "trustedOperations": dict(sorted(machine.calls.items())),
        "rewrites": sorted(machine.words.applied),
        "propositions": MASK_PROPOSITIONS[mask_kind],
    }


# ---------------------------------------------------------------------------------------------------------
# Minimal JVM classfile builder for the four negative bytecode controls
# ---------------------------------------------------------------------------------------------------------


class _Pool:
    def __init__(self):
        self.items: list[bytes] = []
        self.index: dict[tuple, int] = {}
        self.next_slot = 1

    def _add(self, key: tuple, raw: bytes, slots: int = 1) -> int:
        if key in self.index:
            return self.index[key]
        idx = self.next_slot
        self.index[key] = idx
        self.items.append(raw)
        self.next_slot += slots
        return idx

    def utf8(self, text: str) -> int:
        enc = text.encode("utf-8")
        return self._add(("utf8", text), struct.pack(">BH", 1, len(enc)) + enc)

    def cls(self, internal: str) -> int:
        return self._add(("cls", internal), struct.pack(">BH", 7, self.utf8(internal)))

    def long_val(self, val: int) -> int:
        return self._add(("long", val), struct.pack(">Bq", 5, val), slots=2)

    def nat(self, name: str, desc: str) -> int:
        return self._add(("nat", name, desc), struct.pack(">BHH", 12, self.utf8(name), self.utf8(desc)))

    def fieldref(self, owner: str, name: str, desc: str) -> int:
        return self._add(("field", owner, name, desc), struct.pack(">BHH", 9, self.cls(owner), self.nat(name, desc)))

    def methodref(self, owner: str, name: str, desc: str) -> int:
        return self._add(("method", owner, name, desc), struct.pack(">BHH", 10, self.cls(owner), self.nat(name, desc)))


def _build_mutant_wrapper_class(kind: str) -> bytes:
    """Assemble a valid Java 5 `net/jpountz/xxhash/StreamingXXHash32$1.class` for one negative control."""
    cp = _Pool()
    this_cls = cp.cls("net/jpountz/xxhash/StreamingXXHash32$1")
    super_cls = cp.cls("java/lang/Object")
    iface_cls = cp.cls(CHECKSUM_IFACE)
    code_utf = cp.utf8("Code")

    f_this0 = cp.fieldref("net/jpountz/xxhash/StreamingXXHash32$1", "this$0", f"L{STREAM_ABSTRACT};")
    f_stale = cp.fieldref("net/jpountz/xxhash/StreamingXXHash32$1", "stale", "I")
    m_obj_init = cp.methodref("java/lang/Object", "<init>", "()V")
    m_safe_cls = cp.cls(STREAM_SAFE)
    m_safe_init = cp.methodref(STREAM_SAFE, "<init>", "(I)V")
    m_get_val = cp.methodref(STREAM_ABSTRACT, "getValue", "()I")
    m_update_arr = cp.methodref(STREAM_ABSTRACT, "update", "([BII)V")
    m_reset = cp.methodref(STREAM_ABSTRACT, "reset", "()V")
    c_mask32 = cp.long_val(MASK32_CONST)

    fields = [(0x1010, cp.utf8("this$0"), cp.utf8(f"L{STREAM_ABSTRACT};"))]
    if kind == "stale-wrapper-bytes":
        fields.append((0x0002, cp.utf8("stale"), cp.utf8("I")))

    # <init>(Lnet/jpountz/xxhash/StreamingXXHash32;)V
    if kind == "detached-copy":
        # Store a fresh StreamingXXHash32JavaSafe(0) instead of caller's live receiver.
        init_code = (
            b"\x2a"  # aload_0
            + b"\xbb" + struct.pack(">H", m_safe_cls)  # new StreamingXXHash32JavaSafe
            + b"\x59"  # dup
            + b"\x03"  # iconst_0
            + b"\xb7" + struct.pack(">H", m_safe_init)  # invokespecial <init>(I)V
            + b"\xb5" + struct.pack(">H", f_this0)  # putfield this$0
            + b"\x2a"  # aload_0
            + b"\xb7" + struct.pack(">H", m_obj_init)  # invokespecial Object.<init>()V
            + b"\xb1"  # return
        )
    else:
        init_code = (
            b"\x2a\x2b\xb5" + struct.pack(">H", f_this0)
            + b"\x2a\xb7" + struct.pack(">H", m_obj_init)
            + b"\xb1"
        )

    # getValue()J
    if kind == "signed-widening":
        get_code = (
            b"\x2a\xb4" + struct.pack(">H", f_this0)
            + b"\xb6" + struct.pack(">H", m_get_val)
            + b"\x85"  # i2l without mask!
            + b"\xad"  # lreturn
        )
    elif kind == "stale-wrapper-bytes":
        get_code = (
            b"\x2a\xb4" + struct.pack(">H", f_this0)
            + b"\xb6" + struct.pack(">H", m_get_val)
            + b"\x2a\xb4" + struct.pack(">H", f_stale)
            + b"\x82"  # ixor
            + b"\x85"  # i2l
            + b"\x14" + struct.pack(">H", c_mask32)
            + b"\x7f"  # land
            + b"\xad"
        )
    else:
        get_code = (
            b"\x2a\xb4" + struct.pack(">H", f_this0)
            + b"\xb6" + struct.pack(">H", m_get_val)
            + b"\x85"
            + b"\x14" + struct.pack(">H", c_mask32)
            + b"\x7f"
            + b"\xad"
        )

    # update(I)V
    upd_int_prefix = (
        b"\x2a\xb4" + struct.pack(">H", f_this0)
        + b"\x04\xbc\x08"  # iconst_1; newarray byte
        + b"\x59\x03\x1b\x91\x54"  # dup; iconst_0; iload_1; i2b; bastore
        + b"\x03\x04"  # iconst_0; iconst_1
        + b"\xb6" + struct.pack(">H", m_update_arr)
    )
    if kind == "stale-wrapper-bytes":
        upd_int_code = upd_int_prefix + b"\x2a\x04\xb5" + struct.pack(">H", f_stale) + b"\xb1"
    else:
        upd_int_code = upd_int_prefix + b"\xb1"

    # update([BII)V
    upd_arr_code = (
        b"\x2a\xb4" + struct.pack(">H", f_this0)
        + b"\x2b\x1c\x1d"  # aload_1; iload_2; iload_3
        + b"\xb6" + struct.pack(">H", m_update_arr)
        + b"\xb1"
    )

    # reset()V
    if kind == "wrong-reset-receiver":
        reset_code = (
            b"\xbb" + struct.pack(">H", m_safe_cls)
            + b"\x59\x03"
            + b"\xb7" + struct.pack(">H", m_safe_init)
            + b"\xb6" + struct.pack(">H", m_reset)
            + b"\xb1"
        )
    elif kind == "stale-wrapper-bytes":
        reset_code = (
            b"\x2a\xb4" + struct.pack(">H", f_this0)
            + b"\xb6" + struct.pack(">H", m_reset)
            + b"\x2a\x03\xb5" + struct.pack(">H", f_stale)
            + b"\xb1"
        )
    else:
        reset_code = (
            b"\x2a\xb4" + struct.pack(">H", f_this0)
            + b"\xb6" + struct.pack(">H", m_reset)
            + b"\xb1"
        )

    methods_spec = [
        (0x0000, "<init>", f"(L{STREAM_ABSTRACT};)V", 5, 2, init_code),
        (0x0001, "getValue", "()J", 6, 1, get_code),
        (0x0001, "update", "(I)V", 6, 2, upd_int_code),
        (0x0001, "update", "([BII)V", 5, 4, upd_arr_code),
        (0x0001, "reset", "()V", 4, 1, reset_code),
    ]
    encoded_methods = []
    for m_flags, m_name, m_desc, max_stack, max_locals, code_bytes in methods_spec:
        n_idx, d_idx = cp.utf8(m_name), cp.utf8(m_desc)
        code_attr = struct.pack(">HHI", max_stack, max_locals, len(code_bytes)) + code_bytes + struct.pack(">HH", 0, 0)
        attr = struct.pack(">HI", code_utf, len(code_attr)) + code_attr
        encoded_methods.append(struct.pack(">HHHH", m_flags, n_idx, d_idx, 1) + attr)

    encoded_fields = [struct.pack(">HHHH", fl, fn, fd, 0) for fl, fn, fd in fields]

    header = b"\xca\xfe\xba\xbe" + struct.pack(">HHH", 0, 49, cp.next_slot) + b"".join(cp.items)
    body = (
        struct.pack(">HHHH", 0x0030, this_cls, super_cls, 1)
        + struct.pack(">H", iface_cls)
        + struct.pack(">H", len(encoded_fields))
        + b"".join(encoded_fields)
        + struct.pack(">H", len(encoded_methods))
        + b"".join(encoded_methods)
        + struct.pack(">H", 0)
    )
    return header + body


NEGATIVE_CONTROLS = {
    "stale-wrapper-bytes": "stale wrapper",
    "signed-widening": "signed 32->64 widening",
    "detached-copy": "detached copy",
    "wrong-reset-receiver": "wrong reset receiver",
}


def run_negative_controls(jar_path: Path, jdk_home: Path) -> dict:
    """Mutate `StreamingXXHash32$1.class` in four ways and verify `check_archive` rejects each one."""
    jar_path = Path(jar_path)
    jdk_home = Path(jdk_home)
    results = {}
    with tempfile.TemporaryDirectory(prefix="checksum-view-controls-") as tmp:
        work = Path(tmp)
        for kind, expected_phrase in NEGATIVE_CONTROLS.items():
            mutant_bytes = _build_mutant_wrapper_class(kind)
            mutant_jar = work / f"{kind}.jar"
            with zipfile.ZipFile(jar_path, "r") as src, zipfile.ZipFile(mutant_jar, "w", zipfile.ZIP_DEFLATED) as dst:
                replaced = False
                for item in src.infolist():
                    if item.filename == "net/jpountz/xxhash/StreamingXXHash32$1.class":
                        dst.writestr(item, mutant_bytes)
                        replaced = True
                    else:
                        dst.writestr(item, src.read(item.filename))
                if not replaced:
                    raise Refuse(f"{jar_path.name} has no StreamingXXHash32$1.class to mutate")
            try:
                check_archive(mutant_jar, jdk_home, longest=4)
            except Refuse as stop:
                reason = str(stop)
                rejected = expected_phrase in reason
                if not rejected:
                    raise Refuse(
                        f"negative control {kind} failed for unexpected reason {reason!r} "
                        f"(expected {expected_phrase!r})"
                    ) from stop
                results[kind] = {
                    "rejected": True,
                    "mutantClassSha256": hashlib.sha256(mutant_bytes).hexdigest(),
                    "reason": reason,
                }
                continue
            raise Refuse(f"negative control {kind} was NOT rejected by check_archive")
    return results


def join_compatibility_matrix(matrix_doc: dict, registration_doc: dict) -> dict:
    """Join `compatibility/matrix.json` to `proof-follow-ups/registration.json` by JAR SHA-256.

    Filters `sides.*.views` to `factory == "safe"` and checks all 140 stream snapshots and 42 high-nibble
    view losses across the five matched archives.
    """
    reg_by_sha = {
        entry["sha256"]: name
        for name, entry in registration_doc["files"].items()
        if isinstance(entry, dict) and entry.get("path", "").endswith(".jar")
    }
    by_archive: dict[str, dict] = {}
    total_snapshots = 0
    scalar_matches = 0
    high_nibble_losses = 0

    for side_name, side in matrix_doc["sides"].items():
        jar_sha = side["sha256"]
        if jar_sha not in reg_by_sha:
            continue
        archive_key = reg_by_sha[jar_sha]
        safe_views = [v for v in side["views"] if v["factory"] == "safe"]
        # Counts alone cannot distinguish a replayed observation from a missing one.
        histories = {(first, step) for first in ("0", "7") for step in (
            "int", "stream-append", "view-reset", "stream-byte", "view-append", "stream-reset", "slice")}
        if len(safe_views) != len(histories) or {(v["first"], v["step"]) for v in safe_views} != histories:
            raise ValueError(f"{side_name}: missing or repeated safe view history")
        side_scalar_matches = 0
        side_losses = 0
        for row in safe_views:
            s_val = int(row["stream"], 16)
            c_val = int(row["scalar"], 16)
            v_val = int(row["view"], 16)
            total_snapshots += 1
            if s_val == c_val:
                scalar_matches += 1
                side_scalar_matches += 1
            if v_val != s_val:
                if v_val != (s_val & MASK28_CONST) or (s_val >> 28) == 0:
                    raise ValueError(f"unexpected view difference on {side_name}: {row}")
                high_nibble_losses += 1
                side_losses += 1
        rec = by_archive.setdefault(
            archive_key,
            {
                "archive": archive_key,
                "jarSha256": jar_sha,
                "sides": {},
                "safeSnapshots": 0,
                "scalarMatches": 0,
                "highNibbleLosses": 0,
            },
        )
        rec["sides"][side_name] = {
            "safeSnapshots": len(safe_views),
            "scalarMatches": side_scalar_matches,
            "highNibbleLosses": side_losses,
        }
        rec["safeSnapshots"] += len(safe_views)
        rec["scalarMatches"] += side_scalar_matches
        rec["highNibbleLosses"] += side_losses

    for key, archive in by_archive.items():
        sides = archive["sides"]
        if len(sides) != 2 or {name.rsplit("-", 1)[-1] for name in sides} != {"jni", "java"}:
            raise ValueError(f"{key}: expected both loader configurations")
        losses = {row["highNibbleLosses"] for row in sides.values()}
        if losses not in ({0}, {7}):
            raise ValueError(f"{key}: inconsistent high-nibble losses across loaders")

    return {
        "matchedArchives": len(by_archive),
        "totalSafeSnapshots": total_snapshots,
        "totalScalarMatches": scalar_matches,
        "totalHighNibbleLosses": high_nibble_losses,
        "archives": by_archive,
    }


def checksum_view_binding(root: Path, side: dict, recipe: dict) -> dict:
    """Lean application binder (`xxh32-checksum-view/v1`) separating mathematical, bytecode, and finite evidence."""
    from lean_application import require, resolve_jar, resolve_jdk
    from lean_kernel import checked, inside, load

    require(side["member"] in (VIEW_ENTRY, VIEW_MEMBER), "unexpected XXH32 checksum view member")
    bindings = [side, *side.get("additionalArchives", [])]
    require(len({b["archiveKey"] for b in bindings}) == len(bindings), "duplicate checksum archive")
    for binding in bindings:
        require(binding["expectedMask"] in ("mask28", "mask32"), "expected an explicit mask28 or mask32 binding")
    reg = load(checked(inside(root, side["registrationPath"]), side["registrationSha256"]))
    entry = reg["files"][side["archiveKey"]]
    require(entry["sha256"] == side["jarSha256"], f"{side['archiveKey']}: registered JAR SHA-256 mismatch")
    jar = resolve_jar(entry["path"], entry["sha256"])

    jdk_lock = load(checked(inside(root, side["jdkLockPath"]), side["jdkLockSha256"]))
    jdk = resolve_jdk(jdk_lock, side.get("jdkToolId", "tool:jdk-21.0.13-9"), reg["modules"])

    checked_view = check_archive(jar, jdk, expected_mask=side["expectedMask"])
    controls = run_negative_controls(jar, jdk)

    declared = {row["name"] for row in recipe["declarations"]}
    needed_props = {"StripeWords." + rule for rule in checked_view["rewrites"]} | set(checked_view["propositions"])
    require(needed_props <= declared, "a word rewrite or view proposition is absent from the registered Lean model")

    additional_checked = {}
    for extra in side.get("additionalArchives", []):
        extra_entry = reg["files"][extra["archiveKey"]]
        require(extra_entry["sha256"] == extra["jarSha256"], f"{extra['archiveKey']}: registered JAR SHA-256 mismatch")
        extra_jar = resolve_jar(extra_entry["path"], extra_entry["sha256"])
        extra_res = check_archive(extra_jar, jdk, expected_mask=extra["expectedMask"])
        extra_props = {"StripeWords." + rule for rule in extra_res["rewrites"]} | set(extra_res["propositions"])
        require(extra_props <= declared, f"{extra['archiveKey']}: missing proposition in Lean model")
        additional_checked[extra["archiveKey"]] = {
            "jarSha256": extra_res["jarSha256"],
            "maskKind": extra_res["maskKind"],
            "maskConstantHex": extra_res["maskConstantHex"],
            "highNibblePreserved": extra_res["highNibblePreserved"],
            "wrapper": extra_res["wrapper"],
            "vectors": extra_res["vectors"],
            "warmPremiseStatus": extra_res["warmPremise"]["status"],
            "viewChecks": extra_res["viewChecks"],
        }

    finite_evidence = {
        "vectors": checked_view["vectors"],
    }
    if "matrixPath" in side:
        matrix_doc = load(checked(inside(root, side["matrixPath"]), side["matrixSha256"]))
        joined = join_compatibility_matrix(matrix_doc, reg)
        require(
            joined["matchedArchives"] == 5
            and joined["totalSafeSnapshots"] == 140
            and joined["totalScalarMatches"] == 140
            and joined["totalHighNibbleLosses"] == 42,
            f"unexpected 5-archive matrix totals: {joined}",
        )
        for binding in bindings:
            key = binding["archiveKey"]
            archive = joined["archives"].get(key)
            require(archive and archive["jarSha256"] == binding["jarSha256"], f"{key} absent from matrix join")
            expected_losses = 14 if binding["expectedMask"] == "mask28" else 0
            require(archive["highNibbleLosses"] == expected_losses,
                    f"{key}: expected {expected_losses} high-nibble view losses, got {archive}")
        finite_evidence["compatibilityMatrix"] = {
            "matrixSha256": side["matrixSha256"],
            "fiveArchiveTotals": {
                "matchedArchives": joined["matchedArchives"],
                "safeSnapshots": joined["totalSafeSnapshots"],
                "scalarMatches": joined["totalScalarMatches"],
                "highNibbleLosses": joined["totalHighNibbleLosses"],
            },
            "thisArchive": joined["archives"][side["archiveKey"]],
        }

    return {
        "archiveKey": side["archiveKey"],
        "jarSha256": checked_view["jarSha256"],
        "member": side["member"],
        "domain": side["domain"],
        "mathematicalEvidence": {
            "recipeId": recipe["id"],
            "propositions": checked_view["propositions"],
            "wordRewrites": checked_view["rewrites"],
        },
        "bytecodeEvidence": {
            "maskKind": checked_view["maskKind"],
            "maskConstantHex": checked_view["maskConstantHex"],
            "highNibblePreserved": checked_view["highNibblePreserved"],
            "warmPremise": checked_view["warmPremise"],
            "wrapper": checked_view["wrapper"],
            "receiverRelation": checked_view["receiverRelation"],
            "viewChecks": checked_view["viewChecks"],
            "classes": checked_view["classes"],
            "trustedOperations": checked_view["trustedOperations"],
            "negativeControls": controls,
            **({"additionalArchives": additional_checked} if additional_checked else {}),
        },
        "finiteEvidence": finite_evidence,
        "outOfScope": [
            "default LZ4 block-format compatibility",
            "XXHashFactory fastestInstance / fastestJavaInstance provider selection",
            "JNI and Unsafe XXH32 implementations",
        ],
    }
