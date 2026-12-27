#!/usr/bin/env python3
"""Core packet verifier, pure-Python gate-cone SAT solver, and 64-bit captured-relation builder
for Q141 (`verification/experiments/probe-admission`).

Enforces unconditional consistency checks on deciding-pass identity, completeness of the main
check's deciding pass list, path coverage, 64-bit `J`/`long` slot binding, gate-cone integrity,
and vacuity-probe linkage BEFORE solver access. Polarity flips and witness overrides are strictly
labeled `CONTROL_QUERY_ONLY` (`control_only: True`), and `CONFIRMED_FALSE_PRODUCTION_VERDICT`
is never inferred from a boolean flag, disposable mutation, or synthetic control packet.
"""

from __future__ import annotations

import string
import time
from typing import Any

TRUE_LIT = 1
FALSE_LIT = -1
MASK_64 = (1 << 64) - 1
SIGN_64 = 1 << 63
HEX_DIGITS = set(string.hexdigits)

COVERED_PRECONDITIONS = [
    "single static method over a signed 64-bit long parameter in slot 0 (descriptor `(J)...`)",
    "non-empty `--assume` guard expressed in the tool's parameter expression language (no target self-call, not externally javac-compiled, no object receiver/setup preconditions)",
    "main proof finished with Verdict::Verified and identified complete deciding pass(es) matching main PropertyHarness.class SHA-256 with zero unaccounted paths",
    "deciding-pass input-relation gate cone contains only well-formed propositional Input / And / Xor / Ite definitions covering every parameter and path literal",
    "at least one feasible call-entry path reached the target invocation PC in PropertyHarness.check before entering the callee (excluding target-body and failed-assertion literals)",
    "vacuity probe finished on a distinct linked check with matching probe PropertyHarness.class SHA-256, Verdict::Violation, and explicitly populated `raw_inputs[0]` before string rendering",
]

COVERAGE_NOTE = (
    "Admitting one probe witness checks only that this typed witness is representable "
    "in the deciding pass; it never establishes full domain coverage."
)


def is_valid_sha256_hex(val: Any) -> bool:
    return isinstance(val, str) and len(val) == 64 and all(ch in HEX_DIGITS for ch in val)


def to_u64(val: int) -> int:
    return val & MASK_64


def to_i64(val: int) -> int:
    u = val & MASK_64
    return u - (1 << 64) if (u & SIGN_64) else u


def format_u64_hex(val: int) -> str:
    return f"0x{to_u64(val):016x}"


def i64_to_lsb_bits(val: int, width: int = 64) -> list[int]:
    u = to_u64(val)
    return [(u >> k) & 1 for k in range(width)]


def build_equality_assumptions(
    param_lits: list[int],
    witness_i64: int,
    *,
    flip_polarity_bit: int | None = None,
) -> list[int]:
    """Constrain `param_lits[k]` (LSB first) to match two's-complement bit `k` of `witness_i64`."""
    if len(param_lits) != 64:
        raise ValueError(f"expected 64 parameter literals, got {len(param_lits)}")
    u = to_u64(witness_i64)
    eq_lits: list[int] = []
    for k, lit in enumerate(param_lits):
        want_one = ((u >> k) & 1) == 1
        if flip_polarity_bit == k:
            want_one = not want_one
        eq_lits.append(lit if want_one else -lit)
    return eq_lits


class PureSatSolver:
    """Self-contained watched-literal / iterative DPLL SAT solver with conflict budget support."""

    def __init__(self, preferred_decision_vars: list[int] | None = None) -> None:
        self.clauses: list[tuple[int, ...]] = []
        self.max_var: int = 1
        self.preferred_vars: list[int] = list(preferred_decision_vars or [])

    def add_clause(self, lits: list[int]) -> None:
        cleaned: list[int] = []
        seen: set[int] = set()
        for lit in lits:
            v = abs(lit)
            if v > self.max_var:
                self.max_var = v
            if -lit in seen:
                return
            if lit not in seen:
                seen.add(lit)
                cleaned.append(lit)
        self.clauses.append(tuple(cleaned))

    def solve(
        self,
        assumptions: list[int],
        *,
        conflict_budget: int | None = None,
        force_unknown: bool = False,
    ) -> tuple[bool | None, dict[int, bool], int]:
        if force_unknown:
            return None, {}, 0

        for lit in assumptions:
            if abs(lit) > self.max_var:
                self.max_var = abs(lit)

        n_vars = self.max_var
        assign = [-1] * (n_vars + 1)
        trail: list[int] = []

        total_lit_slots = 2 * n_vars + 2
        watches: list[list[int]] = [[] for _ in range(total_lit_slots)]
        unit_clauses: list[int] = []

        def lit_slot(lit: int) -> int:
            return lit if lit > 0 else n_vars - lit

        def lit_val(lit: int) -> int:
            v = assign[abs(lit)]
            if v == -1:
                return -1
            return v if lit > 0 else (1 - v)

        all_clauses = list(self.clauses) + [(a,) for a in assumptions]
        watched_pair: list[list[int]] = []

        for cid, cl in enumerate(all_clauses):
            if len(cl) == 0:
                return False, {}, 0
            if len(cl) == 1:
                unit_clauses.append(cl[0])
                watched_pair.append([cl[0], cl[0]])
            else:
                w0, w1 = cl[0], cl[1]
                watched_pair.append([w0, w1])
                watches[lit_slot(w0)].append(cid)
                watches[lit_slot(w1)].append(cid)

        prop_q: list[int] = []

        def enqueue(lit: int) -> bool:
            cur = lit_val(lit)
            if cur == 1:
                return True
            if cur == 0:
                return False
            var = abs(lit)
            assign[var] = 1 if lit > 0 else 0
            trail.append(var)
            prop_q.append(lit)
            return True

        def propagate() -> bool:
            while prop_q:
                falsified = -prop_q.pop()
                slot = lit_slot(falsified)
                cids = watches[slot]
                watches[slot] = []
                i = 0
                n_cids = len(cids)
                while i < n_cids:
                    cid = cids[i]
                    i += 1
                    pair = watched_pair[cid]
                    if pair[0] == falsified:
                        pair[0], pair[1] = pair[1], pair[0]
                    other = pair[0]
                    if lit_val(other) == 1:
                        watches[slot].append(cid)
                        continue
                    cl = all_clauses[cid]
                    replaced = False
                    for cand in cl:
                        if cand != other and cand != falsified and lit_val(cand) != 0:
                            pair[1] = cand
                            watches[lit_slot(cand)].append(cid)
                            replaced = True
                            break
                    if replaced:
                        continue
                    watches[slot].append(cid)
                    if lit_val(other) == 0:
                        while i < n_cids:
                            watches[slot].append(cids[i])
                            i += 1
                        prop_q.clear()
                        return False
                    if not enqueue(other):
                        while i < n_cids:
                            watches[slot].append(cids[i])
                            i += 1
                        prop_q.clear()
                        return False
            return True

        for u in unit_clauses:
            if not enqueue(u):
                return False, {}, 0
        if not propagate():
            return False, {}, 0

        seen_order: set[int] = set()
        decision_order: list[int] = []
        for v in self.preferred_vars:
            if 1 <= v <= n_vars and v not in seen_order:
                seen_order.add(v)
                decision_order.append(v)
        for v in range(2, n_vars + 1):
            if v not in seen_order:
                decision_order.append(v)

        def pick_unassigned(start_idx: int) -> tuple[int | None, int]:
            for idx in range(start_idx, len(decision_order)):
                v = decision_order[idx]
                if assign[v] == -1:
                    return v, idx
            return None, len(decision_order)

        first_var, first_idx = pick_unassigned(0)
        if first_var is None:
            model = {v: bool(assign[v]) for v in range(1, n_vars + 1) if assign[v] != -1}
            return True, model, 0

        if conflict_budget is not None and conflict_budget <= 0:
            return None, {}, 0

        stack: list[tuple[int, int, int, int]] = [(first_var, 0, len(trail), first_idx)]
        conflicts = 0

        while stack:
            var, phase, saved_len, ord_idx = stack.pop()
            while len(trail) > saved_len:
                uv = trail.pop()
                assign[uv] = -1

            if phase >= 2:
                continue

            stack.append((var, phase + 1, saved_len, ord_idx))
            chosen_lit = -var if phase == 0 else var
            if enqueue(chosen_lit) and propagate():
                nxt_var, nxt_idx = pick_unassigned(ord_idx + 1)
                if nxt_var is None:
                    model = {v: bool(assign[v]) for v in range(1, n_vars + 1) if assign[v] != -1}
                    return True, model, conflicts
                stack.append((nxt_var, 0, len(trail), nxt_idx))
            else:
                conflicts += 1
                if conflict_budget is not None and conflicts >= conflict_budget:
                    return None, {}, conflicts

        return False, {}, conflicts


