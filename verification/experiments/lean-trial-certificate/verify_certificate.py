#!/usr/bin/env python3
"""Independent certificate consumer for `Blaster::cycled` whole-domain coverage (Q117).

Trusted base: Python 3 standard library only (`json`, `hashlib`, `argparse`, `pathlib`, `sys`, `time`).
Imports nothing from `jvmcontract`, runs no SAT solver, and trusts no producer metadata.

Given:
  1. An external caller request (`cycle-coverage-request/v1`) fixing the rule, domain,
     input shape, and source bindings outside the producer.
  2. A narrow certificate (`cycle-coverage-certificate/v1`) containing the observed
     `Blaster::cycled` branch trace, claimed obligations, and exported gate/CNF math core
     (inline under `mathCore` or shared via `mathCorePath` + `mathCoreSha256`).

The consumer independently:
  - Derives the expected branch execution (`direct` vs `zero_origin_fallback`), effective shape,
    and complete required obligation inventory solely from the external request.
  - Verifies request SHA-256, source provenance SHA-256s, branch execution trace, obligation
    inventory completeness, DAG acyclicity, and exact Tseitin + extra CNF SHA-256 match.
  - Evaluates the 5 mandatory boundary witnesses (`i64::MIN`, `-1`, `0`, `1`, `i64::MAX`)
    concretely on the gate DAG and rules out alternative encodings via OBDD if any fails.
  - Compiles the actual emitted gate DAG + conditions + extra clauses into a Reduced Ordered
    Binary Decision Diagram (OBDD) and verifies over ALL 2^64 signed 64-bit inputs (and all
    admitted `(c, p, u_0, ...)` assignments):
      * `part-domain-bounds`: `0 <= p < size` and `0 <= u_i < unit_i.size`
      * `no-unintended-wrap`: fresh 72-bit signed integer circuit `Exact_72` equals `sext_72(word)`
      * `whole-domain-coverage`: exact existential projection onto `X in [-2^63, 2^63 - 1]`
        covers all `2^64` inputs (`missingCount == 0`), extracting an exact lost input `x`
        whenever coverage is incomplete.
  - Cross-checks producer-controlled summary metadata against the consumer's recomputed values.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any

sys.setrecursionlimit(max(sys.getrecursionlimit(), 8192))

REQUEST_SCHEMA = "cycle-coverage-request/v1"
CERT_SCHEMA = "cycle-coverage-certificate/v1"
MATH_SCHEMA = "cycle-coverage-math-core/v1"
SUMS_TERMS_LIMIT = 16


class Rejection(Exception):
    """Structured consumer rejection distinguishing malformed, attribution, inventory, and semantic faults."""

    def __init__(self, kind: str, check: str, reason: str, details: dict[str, Any] | None = None):
        super().__init__(reason)
        self.kind = kind
        self.check = check
        self.reason = reason
        self.details = details or {}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def parse_int(val: Any, field: str) -> int:
    if isinstance(val, bool):
        raise Rejection("malformed_evidence", "schema-parse", f"{field} must be integer, got boolean")
    if isinstance(val, int):
        return val
    if isinstance(val, str):
        try:
            return int(val, 10)
        except ValueError as exc:
            raise Rejection("malformed_evidence", "schema-parse", f"{field} invalid integer string: {val!r}") from exc
    raise Rejection("malformed_evidence", "schema-parse", f"{field} must be integer or decimal string")


def all_signed_range(width: int) -> tuple[int, int]:
    half = 1 << (width - 1)
    return (-half, half - 1)


def within_range(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] >= b[0] and a[1] <= b[1]


def div_euclid(a: int, b: int) -> int:
    if b <= 0:
        raise ValueError("cycle/unit divisor must be positive")
    return a // b


def rem_euclid(a: int, b: int) -> int:
    if b <= 0:
        raise ValueError("cycle/unit divisor must be positive")
    return a % b


def derive_from_request(req: dict[str, Any]) -> dict[str, Any]:
    """Derive expected branch trace, effective shape, and complete obligation inventory from request alone."""
    if not isinstance(req, dict) or req.get("schema") != REQUEST_SCHEMA:
        raise Rejection("malformed_evidence", "request-schema", f"expected request schema {REQUEST_SCHEMA!r}")
    if req.get("rule") != "Blaster::cycled":
        raise Rejection("malformed_evidence", "request-schema", f"unsupported rule {req.get('rule')!r}")

    dom = req.get("domain")
    shape = req.get("shape")
    if not isinstance(dom, dict) or not isinstance(shape, dict):
        raise Rejection("malformed_evidence", "request-schema", "request missing domain or shape object")

    width = parse_int(dom.get("width"), "domain.width")
    if width != 64 or dom.get("signed") is not True:
        raise Rejection("malformed_evidence", "request-schema", "this consumer specifies signed 64-bit domain")
    least = parse_int(dom.get("least"), "domain.least")
    most = parse_int(dom.get("most"), "domain.most")
    w_low, w_high = all_signed_range(width)
    if (least, most) != (w_low, w_high):
        raise Rejection("malformed_evidence", "request-schema", "domain least/most must cover full signed 64-bit range")

    anchors_raw = dom.get("mandatoryAnchors")
    if not isinstance(anchors_raw, list) or not anchors_raw:
        raise Rejection("malformed_evidence", "request-schema", "domain.mandatoryAnchors must be non-empty list")
    anchors = [parse_int(x, "mandatoryAnchors[]") for x in anchors_raw]
    required_five = [w_low, -1, 0, 1, w_high]
    for pt in required_five:
        if pt not in anchors:
            raise Rejection("malformed_evidence", "request-schema", f"mandatory anchor {pt} missing from request")

    size = parse_int(shape.get("size"), "shape.size")
    offset = parse_int(shape.get("offset"), "shape.offset")
    units_raw = shape.get("units")
    if size != 3 or not within_range((offset, offset), (w_low, w_high)):
        raise Rejection(
            "malformed_evidence",
            "request-schema",
            "trial reader restricts shape to size == 3 and signed 64-bit offset so the 72-bit exact bound holds",
        )
    if not isinstance(units_raw, list) or len(units_raw) != 1:
        raise Rejection("malformed_evidence", "request-schema", "trial reader restricts shape.units to exactly 1 unit")

    units: list[dict[str, Any]] = []
    for idx, u in enumerate(units_raw):
        if not isinstance(u, dict):
            raise Rejection("malformed_evidence", "request-schema", f"shape.units[{idx}] must be object")
        u_size = parse_int(u.get("size"), f"units[{idx}].size")
        u_const = parse_int(u.get("constant"), f"units[{idx}].constant")
        u_words = u.get("words")
        if u_size != 2 or u_const != 0 or not isinstance(u_words, list) or len(u_words) != 0:
            raise Rejection(
                "malformed_evidence",
                "request-schema",
                "trial reader restricts unit[0] to size == 2, constant == 0, words == []",
            )
        units.append({"size": u_size, "constant": u_const, "wordCount": 0})

    def compute_frame_math(cur_offset: int, cur_units: list[dict[str, Any]]) -> dict[str, Any]:
        ends = (least, most)
        for u in cur_units:
            low = ends[0] + u["constant"]
            high = ends[1] + u["constant"]
            ends = (div_euclid(low, u["size"]), div_euclid(high, u["size"]))
        first = div_euclid(ends[0] - cur_offset, size)
        last = div_euclid(ends[1] - cur_offset, size)
        origin = cur_offset
        for u in reversed(cur_units):
            origin = origin * u["size"] - u["constant"]
        terms = 2 + sum(1 + u["wordCount"] for u in cur_units)
        fl_ok = within_range((first, last), (w_low, w_high))
        orig_ok = within_range((origin, origin), (w_low, w_high))
        terms_ok = terms <= SUMS_TERMS_LIMIT
        fallback = (not fl_ok) or (not orig_ok) or (not terms_ok)
        return {
            "width": width,
            "least": least,
            "most": most,
            "size": size,
            "offset": cur_offset,
            "units": cur_units,
            "ends": ends,
            "first": first,
            "last": last,
            "origin": origin,
            "terms": terms,
            "firstLastWithinWidth": fl_ok,
            "originWithinWidth": orig_ok,
            "termsWithinLimit": terms_ok,
            "action": "fallback_to_zero" if fallback else "emit_direct",
        }

    f0 = compute_frame_math(offset, units)
    expected_frames = [{"depth": 0, **f0}]
    if f0["action"] == "fallback_to_zero":
        zero_units = [{"size": u["size"], "constant": 0, "wordCount": 0} for u in units]
        f1 = compute_frame_math(0, zero_units)
        if f1["action"] != "emit_direct":
            raise Rejection("malformed_evidence", "request-schema", "zero-origin fallback still exceeds bounds")
        expected_frames.append({"depth": 1, **f1})
        expected_branch = "zero_origin_fallback"
    else:
        expected_branch = "direct"

    effective_frame = expected_frames[-1]

    # Complete obligation inventory derived independently by the consumer:
    # 1-4 tie the checked formula to the external request, pinned Rust source, actual branch, and emitted CNF.
    # 5-6 ensure every admitted tuple satisfies part bounds and reconstructs `word` over Z without 64-bit wrap.
    # 7..11 verify the five explicit signed-64 boundary points (MIN, -1, 0, 1, MAX).
    # 12 proves universal surjectivity across all 2^64 signed 64-bit values.
    obligations = [
        "request-binding",
        "source-binding",
        "branch-trace",
        "circuit-cnf-integrity",
        "part-domain-bounds",
        "no-unintended-wrap",
        *[f"anchor-witness:{pt}" for pt in anchors],
        "whole-domain-coverage",
    ]

    return {
        "width": width,
        "least": least,
        "most": most,
        "anchors": anchors,
        "size": size,
        "offset": offset,
        "units": units,
        "expectedBranch": expected_branch,
        "expectedFrames": expected_frames,
        "effectiveFrame": effective_frame,
        "requiredObligations": obligations,
    }


def floor_witness_for_x(x: int, eff: dict[str, Any]) -> dict[str, Any]:
    """Independent Euclidean witness decomposition for x under effective shape."""
    rem_units: list[int] = []
    cur = x
    for u in eff["units"]:
        cur_shifted = cur + u["constant"]
        r_u = rem_euclid(cur_shifted, u["size"])
        cur = div_euclid(cur_shifted, u["size"])
        rem_units.append(r_u)
    cur_shifted = cur - eff["offset"]
    p = rem_euclid(cur_shifted, eff["size"])
    c = div_euclid(cur_shifted, eff["size"])
    return {"c": c, "p": p, "units": rem_units}


def reconstruct_exact_int(c: int, p: int, unit_vals: list[int], eff: dict[str, Any]) -> int:
    """True unwrapped integer value reconstructed over Z (Python arbitrary-precision int)."""
    val = eff["size"] * c + p + eff["offset"]
    for u, r_u in zip(reversed(eff["units"]), reversed(unit_vals)):
        val = val * u["size"] + r_u - u["constant"]
    return val


# --- Pure-Python Reduced OBDD Engine -------------------------------------------------------------------------------

class OBDD:
    """Reduced Ordered Binary Decision Diagram engine in pure Python."""

    FALSE = 0
    TRUE = 1

    def __init__(self) -> None:
        self.nodes: list[tuple[int, int, int]] = [(10**9, 0, 0), (10**9, 1, 1)]
        self.unique: dict[tuple[int, int, int], int] = {}
        self.apply_cache: dict[tuple[int, int, int], int] = {}
        self.ite_cache: dict[tuple[int, int, int], int] = {}
        self.not_cache: dict[int, int] = {0: 1, 1: 0}

    def mk(self, level: int, lo: int, hi: int) -> int:
        if lo == hi:
            return lo
        key = (level, lo, hi)
        nid = self.unique.get(key)
        if nid is None:
            nid = len(self.nodes)
            self.nodes.append(key)
            self.unique[key] = nid
        return nid

    def var(self, level: int) -> int:
        return self.mk(level, 0, 1)

    def neg(self, u: int) -> int:
        res = self.not_cache.get(u)
        if res is not None:
            return res
        lvl, lo, hi = self.nodes[u]
        res = self.mk(lvl, self.neg(lo), self.neg(hi))
        self.not_cache[u] = res
        self.not_cache[res] = u
        return res

    def apply(self, op: int, u: int, v: int) -> int:
        # op: 0 = AND, 1 = OR, 2 = XOR
        if op == 0:
            if u == 0 or v == 0:
                return 0
            if u == 1:
                return v
            if v == 1:
                return u
            if u == v:
                return u
            if u == self.not_cache.get(v):
                return 0
            if u > v:
                u, v = v, u
        elif op == 1:
            if u == 1 or v == 1:
                return 1
            if u == 0:
                return v
            if v == 0:
                return u
            if u == v:
                return u
            if u == self.not_cache.get(v):
                return 1
            if u > v:
                u, v = v, u
        else:
            if u == 0:
                return v
            if v == 0:
                return u
            if u == v:
                return 0
            if u == 1:
                return self.neg(v)
            if v == 1:
                return self.neg(u)
            if u == self.not_cache.get(v):
                return 1
            if u > v:
                u, v = v, u

        key = (op, u, v)
        res = self.apply_cache.get(key)
        if res is not None:
            return res
        lu, lou, hiu = self.nodes[u]
        lv, lov, hiv = self.nodes[v]
        if lu < lv:
            res = self.mk(lu, self.apply(op, lou, v), self.apply(op, hiu, v))
        elif lv < lu:
            res = self.mk(lv, self.apply(op, u, lov), self.apply(op, u, hiv))
        else:
            res = self.mk(lu, self.apply(op, lou, lov), self.apply(op, hiu, hiv))
        self.apply_cache[key] = res
        return res

    def ite(self, c: int, a: int, b: int) -> int:
        if c == 1 or a == b:
            return a
        if c == 0:
            return b
        if a == 1 and b == 0:
            return c
        if a == 0 and b == 1:
            return self.neg(c)
        key = (c, a, b)
        res = self.ite_cache.get(key)
        if res is not None:
            return res
        lc, loc, hic = self.nodes[c]
        la, loa, hia = self.nodes[a]
        lb, lob, hib = self.nodes[b]
        top = min(lc, la, lb)
        c0, c1 = (loc, hic) if lc == top else (c, c)
        a0, a1 = (loa, hia) if la == top else (a, a)
        b0, b1 = (lob, hib) if lb == top else (b, b)
        res = self.mk(top, self.ite(c0, a0, b0), self.ite(c1, a1, b1))
        self.ite_cache[key] = res
        return res

    def add_bits(self, a: list[int], b: list[int], carry: int = 0) -> tuple[list[int], int]:
        out: list[int] = []
        c = carry
        for x, y in zip(a, b):
            xy = self.apply(2, x, y)
            out.append(self.apply(2, xy, c))
            t = self.apply(0, xy, c)
            u = self.apply(0, x, y)
            c = self.apply(1, t, u)
        return out, c

    def const_bits(self, val: int, width: int) -> list[int]:
        return [1 if (val >> i) & 1 else 0 for i in range(width)]

    def mul_const_bits(self, a: list[int], factor: int) -> list[int]:
        width = len(a)
        if factor == 0:
            return [0] * width
        neg = factor < 0
        mag = -factor if neg else factor
        acc = [0] * width
        shift = 0
        while mag > 0:
            if mag & 1:
                shifted = ([0] * shift + a[: width - shift]) if shift < width else [0] * width
                acc, _ = self.add_bits(acc, shifted, 0)
            mag >>= 1
            shift += 1
        if neg:
            inv = [self.neg(bit) for bit in acc]
            acc, _ = self.add_bits(inv, [0] * width, 1)
        return acc

    def ult_bits(self, a: list[int], b: list[int]) -> int:
        nb = [self.neg(y) for y in b]
        _, carry = self.add_bits(a, nb, 1)
        return self.neg(carry)

    def project_exists(self, root: int, eliminate_levels: set[int]) -> int:
        cache: dict[int, int] = {0: 0, 1: 1}

        def rec(u: int) -> int:
            res = cache.get(u)
            if res is not None:
                return res
            lvl, lo, hi = self.nodes[u]
            plo = rec(lo)
            phi = rec(hi)
            if lvl in eliminate_levels:
                res = self.apply(1, plo, phi)
            else:
                res = self.mk(lvl, plo, phi)
            cache[u] = res
            return res

        return rec(root)

    def count_models(self, root: int, ordered_levels: list[int]) -> int:
        """Exact satisfying-assignment count over `ordered_levels` (sorted ascending)."""
        if root == 0:
            return 0
        pos_of = {lvl: idx for idx, lvl in enumerate(ordered_levels)}
        n_vars = len(ordered_levels)
        memo: dict[int, int] = {0: 0, 1: 1}

        def rec_idx(u: int) -> tuple[int, int]:
            # returns (index_in_ordered_levels_or_n_vars, raw_count_from_that_index)
            if u == 0:
                return (n_vars, 0)
            if u == 1:
                return (n_vars, 1)
            lvl, lo, hi = self.nodes[u]
            idx = pos_of[lvl]
            if u in memo:
                return (idx, memo[u])
            ilo, clo = rec_idx(lo)
            ihi, chi = rec_idx(hi)
            total = (clo << (ilo - idx - 1)) + (chi << (ihi - idx - 1))
            memo[u] = total
            return (idx, total)

        top_idx, count = rec_idx(root)
        return count << top_idx

    def any_model(self, root: int, target_levels: list[int]) -> dict[int, int] | None:
        """Extract one deterministic satisfying assignment (preferring 0) over `target_levels`."""
        if root == 0:
            return None
        assignment = {lvl: 0 for lvl in target_levels}
        u = root
        while u not in (0, 1):
            lvl, lo, hi = self.nodes[u]
            if lo != 0:
                assignment[lvl] = 0
                u = lo
            else:
                assignment[lvl] = 1
                u = hi
        return assignment


# --- Circuit Parsing, Concrete Simulation &CNF Verification --------------------------------------------------------

def expected_instrumented_cycles_sha256(pinned_cycles_sha: str) -> set[str]:
    """Independently compute the allowed read-only trace-instrumented digest from the verified repository source."""
    allowed = {pinned_cycles_sha}
    repo_cycles = Path(__file__).resolve().parents[3] / "lib" / "src" / "bmc" / "bits" / "cycles.rs"
    if not repo_cycles.is_file():
        return allowed
    raw_bytes = repo_cycles.read_bytes()
    if sha256_bytes(raw_bytes) != pinned_cycles_sha:
        return allowed
    orig_text = raw_bytes.decode("utf-8")
    guard_needle = (
        "        if !within((first, last), all(width)) || !within((origin, origin), all(width)) "
        "|| terms > super::super::sums::TERMS {\n"
        "            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, "
        "words: Vec::new() }).collect();\n"
        "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));\n"
        "        }"
    )
    if orig_text.count(guard_needle) == 1:
        instrumented_guard = (
            "        let (_fl_ok, _orig_ok, _terms_ok) = ("
            "within((first, last), all(width)), "
            "within((origin, origin), all(width)), "
            "terms <= super::super::sums::TERMS);\n"
            "        if !within((first, last), all(width)) || !within((origin, origin), all(width)) "
            "|| terms > super::super::sums::TERMS {\n"
            "            super::cert_probe::record_cycled_frame("
            "width, least, most, shape, ends, first, last, origin, terms, "
            "_fl_ok, _orig_ok, _terms_ok, \"fallback_to_zero\");\n"
            "            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, "
            "words: Vec::new() }).collect();\n"
            "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));\n"
            "        }\n"
            "        super::cert_probe::record_cycled_frame("
            "width, least, most, shape, ends, first, last, origin, terms, "
            "_fl_ok, _orig_ok, _terms_ok, \"emit_direct\");"
        )
        patched = orig_text.replace(guard_needle, instrumented_guard, 1)
        allowed.add(sha256_bytes(patched.encode("utf-8")))
    return allowed


def parse_and_normalize_effective_shape(eff_shape: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize every field of `mathCore.effectiveShape` (no missing or extra keys)."""
    expected_keys = {"width", "least", "most", "size", "offset", "units", "first", "last"}
    if set(eff_shape.keys()) != expected_keys:
        raise Rejection(
            "malformed_evidence",
            "effective-shape-schema",
            f"mathCore.effectiveShape must have exact keys {sorted(expected_keys)}, got {sorted(eff_shape.keys())}",
        )
    width = parse_int(eff_shape.get("width"), "effectiveShape.width")
    least = parse_int(eff_shape.get("least"), "effectiveShape.least")
    most = parse_int(eff_shape.get("most"), "effectiveShape.most")
    size = parse_int(eff_shape.get("size"), "effectiveShape.size")
    offset = parse_int(eff_shape.get("offset"), "effectiveShape.offset")
    first = parse_int(eff_shape.get("first"), "effectiveShape.first")
    last = parse_int(eff_shape.get("last"), "effectiveShape.last")
    units_raw = eff_shape.get("units")
    if size < 2 or width <= 0 or least > most or not isinstance(units_raw, list) or not units_raw:
        raise Rejection("malformed_evidence", "effective-shape-schema", "invalid effectiveShape scalar bounds or units")
    norm_units: list[dict[str, Any]] = []
    for idx, u in enumerate(units_raw):
        if not isinstance(u, dict) or set(u.keys()) != {"size", "constant", "wordCount"}:
            raise Rejection(
                "malformed_evidence",
                "effective-shape-schema",
                f"effectiveShape.units[{idx}] must have exact keys ['constant', 'size', 'wordCount']",
            )
        us = parse_int(u.get("size"), f"effectiveShape.units[{idx}].size")
        uc = parse_int(u.get("constant"), f"effectiveShape.units[{idx}].constant")
        uw = parse_int(u.get("wordCount"), f"effectiveShape.units[{idx}].wordCount")
        if us < 2 or uw < 0:
            raise Rejection("malformed_evidence", "effective-shape-schema", f"effectiveShape.units[{idx}] invalid bounds")
        norm_units.append({"size": us, "constant": uc, "wordCount": uw})
    return {
        "width": width,
        "least": least,
        "most": most,
        "size": size,
        "offset": offset,
        "units": norm_units,
        "first": first,
        "last": last,
    }


def expected_input_widths_from_shape(norm_eff: dict[str, Any]) -> tuple[int, int, list[int]]:
    """Derive exact free-input bit widths allocated by `Blaster::cycled` for normalized `effectiveShape`."""
    first = norm_eff["first"]
    last = norm_eff["last"]
    size = norm_eff["size"]
    top_mag = max(last, -first - 1)
    if top_mag < 0:
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "empty cycle range in effectiveShape")
    c_places = top_mag.bit_length() + 1
    p_places = (size - 1).bit_length()
    u_places = [(u["size"] - 1).bit_length() for u in norm_eff["units"]]
    return c_places, p_places, u_places


def parse_and_validate_math_core(math_core: dict[str, Any], width: int, expected_unit_count: int) -> dict[str, Any]:
    if not isinstance(math_core, dict) or math_core.get("schema") != MATH_SCHEMA:
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"expected mathCore schema {MATH_SCHEMA!r}")

    eff_shape = math_core.get("effectiveShape")
    if not isinstance(eff_shape, dict):
        raise Rejection("malformed_evidence", "effective-shape-schema", "mathCore.effectiveShape missing")
    norm_eff = parse_and_normalize_effective_shape(eff_shape)
    if norm_eff["width"] != width:
        raise Rejection(
            "malformed_evidence",
            "effective-shape-schema",
            f"effectiveShape.width={norm_eff['width']} does not match domain width {width}",
        )
    exp_c_bits, exp_p_bits, exp_u_bits = expected_input_widths_from_shape(norm_eff)

    circuit = math_core.get("circuit")
    if not isinstance(circuit, dict):
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "mathCore.circuit missing")

    max_var = parse_int(circuit.get("maxVar"), "circuit.maxVar")
    true_lit = parse_int(circuit.get("trueLit"), "circuit.trueLit")
    if true_lit != 1 or max_var < 1:
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "circuit must use trueLit == 1 and maxVar >= 1")

    inputs = circuit.get("inputs")
    if not isinstance(inputs, dict):
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "circuit.inputs must be object")

    def check_var_list(lst: Any, label: str) -> list[int]:
        if not isinstance(lst, list) or not lst:
            raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"{label} must be non-empty var list")
        out: list[int] = []
        for raw in lst:
            v = parse_int(raw, label)
            if v < 2 or v > max_var:
                raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"{label} var {v} out of range 2..{max_var}")
            out.append(v)
        return out

    cycles_vars = check_var_list(inputs.get("cycles"), "inputs.cycles")
    pos_vars = check_var_list(inputs.get("position"), "inputs.position")
    units_raw = inputs.get("units")
    if not isinstance(units_raw, list) or len(units_raw) != expected_unit_count:
        raise Rejection(
            "malformed_evidence",
            "circuit-cnf-integrity",
            f"inputs.units must have {expected_unit_count} unit var list(s)",
        )
    unit_vars = [check_var_list(u, f"inputs.units[{i}]") for i, u in enumerate(units_raw)]

    if len(exp_u_bits) != expected_unit_count:
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "effectiveShape.units count mismatch")
    if (
        len(cycles_vars) != exp_c_bits
        or len(pos_vars) != exp_p_bits
        or [len(uv) for uv in unit_vars] != exp_u_bits
    ):
        raise Rejection(
            "malformed_evidence",
            "input-bit-widths",
            f"free input widths (c={len(cycles_vars)}, p={len(pos_vars)}, units={[len(uv) for uv in unit_vars]}) "
            f"do not match expected (c={exp_c_bits}, p={exp_p_bits}, units={exp_u_bits}) from effectiveShape",
        )
    # Prove 72-bit signed exact reconstruction cannot wrap for these validated input widths:
    eff_off_abs = abs(parse_int(eff_shape.get("offset"), "effectiveShape.offset"))
    max_c_abs = 1 << (len(cycles_vars) - 1)
    max_p = (1 << len(pos_vars)) - 1
    max_exact_abs = 3 * max_c_abs + max_p + eff_off_abs
    for u_dict, uv in zip(eff_shape["units"], unit_vars):
        max_exact_abs = max_exact_abs * parse_int(u_dict["size"], "unit.size") + ((1 << len(uv)) - 1) + abs(
            parse_int(u_dict["constant"], "unit.constant")
        )
    if max_exact_abs >= (1 << 71):
        raise Rejection("malformed_evidence", "input-bit-widths", "input widths exceed 72-bit exact reconstruction bound")

    parts64 = circuit.get("partsBits64")
    if not isinstance(parts64, dict):
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "circuit.partsBits64 must be object")
    exp_c64 = cycles_vars + [cycles_vars[-1]] * (width - len(cycles_vars))
    exp_p64 = pos_vars + [-1] * (width - len(pos_vars))
    exp_u64 = [uv + [-1] * (width - len(uv)) for uv in unit_vars]
    if (
        len(cycles_vars) > width
        or len(pos_vars) > width
        or any(len(uv) > width for uv in unit_vars)
        or parts64.get("cycles") != exp_c64
        or parts64.get("position") != exp_p64
        or parts64.get("units") != exp_u64
    ):
        raise Rejection(
            "malformed_evidence",
            "circuit-cnf-integrity",
            "circuit.partsBits64 does not match sign/zero-extended inputs",
        )

    all_input_vars = cycles_vars + pos_vars + [v for u in unit_vars for v in u]
    if len(set(all_input_vars)) != len(all_input_vars):
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "duplicate free input variable IDs")
    input_var_set = set(all_input_vars)

    def check_lit(raw: Any, label: str, bound: int = max_var) -> int:
        lit = parse_int(raw, label)
        if lit == 0 or abs(lit) > bound:
            raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"{label} literal {lit} out of range")
        return lit

    gates_raw = circuit.get("gates")
    if not isinstance(gates_raw, list):
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "circuit.gates must be list")

    gates: dict[int, tuple[str, tuple[int, ...]]] = {}
    prev_var = 1
    for idx, row in enumerate(gates_raw):
        if not isinstance(row, list) or len(row) < 4:
            raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"gates[{idx}] malformed tuple")
        gvar = parse_int(row[0], f"gates[{idx}].var")
        op = row[1]
        if gvar <= prev_var or gvar > max_var:
            raise Rejection(
                "malformed_evidence",
                "circuit-cnf-integrity",
                f"gates[{idx}] variable {gvar} not strictly increasing within 2..{max_var}",
            )
        if gvar in input_var_set:
            raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"var {gvar} is both input and gate")
        prev_var = gvar
        if op in ("and", "xor"):
            if len(row) != 4:
                raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"gates[{idx}] {op} expects 2 args")
            a = check_lit(row[2], f"gates[{idx}].a", gvar - 1)
            b = check_lit(row[3], f"gates[{idx}].b", gvar - 1)
            if op == "xor" and (a < 0 or b < 0):
                raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"gates[{idx}] xor args must be positive vars")
            gates[gvar] = (op, (a, b))
        elif op == "ite":
            if len(row) != 5:
                raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"gates[{idx}] ite expects 3 args")
            c = check_lit(row[2], f"gates[{idx}].c", gvar - 1)
            a = check_lit(row[3], f"gates[{idx}].a", gvar - 1)
            b = check_lit(row[4], f"gates[{idx}].b", gvar - 1)
            gates[gvar] = (op, (c, a, b))
        else:
            raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"unknown gate op {op!r}")

    # Every variable 2..max_var must be accounted for as either a free input or a gate
    unaccounted = [v for v in range(2, max_var + 1) if v not in input_var_set and v not in gates]
    if unaccounted:
        raise Rejection(
            "malformed_evidence",
            "circuit-cnf-integrity",
            f"unaccounted variable IDs in 2..{max_var} (e.g. {unaccounted[0]})",
        )

    extra_raw = circuit.get("extraClauses", [])
    if not isinstance(extra_raw, list):
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "circuit.extraClauses must be list")
    extra_clauses: list[list[int]] = []
    for idx, cl in enumerate(extra_raw):
        if not isinstance(cl, list):
            raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"extraClauses[{idx}] must be list")
        extra_clauses.append([check_lit(l, f"extraClauses[{idx}]") for l in cl])

    word_raw = circuit.get("word")
    cond_raw = circuit.get("conditions")
    if not isinstance(word_raw, list) or len(word_raw) != width:
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", f"circuit.word must have {width} literals")
    if not isinstance(cond_raw, list):
        raise Rejection("malformed_evidence", "circuit-cnf-integrity", "circuit.conditions must be list")
    word_lits = [check_lit(l, "word[]") for l in word_raw]
    cond_lits = [check_lit(l, "conditions[]") for l in cond_raw]

    # Reconstruct exact Tseitin + extra clause stream matching Blaster::over + Transcript::clause
    clause_lines: list[str] = ["1 0\n"]
    for v in range(2, max_var + 1):
        g = gates.get(v)
        if g is None:
            continue
        op, args = g
        if op == "and":
            a, b = args
            clause_lines.append(f"{-v} {a} 0\n")
            clause_lines.append(f"{-v} {b} 0\n")
            clause_lines.append(f"{v} {-a} {-b} 0\n")
        elif op == "xor":
            x, y = args
            clause_lines.append(f"{-v} {x} {y} 0\n")
            clause_lines.append(f"{-v} {-x} {-y} 0\n")
            clause_lines.append(f"{v} {-x} {y} 0\n")
            clause_lines.append(f"{v} {x} {-y} 0\n")
        elif op == "ite":
            c, a, b = args
            clause_lines.append(f"{-c} {-a} {v} 0\n")
            clause_lines.append(f"{-c} {a} {-v} 0\n")
            clause_lines.append(f"{c} {-b} {v} 0\n")
            clause_lines.append(f"{c} {b} {-v} 0\n")
    for cl in extra_clauses:
        if cl:
            clause_lines.append(" ".join(str(l) for l in cl) + " 0\n")
        else:
            clause_lines.append("0\n")

    recomputed_count = len(clause_lines)
    recomputed_sha = sha256_bytes("".join(clause_lines).encode("utf-8"))
    claimed_count = parse_int(circuit.get("clauseCount"), "circuit.clauseCount")
    claimed_sha = circuit.get("emittedCnfSha256")
    if recomputed_count != claimed_count or recomputed_sha != claimed_sha:
        raise Rejection(
            "malformed_evidence",
            "circuit-cnf-integrity",
            "reconstructed Tseitin+extra CNF stream does not match circuit.clauseCount or emittedCnfSha256",
            {
                "recomputedClauseCount": recomputed_count,
                "claimedClauseCount": claimed_count,
                "recomputedCnfSha256": recomputed_sha,
                "claimedCnfSha256": claimed_sha,
            },
        )

    return {
        "normalizedEffectiveShape": norm_eff,
        "maxVar": max_var,
        "cyclesVars": cycles_vars,
        "posVars": pos_vars,
        "unitVars": unit_vars,
        "gates": gates,
        "extraClauses": extra_clauses,
        "clauseCount": recomputed_count,
        "emittedCnfSha256": recomputed_sha,
        "wordLits": word_lits,
        "condLits": cond_lits,
    }