class GateBuilder:
    """Builds exact `Def::Input / And / Xor / Ite` 2's-complement bit-blasted circuits matching `Blaster`."""

    def __init__(self) -> None:
        self.next_var: int = 2
        self.free_input_vars: list[int] = []
        self.gates: list[dict[str, Any]] = []
        self.unsupported_defs: list[dict[str, Any]] = []
        self._memo: dict[tuple[str, int, int, int], int] = {}

    def fresh_var(self) -> int:
        v = self.next_var
        self.next_var += 1
        self.free_input_vars.append(v)
        return v

    def fresh_bits(self, count: int) -> list[int]:
        return [self.fresh_var() for _ in range(count)]

    def constant(self, val: int, width: int = 64) -> list[int]:
        mask = (1 << width) - 1
        u = val & mask
        return [TRUE_LIT if ((u >> k) & 1) else FALSE_LIT for k in range(width)]

    def sext(self, bits: list[int], width: int) -> list[int]:
        sign = bits[-1] if bits else FALSE_LIT
        return list(bits) + [sign] * max(0, width - len(bits))

    def zext(self, bits: list[int], width: int) -> list[int]:
        return list(bits) + [FALSE_LIT] * max(0, width - len(bits))

    def and_(self, a: int, b: int) -> int:
        if a == FALSE_LIT or b == FALSE_LIT or a == -b:
            return FALSE_LIT
        if a == TRUE_LIT or a == b:
            return b
        if b == TRUE_LIT:
            return a
        x, y = (a, b) if a < b else (b, a)
        key = ("And", x, y, 0)
        if key in self._memo:
            return self._memo[key]
        v = self.next_var
        self.next_var += 1
        self.gates.append({"var": v, "kind": "And", "args": [x, y]})
        self._memo[key] = v
        return v

    def or_(self, a: int, b: int) -> int:
        return -self.and_(-a, -b)

    def all_(self, lits: list[int]) -> int:
        acc = TRUE_LIT
        for lit in lits:
            acc = self.and_(acc, lit)
        return acc

    def xor_(self, a: int, b: int) -> int:
        if a == FALSE_LIT:
            return b
        if b == FALSE_LIT:
            return a
        if a == TRUE_LIT:
            return -b
        if b == TRUE_LIT:
            return -a
        if a == b:
            return FALSE_LIT
        if a == -b:
            return TRUE_LIT
        sign = 1
        if a < 0:
            a = -a
            sign = -sign
        if b < 0:
            b = -b
            sign = -sign
        x, y = (a, b) if a < b else (b, a)
        key = ("Xor", x, y, 0)
        if key in self._memo:
            v = self._memo[key]
        else:
            v = self.next_var
            self.next_var += 1
            self.gates.append({"var": v, "kind": "Xor", "args": [x, y]})
            self._memo[key] = v
        return v if sign > 0 else -v

    def ite_(self, c: int, t: int, e: int) -> int:
        if c == TRUE_LIT or t == e:
            return t
        if c == FALSE_LIT:
            return e
        if t == TRUE_LIT and e == FALSE_LIT:
            return c
        if t == FALSE_LIT and e == TRUE_LIT:
            return -c
        if c < 0:
            c, t, e = -c, e, t
        key = ("Ite", c, t, e)
        if key in self._memo:
            return self._memo[key]
        v = self.next_var
        self.next_var += 1
        self.gates.append({"var": v, "kind": "Ite", "args": [c, t, e]})
        self._memo[key] = v
        return v

    def ite_bits(self, c: int, t: list[int], e: list[int]) -> list[int]:
        return [self.ite_(c, tb, eb) for tb, eb in zip(t, e, strict=True)]

    def add_with_carry(
        self, a: list[int], b: list[int], cin: int = FALSE_LIT
    ) -> tuple[list[int], int, int]:
        out: list[int] = []
        carry = cin
        carry_into_msb = cin
        n = len(a)
        for i in range(n):
            if i == n - 1:
                carry_into_msb = carry
            axb = self.xor_(a[i], b[i])
            s = self.xor_(axb, carry)
            ab = self.and_(a[i], b[i])
            c_axb = self.and_(carry, axb)
            carry = self.or_(ab, c_axb)
            out.append(s)
        return out, carry_into_msb, carry

    def add(self, a: list[int], b: list[int]) -> list[int]:
        return self.add_with_carry(a, b, FALSE_LIT)[0]

    def add_no_signed_overflow(self, a: list[int], b: list[int]) -> tuple[list[int], int]:
        s, c_in, c_out = self.add_with_carry(a, b, FALSE_LIT)
        overflow = self.xor_(c_in, c_out)
        return s, -overflow

    def eq_bits(self, a: list[int], b: list[int]) -> int:
        return self.all_([-self.xor_(x, y) for x, y in zip(a, b, strict=True)])

    def ult(self, a: list[int], b: list[int]) -> int:
        inv_b = [-bit for bit in b]
        _, _, cout = self.add_with_carry(a, inv_b, TRUE_LIT)
        return -cout

    def slt(self, a: list[int], b: list[int]) -> int:
        sa = list(a[:-1]) + [-a[-1]]
        sb = list(b[:-1]) + [-b[-1]]
        return self.ult(sa, sb)

    def sle(self, a: list[int], b: list[int]) -> int:
        return -self.slt(b, a)

    def mul_by_positive_const_checked(
        self, x: list[int], factor: int
    ) -> tuple[list[int], int]:
        if factor <= 0:
            raise ValueError("factor must be > 0")
        width = len(x)
        max_x = ((1 << (width - 1)) - 1) // factor
        min_x = (-(1 << (width - 1)) + (factor - 1)) // factor
        lo_bits = self.constant(min_x, width)
        hi_bits = self.constant(max_x, width)
        fits = self.and_(self.sle(lo_bits, x), self.sle(x, hi_bits))

        acc = self.constant(0, width)
        for bit_pos in range(factor.bit_length()):
            if (factor >> bit_pos) & 1:
                shifted = [FALSE_LIT] * bit_pos + x[: width - bit_pos]
                acc = self.add(acc, shifted)
        return acc, fits

    def add_unsupported_lazy_dummy(self) -> int:
        v = self.next_var
        self.next_var += 1
        self.unsupported_defs.append({"var": v, "kind": "Lazy", "index": 0})
        return v

    def to_gate_cone_record(self) -> dict[str, Any]:
        return {
            "total_blaster_variables": self.next_var - 1,
            "cone_variable_count": (
                len(self.free_input_vars) + len(self.gates) + len(self.unsupported_defs)
            ),
            "free_input_vars": list(self.free_input_vars),
            "gates": list(self.gates),
            "unsupported_defs": list(self.unsupported_defs),
        }


def evaluate_simple_long_guard(assume_text: str, millis: int) -> bool:
    """Independent Python evaluator for the supported synthetic `long millis` guard expressions."""
    expr = assume_text.strip()
    tokens: list[str] = []
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if expr[i : i + 2] == "&&":
            tokens.append(" and ")
            i += 2
        elif expr[i : i + 2] == "||":
            tokens.append(" or ")
            i += 2
        elif ch.isdigit():
            j = i
            while j < n and (expr[j].isdigit() or expr[j] == "_"):
                j += 1
            num_txt = expr[i:j].replace("_", "")
            if j < n and expr[j] in ("L", "l"):
                j += 1
            tokens.append(num_txt)
            i = j
        elif ch.isalpha() or ch == "_":
            j = i
            while j < n and (expr[j].isalnum() or expr[j] == "_"):
                j += 1
            ident = expr[i:j]
            if ident == "true":
                tokens.append("True")
            elif ident == "false":
                tokens.append("False")
            elif ident == "millis":
                tokens.append("millis")
            else:
                raise ValueError(f"unsupported identifier in guard: {ident!r}")
            i = j
        elif ch in "()+-<>!= ":
            tokens.append(ch)
            i += 1
        else:
            raise ValueError(f"unsupported character in guard: {ch!r}")
    py_expr = "".join(tokens)
    ans = eval(py_expr, {"__builtins__": {}}, {"millis": int(millis)})  # noqa: S307
    if not isinstance(ans, bool):
        raise ValueError(f"guard did not evaluate to bool: {assume_text!r}")
    return ans


def eval_cone_from_model(
    cone: dict[str, Any], orig_to_compact: dict[int, int], compact_model: dict[int, bool]
) -> dict[int, bool]:
    vals: dict[int, bool] = {1: True}
    for v in cone["free_input_vars"]:
        cv = orig_to_compact[v]
        vals[v] = bool(compact_model.get(cv, False))

    def lv(lit: int) -> bool:
        raw = vals.get(abs(lit), False)
        return (not raw) if lit < 0 else raw

    for g in cone["gates"]:
        kind = g["kind"]
        args = g["args"]
        if kind == "And":
            out = lv(args[0]) and lv(args[1])
        elif kind == "Xor":
            out = lv(args[0]) ^ lv(args[1])
        elif kind == "Ite":
            out = lv(args[1]) if lv(args[0]) else lv(args[2])
        else:
            raise ValueError(f"unexpected gate kind: {kind}")
        vals[g["var"]] = out
    return vals


def eval_word_i64_from_vals(word_lits: list[int], vals: dict[int, bool]) -> int:
    acc = 0
    for k, lit in enumerate(word_lits[:64]):
        raw = vals.get(abs(lit), False)
        bit = (not raw) if lit < 0 else raw
        if bit:
            acc |= 1 << k
    if 0 < len(word_lits) < 64:
        slit = word_lits[-1]
        sraw = vals.get(abs(slit), False)
        sbit = (not sraw) if slit < 0 else sraw
        if sbit:
            acc |= MASK_64 ^ ((1 << len(word_lits)) - 1)
    return to_i64(acc)


def _validate_pass_cone_and_slots(dp: dict[str, Any]) -> tuple[dict[str, Any] | None, str, str]:
    cone = dp.get("gate_cone")
    if not isinstance(cone, dict):
        return None, "malformed_gate_cone", f"Deciding pass `{dp.get('pass_id')}` lacks gate_cone."
    unsupported_defs = cone.get("unsupported_defs") or []
    if unsupported_defs:
        return (
            None,
            "unsupported_gate_kind_in_input_cone",
            f"Deciding pass `{dp['pass_id']}` input relation depends on non-propositional gate defs ({unsupported_defs}); withholding loss conclusion.",
        )

    slots = dp.get("input_slots")
    if not isinstance(slots, list) or len(slots) != 1:
        return (
            None,
            "invalid_slot_binding",
            f"Deciding pass `{dp['pass_id']}` must bind exactly 1 64-bit `long` slot 0.",
        )
    slot0 = slots[0]
    param_lits = slot0.get("param_lits")
    if (
        slot0.get("slot") != 0
        or slot0.get("descriptor") != "J"
        or slot0.get("java_type") != "long"
        or slot0.get("bit_width") != 64
        or not isinstance(param_lits, list)
        or len(param_lits) != 64
        or any(not isinstance(x, int) or isinstance(x, bool) or x == 0 for x in param_lits)
    ):
        return (
            None,
            "invalid_slot_binding",
            f"Deciding pass `{dp['pass_id']}` slot 0 binding is invalid (expected slot=0, descriptor='J', java_type='long', bit_width=64, and 64 non-zero int literals).",
        )

    defined_vars: set[int] = set()
    for v in cone.get("free_input_vars") or []:
        if not isinstance(v, int) or isinstance(v, bool) or v < 2 or v in defined_vars:
            return (
                None,
                "malformed_gate_cone",
                f"Deciding pass `{dp['pass_id']}` has invalid or duplicate free input var `{v}`.",
            )
        defined_vars.add(v)

    for g in cone.get("gates") or []:
        kind = g.get("kind")
        gvar = g.get("var")
        args = g.get("args")
        expected_arity = 2 if kind in ("And", "Xor") else (3 if kind == "Ite" else -1)
        if (
            expected_arity < 0
            or not isinstance(gvar, int)
            or isinstance(gvar, bool)
            or gvar < 2
            or gvar in defined_vars
            or not isinstance(args, list)
            or len(args) != expected_arity
        ):
            return (
                None,
                "malformed_gate_cone",
                f"Deciding pass `{dp['pass_id']}` has malformed gate definition `{g}`.",
            )
        for a in args:
            if not isinstance(a, int) or isinstance(a, bool) or a == 0:
                return (
                    None,
                    "malformed_gate_cone",
                    f"Deciding pass `{dp['pass_id']}` gate `{gvar}` has invalid arg `{a}`.",
                )
            av = abs(a)
            if av >= 2 and (av >= gvar or av not in defined_vars):
                return (
                    None,
                    "malformed_gate_cone",
                    f"Deciding pass `{dp['pass_id']}` gate `{gvar}` references undefined or non-topological var `{av}`.",
                )
        defined_vars.add(gvar)

    def check_lits(lits: Any, label: str) -> str | None:
        if not isinstance(lits, list):
            return f"Deciding pass `{dp['pass_id']}` `{label}` is not a list."
        for lit in lits:
            if not isinstance(lit, int) or isinstance(lit, bool) or lit == 0:
                return f"Deciding pass `{dp['pass_id']}` has invalid literal `{lit}` in `{label}`."
            if abs(lit) >= 2 and abs(lit) not in defined_vars:
                return (
                    f"Deciding pass `{dp['pass_id']}` literal `{lit}` in `{label}` is missing from `gate_cone`."
                )
        return None

    for lits_obj, lbl in [
        (param_lits, "slot0.param_lits"),
        (dp.get("initial_conditions"), "initial_conditions"),
    ]:
        err = check_lits(lits_obj, lbl)
        if err is not None:
            return None, "malformed_gate_cone", err

    for cep in dp.get("call_entry_paths") or []:
        err = check_lits(cep.get("cond"), "call_entry_paths.cond")
        if err is not None:
            return None, "malformed_gate_cone", err

    for sh in dp.get("effective_shapes") or []:
        err = check_lits(sh.get("word_lits"), "effective_shapes.word_lits")
        if err is not None:
            return None, "malformed_gate_cone", err
        for pl in sh.get("part_lits") or []:
            err = check_lits(pl, "effective_shapes.part_lits")
            if err is not None:
                return None, "malformed_gate_cone", err

    return slot0, "", ""