def simulate_concrete(
    parsed_circuit: dict[str, Any],
    c_val: int,
    p_val: int,
    unit_vals: list[int],
) -> dict[str, Any]:
    """Deterministically evaluate every gate, condition, extra clause, and 64-bit `word` on `(c, p, units)`."""
    c_vars = parsed_circuit["cyclesVars"]
    p_vars = parsed_circuit["posVars"]
    u_vars = parsed_circuit["unitVars"]

    # Check bit representability of (c_val, p_val, unit_vals) in the circuit's allocated bit widths
    c_width = len(c_vars)
    c_min, c_max = -(1 << (c_width - 1)), (1 << (c_width - 1)) - 1
    if not (c_min <= c_val <= c_max):
        return {"representableInBits": False, "reason": f"c={c_val} outside signed {c_width}-bit [{c_min}, {c_max}]"}
    if not (0 <= p_val < (1 << len(p_vars))):
        return {"representableInBits": False, "reason": f"p={p_val} outside unsigned {len(p_vars)}-bit"}
    if len(unit_vals) != len(u_vars):
        return {"representableInBits": False, "reason": "unit count mismatch"}
    for idx, (uv, ulist) in enumerate(zip(unit_vals, u_vars)):
        if not (0 <= uv < (1 << len(ulist))):
            return {"representableInBits": False, "reason": f"unit[{idx}]={uv} outside unsigned {len(ulist)}-bit"}

    vals = [False] * (parsed_circuit["maxVar"] + 1)
    vals[1] = True
    for i, v in enumerate(c_vars):
        vals[v] = bool((c_val >> i) & 1)
    for i, v in enumerate(p_vars):
        vals[v] = bool((p_val >> i) & 1)
    for uv, ulist in zip(unit_vals, u_vars):
        for i, v in enumerate(ulist):
            vals[v] = bool((uv >> i) & 1)

    def lit_val(lit: int) -> bool:
        b = vals[abs(lit)]
        return b if lit > 0 else (not b)

    gates = parsed_circuit["gates"]
    for v in range(2, parsed_circuit["maxVar"] + 1):
        g = gates.get(v)
        if g is None:
            continue
        op, args = g
        if op == "and":
            vals[v] = lit_val(args[0]) and lit_val(args[1])
        elif op == "xor":
            vals[v] = lit_val(args[0]) ^ lit_val(args[1])
        else:
            vals[v] = lit_val(args[1]) if lit_val(args[0]) else lit_val(args[2])

    conds_ok = all(lit_val(l) for l in parsed_circuit["condLits"])
    extra_ok = all(any(lit_val(l) for l in cl) for cl in parsed_circuit["extraClauses"])
    unsigned_word = 0
    for i, l in enumerate(parsed_circuit["wordLits"]):
        if lit_val(l):
            unsigned_word |= 1 << i
    width = len(parsed_circuit["wordLits"])
    signed_word = unsigned_word - (1 << width) if (unsigned_word & (1 << (width - 1))) else unsigned_word
    return {
        "representableInBits": True,
        "conditionsHold": conds_ok,
        "extraClausesHold": extra_ok,
        "admitted": conds_ok and extra_ok,
        "wordValue": signed_word,
    }


def analyze_semantics_obdd(
    parsed_circuit: dict[str, Any],
    derived: dict[str, Any],
    eff_for_exact: dict[str, Any],
) -> dict[str, Any]:
    """Compile the actual gate DAG into an interleaved OBDD and verify universal bounds, no-wrap, and 2^64 coverage."""
    bdd = OBDD()
    width = derived["width"]  # 64
    c_vars = parsed_circuit["cyclesVars"]
    p_vars = parsed_circuit["posVars"]
    u_vars = parsed_circuit["unitVars"]

    # Interleaved variable ordering (LSB near root, MSB near leaves):
    # x[0], unit bits, pos bits, then interleaved (c[k], x[k+1]) so linear arithmetic carries stay narrow (~16 states).
    lvl = 0
    x_levels: list[int] = []
    u_levels: list[list[int]] = [[] for _ in u_vars]
    p_levels: list[int] = []
    c_levels: list[int] = []

    x_levels.append(lvl)
    lvl += 1
    for idx, ulist in enumerate(u_vars):
        for _ in ulist:
            u_levels[idx].append(lvl)
            lvl += 1
    for _ in p_vars:
        p_levels.append(lvl)
        lvl += 1

    max_k = max(len(c_vars), width - 1)
    for k in range(max_k):
        if k < len(c_vars):
            c_levels.append(lvl)
            lvl += 1
        if k + 1 < width:
            x_levels.append(lvl)
            lvl += 1

    input_levels_ordered = sorted([l for ul in u_levels for l in ul] + p_levels + c_levels)
    eliminate_I = set(input_levels_ordered)

    var_bdd: dict[int, int] = {1: OBDD.TRUE}
    for v, l in zip(c_vars, c_levels):
        var_bdd[v] = bdd.var(l)
    for v, l in zip(p_vars, p_levels):
        var_bdd[v] = bdd.var(l)
    for ulist, llist in zip(u_vars, u_levels):
        for v, l in zip(ulist, llist):
            var_bdd[v] = bdd.var(l)

    def lit_bdd(lit: int) -> int:
        node = var_bdd[abs(lit)]
        return node if lit > 0 else bdd.neg(node)

    gates = parsed_circuit["gates"]
    for v in range(2, parsed_circuit["maxVar"] + 1):
        g = gates.get(v)
        if g is None:
            continue
        op, args = g
        if op == "and":
            var_bdd[v] = bdd.apply(0, lit_bdd(args[0]), lit_bdd(args[1]))
        elif op == "xor":
            var_bdd[v] = bdd.apply(2, lit_bdd(args[0]), lit_bdd(args[1]))
        else:
            var_bdd[v] = bdd.ite(lit_bdd(args[0]), lit_bdd(args[1]), lit_bdd(args[2]))

    admitted = OBDD.TRUE
    for cl in parsed_circuit["extraClauses"]:
        disj = OBDD.FALSE
        for l in cl:
            disj = bdd.apply(1, disj, lit_bdd(l))
        admitted = bdd.apply(0, admitted, disj)
    for l in parsed_circuit["condLits"]:
        admitted = bdd.apply(0, admitted, lit_bdd(l))

    word_bdds = [lit_bdd(l) for l in parsed_circuit["wordLits"]]

    def support_levels(root: int) -> set[int]:
        seen_nodes: set[int] = set()
        lvls: set[int] = set()

        def walk(u: int) -> None:
            if u in (0, 1) or u in seen_nodes:
                return
            seen_nodes.add(u)
            lu, lo, hi = bdd.nodes[u]
            lvls.add(lu)
            walk(lo)
            walk(hi)

        walk(root)
        return lvls

    def slt_signed_bits(a: list[int], b: list[int]) -> int:
        fa = a[:-1] + [bdd.neg(a[-1])]
        fb = b[:-1] + [bdd.neg(b[-1])]
        return bdd.ult_bits(fa, fb)

    def sle_signed_bits(a: list[int], b: list[int]) -> int:
        return bdd.neg(slt_signed_bits(b, a))

    # 1. Independent part-domain and cycle-range bounds check (including individual condition guards required by Bounds)
    p_bdds = [var_bdd[v] for v in p_vars]
    p_pw = max(len(p_bdds) + 1, 8)
    p_ok = bdd.ult_bits(p_bdds + [0] * (p_pw - len(p_bdds)), bdd.const_bits(eff_for_exact["size"], p_pw))
    parts_ok = p_ok
    u_ok_list: list[int] = []
    for u_spec, ulist in zip(eff_for_exact["units"], u_vars):
        ub = [var_bdd[v] for v in ulist]
        uw = max(len(ub) + 1, 8)
        u_ok = bdd.ult_bits(ub + [0] * (uw - len(ub)), bdd.const_bits(u_spec["size"], uw))
        u_ok_list.append(u_ok)
        parts_ok = bdd.apply(0, parts_ok, u_ok)

    part_bound_violation = bdd.apply(0, admitted, bdd.neg(parts_ok))

    c_bdds_for_bounds = [var_bdd[v] for v in c_vars]
    cw_bounds = max(len(c_bdds_for_bounds), 64)
    c_sext_bounds = c_bdds_for_bounds + [c_bdds_for_bounds[-1]] * (cw_bounds - len(c_bdds_for_bounds))
    c_ge_first = sle_signed_bits(bdd.const_bits(eff_for_exact["first"], cw_bounds), c_sext_bounds)
    c_le_last = sle_signed_bits(c_sext_bounds, bdd.const_bits(eff_for_exact["last"], cw_bounds))
    c_level_set = set(c_levels)
    p_level_set = set(p_levels)
    cond_bdds = [lit_bdd(l) for l in parsed_circuit["condLits"]]

    # Verify individual pure-cycles and pure-part condition literals exist where non-trivial (`Blaster::bounds` contract)
    has_pure_c_low = (c_ge_first == 1) or any(
        support_levels(cb).issubset(c_level_set) and bdd.apply(0, cb, bdd.neg(c_ge_first)) == 0
        for cb in cond_bdds
    )
    has_pure_c_high = (c_le_last == 1) or any(
        support_levels(cb).issubset(c_level_set) and bdd.apply(0, cb, bdd.neg(c_le_last)) == 0
        for cb in cond_bdds
    )
    has_pure_p_bound = (p_ok == 1) or any(
        support_levels(cb).issubset(p_level_set) and bdd.apply(0, cb, bdd.neg(p_ok)) == 0
        for cb in cond_bdds
    )
    has_pure_u_bounds = all(
        (u_ok == 1)
        or any(
            support_levels(cb).issubset(set(ll)) and bdd.apply(0, cb, bdd.neg(u_ok)) == 0
            for cb in cond_bdds
        )
        for u_ok, ll in zip(u_ok_list, u_levels)
    )

    # 2. Independent 72-bit signed unwrapped integer reconstruction check:
    # Exact_72(c, p, units) == sext_72(word)
    wide = 72
    c_bdds = [var_bdd[v] for v in c_vars]
    c_sign = c_bdds[-1]
    c72 = c_bdds + [c_sign] * (wide - len(c_bdds))
    p72 = p_bdds + [0] * (wide - len(p_bdds))

    acc72 = bdd.mul_const_bits(c72, eff_for_exact["size"])
    acc72, _ = bdd.add_bits(acc72, p72, 0)
    acc72, _ = bdd.add_bits(acc72, bdd.const_bits(eff_for_exact["offset"], wide), 0)
    for u_spec, ulist in zip(reversed(eff_for_exact["units"]), reversed(u_vars)):
        acc72 = bdd.mul_const_bits(acc72, u_spec["size"])
        ub72 = [var_bdd[v] for v in ulist] + [0] * (wide - len(ulist))
        acc72, _ = bdd.add_bits(acc72, ub72, 0)
        if u_spec["constant"] != 0:
            acc72, _ = bdd.add_bits(acc72, bdd.const_bits(-u_spec["constant"], wide), 0)

    word_sign = word_bdds[-1]
    word72 = word_bdds + [word_sign] * (wide - len(word_bdds))
    no_wrap_eq = OBDD.TRUE
    for j in range(wide - 1, -1, -1):
        bit_eq = bdd.neg(bdd.apply(2, acc72[j], word72[j]))
        no_wrap_eq = bdd.apply(0, no_wrap_eq, bit_eq)

    wrap_violation = bdd.apply(0, admitted, bdd.neg(no_wrap_eq))

    # 3. Valid non-wrapping admitted tuples and universal projection onto X in [-2^63, 2^63 - 1]
    valid_admitted = bdd.apply(0, bdd.apply(0, admitted, parts_ok), no_wrap_eq)
    raw_admitted_count = bdd.count_models(admitted, input_levels_ordered)
    valid_admitted_count = bdd.count_models(valid_admitted, input_levels_ordered)

    x_bdds = [bdd.var(l) for l in x_levels]
    rel = valid_admitted
    for k in range(width - 1, -1, -1):
        eq_k = bdd.neg(bdd.apply(2, word_bdds[k], x_bdds[k]))
        rel = bdd.apply(0, rel, eq_k)

    covered_x = bdd.project_exists(rel, eliminate_I)
    x_levels_sorted = sorted(x_levels)
    covered_count = bdd.count_models(covered_x, x_levels_sorted)
    total_domain = 1 << width
    missing_count = total_domain - covered_count

    def decode_I_model(m: dict[int, int]) -> dict[str, Any]:
        c_u = sum((m[l] << i) for i, l in enumerate(c_levels))
        if c_u & (1 << (len(c_levels) - 1)):
            c_u -= 1 << len(c_levels)
        p_u = sum((m[l] << i) for i, l in enumerate(p_levels))
        us = [sum((m[l] << i) for i, l in enumerate(ll)) for ll in u_levels]
        return {"c": str(c_u), "p": p_u, "units": us}

    def decode_X_model(m: dict[int, int]) -> int:
        x_u = sum((m[l] << i) for i, l in enumerate(x_levels))
        if x_u & (1 << (width - 1)):
            x_u -= 1 << width
        return x_u

    def any_encoding_for_x(target_x: int) -> dict[str, Any] | None:
        # Query `admitted & (word == target_x)` over ALL 2^(m+3) bit assignments (rules out every alternative!)
        q = admitted
        for k in range(width - 1, -1, -1):
            bit = (target_x >> k) & 1
            lit_node = word_bdds[k] if bit else bdd.neg(word_bdds[k])
            q = bdd.apply(0, q, lit_node)
            if q == 0:
                return None
        m = bdd.any_model(q, input_levels_ordered)
        return decode_I_model(m) if m is not None else None

    part_ce = bdd.any_model(part_bound_violation, input_levels_ordered)
    wrap_ce = bdd.any_model(wrap_violation, input_levels_ordered)
    missing_x_model = bdd.any_model(bdd.neg(covered_x), x_levels_sorted)
    first_missing_x = decode_X_model(missing_x_model) if missing_x_model is not None else None
    first_missing_alt = any_encoding_for_x(first_missing_x) if first_missing_x is not None else None

    return {
        "obddNodeCount": len(bdd.nodes),
        "rawAdmittedCount": raw_admitted_count,
        "validAdmittedCount": valid_admitted_count,
        "coveredDomainCount": covered_count,
        "missingDomainCount": missing_count,
        "partBoundsHold": part_bound_violation == 0,
        "partBoundsCounterexample": decode_I_model(part_ce) if part_ce is not None else None,
        "individualGuardLiteralsPresent": {
            "cycleLowerBound": has_pure_c_low,
            "cycleUpperBound": has_pure_c_high,
            "positionBound": has_pure_p_bound,
            "unitBounds": has_pure_u_bounds,
        },
        "noUnintendedWrapHolds": wrap_violation == 0,
        "wrapCounterexample": decode_I_model(wrap_ce) if wrap_ce is not None else None,
        "wholeDomainCovered": covered_x == 1 and missing_count == 0,
        "firstMissingInput": str(first_missing_x) if first_missing_x is not None else None,
        "firstMissingAlternativeEncoding": first_missing_alt,
        "anyEncodingForX": any_encoding_for_x,
    }