def evaluate_packet_in_python(
    packet: dict[str, Any],
    *,
    expected_pass_id: str | None = None,
    expected_harness_sha256: str | None = None,
    drop_probe: bool = False,
    drop_raw_slot0: bool = False,
    witness_override_i64: int | None = None,
    flip_polarity_bit: int | None = None,
    conflict_budget: int | None = None,
    simulate_inconclusive_solver: bool = False,
    jvm_guard_oracle: dict[str, Any] | None = None,
    bound_jvm_refutation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the complete Q141 admission diagnostic on a `CapturedPacket` in pure Python."""
    t0 = time.monotonic()
    ctx = packet.get("property_context") or {}
    is_control_query = (witness_override_i64 is not None) or (flip_polarity_bit is not None)

    def finish(
        category: str,
        subkind: str,
        control_only: bool,
        reason: str,
        details: dict[str, Any],
        *,
        note: str = COVERAGE_NOTE,
    ) -> dict[str, Any]:
        query_ms = round((time.monotonic() - t0) * 1000.0, 3)
        return {
            "category": category,
            "subkind": subkind,
            "control_only": control_only,
            "reason": reason,
            "covered_preconditions": COVERED_PRECONDITIONS,
            "coverage_note": note,
            "evidence_source": packet.get("evidence_source", "unknown"),
            "disposable_mutation": packet.get("disposable_mutation"),
            "capture_overhead_ms": packet.get("capture_overhead_ms", 0.0),
            "admission_query_ms": query_ms,
            "details": details,
        }

    if flip_polarity_bit is not None and not (0 <= flip_polarity_bit < 64):
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "invalid_polarity_bit_index",
            True,
            f"Polarity bit index {flip_polarity_bit} is outside 64-bit range 0..64.",
            {"flip_polarity_bit": flip_polarity_bit},
        )

    # 1. Guard & scalar precondition validation
    if ctx.get("assume_text") is None or ctx.get("probe_bytes_empty", False):
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "empty_guard_no_probe",
            is_control_query,
            "No `--assume` guard was supplied (`harness.probe` is empty), so no separate non-vacuity witness exists to check.",
            {"assume": ctx.get("assume_text"), "probe_bytes_empty": ctx.get("probe_bytes_empty")},
        )

    params = ctx.get("params") or []
    valid_single_long_param = (
        isinstance(params, list)
        and len(params) == 1
        and params[0].get("slot") == 0
        and params[0].get("descriptor") == "J"
        and params[0].get("java_type") == "long"
    )
    if (
        ctx.get("over_objects", False)
        or ctx.get("has_setup", False)
        or ctx.get("assume_has_call", False)
        or ctx.get("assume_is_compiled", False)
        or ctx.get("entry_type_descriptors") != ["J"]
        or not valid_single_long_param
    ):
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "unsupported_precondition_shape",
            is_control_query,
            "Claim uses object/setup construction, a self-call or javac-compiled `--assume`, or non-(long slot 0) entry parameters outside covered scalar preconditions.",
            {
                "entry_type_descriptors": ctx.get("entry_type_descriptors"),
                "params": params,
                "over_objects": ctx.get("over_objects"),
                "has_setup": ctx.get("has_setup"),
                "assume_has_call": ctx.get("assume_has_call"),
                "assume_is_compiled": ctx.get("assume_is_compiled"),
            },
        )

    main_sha = ctx.get("main_harness_sha256")
    ctx_probe_sha = ctx.get("probe_harness_sha256")
    if not is_valid_sha256_hex(main_sha) or not is_valid_sha256_hex(ctx_probe_sha) or main_sha == ctx_probe_sha:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "harness_digest_mismatch",
            is_control_query,
            "Main and vacuity-probe harness SHA-256 digests must be valid distinct 64-hex digests.",
            {"main_harness_sha256": main_sha, "probe_harness_sha256": ctx_probe_sha},
        )

    # 2. Main check & complete deciding-pass linkage (unconditional!)
    dcid = packet.get("deciding_check_id")
    if not isinstance(dcid, int) or isinstance(dcid, bool) or dcid <= 0:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "main_proof_not_verified",
            is_control_query,
            "Packet has no valid `deciding_check_id`.",
            {"deciding_check_id": dcid},
        )

    deciding_ids = list(packet.get("deciding_pass_ids") or [])
    if packet.get("main_proof_verdict") != "Verified" or not deciding_ids:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "main_proof_not_verified",
            is_control_query,
            f"Main proof did not finish with Verified deciding pass(es) (verdict={packet.get('main_proof_verdict')}).",
            {"main_proof_verdict": packet.get("main_proof_verdict"), "deciding_pass_ids": deciding_ids},
        )

    checks = packet.get("checks") or []
    matching_main_checks = [c for c in checks if c.get("check_id") == dcid]
    if len(matching_main_checks) != 1:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            f"Expected uniquely 1 BmcCheckRecord for deciding_check_id={dcid}, found {len(matching_main_checks)}.",
            {"deciding_check_id": dcid},
        )
    main_check = matching_main_checks[0]
    if (
        main_check.get("is_vacuity_probe_check", False)
        or main_check.get("final_verdict") != "Verified"
        or main_check.get("harness_class") != "PropertyHarness"
        or main_check.get("harness_method") != "check"
        or main_check.get("deciding_pass_ids") != deciding_ids
        or len(set(deciding_ids)) != len(deciding_ids)
    ):
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            f"Main check `{dcid}` linkage is inconsistent with `deciding_pass_ids` or marked as probe/non-Verified.",
            {
                "check_id": dcid,
                "check_deciding_pass_ids": main_check.get("deciding_pass_ids"),
                "packet_deciding_pass_ids": deciding_ids,
            },
        )
    if main_check.get("harness_file_sha256") != main_sha:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "harness_digest_mismatch",
            is_control_query,
            "Main BmcCheckRecord harness SHA-256 does not match `property_context.main_harness_sha256`.",
            {"check_harness_sha256": main_check.get("harness_file_sha256"), "main_harness_sha256": main_sha},
        )

    parts_count = main_check.get("parts_count", 0)
    if not isinstance(parts_count, int) or isinstance(parts_count, bool) or parts_count < 0:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            f"Invalid `parts_count` on main check: {parts_count!r}.",
            {"parts_count": parts_count},
        )
    if parts_count == 0 and len(deciding_ids) != 1:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            f"Unpartitioned main check (parts_count=0) must have exactly 1 deciding pass, got {len(deciding_ids)}.",
            {"deciding_pass_ids": deciding_ids},
        )

    all_passes = packet.get("passes") or []
    passes_in_dcid = [p for p in all_passes if p.get("check_id") == dcid]
    flagged_in_dcid = [p.get("pass_id") for p in passes_in_dcid if p.get("is_deciding_pass", False)]
    if flagged_in_dcid != deciding_ids:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            f"Passes marked `is_deciding_pass` in check {dcid} ({flagged_in_dcid}) do not match `deciding_pass_ids` ({deciding_ids}).",
            {"flagged_in_check": flagged_in_dcid, "deciding_pass_ids": deciding_ids},
        )
    if parts_count > 0:
        settled_parts = [
            p.get("pass_id")
            for p in passes_in_dcid
            if p.get("is_partitioned_part", False)
            and p.get("wanted_restart") is None
            and p.get("pass_verdict") == "Verified"
        ]
        if settled_parts != deciding_ids:
            return finish(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "incomplete_partition_deciding_passes",
                is_control_query,
                f"Partitioned main check deciding_pass_ids ({deciding_ids}) omits or mismatches settled leaf passes ({settled_parts}).",
                {"settled_leaf_passes": settled_parts, "deciding_pass_ids": deciding_ids},
            )

    if expected_pass_id is not None and deciding_ids != [expected_pass_id]:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            f"Requested expected_pass_id `{expected_pass_id}` does not match actual deciding_pass_ids {deciding_ids}.",
            {"expected_pass_id": expected_pass_id, "actual_deciding_pass_ids": deciding_ids},
        )

    exp_sha = expected_harness_sha256 if expected_harness_sha256 is not None else main_sha
    if exp_sha != main_sha:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "harness_digest_mismatch",
            is_control_query,
            f"Expected harness SHA-256 `{exp_sha}` does not match main PropertyHarness.class SHA-256 `{main_sha}`.",
            {"expected_harness_sha256": exp_sha, "main_harness_sha256": main_sha},
        )

    # 3. Deciding-pass identity & harness digest validation (unconditional), followed by
    #    vacuity-probe presence/linkage/verdict BEFORE requiring non-empty `call_entry_paths`!
    #    (On a contradictory vacuous guard, the main pass proves all paths infeasible before any
    #    target call is reached, so `call_entry_paths` is legitimately empty while the probe
    #    proves `Verified` -> `PROBE_FAILURE_OR_VACUOUS / vacuous_guard`.)
    deciding_passes_raw: list[dict[str, Any]] = []
    for pid in deciding_ids:
        matches = [p for p in all_passes if p.get("pass_id") == pid]
        if len(matches) != 1:
            return finish(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "missing_deciding_pass_record",
                is_control_query,
                f"Deciding pass `{pid}` missing or duplicated in `packet.passes`.",
                {"pass_id": pid},
            )
        dp = matches[0]
        if (
            dp.get("check_id") != dcid
            or not dp.get("is_deciding_pass", False)
            or dp.get("is_vacuity_probe_check", False)
            or dp.get("wanted_restart") is not None
            or dp.get("pass_verdict") != "Verified"
            or dp.get("calls_as_one_function") != (not main_check.get("calls_as_written", False))
            or dp.get("is_partitioned_part", False) != (parts_count > 0)
        ):
            return finish(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "wrong_pass_identity",
                is_control_query,
                f"Deciding pass `{pid}` failed unconditional identity/finality invariants.",
                {
                    "pass_id": pid,
                    "check_id": dp.get("check_id"),
                    "is_deciding_pass": dp.get("is_deciding_pass"),
                    "is_vacuity_probe_check": dp.get("is_vacuity_probe_check"),
                    "wanted_restart": dp.get("wanted_restart"),
                    "pass_verdict": dp.get("pass_verdict"),
                },
            )
        if (
            dp.get("harness_class") != "PropertyHarness"
            or dp.get("harness_method") != "check"
            or dp.get("harness_descriptor") != "(J)V"
            or dp.get("harness_file_sha256") != main_sha
        ):
            return finish(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "harness_digest_mismatch",
                is_control_query,
                f"Deciding pass `{pid}` harness metadata or SHA-256 did not match main PropertyHarness.check(J)V.",
                {"pass_id": pid, "pass_sha256": dp.get("harness_file_sha256")},
            )
        deciding_passes_raw.append(dp)

    probe = None if drop_probe else packet.get("vacuity_probe")
    if probe is None:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "missing_probe_result",
            is_control_query,
            "No vacuity probe result was captured for this guarded property.",
            {"drop_probe": drop_probe},
        )

    if probe.get("probe_harness_sha256") != ctx_probe_sha or probe.get("probe_harness_sha256") == main_sha:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "probe_harness_digest_mismatch",
            is_control_query,
            f"Vacuity probe harness SHA-256 `{probe.get('probe_harness_sha256')}` does not match property context probe SHA-256 `{ctx_probe_sha}`.",
            {
                "probe_harness_sha256": probe.get("probe_harness_sha256"),
                "expected_probe_harness_sha256": ctx_probe_sha,
            },
        )

    pcid = probe.get("probe_check_id")
    if not isinstance(pcid, int) or isinstance(pcid, bool) or pcid <= 0 or pcid == dcid:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "invalid_probe_linkage",
            is_control_query,
            f"Vacuity probe `probe_check_id` ({pcid!r}) must exist and differ from main `deciding_check_id` ({dcid}).",
            {"probe_check_id": pcid, "deciding_check_id": dcid},
        )
    matching_probe_checks = [c for c in checks if c.get("check_id") == pcid]
    if len(matching_probe_checks) != 1:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "invalid_probe_linkage",
            is_control_query,
            f"Expected uniquely 1 BmcCheckRecord for probe_check_id={pcid}, found {len(matching_probe_checks)}.",
            {"probe_check_id": pcid},
        )
    probe_chk = matching_probe_checks[0]
    if (
        not probe_chk.get("is_vacuity_probe_check", False)
        or probe_chk.get("harness_class") != "PropertyHarness"
        or probe_chk.get("harness_method") != "check"
        or probe_chk.get("harness_file_sha256") != ctx_probe_sha
        or probe_chk.get("final_verdict") != probe.get("verdict")
    ):
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "invalid_probe_linkage",
            is_control_query,
            f"Vacuity probe BmcCheckRecord `{pcid}` metadata/digest/verdict does not match `vacuity_probe`.",
            {"probe_check_id": pcid},
        )

    pverdict = probe.get("verdict")
    if pverdict == "Verified":
        return finish(
            "PROBE_FAILURE_OR_VACUOUS",
            "vacuous_guard",
            is_control_query,
            "Vacuity probe proved Verified: no input in the domain reaches the target call under `--assume`.",
            {"probe_verdict": pverdict},
        )
    if pverdict == "Unverifiable":
        if probe.get("out_of_time", False):
            return finish(
                "INCONCLUSIVE_SOLVER_OR_SCOPE",
                "probe_timeout",
                is_control_query,
                f"Vacuity probe timed out without producing a reachability witness ({probe.get('problem')}).",
                {"probe_verdict": pverdict, "problem": probe.get("problem")},
            )
        return finish(
            "PROBE_FAILURE_OR_VACUOUS",
            "probe_unverifiable",
            is_control_query,
            f"Vacuity probe returned Unverifiable ({probe.get('problem')}), so no reachability witness is available.",
            {"probe_verdict": pverdict, "problem": probe.get("problem")},
        )
    if pverdict != "Violation":
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "invalid_probe_verdict",
            is_control_query,
            f"Vacuity probe verdict `{pverdict}` is invalid; expected Verified, Violation, or Unverifiable.",
            {"probe_verdict": pverdict},
        )

    # 4. Per-deciding-pass call-entry path coverage, slot binding, and gate-cone validation
    deciding_passes: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for dp in deciding_passes_raw:
        pid = dp["pass_id"]
        target_pc = dp.get("target_call_pc")
        ceps = dp.get("call_entry_paths") or []
        if (
            target_pc is None
            or not dp.get("complete_path_coverage", False)
            or dp.get("unaccounted_paths", 0) != 0
            or dp.get("paths", 0) <= 0
            or not ceps
            or any(cep.get("pc") != target_pc for cep in ceps)
        ):
            return finish(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "incomplete_call_entry_paths",
                is_control_query,
                f"Deciding pass `{pid}` has incomplete or unaccounted call-entry path coverage.",
                {
                    "pass_id": pid,
                    "complete_path_coverage": dp.get("complete_path_coverage"),
                    "unaccounted_paths": dp.get("unaccounted_paths"),
                    "entry_paths_count": len(ceps),
                },
            )

        slot0, err_sub, err_msg = _validate_pass_cone_and_slots(dp)
        if slot0 is None:
            return finish(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                err_sub,
                is_control_query,
                err_msg,
                {"pass_id": pid},
            )
        deciding_passes.append((dp, slot0))

    if probe.get("has_raw_arrays", False) or probe.get("has_raw_same", False):
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "unexpected_non_scalar_probe_inputs",
            is_control_query,
            "Vacuity probe recorded unexpected array or alias inputs on a scalar `(J)` signature.",
            {"has_raw_arrays": probe.get("has_raw_arrays"), "has_raw_same": probe.get("has_raw_same")},
        )

    raw_inputs = dict(probe.get("raw_inputs") or {})
    slot0_raw = (
        None
        if drop_raw_slot0
        else (raw_inputs.get("0") if "0" in raw_inputs else raw_inputs.get(0))  # type: ignore[arg-type]
    )
    if slot0_raw is None:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "missing_raw_input_slot",
            is_control_query,
            "Vacuity probe returned Violation, but `raw_inputs` is missing slot 0 (`JbmcResult::arguments` would silently default missing slots to 0 at `lib/src/jbmc.rs:288`).",
            {"raw_inputs": raw_inputs},
        )
    if len(raw_inputs) != 1:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "unexpected_extra_raw_input_slots",
            is_control_query,
            f"Vacuity probe recorded {len(raw_inputs)} scalar slots; expected only slot 0.",
            {"raw_inputs": raw_inputs},
        )

    try:
        parsed_raw = int(str(slot0_raw).strip(), 10)
    except ValueError as exc:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "malformed_raw_input_slot",
            is_control_query,
            f"Slot 0 raw input `{slot0_raw}` is not a valid decimal integer: {exc}",
            {"raw_slot0": slot0_raw},
        )
    if not (-(1 << 63) <= parsed_raw <= (1 << 63) - 1):
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "malformed_raw_input_slot",
            is_control_query,
            f"Slot 0 raw input `{parsed_raw}` is outside signed 64-bit `long` range.",
            {"raw_slot0": slot0_raw},
        )

    # 5. Always check the recorded probe witness `parsed_raw` against `--assume` first!
    try:
        probe_py_guard = evaluate_simple_long_guard(ctx["assume_text"], parsed_raw)
    except ValueError as exc:
        return finish(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "guard_eval_unsupported",
            is_control_query,
            f"Independent guard evaluation unsupported for `{ctx['assume_text']}`: {exc}",
            {"assume": ctx["assume_text"]},
        )

    probe_jvm_guard = (
        bool(jvm_guard_oracle["guard_holds"])
        if (jvm_guard_oracle is not None and not is_control_query)
        else probe_py_guard
    )
    if not probe_py_guard or not probe_jvm_guard:
        return finish(
            "PROBE_FAILURE_OR_VACUOUS",
            "probe_witness_failed_independent_guard",
            is_control_query,
            f"Recorded probe witness `{parsed_raw}` ({format_u64_hex(parsed_raw)}) failed independent guard evaluation (python={probe_py_guard}, jvm={probe_jvm_guard}).",
            {
                "witness_i64": str(parsed_raw),
                "witness_u64_hex": format_u64_hex(parsed_raw),
                "python_guard_holds": probe_py_guard,
                "jvm_guard_holds": probe_jvm_guard,
            },
        )

    base_witness = witness_override_i64 if witness_override_i64 is not None else parsed_raw
    effective_queried_i64 = (
        to_i64(to_u64(base_witness) ^ (1 << flip_polarity_bit))
        if flip_polarity_bit is not None
        else base_witness
    )
    effective_query_guard_holds = evaluate_simple_long_guard(
        ctx["assume_text"], effective_queried_i64
    )

    # 6. Fresh-solver existential SAT query across all deciding passes & call-entry paths
    any_cycles_engaged = False
    path_outcomes: list[dict[str, Any]] = []
    admitted_detail: dict[str, Any] | None = None
    saw_unknown = False
    total_cone_vars = 0
    total_cone_clauses = 0

    for dp, slot0 in deciding_passes:
        if dp.get("effective_shapes"):
            any_cycles_engaged = True

        eq_orig_lits = build_equality_assumptions(slot0["param_lits"], effective_queried_i64)

        cone = dp["gate_cone"]
        all_vars: set[int] = set(cone["free_input_vars"])
        for g in cone["gates"]:
            all_vars.add(g["var"])
            for a in g["args"]:
                if abs(a) >= 2:
                    all_vars.add(abs(a))
        orig_to_compact = {v: idx + 2 for idx, v in enumerate(sorted(all_vars))}

        def map_lit(orig: int) -> int:
            if orig == TRUE_LIT:
                return TRUE_LIT
            if orig == FALSE_LIT:
                return FALSE_LIT
            cv = orig_to_compact[abs(orig)]
            return -cv if orig < 0 else cv

        preferred_compact: list[int] = []
        for sh in dp.get("effective_shapes", []):
            part_lits = sh.get("part_lits") or []
            for pl in reversed(part_lits[1:]):
                for lit in pl:
                    if abs(lit) in orig_to_compact:
                        preferred_compact.append(orig_to_compact[abs(lit)])
            if part_lits:
                for lit in part_lits[0]:
                    if abs(lit) in orig_to_compact:
                        preferred_compact.append(orig_to_compact[abs(lit)])

        solver = PureSatSolver(preferred_decision_vars=preferred_compact)
        solver.add_clause([TRUE_LIT])
        clauses_count = 1
        for g in cone["gates"]:
            o = map_lit(g["var"])
            kind = g["kind"]
            args = g["args"]
            if kind == "And":
                a, b = map_lit(args[0]), map_lit(args[1])
                solver.add_clause([-o, a])
                solver.add_clause([-o, b])
                solver.add_clause([o, -a, -b])
                clauses_count += 3
            elif kind == "Xor":
                x, y = map_lit(args[0]), map_lit(args[1])
                solver.add_clause([-o, x, y])
                solver.add_clause([-o, -x, -y])
                solver.add_clause([o, -x, y])
                solver.add_clause([o, x, -y])
                clauses_count += 4
            elif kind == "Ite":
                c, a, b = map_lit(args[0]), map_lit(args[1]), map_lit(args[2])
                solver.add_clause([-c, -a, o])
                solver.add_clause([-c, a, -o])
                solver.add_clause([c, -b, o])
                solver.add_clause([c, b, -o])
                clauses_count += 4
            else:
                raise ValueError(f"unexpected gate kind: {kind}")

        total_cone_vars += cone["cone_variable_count"]
        total_cone_clauses += clauses_count

        for cep in dp["call_entry_paths"]:
            assumptions: list[int] = []
            trivial_false = False
            for orig_l in [*dp["initial_conditions"], *cep["cond"], *eq_orig_lits]:
                ml = map_lit(orig_l)
                if ml == FALSE_LIT:
                    trivial_false = True
                elif ml != TRUE_LIT:
                    assumptions.append(ml)

            if trivial_false:
                ans, model, conflicts = False, {}, 0
            else:
                ans, model, conflicts = solver.solve(
                    assumptions,
                    conflict_budget=conflict_budget,
                    force_unknown=simulate_inconclusive_solver,
                )

            if ans is True:
                vals = eval_cone_from_model(cone, orig_to_compact, model)
                reconstructed = eval_word_i64_from_vals(slot0["param_lits"], vals)
                conds_ok = all(
                    ((not vals.get(abs(l), False)) if l < 0 else vals.get(abs(l), False))
                    for l in [*dp["initial_conditions"], *cep["cond"]]
                )
                assert reconstructed == effective_queried_i64, (
                    f"reconstructed {reconstructed} != expected {effective_queried_i64}"
                )
                assert conds_ok, "satisfying model failed gate-DAG path condition verification"

                parts_decoded = [
                    [str(eval_word_i64_from_vals(pl, vals)) for pl in sh.get("part_lits", [])]
                    for sh in dp.get("effective_shapes", [])
                ]
                path_outcomes.append(
                    {
                        "pass_id": dp["pass_id"],
                        "path_index": cep["path_index"],
                        "pc": cep["pc"],
                        "status": "SAT",
                        "conflicts": conflicts,
                        "reconstructed_i64": str(reconstructed),
                        "internal_cycled_parts": parts_decoded,
                    }
                )
                if admitted_detail is None:
                    admitted_detail = {
                        "admitting_pass_id": dp["pass_id"],
                        "admitting_path_index": cep["path_index"],
                        "admitting_call_pc": cep["pc"],
                        "reconstructed_i64": str(reconstructed),
                        "reconstructed_u64_hex": format_u64_hex(reconstructed),
                        "internal_cycled_parts": parts_decoded,
                        "all_path_conditions_verified_on_dag": conds_ok,
                    }
            elif ans is False:
                path_outcomes.append(
                    {
                        "pass_id": dp["pass_id"],
                        "path_index": cep["path_index"],
                        "pc": cep["pc"],
                        "status": "UNSAT",
                        "conflicts": conflicts,
                    }
                )
            else:
                saw_unknown = True
                path_outcomes.append(
                    {
                        "pass_id": dp["pass_id"],
                        "path_index": cep["path_index"],
                        "pc": cep["pc"],
                        "status": "UNKNOWN",
                        "conflicts": conflicts,
                    }
                )

    common = {
        "deciding_check_id": dcid,
        "deciding_pass_ids": deciding_ids,
        "main_harness_sha256": main_sha,
        "probe_harness_sha256": probe["probe_harness_sha256"],
        "raw_slot0_decimal": str(slot0_raw),
        "recorded_probe_witness_i64": str(parsed_raw),
        "queried_witness_i64": str(effective_queried_i64),
        "queried_witness_u64_hex": format_u64_hex(effective_queried_i64),
        "lsb_first_bits": i64_to_lsb_bits(effective_queried_i64),
        "witness_override_i64": str(witness_override_i64) if witness_override_i64 is not None else None,
        "flipped_polarity_bit": flip_polarity_bit,
        "equality_assumption_lits_pass0": build_equality_assumptions(
            deciding_passes[0][1]["param_lits"], effective_queried_i64
        ),
        "recorded_probe_witness_guard_holds": probe_py_guard,
        "effective_query_guard_holds": effective_query_guard_holds,
        "independent_jvm_guard_oracle": jvm_guard_oracle,
        "cycles_engaged_in_deciding_pass": any_cycles_engaged,
        "fresh_solver_signature": "PureSatSolver (two-watched-literal DPLL)",
        "cone_variables": total_cone_vars,
        "cone_clauses": total_cone_clauses,
        "path_outcomes": path_outcomes,
        "admitted_witness_detail": admitted_detail,
    }

    # 7. Control-only classification for polarity flips or witness overrides
    if is_control_query:
        if admitted_detail is not None:
            subkind = "control_query_sat"
            reason = (
                f"Control-only query `{effective_queried_i64}` "
                f"({format_u64_hex(effective_queried_i64)}) is SAT in the preserved deciding-pass relation."
            )
        elif saw_unknown:
            subkind = "control_query_inconclusive"
            reason = (
                f"Control-only query `{effective_queried_i64}` "
                f"({format_u64_hex(effective_queried_i64)}) ended inconclusively (UNKNOWN)."
            )
        elif not effective_query_guard_holds:
            subkind = "control_query_outside_guard"
            reason = (
                f"Control-only modified query `{effective_queried_i64}` "
                f"({format_u64_hex(effective_queried_i64)}) lies outside `--assume` and is rejected by the preserved call-entry guard."
            )
        else:
            subkind = "control_query_unsat_inside_guard"
            reason = (
                f"Control-only query `{effective_queried_i64}` "
                f"({format_u64_hex(effective_queried_i64)}) satisfies `--assume` but is UNSAT in the preserved deciding-pass relation."
            )
        return finish(
            "CONTROL_QUERY_ONLY",
            subkind,
            True,
            reason,
            common,
            note="Control-only override/polarity query; never classified as an authentic probe witness outcome.",
        )

    # 8. Authentic recorded vacuity-probe witness classification
    is_unmodified_prod = (
        packet.get("evidence_source") == "live_native_unmodified_production"
        and packet.get("disposable_mutation") is None
    )

    if admitted_detail is not None:
        if any_cycles_engaged:
            return finish(
                "ADMITTED_BY_DECIDING_PASS",
                "witness_admitted_with_cycles_engaged",
                not is_unmodified_prod,
                f"Typed probe witness `{parsed_raw}` ({format_u64_hex(parsed_raw)}) satisfies `--assume` independently and is existentially SAT in the preserved deciding-pass cyclic input relation.",
                common,
            )
        return finish(
            "ORDINARY_BYPASS_NO_CYCLES",
            "witness_admitted_without_cycle_rewriting",
            not is_unmodified_prod,
            f"Typed probe witness `{parsed_raw}` ({format_u64_hex(parsed_raw)}) is admitted by the deciding pass, but `Blaster::cycled` was not engaged (`effective_shapes` empty); kept separate from cyclic admission.",
            common,
        )

    if saw_unknown:
        return finish(
            "INCONCLUSIVE_SOLVER_OR_SCOPE",
            "inconclusive_solver_response",
            not is_unmodified_prod,
            f"Fresh solver stopped inconclusively (UNKNOWN) on at least one deciding-pass call-entry path for `{parsed_raw}`; withholding lost-input conclusion.",
            common,
        )

    if bound_jvm_refutation is not None:
        if not is_unmodified_prod:
            return finish(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "false_production_verdict_requires_unmodified_production_evidence",
                True,
                "Refusing to classify CONFIRMED_FALSE_PRODUCTION_VERDICT from disposable mutation or synthetic control evidence; unmodified production evidence is required.",
                common,
            )
        ref_i64 = bound_jvm_refutation.get("refuting_input_i64")
        ref_guard_ok = (
            isinstance(ref_i64, int)
            and not isinstance(ref_i64, bool)
            and evaluate_simple_long_guard(ctx["assume_text"], ref_i64)
        )
        binding_ok = (
            bound_jvm_refutation.get("target_class") == ctx.get("target_class")
            and bound_jvm_refutation.get("target_method") == ctx.get("target_method")
            and bound_jvm_refutation.get("target_descriptor") == ctx.get("target_descriptor")
            and bound_jvm_refutation.get("assume_text") == ctx.get("assume_text")
            and is_valid_sha256_hex(bound_jvm_refutation.get("target_class_sha256"))
            and is_valid_sha256_hex(bound_jvm_refutation.get("oracle_output_sha256"))
            and bool(str(bound_jvm_refutation.get("java_runtime_version") or "").strip())
            and bound_jvm_refutation.get("guard_holds_on_jvm") is True
            and ref_guard_ok
            and bound_jvm_refutation.get("target_returned_false_on_jvm") is True
        )
        if not binding_ok:
            return finish(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "invalid_jvm_refutation_binding",
                False,
                "Bound JVM refutation receipt failed target, guard, digest, or JVM counterexample verification.",
                common,
            )
        return finish(
            "CONFIRMED_FALSE_PRODUCTION_VERDICT",
            "bound_production_lost_witness_and_jvm_refutation",
            False,
            f"Unmodified production proof excluded legal probe witness `{parsed_raw}` AND bound JVM receipt confirmed counterexample `{ref_i64}` under `--assume`.",
            common,
            note="Stop immediately and follow CLAUDE.md private hold rules before repair or broader rechecks.",
        )

    subkind = (
        "disposable_mutation_lost_probe_witness"
        if packet.get("disposable_mutation") is not None
        else (
            "captured_control_lost_probe_witness"
            if not is_unmodified_prod
            else "unmodified_production_lost_probe_witness"
        )
    )
    return finish(
        "SURPRISING_LOST_INPUT",
        subkind,
        not is_unmodified_prod,
        f"Typed probe witness `{parsed_raw}` ({format_u64_hex(parsed_raw)}) satisfies `--assume` independently and was reported by the vacuity probe, yet is exhaustively UNSAT across ALL internal decompositions and call-entry paths of the Verified deciding pass.",
        common,
    )


def _any_true(*flags: bool) -> bool:
    return any(flags)


def build_captured_cycled_packet(
    *,
    target_method: str = "upToTwelve",
    assume_text: str | None = "millis >= -62167219200000L && millis <= 253402300799999L",
    probe_witness_i64: int | None = 15,
    probe_verdict: str = "Violation",
    probe_out_of_time: bool = False,
    engage_cycles: bool = True,
    cycle_size: int = 24,
    unit_size: int = 10,
    mutation_drop_nonpositive_cycles: bool = False,
    alternative_two_encodings: bool = False,
    drop_first_alternative_for_witness: int | None = None,
    exclude_word_value: int | None = None,
    include_failed_assertion_bug: bool = False,
    inject_unsupported_lazy_gate: bool = False,
) -> dict[str, Any]:
    """Build a labeled captured-relation packet matching the complete live check/pass/probe envelope."""
    gb = GateBuilder()
    width = 64
    initial_conditions: list[int] = []
    effective_shapes: list[dict[str, Any]] = []

    if alternative_two_encodings:
        sel = gb.fresh_var()
        enc0 = gb.fresh_bits(width)
        enc1_raw = gb.fresh_bits(width)
        mask_c = gb.constant(0x5555_5555_5555_5555, width)
        enc1 = [gb.xor_(b, m) for b, m in zip(enc1_raw, mask_c, strict=True)]
        word = gb.ite_bits(sel, enc1, enc0)
        if drop_first_alternative_for_witness is not None:
            w_bits = gb.constant(drop_first_alternative_for_witness, width)
            is_w_on_0 = gb.and_(-sel, gb.eq_bits(enc0, w_bits))
            initial_conditions.append(-is_w_on_0)
        effective_shapes.append(
            {
                "width": width,
                "effective_branch": "two_alternative_decompositions",
                "size": 2,
                "offset": 0,
                "units": [],
                "first_bound": str(-(1 << 63)),
                "last_bound": str((1 << 63) - 1),
                "origin": "0",
                "word_lits": word,
                "part_lits": [enc0, enc1_raw, [sel]],
                "part_fresh_bits": [64, 64, 1],
                "sum_constant": "0",
                "sum_terms": ["1"],
                "mutation_applied": (
                    "dropped_one_decomposition_only"
                    if drop_first_alternative_for_witness is not None
                    else None
                ),
            }
        )
    elif engage_cycles:
        full_min = -(1 << 63)
        full_max = (1 << 63) - 1
        ends0 = full_min // unit_size
        ends1 = full_max // unit_size
        first_c = ends0 // cycle_size
        last_c = ends1 // cycle_size
        eff_first = 1 if mutation_drop_nonpositive_cycles else first_c
        places = max(-first_c - 1, last_c).bit_length() + 1
        cycles_raw = gb.fresh_bits(places)
        cycles = gb.sext(cycles_raw, width)

        p_bits_len = (cycle_size - 1).bit_length()
        p_raw = gb.fresh_bits(p_bits_len)
        p = gb.zext(p_raw, width)

        r_bits_len = (unit_size - 1).bit_length()
        r_raw = gb.fresh_bits(r_bits_len)
        r = gb.zext(r_raw, width)

        initial_conditions.append(gb.sle(gb.constant(eff_first, width), cycles))
        initial_conditions.append(gb.sle(cycles, gb.constant(last_c, width)))
        initial_conditions.append(gb.slt(p, gb.constant(cycle_size, width)))
        initial_conditions.append(gb.slt(r, gb.constant(unit_size, width)))

        c_times_s, fits_cs = gb.mul_by_positive_const_checked(cycles, cycle_size)
        q1, fits_q1 = gb.add_no_signed_overflow(c_times_s, p)
        q1_times_u, fits_qu = gb.mul_by_positive_const_checked(q1, unit_size)
        word, fits_word = gb.add_no_signed_overflow(q1_times_u, r)
        initial_conditions.extend([fits_cs, fits_q1, fits_qu, fits_word])

        effective_shapes.append(
            {
                "width": width,
                "effective_branch": "ordinary_direct",
                "size": cycle_size,
                "offset": 0,
                "units": [{"size": unit_size, "constant": 0, "word_terms_count": 0}],
                "first_bound": str(eff_first),
                "last_bound": str(last_c),
                "origin": "0",
                "word_lits": word,
                "part_lits": [cycles, p, r],
                "part_fresh_bits": [places, p_bits_len, r_bits_len],
                "sum_constant": "0",
                "sum_terms": [str(cycle_size * unit_size), str(unit_size), "1"],
                "mutation_applied": (
                    "drop_nonpositive_cycles" if mutation_drop_nonpositive_cycles else None
                ),
            }
        )
    else:
        word = gb.fresh_bits(width)

    if exclude_word_value is not None:
        initial_conditions.append(-gb.eq_bits(word, gb.constant(exclude_word_value, width)))

    if inject_unsupported_lazy_gate:
        lazy_lit = gb.add_unsupported_lazy_dummy()
        initial_conditions.append(gb.or_(lazy_lit, -lazy_lit))

    call_entry_paths: list[dict[str, Any]] = []
    if assume_text is None:
        call_entry_paths.append({"path_index": 0, "pc": 12, "cond": list(initial_conditions)})
    elif "||" in assume_text:
        left_s, right_s = [part.strip() for part in assume_text.split("||", 1)]
        upper_neg = int(left_s.split("<=")[1].strip().rstrip("Ll"))
        lower_pos = int(right_s.split(">=")[1].strip().rstrip("Ll"))
        c_left = gb.sle(word, gb.constant(upper_neg, width))
        c_right = gb.sle(gb.constant(lower_pos, width), word)
        call_entry_paths.append({"path_index": 0, "pc": 28, "cond": [*initial_conditions, c_left]})
        call_entry_paths.append(
            {"path_index": 1, "pc": 28, "cond": [*initial_conditions, -c_left, c_right]}
        )
    elif (
        "&&" in assume_text
        and ">" in assume_text
        and "<" in assume_text
        and "0L" in assume_text
        and ">=" not in assume_text
    ):
        # Match live contradictory guard behavior: main pass proves branch infeasible before any call!
        call_entry_paths = []
    elif "&&" in assume_text and "<" in assume_text and "<=" not in assume_text:
        left_s, right_s = [part.strip() for part in assume_text.split("&&", 1)]
        lo = int(left_s.split(">=")[1].strip().rstrip("Ll"))
        hi = int(right_s.split("<")[1].strip().rstrip("Ll"))
        c_lo = gb.sle(gb.constant(lo, width), word)
        c_hi = gb.slt(word, gb.constant(hi, width))
        call_entry_paths.append(
            {"path_index": 0, "pc": 24, "cond": [*initial_conditions, c_lo, c_hi]}
        )
    else:
        left_s, right_s = [part.strip() for part in assume_text.split("&&", 1)]
        lo = int(left_s.split(">=")[1].strip().rstrip("Ll"))
        hi = int(right_s.split("<=")[1].strip().rstrip("Ll"))
        c_lo = gb.sle(gb.constant(lo, width), word)
        c_hi = gb.sle(word, gb.constant(hi, width))
        cond = [*initial_conditions, c_lo, c_hi]
        if include_failed_assertion_bug:
            cond.append(FALSE_LIT)
        call_entry_paths.append({"path_index": 0, "pc": 24, "cond": cond})

    main_sha = "a111111111111111111111111111111111111111111111111111111111111111"
    probe_sha = "b222222222222222222222222222222222222222222222222222222222222222"

    pre_restart_pass = {
        "pass_id": "check-1-pass-1",
        "check_id": 1,
        "pass_seq_in_check": 1,
        "is_vacuity_probe_check": False,
        "is_deciding_pass": False,
        "is_partitioned_part": False,
        "calls_as_one_function": True,
        "harness_class": "PropertyHarness",
        "harness_method": "check",
        "harness_descriptor": "(J)V",
        "harness_file_sha256": main_sha,
        "method_bytecode_sha256": "c333333333333333333333333333333333333333333333333333333333333333",
        "target_call_pc": 24,
        "complete_path_coverage": False,
        "unaccounted_paths": 0,
        "input_slots": [],
        "effective_shapes": [],
        "initial_conditions": [],
        "call_entry_paths": [],
        "gate_cone": {
            "total_blaster_variables": 65,
            "cone_variable_count": 0,
            "free_input_vars": [],
            "gates": [],
            "unsupported_defs": [],
        },
        "pass_verdict": "Unverifiable",
        "wanted_restart": f"parameter 0 is to be written as cycles of {cycle_size * unit_size}",
        "paths": 1,
        "merges": 0,
        "variables": 65,
        "clauses": 120,
        "solves": 2,
        "conflicts": 2000,
        "inputs_tried": 0,
        "arithmetic_answers": 0,
    }

    deciding_pass_id = "check-1-pass-2" if engage_cycles else "check-1-pass-1"
    deciding_pass = {
        "pass_id": deciding_pass_id,
        "check_id": 1,
        "pass_seq_in_check": 2 if engage_cycles else 1,
        "is_vacuity_probe_check": False,
        "is_deciding_pass": True,
        "is_partitioned_part": False,
        "calls_as_one_function": True,
        "harness_class": "PropertyHarness",
        "harness_method": "check",
        "harness_descriptor": "(J)V",
        "harness_file_sha256": main_sha,
        "method_bytecode_sha256": "c333333333333333333333333333333333333333333333333333333333333333",
        "target_call_pc": call_entry_paths[0]["pc"] if call_entry_paths else 24,
        "complete_path_coverage": True,
        "unaccounted_paths": 0,
        "input_slots": [
            {
                "slot": 0,
                "descriptor": "J",
                "java_type": "long",
                "bit_width": 64,
                "param_lits": word,
            }
        ],
        "effective_shapes": effective_shapes,
        "initial_conditions": initial_conditions,
        "call_entry_paths": call_entry_paths,
        "gate_cone": gb.to_gate_cone_record(),
        "pass_verdict": "Verified",
        "wanted_restart": None,
        "paths": max(1, len(call_entry_paths)),
        "merges": 0,
        "variables": gb.next_var - 1,
        "clauses": len(gb.gates) * 4,
        "solves": len(call_entry_paths),
        "conflicts": 12,
        "inputs_tried": cycle_size * unit_size if engage_cycles else 0,
        "arithmetic_answers": 0,
    }

    passes = [pre_restart_pass, deciding_pass] if engage_cycles else [deciding_pass]
    checks = [
        {
            "check_id": 1,
            "is_vacuity_probe_check": False,
            "harness_class": "PropertyHarness",
            "harness_method": "check",
            "harness_file_sha256": main_sha,
            "final_verdict": "Verified",
            "calls_as_written": False,
            "parts_count": 0,
            "deciding_pass_ids": [deciding_pass_id],
        }
    ]

    vacuity_probe = None
    if assume_text is not None:
        raw_inputs = {"0": str(probe_witness_i64)} if probe_witness_i64 is not None else {}
        vacuity_probe = {
            "probe_check_id": 2,
            "probe_harness_sha256": probe_sha,
            "verdict": probe_verdict,
            "out_of_time": probe_out_of_time,
            "problem": (
                "the solver did not finish within the time limit"
                if probe_out_of_time
                else ("synthetic probe failure" if probe_verdict == "Unverifiable" else None)
            ),
            "raw_inputs": raw_inputs,
            "has_raw_arrays": False,
            "has_raw_same": False,
        }
        probe_pass = {
            "pass_id": "check-2-pass-1",
            "check_id": 2,
            "pass_seq_in_check": 1,
            "is_vacuity_probe_check": True,
            "is_deciding_pass": True,
            "is_partitioned_part": False,
            "calls_as_one_function": True,
            "harness_class": "PropertyHarness",
            "harness_method": "check",
            "harness_descriptor": "(J)V",
            "harness_file_sha256": probe_sha,
            "method_bytecode_sha256": "d444444444444444444444444444444444444444444444444444444444444444",
            "target_call_pc": None,
            "complete_path_coverage": False,
            "unaccounted_paths": 0,
            "input_slots": [],
            "effective_shapes": [],
            "initial_conditions": [],
            "call_entry_paths": [],
            "gate_cone": {
                "total_blaster_variables": 65,
                "cone_variable_count": 0,
                "free_input_vars": [],
                "gates": [],
                "unsupported_defs": [],
            },
            "pass_verdict": probe_verdict,
            "wanted_restart": None,
            "paths": 1,
            "merges": 0,
            "variables": 65,
            "clauses": 64,
            "solves": 1,
            "conflicts": 0,
            "inputs_tried": 0,
            "arithmetic_answers": 0,
        }
        passes.append(probe_pass)
        checks.append(
            {
                "check_id": 2,
                "is_vacuity_probe_check": True,
                "harness_class": "PropertyHarness",
                "harness_method": "check",
                "harness_file_sha256": probe_sha,
                "final_verdict": probe_verdict,
                "calls_as_written": False,
                "parts_count": 0,
                "deciding_pass_ids": ["check-2-pass-1"],
            }
        )

    return {
        "schema_version": "q141-probe-admission-packet/v1",
        "evidence_source": "labeled_captured_relation_control",
        "disposable_mutation": (
            "drop_nonpositive_cycles" if mutation_drop_nonpositive_cycles else None
        ),
        "property_context": {
            "target_class": "Whole",
            "target_method": target_method,
            "target_descriptor": "(J)Z",
            "entry_type_descriptors": ["J"],
            "params": [{"name": "millis", "descriptor": "J", "java_type": "long", "slot": 0}],
            "assume_text": assume_text,
            "assume_has_call": False,
            "assume_is_compiled": False,
            "over_objects": False,
            "has_setup": False,
            "main_harness_sha256": main_sha,
            "probe_harness_sha256": probe_sha if assume_text is not None else None,
            "probe_bytes_empty": assume_text is None,
        },
        "main_proof_verdict": "Verified",
        "main_proof_vacuous": (
            "no input in the domain reaches the calls" if probe_verdict == "Verified" else None
        ),
        "main_proof_output": (
            f"✓ Whole#{target_method} satisfies `result`\n"
            + (
                f"  not vacuous: Whole.{target_method}(millis={probe_witness_i64}L) reaches the calls\n"
                if (
                    assume_text is not None
                    and probe_verdict == "Violation"
                    and probe_witness_i64 is not None
                )
                else ""
            )
        ),
        "deciding_check_id": 1,
        "deciding_pass_ids": [deciding_pass_id],
        "checks": checks,
        "passes": passes,
        "vacuity_probe": vacuity_probe,
        "capture_overhead_ms": 0.0,
    }