def verify(
    request_path: Path,
    certificate_path: Path,
    *,
    math_core_override: Path | None = None,
    allow_unpinned_source: bool = False,
) -> dict[str, Any]:
    """Execute the full independent consumer verification pipeline."""
    t0 = time.perf_counter()
    try:
        req_bytes = request_path.read_bytes()
        cert_bytes = certificate_path.read_bytes()
    except OSError as exc:
        return {
            "status": "rejected",
            "rejectionKind": "malformed_evidence",
            "firstFailedCheck": "io-read",
            "reason": str(exc),
            "elapsedMs": round((time.perf_counter() - t0) * 1000.0, 3),
        }

    try:
        try:
            req = json.loads(req_bytes.decode("utf-8"))
        except Exception as exc:
            raise Rejection("malformed_evidence", "request-json-parse", f"invalid request JSON: {exc}") from exc
        try:
            cert = json.loads(cert_bytes.decode("utf-8"))
        except Exception as exc:
            raise Rejection("malformed_evidence", "certificate-json-parse", f"invalid certificate JSON: {exc}") from exc

        if not isinstance(cert, dict) or cert.get("schema") != CERT_SCHEMA:
            raise Rejection("malformed_evidence", "certificate-schema", f"expected certificate schema {CERT_SCHEMA!r}")

        derived = derive_from_request(req)
        req_sha = sha256_bytes(req_bytes)

        # Load mathCore early (if well-formed) so even attribution/branch failures can include semantic diagnosis
        math_core: dict[str, Any] | None = None
        if "mathCore" in cert and "mathCorePath" in cert:
            raise Rejection("malformed_evidence", "certificate-schema", "specify either mathCore or mathCorePath, not both")
        if "mathCore" in cert:
            if not isinstance(cert["mathCore"], dict):
                raise Rejection("malformed_evidence", "certificate-schema", "mathCore must be object")
            math_core = cert["mathCore"]
        elif "mathCorePath" in cert:
            mc_rel = cert["mathCorePath"]
            if not isinstance(mc_rel, str) or not mc_rel:
                raise Rejection("malformed_evidence", "certificate-schema", "mathCorePath must be non-empty string")
            mc_path = math_core_override or (certificate_path.parent / mc_rel)
            try:
                math_core = json.loads(mc_path.read_bytes().decode("utf-8"))
            except Exception as exc:
                raise Rejection("malformed_evidence", "math-core-load", f"cannot load mathCorePath {mc_path}: {exc}") from exc
        else:
            raise Rejection("malformed_evidence", "certificate-schema", "certificate missing mathCore / mathCorePath")

        mc_sha = sha256_bytes(canonical_json_bytes(math_core))
        if cert.get("mathCoreSha256") != mc_sha:
            raise Rejection(
                "malformed_evidence",
                "math-core-digest",
                f"mathCoreSha256 mismatch: expected {mc_sha}, certificate has {cert.get('mathCoreSha256')!r}",
            )

        # Parse and validate circuit & Tseitin CNF integrity first so malformed circuits are always classified as malformed_evidence
        parsed_circuit = parse_and_validate_math_core(math_core, derived["width"], len(derived["units"]))

        # Check 1: Request binding
        if cert.get("requestSha256") != req_sha or cert.get("requestId") != req.get("requestId"):
            raise Rejection(
                "provenance_or_attribution_failure",
                "request-binding",
                "certificate requestId or requestSha256 does not match caller request",
                {
                    "expectedRequestId": req.get("requestId"),
                    "certificateRequestId": cert.get("requestId"),
                    "expectedRequestSha256": req_sha,
                    "certificateRequestSha256": cert.get("requestSha256"),
                },
            )

        complete_circuit_sha = sha256_bytes(canonical_json_bytes(math_core["circuit"]))

        # Check 2: Source provenance & caller-owned baseline circuit binding
        prov = cert.get("sourceProvenance")
        if not isinstance(prov, dict):
            raise Rejection("malformed_evidence", "source-binding", "certificate missing sourceProvenance object")
        unmod_map = prov.get("unmodifiedSourceSha256")
        ws_git_map = prov.get("workspaceGitObjects")
        ws_base_rev = prov.get("workspaceBaseRevision")
        cert_trial_rev = prov.get("trialRevision")
        exec_cycles_sha = prov.get("executedCyclesRsSha256")
        instr = prov.get("instrumentation")
        if (
            not isinstance(unmod_map, dict)
            or not isinstance(ws_git_map, dict)
            or not isinstance(ws_base_rev, str)
            or len(ws_base_rev) != 40
            or any(ch not in "0123456789abcdef" for ch in ws_base_rev)
            or not isinstance(cert_trial_rev, str)
            or not isinstance(exec_cycles_sha, str)
            or not isinstance(instr, dict)
        ):
            raise Rejection("malformed_evidence", "source-binding", "sourceProvenance missing or malformed provenance fields")

        # Validate transcript-selection observations & internal instrumentation consistency in all modes:
        tmode = instr.get("transcriptModeDisablesSelection")
        if (
            not isinstance(tmode, dict)
            or set(tmode.keys()) != {"hasRoomForWithoutTranscript", "hasRoomForWithTranscript"}
            or tmode.get("hasRoomForWithoutTranscript") is not True
            or tmode.get("hasRoomForWithTranscript") is not False
        ):
            raise Rejection(
                "provenance_or_attribution_failure",
                "source-binding",
                "instrumentation.transcriptModeDisablesSelection disagrees with Blaster::has_room_for transcript rule",
                {"transcriptModeDisablesSelection": tmode},
            )
        if (
            instr.get("ordinaryBlasterMatchesRecorded") is not True
            or instr.get("instrumentedCnfSha256") != parsed_circuit["emittedCnfSha256"]
            or instr.get("instrumentedCompleteCircuitSha256") != complete_circuit_sha
            or instr.get("cnfByteForByteIdentical")
            != (
                instr.get("unmodifiedCnfSha256") is not None
                and instr.get("unmodifiedCnfSha256") == parsed_circuit["emittedCnfSha256"]
            )
            or instr.get("completeCircuitByteForByteIdentical")
            != (
                instr.get("unmodifiedCompleteCircuitSha256") is not None
                and instr.get("unmodifiedCompleteCircuitSha256") == complete_circuit_sha
            )
        ):
            raise Rejection(
                "provenance_or_attribution_failure",
                "source-binding",
                "inconsistent instrumentation CNF/circuit digests or missing ordinary Blaster::new() parity",
            )

        pinned_binding = req.get("sourceBinding", {})
        baseline_cap = req.get("baselineCapture")
        if not allow_unpinned_source:
            if not isinstance(baseline_cap, dict) or not isinstance(pinned_binding, dict):
                raise Rejection("malformed_evidence", "request-schema", "request missing caller-owned sourceBinding or baselineCapture")
            if cert_trial_rev != req.get("trialRevision"):
                raise Rejection(
                    "provenance_or_attribution_failure",
                    "source-binding",
                    f"sourceProvenance.trialRevision {cert_trial_rev!r} does not match pinned {req.get('trialRevision')!r}",
                )
            expected_sha_map = {
                rel_path: spec["sha256"]
                for rel_path, spec in pinned_binding.items()
                if isinstance(spec, dict) and "sha256" in spec
            }
            expected_git_map = {
                rel_path: spec["gitObject"]
                for rel_path, spec in pinned_binding.items()
                if isinstance(spec, dict) and "gitObject" in spec
            }
            if set(unmod_map.keys()) != set(expected_sha_map.keys()):
                raise Rejection(
                    "provenance_or_attribution_failure",
                    "source-binding",
                    "unmodifiedSourceSha256 key set does not match caller request sourceBinding",
                )
            for rel_path, want_sha in expected_sha_map.items():
                if unmod_map.get(rel_path) != want_sha:
                    raise Rejection(
                        "provenance_or_attribution_failure",
                        "source-binding",
                        f"unmodified source digest mismatch for {rel_path}",
                        {"expected": want_sha, "actual": unmod_map.get(rel_path)},
                    )
            if set(ws_git_map.keys()) != set(expected_git_map.keys()):
                raise Rejection(
                    "provenance_or_attribution_failure",
                    "source-binding",
                    "workspaceGitObjects key set does not match caller request sourceBinding",
                )
            for rel_path, want_oid in expected_git_map.items():
                if ws_git_map.get(rel_path) != want_oid:
                    raise Rejection(
                        "provenance_or_attribution_failure",
                        "source-binding",
                        f"pinned Git object mismatch for {rel_path}",
                        {"expected": want_oid, "actual": ws_git_map.get(rel_path)},
                    )

            pinned_cycles_sha = pinned_binding["lib/src/bmc/bits/cycles.rs"]["sha256"]
            allowed_exec_shas = expected_instrumented_cycles_sha256(pinned_cycles_sha)
            if exec_cycles_sha not in allowed_exec_shas:
                raise Rejection(
                    "provenance_or_attribution_failure",
                    "source-binding",
                    "executedCyclesRsSha256 is neither the pinned cycles.rs nor its verified trace-only instrumentation",
                    {
                        "pinnedCyclesSha256": pinned_cycles_sha,
                        "allowedExecutedSha256": sorted(allowed_exec_shas),
                        "executedCyclesSha256": exec_cycles_sha,
                    },
                )
            # Compare BOTH instrumentation CNF digests and BOTH complete circuit digests against caller-owned baselineCapture
            want_circ_sha = baseline_cap.get("completeCircuitSha256")
            want_cnf_sha = baseline_cap.get("emittedCnfSha256")
            if (
                complete_circuit_sha != want_circ_sha
                or parsed_circuit["emittedCnfSha256"] != want_cnf_sha
                or instr.get("cnfByteForByteIdentical") is not True
                or instr.get("completeCircuitByteForByteIdentical") is not True
                or instr.get("unmodifiedCnfSha256") != want_cnf_sha
                or instr.get("instrumentedCnfSha256") != want_cnf_sha
                or instr.get("unmodifiedCompleteCircuitSha256") != want_circ_sha
                or instr.get("instrumentedCompleteCircuitSha256") != want_circ_sha
            ):
                raise Rejection(
                    "provenance_or_attribution_failure",
                    "source-binding",
                    "complete circuit or CNF digest differs from caller-owned baseline capture",
                    {
                        "expectedCompleteCircuitSha256": want_circ_sha,
                        "actualCompleteCircuitSha256": complete_circuit_sha,
                        "expectedCnfSha256": want_cnf_sha,
                        "actualCnfSha256": parsed_circuit["emittedCnfSha256"],
                    },
                )

        # Check 3: Complete obligation inventory check (before trusting any claim)
        claimed_obs = cert.get("claimedObligations")
        if not isinstance(claimed_obs, list) or not all(isinstance(k, str) for k in claimed_obs):
            raise Rejection("malformed_evidence", "obligation-inventory", "claimedObligations must be list of strings")
        claimed_set = set(claimed_obs)
        if len(claimed_set) != len(claimed_obs):
            raise Rejection("malformed_evidence", "obligation-inventory", "duplicate entries in claimedObligations")
        for req_ob in derived["requiredObligations"]:
            if req_ob not in claimed_set:
                raise Rejection(
                    "incomplete_obligations",
                    f"obligation-inventory:{req_ob}",
                    f"certificate omits required obligation {req_ob!r}",
                    {"missingObligation": req_ob, "requiredCount": len(derived["requiredObligations"])},
                )
        extra_obs = sorted(claimed_set - set(derived["requiredObligations"]))
        if extra_obs:
            raise Rejection(
                "malformed_evidence",
                "obligation-inventory",
                f"certificate contains unrecognized obligations: {extra_obs}",
            )

        # Check 4: Branch execution trace check (recomputing frame math independently)
        btrace = cert.get("branchTrace")
        if not isinstance(btrace, dict) or not isinstance(btrace.get("frames"), list) or not btrace["frames"]:
            raise Rejection("malformed_evidence", "branch-trace", "branchTrace.frames must be non-empty list")

        frames = btrace["frames"]
        f0 = frames[0]
        if not isinstance(f0, dict):
            raise Rejection("malformed_evidence", "branch-trace", "branchTrace.frames[0] must be object")

        exp0 = derived["expectedFrames"][0]
        f0_offset = parse_int(f0.get("offset"), "frames[0].offset")
        f0_size = parse_int(f0.get("size"), "frames[0].size")
        f0_width = parse_int(f0.get("width"), "frames[0].width")
        if (f0_width, f0_size, f0_offset) != (exp0["width"], exp0["size"], exp0["offset"]):
            raise Rejection(
                "provenance_or_attribution_failure",
                "branch-trace",
                f"trace entry (width={f0_width}, size={f0_size}, offset={f0_offset}) does not match request "
                f"(width={exp0['width']}, size={exp0['size']}, offset={exp0['offset']})",
            )

        # Verify each recorded frame's arithmetic and check whether actual branch decision matches specification
        if len(frames) != len(derived["expectedFrames"]) or btrace.get("entryBranch") != derived["expectedBranch"]:
            # Distinguish an attribution lie vs an actual faulty producer branch execution (e.g. missing origin guard):
            sem_diag = analyze_semantics_obdd(parsed_circuit, derived, derived["effectiveFrame"])
            del sem_diag["anyEncodingForX"]
            actual_action = f0.get("action")
            if f0_offset == exp0["offset"] and actual_action == "emit_direct" and exp0["action"] == "fallback_to_zero":
                raise Rejection(
                    "semantic_failure",
                    "branch-trace",
                    f"encoder executed {actual_action!r} instead of required {exp0['action']!r} "
                    f"(scaled origin {exp0['origin']} is outside signed 64-bit range)",
                    {"expectedBranch": derived["expectedBranch"], "observedFrames": frames, "semanticDiagnosis": sem_diag},
                )
            raise Rejection(
                "provenance_or_attribution_failure",
                "branch-trace",
                f"branchTrace {btrace.get('entryBranch')!r} ({len(frames)} frames) does not match expected "
                f"{derived['expectedBranch']!r} ({len(derived['expectedFrames'])} frames)",
                {"expectedBranch": derived["expectedBranch"], "semanticDiagnosis": sem_diag},
            )

        for idx, (obs_f, exp_f) in enumerate(zip(frames, derived["expectedFrames"])):
            if not isinstance(obs_f, dict) or not isinstance(obs_f.get("ends"), list) or len(obs_f["ends"]) != 2:
                raise Rejection("malformed_evidence", "branch-trace", f"frames[{idx}] malformed object or ends")
            if not isinstance(obs_f.get("units"), list) or len(obs_f["units"]) != len(exp_f["units"]):
                raise Rejection("malformed_evidence", "branch-trace", f"frames[{idx}].units count mismatch")
            obs_units = [
                {
                    "size": parse_int(u.get("size"), "unit.size"),
                    "constant": parse_int(u.get("constant"), "unit.constant"),
                    "wordCount": parse_int(u.get("wordCount"), "unit.wordCount"),
                }
                for u in obs_f["units"]
                if isinstance(u, dict)
            ]
            if len(obs_units) != len(exp_f["units"]):
                raise Rejection("malformed_evidence", "branch-trace", f"frames[{idx}].units malformed")
            checks = [
                ("depth", parse_int(obs_f.get("depth"), "depth"), exp_f["depth"]),
                ("width", parse_int(obs_f.get("width"), "width"), exp_f["width"]),
                ("least", parse_int(obs_f.get("least"), "least"), exp_f["least"]),
                ("most", parse_int(obs_f.get("most"), "most"), exp_f["most"]),
                ("size", parse_int(obs_f.get("size"), "size"), exp_f["size"]),
                ("offset", parse_int(obs_f.get("offset"), "offset"), exp_f["offset"]),
                ("units", obs_units, exp_f["units"]),
                ("ends", (parse_int(obs_f["ends"][0], "ends[0]"), parse_int(obs_f["ends"][1], "ends[1]")), exp_f["ends"]),
                ("first", parse_int(obs_f.get("first"), "first"), exp_f["first"]),
                ("last", parse_int(obs_f.get("last"), "last"), exp_f["last"]),
                ("origin", parse_int(obs_f.get("origin"), "origin"), exp_f["origin"]),
                ("terms", parse_int(obs_f.get("terms"), "terms"), exp_f["terms"]),
                ("firstLastWithinWidth", obs_f.get("firstLastWithinWidth"), exp_f["firstLastWithinWidth"]),
                ("originWithinWidth", obs_f.get("originWithinWidth"), exp_f["originWithinWidth"]),
                ("termsWithinLimit", obs_f.get("termsWithinLimit"), exp_f["termsWithinLimit"]),
                ("action", obs_f.get("action"), exp_f["action"]),
            ]
            for key, got, want in checks:
                if got != want:
                    raise Rejection(
                        "provenance_or_attribution_failure",
                        "branch-trace",
                        f"frames[{idx}].{key} mismatch: got {got!r}, expected {want!r}",
                    )

        # Check complete mathCore effectiveShape (including domain, size, units, offset, first, last) matches terminal frame
        norm_eff = parsed_circuit["normalizedEffectiveShape"]
        eff_exp = derived["effectiveFrame"]
        expected_terminal_shape = {
            "width": eff_exp["width"],
            "least": eff_exp["least"],
            "most": eff_exp["most"],
            "size": eff_exp["size"],
            "offset": eff_exp["offset"],
            "units": eff_exp["units"],
            "first": eff_exp["first"],
            "last": eff_exp["last"],
        }
        for key in ("width", "least", "most", "size", "offset", "units", "first", "last"):
            if norm_eff[key] != expected_terminal_shape[key]:
                raise Rejection(
                    "provenance_or_attribution_failure",
                    "branch-trace",
                    f"mathCore.effectiveShape.{key} mismatch against terminal branchTrace frame: "
                    f"got {norm_eff[key]!r}, expected {expected_terminal_shape[key]!r}",
                )

        # Check 5 & 6: Symbolic OBDD analysis of part-domain-bounds, no-unintended-wrap, and whole-domain-coverage
        sem = analyze_semantics_obdd(parsed_circuit, derived, eff_exp)
        any_encoding_for_x = sem.pop("anyEncodingForX")

        if not sem["partBoundsHold"]:
            raise Rejection(
                "semantic_failure",
                "part-domain-bounds",
                "admitted assignment violates part bounds (0 <= p < size or 0 <= unit_part < unit_size)",
                {"counterexample": sem["partBoundsCounterexample"], "semanticSummary": sem},
            )
        guards_present = sem["individualGuardLiteralsPresent"]
        if not all(guards_present.values()):
            missing_guards = [k for k, ok in guards_present.items() if not ok]
            raise Rejection(
                "semantic_failure",
                "part-domain-bounds",
                f"conditions array omits individual range guard literal(s) required by Bounds: {missing_guards}",
                {"individualGuardLiteralsPresent": guards_present},
            )

        if not sem["noUnintendedWrapHolds"]:
            ce = sem["wrapCounterexample"]
            c_ce = int(ce["c"])
            p_ce = int(ce["p"])
            u_ce = [int(v) for v in ce["units"]]
            sim_ce = simulate_concrete(parsed_circuit, c_ce, p_ce, u_ce)
            exact_z = reconstruct_exact_int(c_ce, p_ce, u_ce, eff_exp)
            raise Rejection(
                "semantic_failure",
                "no-unintended-wrap",
                f"admitted assignment wraps in 64-bit arithmetic: exact integer {exact_z} != 64-bit word {sim_ce['wordValue']}",
                {"counterexample": ce, "exactInteger": str(exact_z), "word64": str(sim_ce["wordValue"])},
            )

        # Check 7..11: Mandatory anchor witnesses (MIN, -1, 0, 1, MAX) evaluated concretely + alternative ruling-out
        witness_map = math_core.get("anchorWitnesses")
        if not isinstance(witness_map, dict):
            raise Rejection("malformed_evidence", "anchor-witnesses", "mathCore.anchorWitnesses must be object")

        verified_anchors: dict[str, Any] = {}
        for pt in derived["anchors"]:
            pt_key = str(pt)
            ob_name = f"anchor-witness:{pt_key}"
            w_entry = witness_map.get(pt_key)
            if not isinstance(w_entry, dict) or not isinstance(w_entry.get("units"), list):
                raise Rejection("malformed_evidence", ob_name, f"missing or malformed anchor witness for {pt_key}")
            c_val = parse_int(w_entry.get("c"), f"anchor[{pt_key}].c")
            p_val = parse_int(w_entry.get("p"), f"anchor[{pt_key}].p")
            u_vals = [parse_int(v, f"anchor[{pt_key}].units[]") for v in w_entry["units"]]

            sim = simulate_concrete(parsed_circuit, c_val, p_val, u_vals)
            exact_z = reconstruct_exact_int(c_val, p_val, u_vals, eff_exp)
            bounds_ok = (0 <= p_val < eff_exp["size"]) and all(
                0 <= uv < us["size"] for uv, us in zip(u_vals, eff_exp["units"])
            )
            if (
                not sim.get("representableInBits")
                or not sim.get("admitted")
                or not bounds_ok
                or sim.get("wordValue") != pt
                or exact_z != pt
            ):
                alt = any_encoding_for_x(pt)
                raise Rejection(
                    "semantic_failure",
                    ob_name,
                    f"anchor {pt_key} failed concrete verification; alternativeEncodingsExist={alt is not None}",
                    {
                        "anchor": pt_key,
                        "suppliedWitness": {"c": str(c_val), "p": p_val, "units": u_vals},
                        "simulation": sim,
                        "exactInteger": str(exact_z),
                        "alternativeEncodingsExist": alt is not None,
                        "alternativeEncoding": alt,
                        "lossConfirmed": alt is None,
                    },
                )
            exp_floor = floor_witness_for_x(pt, eff_exp)
            verified_anchors[pt_key] = {
                "c": str(c_val),
                "p": p_val,
                "units": u_vals,
                "matchesCanonicalFloorWitness": (
                    c_val == exp_floor["c"] and p_val == exp_floor["p"] and u_vals == exp_floor["units"]
                ),
            }

        # Check 12: Whole-domain coverage across all 2^64 signed 64-bit values
        if not sem["wholeDomainCovered"]:
            lost_x = int(sem["firstMissingInput"])
            alt = sem["firstMissingAlternativeEncoding"]
            raise Rejection(
                "semantic_failure",
                "whole-domain-coverage",
                f"incomplete domain coverage: {sem['missingDomainCount']} of 2^64 inputs unrepresentable "
                f"(first missing x = {lost_x}, alternativeEncodingsExist={alt is not None})",
                {
                    "coveredDomainCount": str(sem["coveredDomainCount"]),
                    "missingDomainCount": str(sem["missingDomainCount"]),
                    "firstMissingInput": str(lost_x),
                    "alternativeEncodingsExist": alt is not None,
                    "lossConfirmed": alt is None,
                },
            )

        # Cross-check producer-controlled summary metadata against recomputed truths
        pmeta = cert.get("producerMetadata")
        if not isinstance(pmeta, dict):
            raise Rejection("malformed_evidence", "metadata-consistency", "certificate missing producerMetadata object")
        expected_meta = {
            "claimedBranch": derived["expectedBranch"],
            "claimedAdmittedCount": str(sem["validAdmittedCount"]),
            "claimedCoveredCount": str(sem["coveredDomainCount"]),
            "claimedMissingCount": str(sem["missingDomainCount"]),
            "claimedNoUnintendedWrap": True,
        }
        for mk_key, want_val in expected_meta.items():
            if pmeta.get(mk_key) != want_val:
                raise Rejection(
                    "provenance_or_attribution_failure",
                    "metadata-consistency",
                    f"producerMetadata.{mk_key}={pmeta.get(mk_key)!r} disagrees with recomputed {want_val!r}",
                    {"field": mk_key, "claimed": pmeta.get(mk_key), "recomputed": want_val},
                )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "status": "accepted",
            "requestId": req["requestId"],
            "requestSha256": req_sha,
            "mathCoreSha256": mc_sha,
            "mathCoreSharedViaPath": "mathCorePath" in cert,
            "sourceBindingMode": "unpinned_override" if allow_unpinned_source else "pinned_verified",
            "verifiedBranch": derived["expectedBranch"],
            "effectiveOffset": str(eff_exp["offset"]),
            "effectiveCycleRange": [str(eff_exp["first"]), str(eff_exp["last"])],
            "obligationsRequired": len(derived["requiredObligations"]),
            "obligationsDischarged": derived["requiredObligations"],
            "circuitStats": {
                "maxVar": parsed_circuit["maxVar"],
                "gateCount": len(parsed_circuit["gates"]),
                "clauseCount": parsed_circuit["clauseCount"],
                "emittedCnfSha256": parsed_circuit["emittedCnfSha256"],
                "completeCircuitSha256": complete_circuit_sha,
                "obddNodeCount": sem["obddNodeCount"],
            },
            "coverageProof": {
                "domainWidth": derived["width"],
                "admittedAssignmentCount": str(sem["validAdmittedCount"]),
                "coveredDomainCount": str(sem["coveredDomainCount"]),
                "missingDomainCount": str(sem["missingDomainCount"]),
                "bijectiveOnDomain": sem["validAdmittedCount"] == (1 << derived["width"]) == sem["coveredDomainCount"],
                "noUnintendedWrap": True,
                "verifiedAnchors": verified_anchors,
            },
            "elapsedMs": elapsed_ms,
        }

    except Rejection as rej:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "status": "rejected",
            "rejectionKind": rej.kind,
            "firstFailedCheck": rej.check,
            "reason": rej.reason,
            "details": rej.details,
            "elapsedMs": elapsed_ms,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Independent cycle-coverage certificate consumer (Q117).")
    parser.add_argument("--request", required=True, type=Path, help="Path to external caller request JSON.")
    parser.add_argument("--certificate", required=True, type=Path, help="Path to producer certificate JSON.")
    parser.add_argument("--math-core", type=Path, default=None, help="Optional override path for shared mathCore JSON.")
    parser.add_argument(
        "--allow-unpinned-source",
        action="store_true",
        help="Skip pinned source SHA-256 check to evaluate mutant semantics independently of source digest changes.",
    )
    parser.add_argument("--json", action="store_true", help="Print full JSON result.")
    args = parser.parse_args(argv)

    result = verify(
        args.request,
        args.certificate,
        math_core_override=args.math_core,
        allow_unpinned_source=args.allow_unpinned_source,
    )
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        if result["status"] == "accepted":
            print(
                f"ACCEPTED {result['requestId']} · branch={result['verifiedBranch']} "
                f"· obligations={result['obligationsRequired']} · covered={result['coverageProof']['coveredDomainCount']}/2^64 "
                f"· cnf={result['circuitStats']['emittedCnfSha256'][:16]}… · {result['elapsedMs']} ms"
            )
        else:
            print(
                f"REJECTED [{result['rejectionKind']}] firstFailedCheck={result['firstFailedCheck']} "
                f"· {result['reason']} ({result['elapsedMs']} ms)"
            )

    if result["status"] == "accepted":
        return 0
    return 2 if result["rejectionKind"] == "malformed_evidence" else 1


if __name__ == "__main__":
    raise SystemExit(main())
