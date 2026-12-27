#!/usr/bin/env python3
"""Independent offline diagnostic and verifier for deferred SAT solver query streams (Q179).

Trusted base: Python 3 standard library only (`argparse`, `hashlib`, `json`, `os`, `pathlib`,
`re`, `stat`, `sys`, `time`, `tomllib`). Executes **zero** subprocesses, imports nothing from
`jvmcontract` or `capture_deferred.py`, runs no external SAT solver, and never infers missing
source, crate, or tool identities from a nearby checkout.

Given:
  1. An external query schedule (`deferred-query-schedule/v1`) fixing the `Blaster::cycled`
     request and ordered pre-numbering query steps.
  2. A saved or scratch capture (`deferred-query-capture/v1`) recording the solver generations,
     pre-solve clause additions, signed per-call solver assumptions, variable-mapping additions,
     solver-free returns, and post-solve observations.
  3. Pinned reference graph artifacts (Q117 `shared-math-core.json` and Q140 `results.json` /
     803-slot canonical DAG digest), plus optional live repository root when checking whether
     a workspace or isolated fixture edit reopens the saved capture.

For every query step `k`, the verifier independently:
  - Validates provenance, core `bmc`/`Cargo` pins, 230-file crate compilation-unit manifest,
    linked solver & tool identities (refusing any missing/empty identity without inference),
    uninstrumented-baseline parity metadata, and exact binding of the observed pre-numbering
    graph to the reviewed Q117 & Q140 reference graph (reporting the first gate/literal diff
    if a graph differs).
  - Derives the expected `direct` vs `zero_origin_fallback` branch frames from the external
    request alone and checks `branchTrace`.
  - Separates solver-free `FALSE` (`-1`) returns from solver calls and verifies `capturePhase ==
    "before_solver_answer"`.
  - Enforces fresh generation isolation on solver renewal (a renewed solver starts at `[[1]]`
    with an empty variable map and inherits zero clauses or mappings from prior generations).
  - Validates consistent 1-to-1 variable mapping `mu` (constant `1 -> 1`, strict injectivity,
    monotonic persistence within a generation, preservation of all 65 original part-input bits,
    64-bit sign/zero-extended part aliases/constants, and observable query roots).
  - Reconstructs required gate and input dependency cones backward from raw pre-numbering
    queries independently of the producer's emitted list, verifying that irrelevant gates stay
    absent.
  - Proves **both directions** of the projected relation across all `2^65` part-bit assignments
    `(c : 62b, p : 2b, r : 1b)` via BOTH:
      (A) Complete gate-wise Tseitin equivalence with 100% persistent clause-inventory and
          per-call signed-assumption accounting (handling constants, negated aliases, shared
          fanout variables, unused gates, and all prior persistent clauses in the generation),
      (B) Direct 65-input Reduced OBDD compilation of the raw active solver clauses + signed
          solver assumptions (existentially projecting any solver variables lacking complete
          functional Tseitin definitions) compared against the reference pre-numbering ROBDD,
          extracting a concrete semantic counterexample `(c, p, r, unwrapped_x, wrapped_word64)`
          whenever the projected relation differs in either direction!
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import tomllib
from typing import Any

sys.setrecursionlimit(max(sys.getrecursionlimit(), 10000))

CAPTURE_SCHEMA = "deferred-query-capture/v1"
SCHEDULE_SCHEMA = "deferred-query-schedule/v1"
SUMS_TERMS_LIMIT = 16

EXPECTED_Q117_LANDED_COMMIT = "dac7605d095e8c0533a45c3fe3109e348a4ee3af"
EXPECTED_Q140_LANDED_COMMIT = "bd3242dbc0909adbdff1d3e9b07095a70b960f11"
EXPECTED_Q114_LANDED_COMMIT = "3a400fa58ec8bd3dba675951aa698dbf6d37660c"
EXPECTED_Q118_LANDED_COMMIT = "ba5139737f9b219dea8e98a9abdd51d914f2997a"
EXPECTED_COMMON_TRIAL_REVISION = "3452baff566016cbe55e4701094d2ba9606e7d02"
EXPECTED_PRODUCER_SCRIPT_REL = "verification/experiments/deferred-queries/capture_deferred.py"
EXPECTED_MAPPER_READ_PHASE = "post_solve_blaster_numbering_table_invariant_across_single_boolean_sat_solve"

REQUIRED_CORE_PINS = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/sat.rs",
    "lib/src/bmc/cycles.rs",
    "lib/src/bmc/bits/cycles.rs",
    "lib/src/bmc/bits/bounds.rs",
    "lib/src/bmc/sums.rs",
    "lib/src/bmc/linear.rs",
    "lib/src/bmc/transcript.rs",
)

_DIRECT_INCLUDE_RE = re.compile(r'include_(?:bytes|str)!\(\s*"([^"]+)"\s*\)')
_MODEL_MACRO_RE = re.compile(
    r'\bmodel!\(\s*(?:(?:jbmc|checker)\s+)?"[^"]+"\s*,\s*"[^"]+"\s*,\s*"([^"]+)"'
)
_RUST_MOD_DECL_RE = re.compile(r"\bmod\s+(?:r#)?([A-Za-z_][A-Za-z0-9_]*)\s*;")
_RUST_INLINE_MOD_RE = re.compile(r"\bmod\s+(?:r#)?([A-Za-z_][A-Za-z0-9_]*)\s*\{")


class DiagnosticRejection(Exception):
    """Structured diagnostic failure separating semantic differences from structural/provenance refusals."""

    def __init__(
        self,
        kind: str,
        check: str,
        reason: str,
        *,
        semantic_difference: dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(reason)
        self.kind = kind
        self.check = check
        self.reason = reason
        self.semantic_difference = semantic_difference
        self.details = details or {}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _nonempty_str(val: Any) -> str:
    return val.strip() if isinstance(val, str) else ""


def _is_hex(val: Any, length: int) -> bool:
    s = _nonempty_str(val)
    return len(s) == length and all(ch in "0123456789abcdef" for ch in s)


def _parse_int(val: Any, field: str) -> int:
    if isinstance(val, bool):
        raise DiagnosticRejection("structural_refusal", "schema-parse", f"{field} must be integer, got bool")
    if isinstance(val, int):
        return val
    if isinstance(val, str):
        try:
            return int(val, 10)
        except ValueError as exc:
            raise DiagnosticRejection("structural_refusal", "schema-parse", f"{field} invalid int: {val!r}") from exc
    raise DiagnosticRejection("structural_refusal", "schema-parse", f"{field} must be int or decimal string")


def git_object_sha1_pure(root: Path, rel: str) -> str:
    target = root / rel if rel else root
    if not target.exists():
        raise FileNotFoundError(rel)
    if not target.is_dir():
        st = os.lstat(target)
        raw = os.readlink(target).encode("utf-8") if stat.S_ISLNK(st.st_mode) else target.read_bytes()
        return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
    entries: list[tuple[bytes, bytes]] = []
    for child in target.iterdir():
        c_rel = f"{rel}/{child.name}" if rel else child.name
        c_hex = git_object_sha1_pure(root, c_rel)
        if child.is_dir():
            mode = "40000"
            skey = f"{child.name}/".encode("utf-8")
        else:
            cst = os.lstat(child)
            mode = "120000" if stat.S_ISLNK(cst.st_mode) else ("100755" if (cst.st_mode & stat.S_IXUSR) else "100644")
            skey = child.name.encode("utf-8")
        entries.append((skey, f"{mode} {child.name}\0".encode("utf-8") + bytes.fromhex(c_hex)))
    entries.sort(key=lambda item: item[0])
    body = b"".join(rec for _, rec in entries)
    return hashlib.sha1(f"tree {len(body)}\0".encode("ascii") + body).hexdigest()


def _strip_rust_comments_keep_strings(src: str, *, blank_strings: bool = False) -> str:
    """Minimal pure-Python Rust comment/string blanker (zero repo-helper imports)."""
    out: list[str] = []
    i = 0
    n = len(src)
    while i < n:
        if src.startswith("//", i):
            j = src.find("\n", i + 2)
            if j == -1:
                break
            out.append("\n")
            i = j + 1
        elif src.startswith("/*", i):
            depth = 1
            j = i + 2
            while j < n and depth > 0:
                if src.startswith("/*", j):
                    depth += 1
                    j += 2
                elif src.startswith("*/", j):
                    depth -= 1
                    j += 2
                else:
                    if src[j] == "\n":
                        out.append("\n")
                    j += 1
            i = j
        elif src[i] == "r" and i + 1 < n and src[i + 1] in ('"', "#"):
            hashes = 0
            j = i + 1
            while j < n and src[j] == "#":
                hashes += 1
                j += 1
            if j < n and src[j] == '"':
                end_tok = '"' + ("#" * hashes)
                k = src.find(end_tok, j + 1)
                end_idx = n if k == -1 else k + len(end_tok)
                seg = src[i:end_idx]
                out.append("".join("\n" if ch == "\n" else " " for ch in seg) if blank_strings else seg)
                i = end_idx
            else:
                out.append(src[i])
                i += 1
        elif src[i] == '"':
            # Check not char literal `'"'`
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == '"':
                    j += 1
                    break
                j += 1
            seg = src[i:j]
            out.append("".join("\n" if ch == "\n" else " " for ch in seg) if blank_strings else seg)
            i = j
        elif src[i] == "'" and i + 2 < n:
            if src[i + 1] == "\\" and i + 3 < n and src[i + 3] == "'":
                out.append("    " if blank_strings else src[i : i + 4])
                i += 4
            elif src[i + 2] == "'":
                out.append("   " if blank_strings else src[i : i + 3])
                i += 3
            else:
                out.append(src[i])
                i += 1
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def _discover_rust_mods_pure(code_no_strings: str) -> list[tuple[tuple[str, ...], str]]:
    """Find external `mod foo;` declarations along with enclosing inline `mod bar { ... }` path."""
    found: list[tuple[tuple[str, ...], str]] = []
    pos = 0
    n = len(code_no_strings)
    inline_stack: list[tuple[str, int]] = []
    brace_depth = 0

    token_re = re.compile(r"\{|\}|\bmod\s+(?:r#)?([A-Za-z_][A-Za-z0-9_]*)\s*([;{])")
    for m in token_re.finditer(code_no_strings):
        tok = m.group(0)
        if tok == "{":
            brace_depth += 1
        elif tok == "}":
            brace_depth -= 1
            while inline_stack and inline_stack[-1][1] > brace_depth:
                inline_stack.pop()
        else:
            mod_name = m.group(1)
            punct = m.group(2)
            cur_inline = tuple(name for name, _ in inline_stack)
            if punct == ";":
                found.append((cur_inline, mod_name))
            else:
                brace_depth += 1
                inline_stack.append((mod_name, brace_depth))
        pos = m.end()
        if pos >= n:
            break
    return found


def recompute_crate_manifest_pure(repo_root: Path) -> dict[str, Any]:
    """Independently recompute the `jvmcontract` crate + embedded-asset manifest using stdlib only."""
    cargo_toml_path = repo_root / "lib/Cargo.toml"
    cargo_lock_path = repo_root / "lib/Cargo.lock"
    if not cargo_toml_path.is_file() or not cargo_lock_path.is_file():
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "dependency-pin-mismatch",
            "missing lib/Cargo.toml or lib/Cargo.lock in workspace tree",
        )
    cargo_toml = tomllib.loads(cargo_toml_path.read_text(encoding="utf-8"))
    lib_entry = "lib/" + cargo_toml.get("lib", {}).get("path", "src/lib.rs")
    bin_entries = ["lib/" + b["path"] for b in cargo_toml.get("bin", []) if "path" in b]

    seen_rs: set[str] = set()

    def resolve_child(parent_rel: str, inline_path: tuple[str, ...], mod_name: str) -> str:
        p = Path(parent_rel)
        base_dir = p.parent if p.name in ("lib.rs", "main.rs", "mod.rs") else p.parent / p.stem
        for seg in inline_path:
            base_dir = base_dir / seg
        for cand in ((base_dir / f"{mod_name}.rs").as_posix(), (base_dir / mod_name / "mod.rs").as_posix()):
            if (repo_root / cand).is_file():
                return cand
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "dependency-pin-mismatch",
            f"missing linked Rust module {mod_name!r} declared in {parent_rel}",
        )

    def walk(file_rel: str) -> None:
        if file_rel in seen_rs:
            return
        full_p = repo_root / file_rel
        if not full_p.is_file():
            raise DiagnosticRejection(
                "provenance_or_pin_refusal",
                "dependency-pin-mismatch",
                f"missing crate entry file {file_rel}",
            )
        seen_rs.add(file_rel)
        blanked = _strip_rust_comments_keep_strings(full_p.read_text(encoding="utf-8"), blank_strings=True)
        for inline_p, sub_mod in _discover_rust_mods_pure(blanked):
            walk(resolve_child(file_rel, inline_p, sub_mod))

    walk(lib_entry)
    for b_rel in bin_entries:
        walk(b_rel)

    embedded: set[str] = set()
    for rs_rel in sorted(seen_rs):
        no_comments = _strip_rust_comments_keep_strings((repo_root / rs_rel).read_text(encoding="utf-8"), blank_strings=False)
        parent_parts = list(Path(rs_rel).parent.parts)
        for inc in _DIRECT_INCLUDE_RE.findall(no_comments):
            parts = list(parent_parts)
            for seg in Path(inc).parts:
                if seg in ("", "."):
                    continue
                if seg == "..":
                    parts.pop()
                else:
                    parts.append(seg)
            emb_rel = "/".join(parts)
            if not (repo_root / emb_rel).is_file():
                raise DiagnosticRejection(
                    "provenance_or_pin_refusal",
                    "dependency-pin-mismatch",
                    f"missing compile-time embedded asset {emb_rel} referenced by {rs_rel}",
                )
            embedded.add(emb_rel)
        if Path(rs_rel).name == "models.rs":
            for cls_rel in _MODEL_MACRO_RE.findall(no_comments):
                emb_rel = f"lib/models/classes/{cls_rel}"
                if not (repo_root / emb_rel).is_file():
                    raise DiagnosticRejection(
                        "provenance_or_pin_refusal",
                        "dependency-pin-mismatch",
                        f"missing embedded model class {emb_rel}",
                    )
                embedded.add(emb_rel)

    all_files = sorted(seen_rs | embedded | {"lib/Cargo.toml", "lib/Cargo.lock"})
    h = hashlib.sha256()
    for rel in all_files:
        h.update(f"{rel}\0{sha256_file(repo_root / rel)}\n".encode("utf-8"))
    return {
        "rustModuleCount": len(seen_rs),
        "embeddedAssetCount": len(embedded),
        "totalFileCount": len(all_files),
        "manifestSha256": h.hexdigest(),
    }


def compute_q140_canonical_dag_sha256(gates: list[list[Any]], word: list[int], conditions: list[int], max_var: int) -> str:
    gate_map: dict[int, list[Any]] = {int(g[0]): g for g in gates}
    slots: list[tuple[Any, ...]] = [("unused",)]
    if max_var >= 1:
        slots.append(("constTrue",))
    input_ordinal = 0
    for v in range(2, max_var + 1):
        g = gate_map.get(v)
        if g is None:
            input_ordinal += 1
            slots.append(("input", input_ordinal))
        elif g[1] == "and":
            slots.append(("and", int(g[2]), int(g[3])))
        elif g[1] == "xor":
            slots.append(("xor", int(g[2]), int(g[3])))
        elif g[1] == "ite":
            slots.append(("ite", int(g[2]), int(g[3]), int(g[4])))
        else:
            raise DiagnosticRejection("structural_refusal", "reference-graph-schema", f"unknown gate op {g[1]!r}")
    payload = {
        "gates": slots,
        "wordLits": [int(w) for w in word],
        "condLits": [int(c) for c in conditions],
    }
    return sha256_bytes(json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def derive_expected_branch_frames(req: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """Derive exact `direct` vs `zero_origin_fallback` branch trace solely from the external request."""
    if not isinstance(req, dict) or req.get("rule") != "Blaster::cycled":
        raise DiagnosticRejection("structural_refusal", "request-schema", "expected rule == 'Blaster::cycled'")
    dom = req.get("domain")
    shape = req.get("shape")
    if not isinstance(dom, dict) or not isinstance(shape, dict):
        raise DiagnosticRejection("structural_refusal", "request-schema", "missing domain or shape in request")

    width = _parse_int(dom.get("width"), "domain.width")
    least = _parse_int(dom.get("least"), "domain.least")
    most = _parse_int(dom.get("most"), "domain.most")
    if width != 64 or dom.get("signed") is not True or (least, most) != (-(1 << 63), (1 << 63) - 1):
        raise DiagnosticRejection("structural_refusal", "request-schema", "expected full signed 64-bit domain")

    size = _parse_int(shape.get("size"), "shape.size")
    offset = _parse_int(shape.get("offset"), "shape.offset")
    units_raw = shape.get("units")
    if size != 3 or not isinstance(units_raw, list) or len(units_raw) != 1:
        raise DiagnosticRejection("structural_refusal", "request-schema", "expected size==3 and 1 unit")

    u0 = units_raw[0]
    if not isinstance(u0, dict):
        raise DiagnosticRejection("structural_refusal", "request-schema", "unit[0] must be object")
    u_size = _parse_int(u0.get("size"), "unit[0].size")
    u_const = _parse_int(u0.get("constant"), "unit[0].constant")
    u_words = u0.get("words")
    if u_size != 2 or u_const != 0 or u_words != []:
        raise DiagnosticRejection("structural_refusal", "request-schema", "expected unit[0]=(size=2, constant=0, words=[])")

    units = [{"size": u_size, "constant": str(u_const), "wordCount": 0}]
    w_low, w_high = -(1 << 63), (1 << 63) - 1

    def frame_at(depth: int, cur_offset: int, cur_units: list[dict[str, Any]]) -> dict[str, Any]:
        ends = (least, most)
        for u in cur_units:
            uc = int(u["constant"])
            us = int(u["size"])
            ends = ((ends[0] + uc) // us, (ends[1] + uc) // us)
        first = (ends[0] - cur_offset) // size
        last = (ends[1] - cur_offset) // size
        origin = cur_offset
        for u in reversed(cur_units):
            origin = origin * int(u["size"]) - int(u["constant"])
        terms = 2 + sum(1 + int(u["wordCount"]) for u in cur_units)
        fl_ok = first >= w_low and last <= w_high
        orig_ok = w_low <= origin <= w_high
        terms_ok = terms <= SUMS_TERMS_LIMIT
        fallback = (not fl_ok) or (not orig_ok) or (not terms_ok)
        return {
            "depth": depth,
            "width": width,
            "least": str(least),
            "most": str(most),
            "size": size,
            "offset": str(cur_offset),
            "units": cur_units,
            "ends": [str(ends[0]), str(ends[1])],
            "first": str(first),
            "last": str(last),
            "origin": str(origin),
            "terms": terms,
            "firstLastWithinWidth": fl_ok,
            "originWithinWidth": orig_ok,
            "termsWithinLimit": terms_ok,
            "action": "fallback_to_zero" if fallback else "emit_direct",
        }

    f0 = frame_at(0, offset, units)
    frames = [f0]
    if f0["action"] == "fallback_to_zero":
        z_units = [{"size": u["size"], "constant": "0", "wordCount": 0} for u in units]
        f1 = frame_at(1, 0, z_units)
        frames.append(f1)
        return "zero_origin_fallback", frames
    return "direct", frames


class ROBDD:
    """Reduced Ordered Binary Decision Diagram engine supporting existential projection & witness extraction."""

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

    def project_exists(self, root: int, eliminate_levels: set[int]) -> int:
        if not eliminate_levels or root in (0, 1):
            return root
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

    def extract_assignment(self, root: int, all_levels: list[int]) -> dict[int, bool]:
        """Extract a concrete satisfying Boolean assignment `{level: bool}` for `root != 0`."""
        if root == 0:
            raise ValueError("cannot extract assignment from FALSE ROBDD")
        chosen: dict[int, bool] = {}
        cur = root
        while cur not in (0, 1):
            lvl, lo, hi = self.nodes[cur]
            if lo != 0:
                chosen[lvl] = False
                cur = lo
            else:
                chosen[lvl] = True
                cur = hi
        for lvl in all_levels:
            chosen.setdefault(lvl, False)
        return chosen


def canonical_clause(lits: list[int]) -> tuple[int, ...] | None:
    """Normalize a CNF clause: deduplicate literals, return `None` if tautological (`l` and `-l`)."""
    s: set[int] = set()
    for raw in lits:
        lit = int(raw)
        if lit == 0:
            raise DiagnosticRejection("structural_refusal", "clause-format", "0 literal forbidden in clause")
        if -lit in s:
            return None
        s.add(lit)
    return tuple(sorted(s, key=lambda x: (abs(x), x < 0)))


def expected_tseitin_clause_list_for_gate(
    gate: tuple[str, ...],
    out_svar: int,
    map_lit,
) -> list[tuple[int, ...]]:
    """Ordered list of canonical non-tautological Tseitin CNF clauses emitted for `gate` (preserving multiplicities)."""
    op = gate[0]
    o = out_svar
    if op == "and":
        a, b = map_lit(int(gate[1])), map_lit(int(gate[2]))
        raw = [[-o, a], [-o, b], [o, -a, -b]]
    elif op == "xor":
        x, y = map_lit(int(gate[1])), map_lit(int(gate[2]))
        raw = [[-o, x, y], [-o, -x, -y], [o, -x, y], [o, x, -y]]
    elif op == "ite":
        c, a, b = map_lit(int(gate[1])), map_lit(int(gate[2])), map_lit(int(gate[3]))
        raw = [[-c, -a, o], [-c, a, -o], [c, -b, o], [c, b, -o]]
    else:
        raise ValueError(f"unsupported gate op {op!r}")
    out: list[tuple[int, ...]] = []
    for cl in raw:
        norm = canonical_clause(cl)
        if norm is not None:
            out.append(norm)
    return out


def expected_tseitin_clauses_for_gate(
    gate: tuple[str, ...],
    out_svar: int,
    map_lit,
) -> set[tuple[int, ...]]:
    """Canonical Tseitin CNF clause set emitted by `Blaster::{and,xor,ite}_clauses` under `map_lit`."""
    return set(expected_tseitin_clause_list_for_gate(gate, out_svar, map_lit))


class ReferenceGraphModel:
    """Pre-compiled ROBDD and concrete evaluator for the verified pre-numbering reference graph."""

    def __init__(self, ref_circuit: dict[str, Any]) -> None:
        self.max_var: int = int(ref_circuit["maxVar"])
        self.cycles_vars: list[int] = [int(v) for v in ref_circuit["inputs"]["cycles"]]
        self.pos_vars: list[int] = [int(v) for v in ref_circuit["inputs"]["position"]]
        self.unit_vars: list[list[int]] = [[int(v) for v in u] for u in ref_circuit["inputs"]["units"]]
        self.parts_bits64: dict[str, Any] = ref_circuit["partsBits64"]
        self.word_lits: list[int] = [int(l) for l in ref_circuit["word"]]
        self.cond_lits: list[int] = [int(l) for l in ref_circuit["conditions"]]

        self.input_vars_set: set[int] = set(self.cycles_vars) | set(self.pos_vars)
        for uv in self.unit_vars:
            self.input_vars_set.update(uv)
        if len(self.cycles_vars) != 62 or len(self.pos_vars) != 2 or self.unit_vars != [[801]] and len(self.unit_vars[0]) != 1:
            raise DiagnosticRejection("structural_refusal", "reference-graph-schema", "unexpected cycled input bit widths")

        self.gates: dict[int, tuple[Any, ...]] = {}
        for g in ref_circuit["gates"]:
            gv = int(g[0])
            op = str(g[1])
            if gv < 2 or gv > self.max_var or gv in self.input_vars_set or gv in self.gates:
                raise DiagnosticRejection("structural_refusal", "reference-graph-schema", f"invalid gate id {gv}")
            if op in ("and", "xor") and len(g) == 4:
                a, b = int(g[2]), int(g[3])
                if not (1 <= abs(a) < gv and 1 <= abs(b) < gv):
                    raise DiagnosticRejection("structural_refusal", "reference-graph-schema", f"non-topological gate {gv}")
                self.gates[gv] = (op, a, b)
            elif op == "ite" and len(g) == 5:
                c, a, b = int(g[2]), int(g[3]), int(g[4])
                if not (1 <= abs(c) < gv and 1 <= abs(a) < gv and 1 <= abs(b) < gv):
                    raise DiagnosticRejection("structural_refusal", "reference-graph-schema", f"non-topological ite {gv}")
                self.gates[gv] = (op, c, a, b)
            else:
                raise DiagnosticRejection("structural_refusal", "reference-graph-schema", f"malformed gate {g!r}")

        # Build MSB-first interleaved variable ordering matching Q140 (`r[0], c[61], ..., c[2], c[1], p[1], c[0], p[0]`)
        # so the entire 803-gate ROBDD stays ~3,000 nodes and compiles in <10 ms!
        ordered_inputs: list[int] = [self.unit_vars[0][0]]
        for idx in range(61, 1, -1):
            ordered_inputs.append(self.cycles_vars[idx])
        ordered_inputs.extend([self.cycles_vars[1], self.pos_vars[1], self.cycles_vars[0], self.pos_vars[0]])

        self.bdd = ROBDD()
        self.var_to_level: dict[int, int] = {}
        self.level_to_var: dict[int, int] = {}
        for lvl, gv in enumerate(ordered_inputs):
            self.var_to_level[gv] = lvl
            self.level_to_var[lvl] = gv
        self.input_levels: list[int] = list(range(len(ordered_inputs)))
        self.next_free_level: int = len(ordered_inputs)

        self.var_bdd: dict[int, int] = {1: ROBDD.TRUE}
        for gv in ordered_inputs:
            self.var_bdd[gv] = self.bdd.var(self.var_to_level[gv])

        for gv in sorted(self.gates):
            g_def = self.gates[gv]
            if g_def[0] == "and":
                self.var_bdd[gv] = self.bdd.apply(0, self.lit_bdd(g_def[1]), self.lit_bdd(g_def[2]))
            elif g_def[0] == "xor":
                self.var_bdd[gv] = self.bdd.apply(2, self.lit_bdd(g_def[1]), self.lit_bdd(g_def[2]))
            else:
                self.var_bdd[gv] = self.bdd.ite(self.lit_bdd(g_def[1]), self.lit_bdd(g_def[2]), self.lit_bdd(g_def[3]))

    def lit_bdd(self, lit: int) -> int:
        v = abs(lit)
        b = self.var_bdd[v]
        return b if lit > 0 else self.bdd.neg(b)

    def independent_cone(self, raw_query_lits: list[int]) -> tuple[set[int], set[int]]:
        """Reconstruct `(needed_gates, needed_inputs)` backward from `raw_query_lits` alone."""
        needed_gates: set[int] = set()
        needed_inputs: set[int] = set()
        seen: set[int] = set()
        stack: list[int] = []
        for raw_l in raw_query_lits:
            lit = int(raw_l)
            if lit == 1:
                continue
            v = abs(lit)
            if v == 1:
                continue
            if v < 2 or v > self.max_var or (v not in self.input_vars_set and v not in self.gates):
                raise DiagnosticRejection(
                    "structural_refusal",
                    "query-literal-range",
                    f"query literal {lit} references unknown pre-numbering variable {v}",
                )
            stack.append(v)

        while stack:
            v = stack.pop()
            if v in seen or v < 2:
                continue
            seen.add(v)
            if v in self.input_vars_set:
                needed_inputs.add(v)
            else:
                needed_gates.add(v)
                g_def = self.gates[v]
                for operand in g_def[1:]:
                    ov = abs(int(operand))
                    if ov >= 2 and ov not in seen:
                        stack.append(ov)
        return needed_gates, needed_inputs

    def evaluate_concrete(self, input_vals: dict[int, bool]) -> dict[int, bool]:
        vals: dict[int, bool] = {1: True}
        for iv in self.input_vars_set:
            vals[iv] = bool(input_vals.get(iv, False))
        for gv in sorted(self.gates):
            g_def = self.gates[gv]
            if g_def[0] == "and":
                a = vals[abs(g_def[1])] if g_def[1] > 0 else (not vals[abs(g_def[1])])
                b = vals[abs(g_def[2])] if g_def[2] > 0 else (not vals[abs(g_def[2])])
                vals[gv] = a and b
            elif g_def[0] == "xor":
                a = vals[abs(g_def[1])] if g_def[1] > 0 else (not vals[abs(g_def[1])])
                b = vals[abs(g_def[2])] if g_def[2] > 0 else (not vals[abs(g_def[2])])
                vals[gv] = a != b
            else:
                c = vals[abs(g_def[1])] if g_def[1] > 0 else (not vals[abs(g_def[1])])
                a = vals[abs(g_def[2])] if g_def[2] > 0 else (not vals[abs(g_def[2])])
                b = vals[abs(g_def[3])] if g_def[3] > 0 else (not vals[abs(g_def[3])])
                vals[gv] = a if c else b
        return vals

    def decode_tuple_from_level_assignment(self, level_assign: dict[int, bool]) -> dict[str, Any]:
        input_vals = {
            gv: bool(level_assign.get(lvl, False))
            for gv, lvl in self.var_to_level.items()
        }
        raw_c = 0
        for i, gv in enumerate(self.cycles_vars):
            if input_vals[gv]:
                raw_c |= 1 << i
        if raw_c & (1 << 61):
            c_signed = raw_c - (1 << 62)
        else:
            c_signed = raw_c

        p_val = sum((1 << i) for i, gv in enumerate(self.pos_vars) if input_vals[gv])
        r_val = 1 if input_vals[self.unit_vars[0][0]] else 0
        exact_z = 2 * (3 * c_signed + p_val) + r_val

        all_vals = self.evaluate_concrete(input_vals)
        raw_w64 = 0
        for i, wl in enumerate(self.word_lits):
            b = all_vals[abs(wl)] if wl > 0 else (not all_vals[abs(wl)])
            if b:
                raw_w64 |= 1 << i
        w64_signed = raw_w64 - (1 << 64) if (raw_w64 & (1 << 63)) else raw_w64
        conds_hold = [
            (all_vals[abs(cl)] if cl > 0 else (not all_vals[abs(cl)]))
            for cl in self.cond_lits
        ]
        return {
            "c": str(c_signed),
            "p": p_val,
            "units": [r_val],
            "unwrappedExactZ": str(exact_z),
            "graphWord64": str(w64_signed),
            "graphConditionsHold": conds_hold,
        }


def _derive_expected_disposable_bits_and_cycles_sha256(repo_root: Path) -> tuple[str, str]:
    """Independently derive expected disposable `bits.rs` and `cycles.rs` SHA-256s from `repo_root`."""
    bits_text = (repo_root / "lib/src/bmc/bits.rs").read_text(encoding="utf-8")
    bits_needle = "mod cycles;\n"
    if bits_text.count(bits_needle) != 1:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "capture-artifact-pin-mismatch",
            "expected unique `mod cycles;` in lib/src/bmc/bits.rs when verifying disposable variant digest",
        )
    exp_bits_sha = sha256_bytes(bits_text.replace(bits_needle, "mod cycles;\npub mod deferred_probe;\n", 1).encode("utf-8"))

    cycles_text = (repo_root / "lib/src/bmc/bits/cycles.rs").read_text(encoding="utf-8")
    guard_needle = (
        "        if !within((first, last), all(width)) || !within((origin, origin), all(width)) "
        "|| terms > super::super::sums::TERMS {\n"
        "            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, "
        "words: Vec::new() }).collect();\n"
        "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));\n"
        "        }"
    )
    if cycles_text.count(guard_needle) != 1:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "capture-artifact-pin-mismatch",
            "expected unique fallback guard in lib/src/bmc/bits/cycles.rs when verifying disposable variant digest",
        )
    replacement = (
        "        let (_fl_ok, _orig_ok, _terms_ok) = ("
        "within((first, last), all(width)), "
        "within((origin, origin), all(width)), "
        "terms <= super::super::sums::TERMS);\n"
        "        if !_fl_ok || !_orig_ok || !_terms_ok {\n"
        "            super::deferred_probe::record_cycled_frame("
        "width, least, most, shape, ends, first, last, origin, terms, "
        "_fl_ok, _orig_ok, _terms_ok, \"fallback_to_zero\");\n"
        "            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, "
        "words: Vec::new() }).collect();\n"
        "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));\n"
        "        }\n"
        "        super::deferred_probe::record_cycled_frame("
        "width, least, most, shape, ends, first, last, origin, terms, "
        "_fl_ok, _orig_ok, _terms_ok, \"emit_direct\");"
    )
    exp_inst_cycles_sha = sha256_bytes(cycles_text.replace(guard_needle, replacement, 1).encode("utf-8"))
    return exp_bits_sha, exp_inst_cycles_sha


def verify_provenance_and_pins(
    capture: dict[str, Any],
    *,
    repo_root: Path,
    verify_workspace_pins: bool,
) -> dict[str, Any]:
    """Validate all recorded identities without inferring missing pins from `repo_root`."""
    prov = capture.get("provenance")
    if not isinstance(prov, dict):
        raise DiagnosticRejection("provenance_or_pin_refusal", "missing-required-identity", "missing provenance object")

    if not _is_hex(prov.get("workspaceBaseRevision"), 40):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            f"missing or invalid workspaceBaseRevision: {prov.get('workspaceBaseRevision')!r}",
        )

    trial_rec = prov.get("trialRevisionReconciliation")
    if (
        not isinstance(trial_rec, dict)
        or trial_rec.get("commonTrialRevision") != EXPECTED_COMMON_TRIAL_REVISION
        or not isinstance(trial_rec.get("coreCycleAndSatFilesIdenticalToTrialRevision"), bool)
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-revision-mismatch",
            f"missing or mismatched trialRevisionReconciliation.commonTrialRevision (expected {EXPECTED_COMMON_TRIAL_REVISION})",
        )

    core_pins = prov.get("coreSourcePins")
    if not isinstance(core_pins, dict):
        raise DiagnosticRejection("provenance_or_pin_refusal", "missing-required-identity", "missing coreSourcePins map")
    for req_rel in REQUIRED_CORE_PINS:
        entry = core_pins.get(req_rel)
        if not isinstance(entry, dict) or not _is_hex(entry.get("sha256"), 64) or not _is_hex(entry.get("gitSha1"), 40):
            raise DiagnosticRejection(
                "provenance_or_pin_refusal",
                "missing-required-identity",
                f"missing or malformed SHA-256 / Git blob pin for required dependency {req_rel}",
            )

    crate_unit = prov.get("crateCompilationUnit")
    if (
        not isinstance(crate_unit, dict)
        or not isinstance(crate_unit.get("totalFileCount"), int)
        or crate_unit["totalFileCount"] < 150
        or not _is_hex(crate_unit.get("manifestSha256"), 64)
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            "missing or incomplete crateCompilationUnit manifest identity",
        )

    linked_solver = prov.get("linkedSolver")
    if not isinstance(linked_solver, dict):
        raise DiagnosticRejection("provenance_or_pin_refusal", "missing-required-identity", "missing linkedSolver block")
    c_lock = linked_solver.get("cargoLock")
    stmt_rec = linked_solver.get("statementRecord")
    runtime_sig = _nonempty_str(linked_solver.get("runtimeSignature"))
    if (
        not isinstance(c_lock, dict)
        or _nonempty_str(c_lock.get("name")) != "cadical"
        or not _nonempty_str(c_lock.get("version"))
        or not _is_hex(c_lock.get("checksum"), 64)
        or not runtime_sig
        or not isinstance(stmt_rec, dict)
        or not _nonempty_str(stmt_rec.get("solver"))
        or not _nonempty_str(stmt_rec.get("version"))
        or not _nonempty_str(stmt_rec.get("source"))
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            "missing or incomplete linked CaDiCaL solver Cargo.lock / statementRecord / runtimeSignature identity",
        )
    expected_stmt_source = f"bundled by the Rust crate {c_lock['name']} {c_lock['version']}"
    expected_runtime_sig = f"{stmt_rec['solver']} {stmt_rec['version']} (bundled)"
    if stmt_rec.get("source") != expected_stmt_source or runtime_sig != expected_runtime_sig:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "linked-solver-lock-mismatch",
            f"linkedSolver runtimeSignature/statementRecord ({runtime_sig!r} / {stmt_rec.get('source')!r}) "
            f"disagrees with expected ({expected_runtime_sig!r} / {expected_stmt_source!r})",
        )

    tools = prov.get("toolIdentities")
    if (
        not isinstance(tools, dict)
        or not _nonempty_str(tools.get("rustcVersion")).startswith("rustc ")
        or not _nonempty_str(tools.get("cargoVersion")).startswith("cargo ")
        or not _nonempty_str(tools.get("pythonVersion")).startswith("Python ")
        or not isinstance(tools.get("cargoProfile"), dict)
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            "missing or ambiguous rustc, cargo, python, or cargoProfile identity (verifier never infers from host)",
        )

    # Compare `linkedSolver.cargoLock` and `toolIdentities.cargoProfile` against actual `lib/Cargo.lock` & `lib/Cargo.toml`:
    cargo_lock_path = repo_root / "lib/Cargo.lock"
    cargo_toml_path = repo_root / "lib/Cargo.toml"
    if not cargo_lock_path.is_file() or not cargo_toml_path.is_file():
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            f"missing lib/Cargo.lock or lib/Cargo.toml under {repo_root}",
        )
    parsed_lock = tomllib.loads(cargo_lock_path.read_text(encoding="utf-8"))
    cadical_pkgs = [p for p in parsed_lock.get("package", []) if p.get("name") == "cadical"]
    if len(cadical_pkgs) != 1:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "linked-solver-lock-mismatch",
            f"expected unique cadical entry in lib/Cargo.lock, found {len(cadical_pkgs)}",
        )
    expected_cadical_lock = {
        "name": cadical_pkgs[0]["name"],
        "version": cadical_pkgs[0]["version"],
        "source": cadical_pkgs[0].get("source"),
        "checksum": cadical_pkgs[0].get("checksum"),
        "dependencies": list(cadical_pkgs[0].get("dependencies", [])),
    }
    if c_lock != expected_cadical_lock:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "linked-solver-lock-mismatch",
            f"linkedSolver.cargoLock {c_lock!r} disagrees with pinned lib/Cargo.lock {expected_cadical_lock!r}",
        )

    parsed_toml = tomllib.loads(cargo_toml_path.read_text(encoding="utf-8"))
    expected_profile = {
        "name": "test-fast",
        "settings": (parsed_toml.get("profile") or {}).get("test-fast") or {},
        "offline": True,
    }
    if tools.get("cargoProfile") != expected_profile:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "cargo-profile-mismatch",
            f"toolIdentities.cargoProfile {tools.get('cargoProfile')!r} disagrees with lib/Cargo.toml {expected_profile!r}",
        )

    cap_changes = prov.get("captureChanges")
    parity = (cap_changes or {}).get("uninstrumentedBaselineParity") if isinstance(cap_changes, dict) else None
    if (
        not isinstance(cap_changes, dict)
        or cap_changes.get("producerScriptPath") != EXPECTED_PRODUCER_SCRIPT_REL
        or not _is_hex(cap_changes.get("producerScriptSha256"), 64)
        or not _is_hex(cap_changes.get("probeBundleSha256"), 64)
        or not isinstance(parity, dict)
        or parity.get("verified") is not True
        or parity.get("zeroDecisionOrClauseCountDrift") is not True
        or not _is_hex(parity.get("compiledBitsRsSha256"), 64)
        or not _is_hex(parity.get("unmodifiedCyclesRsSha256"), 64)
        or not _is_hex(parity.get("instrumentedCyclesRsSha256"), 64)
        or not _is_hex(parity.get("compiledSatRsSha256"), 64)
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "uninstrumented-parity-missing",
            "capture is missing verified uninstrumented-baseline parity attestation or compiled file digests",
        )

    prod_script_path = repo_root / EXPECTED_PRODUCER_SCRIPT_REL
    if verify_workspace_pins or prod_script_path.is_file():
        if not prod_script_path.is_file():
            raise DiagnosticRejection(
                "provenance_or_pin_refusal",
                "producer-script-pin-mismatch",
                f"missing producer script {EXPECTED_PRODUCER_SCRIPT_REL} under {repo_root}",
            )
        actual_prod_sha = sha256_file(prod_script_path)
        if cap_changes["producerScriptSha256"] != actual_prod_sha:
            raise DiagnosticRejection(
                "provenance_or_pin_refusal",
                "producer-script-pin-mismatch",
                f"producerScriptSha256 {cap_changes['producerScriptSha256'][:12]} != actual {actual_prod_sha[:12]}",
            )

    var_arts = cap_changes.get("disposableVariantArtifacts")
    base_art = (var_arts or {}).get("unmodifiedBaseline") if isinstance(var_arts, dict) else None
    inst_art = (var_arts or {}).get("instrumentedCapture") if isinstance(var_arts, dict) else None
    req_art_hex_keys = (
        "generatedBitsRsSha256",
        "generatedCyclesRsSha256",
        "compiledSatRsSha256",
        "generatedDeferredProbeRsSha256",
        "generatedProbeBinRsSha256",
        "probeBundleSha256",
        "compiledBinarySha256",
    )
    for label, expected_vname, art in (
        ("unmodifiedBaseline", "unmodified-baseline", base_art),
        ("instrumentedCapture", "instrumented-capture", inst_art),
    ):
        if (
            not isinstance(art, dict)
            or art.get("variant") != expected_vname
            or any(not _is_hex(art.get(k), 64) for k in req_art_hex_keys)
            or not isinstance(art.get("compiledBinaryBytes"), int)
            or art["compiledBinaryBytes"] <= 0
        ):
            raise DiagnosticRejection(
                "provenance_or_pin_refusal",
                "capture-artifact-pin-mismatch",
                f"missing or malformed disposableVariantArtifacts.{label} digests",
            )
    assert isinstance(base_art, dict) and isinstance(inst_art, dict)
    if (
        base_art["generatedCyclesRsSha256"] != core_pins["lib/src/bmc/bits/cycles.rs"]["sha256"]
        or base_art["generatedCyclesRsSha256"] != parity["unmodifiedCyclesRsSha256"]
        or inst_art["generatedCyclesRsSha256"] != parity["instrumentedCyclesRsSha256"]
        or base_art["compiledSatRsSha256"] != core_pins["lib/src/bmc/sat.rs"]["sha256"]
        or inst_art["compiledSatRsSha256"] != core_pins["lib/src/bmc/sat.rs"]["sha256"]
        or inst_art["compiledSatRsSha256"] != parity["compiledSatRsSha256"]
        or base_art["generatedBitsRsSha256"] != inst_art["generatedBitsRsSha256"]
        or inst_art["generatedBitsRsSha256"] != parity["compiledBitsRsSha256"]
        or inst_art["probeBundleSha256"] != cap_changes["probeBundleSha256"]
        or base_art["generatedProbeBinRsSha256"] != inst_art["generatedProbeBinRsSha256"]
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "capture-artifact-pin-mismatch",
            "disposableVariantArtifacts digests disagree with coreSourcePins or uninstrumentedBaselineParity",
        )

    refs = prov.get("referenceBindings")
    q117_ref = (refs or {}).get("q117SharedMathCore") if isinstance(refs, dict) else None
    q140_ref = (refs or {}).get("q140CycleGraph") if isinstance(refs, dict) else None
    q118_ref = (refs or {}).get("q118JvmDifferential") if isinstance(refs, dict) else None
    if (
        not isinstance(q117_ref, dict)
        or not _nonempty_str(q117_ref.get("path"))
        or not _is_hex(q117_ref.get("sha256"), 64)
        or not isinstance(q140_ref, dict)
        or not _nonempty_str(q140_ref.get("resultsPath"))
        or not _is_hex(q140_ref.get("resultsSha256"), 64)
        or not _nonempty_str(q140_ref.get("exportedBridgePath"))
        or not _is_hex(q140_ref.get("exportedBridgeSha256"), 64)
        or not _is_hex(q140_ref.get("canonical803SlotDagSha256"), 64)
        or not isinstance(q118_ref, dict)
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            "missing Q117, Q140, or Q118 reviewed reference bindings",
        )
    if (
        q117_ref.get("landedCommit") != EXPECTED_Q117_LANDED_COMMIT
        or q140_ref.get("landedCommit") != EXPECTED_Q140_LANDED_COMMIT
        or q140_ref.get("q114LandedCommit") != EXPECTED_Q114_LANDED_COMMIT
        or q118_ref.get("landedCommit") != EXPECTED_Q118_LANDED_COMMIT
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-revision-mismatch",
            "referenceBindings landedCommit fields disagree with reviewed Q117/Q140/Q114/Q118 commit IDs",
        )

    # Read actual Q140 `results.json` and Q114 `ExportedBridge.lean` files on disk so Q140 digest never comes solely from stream!
    q140_res_file = repo_root / q140_ref["resultsPath"]
    q114_bridge_file = repo_root / q140_ref["exportedBridgePath"]
    if not q140_res_file.is_file() or not q114_bridge_file.is_file():
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-reference-graph",
            f"missing Q140 results.json or Q114 ExportedBridge.lean under {repo_root}",
        )
    actual_q140_res_bytes = q140_res_file.read_bytes()
    actual_q114_bridge_sha = sha256_file(q114_bridge_file)
    if sha256_bytes(actual_q140_res_bytes) != q140_ref["resultsSha256"]:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-graph-pin-mismatch",
            f"Q140 results.json SHA-256 mismatch ({sha256_bytes(actual_q140_res_bytes)[:12]} != {q140_ref['resultsSha256'][:12]})",
        )
    if actual_q114_bridge_sha != q140_ref["exportedBridgeSha256"]:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-graph-pin-mismatch",
            f"Q114 ExportedBridge.lean SHA-256 mismatch ({actual_q114_bridge_sha[:12]} != {q140_ref['exportedBridgeSha256'][:12]})",
        )
    q140_res_doc = json.loads(actual_q140_res_bytes.decode("utf-8"))
    actual_q140_dag_sha = ((q140_res_doc.get("robddEquivalence") or {}).get("offset0CanonicalDagSha256"))
    actual_q140_max_dag_sha = ((q140_res_doc.get("robddEquivalence") or {}).get("offsetMaxCanonicalDagSha256"))
    q140_pinned_bridge_sha = (
        (((q140_res_doc.get("q114Inputs") or {}).get("files") or {}).get(q140_ref["exportedBridgePath"]) or {}).get("expectedSha256")
    )
    if (
        not _is_hex(actual_q140_dag_sha, 64)
        or actual_q140_dag_sha != actual_q140_max_dag_sha
        or q140_ref["canonical803SlotDagSha256"] != actual_q140_dag_sha
        or q140_pinned_bridge_sha != actual_q114_bridge_sha
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-graph-pin-mismatch",
            "recorded Q140 canonical803SlotDagSha256 or ExportedBridge pin disagrees with actual Q140 results.json",
        )

    missing_pins = prov.get("missingPinsPerUse")
    if (
        not isinstance(missing_pins, dict)
        or not isinstance(missing_pins.get("liveCaptureGeneration"), list)
        or not missing_pins["liveCaptureGeneration"]
        or not isinstance(missing_pins.get("offlineProjectedRelationVerification"), list)
        or not isinstance(prov.get("reopeningTriggers"), list)
    ):
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            "missing missingPinsPerUse or reopeningTriggers disclosure",
        )

    workspace_checked = False
    if verify_workspace_pins:
        changed_deps: list[str] = []
        for rel, pin_obj in core_pins.items():
            f_path = repo_root / rel
            if not f_path.is_file():
                changed_deps.append(f"{rel} (missing)")
            else:
                act_sha = sha256_file(f_path)
                act_git = git_object_sha1_pure(repo_root, rel)
                if act_sha != pin_obj["sha256"] or act_git != pin_obj["gitSha1"]:
                    changed_deps.append(f"{rel} (recorded sha256={pin_obj['sha256'][:12]} != actual {act_sha[:12]})")
        core_git = prov.get("coreGitObjects") or {}
        if isinstance(core_git, dict):
            for g_rel, exp_git in core_git.items():
                if not (repo_root / g_rel).exists():
                    changed_deps.append(f"{g_rel} (missing git tree/blob)")
                elif git_object_sha1_pure(repo_root, g_rel) != exp_git:
                    changed_deps.append(f"{g_rel} (git object mismatch)")
        live_crate = recompute_crate_manifest_pure(repo_root)
        if (
            live_crate["manifestSha256"] != crate_unit["manifestSha256"]
            or live_crate["totalFileCount"] != crate_unit["totalFileCount"]
        ):
            changed_deps.append(
                f"crateCompilationUnit (recorded {crate_unit['totalFileCount']} files / "
                f"{crate_unit['manifestSha256'][:12]} != actual {live_crate['totalFileCount']} files / "
                f"{live_crate['manifestSha256'][:12]})"
            )
        if changed_deps:
            raise DiagnosticRejection(
                "provenance_or_pin_refusal",
                "reopened-by-dependency-change",
                f"saved capture {capture.get('captureId')!r} reopened by changed dependency input(s): {changed_deps}",
                details={"changedDependencies": changed_deps},
            )
        workspace_checked = True

    if (
        (repo_root / "lib/src/bmc/bits.rs").is_file()
        and (repo_root / "lib/src/bmc/bits/cycles.rs").is_file()
        and sha256_file(repo_root / "lib/src/bmc/bits.rs") == core_pins["lib/src/bmc/bits.rs"]["sha256"]
        and sha256_file(repo_root / "lib/src/bmc/bits/cycles.rs") == core_pins["lib/src/bmc/bits/cycles.rs"]["sha256"]
    ):
        exp_bits_sha, exp_inst_cycles_sha = _derive_expected_disposable_bits_and_cycles_sha256(repo_root)
        if inst_art["generatedBitsRsSha256"] != exp_bits_sha or inst_art["generatedCyclesRsSha256"] != exp_inst_cycles_sha:
            raise DiagnosticRejection(
                "provenance_or_pin_refusal",
                "capture-artifact-pin-mismatch",
                "disposableVariantArtifacts generated bits.rs or cycles.rs SHA-256 disagrees with deterministic patch of repo sources",
            )

    return {
        "workspacePinsVerified": workspace_checked,
        "q117Path": q117_ref["path"],
        "q117Sha256": q117_ref["sha256"],
        "q140CanonicalDagSha256": actual_q140_dag_sha,
    }


def load_and_bind_reference_graph(
    capture: dict[str, Any],
    *,
    repo_root: Path,
    pin_info: dict[str, Any],
    reference_math_core_override: Path | None = None,
) -> ReferenceGraphModel:
    """Verify the capture's pre-numbering graph against Q117 `shared-math-core.json` and Q140's DAG digest."""
    mc_path = reference_math_core_override or (repo_root / pin_info["q117Path"])
    if not mc_path.is_file():
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-reference-graph",
            f"missing Q117 reference math core at {mc_path}",
        )
    mc_bytes = mc_path.read_bytes()
    if reference_math_core_override is None and sha256_bytes(mc_bytes) != pin_info["q117Sha256"]:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-graph-pin-mismatch",
            f"Q117 shared-math-core.json SHA-256 mismatch ({sha256_bytes(mc_bytes)[:12]} != {pin_info['q117Sha256'][:12]})",
        )
    ref_circuit = json.loads(mc_bytes.decode("utf-8"))["circuit"]
    ref_gates_sha = sha256_bytes(canonical_json_bytes(ref_circuit["gates"]))
    ref_q140_sha = compute_q140_canonical_dag_sha256(
        ref_circuit["gates"], ref_circuit["word"], ref_circuit["conditions"], int(ref_circuit["maxVar"])
    )
    if reference_math_core_override is None and ref_q140_sha != pin_info["q140CanonicalDagSha256"]:
        raise DiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-graph-pin-mismatch",
            "Q117 shared-math-core.json and Q140 canonical 803-slot DAG digest disagreed",
        )

    pre = capture.get("preNumberingBinding")
    if not isinstance(pre, dict):
        raise DiagnosticRejection("structural_refusal", "pre-numbering-binding", "missing preNumberingBinding block")
    if pre.get("transcriptModeEnabled") is not False:
        raise DiagnosticRejection("structural_refusal", "transcript-mode-forbidden", "transcript mode must remain disabled")
    if pre.get("hasRoomForCycleSelection") is not True or pre.get("takesWordTerms") is not False:
        raise DiagnosticRejection("structural_refusal", "blaster-mode-invalid", "expected clause-based non-transcript Blaster")
    if pre.get("clausesEmittedBeforeFirstQuery") != 1:
        raise DiagnosticRejection(
            "structural_refusal",
            "pre-query-clause-leak",
            f"expected only unit clause [1] (count 1) after defer()+cycled() before queries, got {pre.get('clausesEmittedBeforeFirstQuery')}",
        )

    diffs: list[str] = []
    if pre.get("maxVar") != ref_circuit["maxVar"]:
        diffs.append(f"maxVar: observed {pre.get('maxVar')} != reference {ref_circuit['maxVar']}")
    if pre.get("trueLit") != 1:
        diffs.append(f"trueLit: observed {pre.get('trueLit')} != 1")
    if pre.get("inputs") != ref_circuit["inputs"]:
        diffs.append("inputs partition (cycles/position/units) differs from reference")
    if pre.get("partsBits64") != ref_circuit["partsBits64"]:
        diffs.append("64-bit sign/zero-extended partsBits64 differs from reference")
    if pre.get("word") != ref_circuit["word"]:
        for idx, (ow, rw) in enumerate(zip(pre.get("word") or [], ref_circuit["word"])):
            if ow != rw:
                diffs.append(f"word[{idx}]: observed {ow} != reference {rw}")
                break
        else:
            diffs.append("word length differs from reference")
    if pre.get("conditions") != ref_circuit["conditions"]:
        diffs.append(f"conditions: observed {pre.get('conditions')} != reference {ref_circuit['conditions']}")
    if (
        pre.get("gatesCount") != len(ref_circuit["gates"])
        or pre.get("gatesCanonicalSha256") != ref_gates_sha
        or pre.get("q140Canonical803SlotDagSha256") != ref_q140_sha
        or pre.get("matchesQ117SharedMathCore") is not True
        or pre.get("matchesQ140SavedDag") is not True
    ):
        diffs.append(
            f"pre-numbering gates digest mismatch (observed {pre.get('gatesCanonicalSha256')} / "
            f"{pre.get('q140Canonical803SlotDagSha256')} != reference {ref_gates_sha} / {ref_q140_sha})"
        )
    if diffs:
        raise DiagnosticRejection(
            "structural_refusal",
            "pre-numbering-graph-mismatch",
            "observed pre-numbering graph differs from reviewed Q117/Q140 reference: " + "; ".join(diffs),
            details={"graphDifferences": diffs},
        )

    # Also check constant/alias invariants on `partsBits64` and `word[0]`:
    c_bits = pre["partsBits64"]["cycles"]
    p_bits = pre["partsBits64"]["position"]
    r_bits = pre["partsBits64"]["units"][0]
    if not (c_bits[61] == c_bits[62] == c_bits[63] and all(b == -1 for b in p_bits[2:]) and all(b == -1 for b in r_bits[1:])):
        raise DiagnosticRejection(
            "structural_refusal",
            "part-extension-alias-mismatch",
            "expected sign-extension alias on cycles[61..63] and FALSE (-1) zero-extension on position[2..63], unit[1..63]",
        )
    if pre["word"][0] != r_bits[0]:
        raise DiagnosticRejection("structural_refusal", "root-alias-mismatch", "expected word[0] to alias unit input bit r[0]")

    return ReferenceGraphModel(ref_circuit)


def simulate_native_lifo_numbering(
    ref: ReferenceGraphModel,
    raw_query_lits: list[int],
    prior_map: dict[int, int],
    prior_emitted_gates: set[int],
    prior_max_svar: int,
) -> tuple[dict[int, int], set[int], int]:
    """Optional cross-check reproducing `Blaster::give_gates` LIFO stack + `assumptions.iter().map(number)`."""
    var_map = dict(prior_map)
    emitted_gates = set(prior_emitted_gates)
    next_svar = prior_max_svar

    def hold_var(v: int) -> int:
        nonlocal next_svar
        if v not in var_map:
            next_svar += 1
            var_map[v] = next_svar
        return var_map[v]

    filtered = [int(l) for l in raw_query_lits if int(l) != 1]
    stack = [abs(l) for l in filtered]
    while stack:
        v = stack.pop()
        if v < 2:
            continue
        if v in ref.gates:
            hold_var(v)
            if v in emitted_gates:
                continue
            emitted_gates.add(v)
            g = ref.gates[v]
            if g[0] == "and":
                o, a, b = v, int(g[1]), int(g[2])
                clause_seq = [[-o, a], [-o, b], [o, -a, -b]]
            elif g[0] == "xor":
                o, x, y = v, int(g[1]), int(g[2])
                clause_seq = [[-o, x, y], [-o, -x, -y], [o, -x, y], [o, x, -y]]
            else:
                o, c, a, b = v, int(g[1]), int(g[2]), int(g[3])
                clause_seq = [[-c, -a, o], [-c, a, -o], [c, -b, o], [c, b, -o]]
            for cl in clause_seq:
                for lit in cl:
                    stack.append(abs(lit))
                for lit in cl:
                    if abs(lit) >= 2:
                        hold_var(abs(lit))
    for l in filtered:
        if abs(l) >= 2:
            hold_var(abs(l))
    return var_map, emitted_gates, next_svar


def evaluate_projected_solver_robdd(
    ref: ReferenceGraphModel,
    *,
    raw_query_lits: list[int],
    active_clauses: list[list[int]],
    solver_assumptions: list[int],
    var_map: dict[int, int],
) -> dict[str, Any]:
    """Compile BOTH `G ∧ Q_k` and raw `(active_clauses ∧ solver_assumptions)` into ROBDD and check both directions."""
    bdd = ref.bdd

    # 1. Reference ROBDD `B_ref` over the 65 part-input bits:
    b_ref = ROBDD.TRUE
    for raw_l in raw_query_lits:
        lit = int(raw_l)
        if lit == 1:
            continue
        if lit == -1:
            b_ref = ROBDD.FALSE
            break
        b_ref = bdd.apply(0, b_ref, ref.lit_bdd(lit))

    # 2. Solver formula ROBDD `B_solver_proj`:
    #    - Solver variable `1` gets a free level UNLESS forced true by unit `[1]` in `active_clauses`!
    #    - Every mapped part-input bit `gv in ref.input_vars_set` with `svar = var_map[gv]` binds `svar` to `ref.var_bdd[gv]`
    #      ONLY when `svar` is uniquely mapped (if two inputs collided on the same `svar`, constrain equality `b1 <-> b2`!).
    #    - Any gate solver variable `svar = var_map[gv]` whose exact canonical Tseitin clauses over already-bound
    #      operands are ALL present in `active_clauses` can be functionally substituted (`exists s. (s <-> f(X)) & Psi == Psi[f(X)/s]`),
    #      removing those accounted Tseitin clauses from the residual CNF!
    #    - EVERY remaining solver variable (unmapped, missing/partial Tseitin definition, etc.) receives its own
    #      fresh existential ROBDD variable level `xi_s`, all remaining clauses + `solver_assumptions` are conjoined
    #      literally, and `bdd.project_exists` eliminates all `xi_s`!
    clause_multiset: dict[tuple[int, ...], int] = {}
    tautological_count = 0
    all_solver_vars: set[int] = {1}
    for cl in active_clauses:
        for l in cl:
            all_solver_vars.add(abs(int(l)))
        norm = canonical_clause(cl)
        if norm is None:
            tautological_count += 1
        else:
            clause_multiset[norm] = clause_multiset.get(norm, 0) + 1
    for l in solver_assumptions:
        all_solver_vars.add(abs(int(l)))

    svar_bdd: dict[int, int] = {}
    collision_constraints: list[int] = []
    free_solver_levels: set[int] = set()
    svar_to_free_lvl: dict[int, int] = {}

    def alloc_free_svar(sv: int) -> int:
        if sv not in svar_bdd:
            lvl = ref.next_free_level
            ref.next_free_level += 1
            free_solver_levels.add(lvl)
            svar_to_free_lvl[sv] = lvl
            svar_bdd[sv] = bdd.var(lvl)
        return svar_bdd[sv]

    if (1,) in clause_multiset:
        svar_bdd[1] = ROBDD.TRUE
    else:
        alloc_free_svar(1)

    for gv in sorted(ref.input_vars_set):
        if gv in var_map:
            sv = var_map[gv]
            gb = ref.var_bdd[gv]
            if sv in svar_bdd:
                # Collision! `svar` was already assigned (e.g. to `1` or another input bit): require `svar_bdd[sv] == gb`!
                eq_b = bdd.neg(bdd.apply(2, svar_bdd[sv], gb))
                collision_constraints.append(eq_b)
            else:
                svar_bdd[sv] = gb

    def map_graph_lit_if_ready(glit: int) -> int | None:
        gv = abs(glit)
        if gv == 1:
            return 1 if glit > 0 else -1
        sv = var_map.get(gv)
        if sv is None:
            return None
        return sv if glit > 0 else -sv

    substituted_tseitin_clauses: set[tuple[int, ...]] = set()
    for gv in sorted(ref.gates):
        sv = var_map.get(gv)
        if sv is None or sv in svar_bdd:
            continue
        g_def = ref.gates[gv]
        mapped_ops = [map_graph_lit_if_ready(int(op_l)) for op_l in g_def[1:]]
        if any(m is None for m in mapped_ops):
            alloc_free_svar(sv)
            continue
        for m in mapped_ops:
            assert m is not None
            if abs(m) not in svar_bdd:
                alloc_free_svar(abs(m))
        exp_clauses = expected_tseitin_clauses_for_gate(
            g_def,
            sv,
            lambda gl: map_graph_lit_if_ready(gl) or 0,
        )
        if exp_clauses and all(cl in clause_multiset for cl in exp_clauses):
            def sb_of(slit: int) -> int:
                base = svar_bdd[abs(slit)]
                return base if slit > 0 else bdd.neg(base)

            if g_def[0] == "and":
                svar_bdd[sv] = bdd.apply(0, sb_of(mapped_ops[0]), sb_of(mapped_ops[1]))  # type: ignore[arg-type]
            elif g_def[0] == "xor":
                svar_bdd[sv] = bdd.apply(2, sb_of(mapped_ops[0]), sb_of(mapped_ops[1]))  # type: ignore[arg-type]
            else:
                svar_bdd[sv] = bdd.ite(sb_of(mapped_ops[0]), sb_of(mapped_ops[1]), sb_of(mapped_ops[2]))  # type: ignore[arg-type]
            substituted_tseitin_clauses.update(exp_clauses)
        else:
            # Missing or incomplete Tseitin definition for `gv`: bind `sv` to a free existential BDD variable
            # so downstream intact gates still compose over `svar_bdd[sv]` without blowing up existential levels!
            alloc_free_svar(sv)

    # Allocate fresh existential BDD levels for any remaining unmapped solver variable appearing in clauses/assumptions:
    for sv in sorted(all_solver_vars):
        if sv not in svar_bdd:
            alloc_free_svar(sv)

    def solver_lit_bdd(slit: int) -> int:
        b = svar_bdd[abs(slit)]
        return b if slit > 0 else bdd.neg(b)

    b_solver_full = ROBDD.TRUE
    for cc in collision_constraints:
        b_solver_full = bdd.apply(0, b_solver_full, cc)

    for norm_cl in sorted(clause_multiset):
        if norm_cl == (1,) and svar_bdd.get(1) == ROBDD.TRUE:
            continue
        if norm_cl in substituted_tseitin_clauses:
            continue
        cl_bdd = ROBDD.FALSE
        for slit in norm_cl:
            cl_bdd = bdd.apply(1, cl_bdd, solver_lit_bdd(slit))
        b_solver_full = bdd.apply(0, b_solver_full, cl_bdd)

    for slit in solver_assumptions:
        b_solver_full = bdd.apply(0, b_solver_full, solver_lit_bdd(int(slit)))

    b_solver_proj = bdd.project_exists(b_solver_full, free_solver_levels)

    # Check observable roots agreement on `b_solver_full` as well:
    root_disagreement_witness: dict[str, Any] | None = None
    for raw_l in raw_query_lits:
        rlit = int(raw_l)
        if abs(rlit) == 1:
            continue
        ms = map_graph_lit_if_ready(rlit)
        if ms is not None and abs(ms) in svar_bdd:
            diff_root = bdd.apply(0, b_solver_full, bdd.apply(2, solver_lit_bdd(ms), ref.lit_bdd(rlit)))
            if diff_root != ROBDD.FALSE:
                assign = bdd.extract_assignment(diff_root, ref.input_levels + sorted(free_solver_levels))
                root_disagreement_witness = {
                    "rootGraphLiteral": rlit,
                    "mappedSolverLiteral": ms,
                    "tuple": ref.decode_tuple_from_level_assignment(assign),
                }
                break

    excluded_valid = bdd.apply(0, b_ref, bdd.neg(b_solver_proj))
    spurious_invalid = bdd.apply(0, b_solver_proj, bdd.neg(b_ref))

    semantic_diff: dict[str, Any] | None = None
    if excluded_valid != ROBDD.FALSE or spurious_invalid != ROBDD.FALSE or root_disagreement_witness is not None:
        semantic_diff = {}
        if excluded_valid != ROBDD.FALSE:
            assign = bdd.extract_assignment(excluded_valid, ref.input_levels)
            semantic_diff["validAssignmentExcludedBySolver"] = ref.decode_tuple_from_level_assignment(assign)
        if spurious_invalid != ROBDD.FALSE:
            # Extract full solver + input assignment from `b_solver_full & ~b_ref`
            full_spurious = bdd.apply(0, b_solver_full, bdd.neg(b_ref))
            assign = bdd.extract_assignment(full_spurious, ref.input_levels + sorted(free_solver_levels))
            free_svar_vals = {str(sv): bool(assign.get(lvl, False)) for sv, lvl in svar_to_free_lvl.items()}
            semantic_diff["invalidAssignmentAdmittedBySolver"] = {
                **ref.decode_tuple_from_level_assignment(assign),
                "unconstrainedSolverVariableValues": free_svar_vals,
            }
        if root_disagreement_witness is not None:
            semantic_diff["observableRootDisagreement"] = root_disagreement_witness

    return {
        "refSatisfiable": b_ref != ROBDD.FALSE,
        "solverSatisfiable": b_solver_proj != ROBDD.FALSE,
        "twoWayProjectedEquivalent": semantic_diff is None,
        "tautologicalClauseCount": tautological_count,
        "clauseMultiset": clause_multiset,
        "semanticDifference": semantic_diff,
    }


def verify_capture(
    schedule: dict[str, Any],
    capture: dict[str, Any],
    *,
    repo_root: Path,
    verify_workspace_pins: bool = True,
    reference_math_core_override: Path | None = None,
    schedule_file_sha256: str | None = None,
) -> dict[str, Any]:
    """Run the full independent Q179 diagnostic on `capture` against external `schedule`."""
    t0 = time.perf_counter()

    if not isinstance(schedule, dict) or schedule.get("schema") != SCHEDULE_SCHEMA:
        raise DiagnosticRejection("structural_refusal", "schedule-schema", f"expected {SCHEDULE_SCHEMA!r}")
    if not isinstance(capture, dict) or capture.get("schema") != CAPTURE_SCHEMA:
        raise DiagnosticRejection("structural_refusal", "capture-schema", f"expected {CAPTURE_SCHEMA!r}")
    if capture.get("evidenceKind") != "live-deferred-solver-interface-capture":
        raise DiagnosticRejection("structural_refusal", "evidence-kind", "unexpected evidenceKind")

    pin_info = verify_provenance_and_pins(
        capture,
        repo_root=repo_root,
        verify_workspace_pins=verify_workspace_pins,
    )

    sched_bind = capture.get("schedule")
    if not isinstance(sched_bind, dict) or sched_bind.get("scheduleId") != schedule.get("scheduleId"):
        raise DiagnosticRejection("structural_refusal", "schedule-binding", "scheduleId mismatch")
    if schedule_file_sha256 is not None and sched_bind.get("scheduleFileSha256") != schedule_file_sha256:
        raise DiagnosticRejection("structural_refusal", "schedule-binding", "scheduleFileSha256 mismatch")
    req_id = sched_bind.get("requestId")
    req_matches = [r for r in schedule.get("requests", []) if isinstance(r, dict) and r.get("requestId") == req_id]
    if len(req_matches) != 1:
        raise DiagnosticRejection("structural_refusal", "schedule-binding", f"requestId {req_id!r} missing from schedule")
    ext_req = req_matches[0]
    ext_queries = schedule.get("queries")
    if not isinstance(ext_queries, list) or not ext_queries:
        raise DiagnosticRejection("structural_refusal", "schedule-binding", "schedule queries must be non-empty list")

    if sched_bind.get("request") != ext_req:
        raise DiagnosticRejection(
            "structural_refusal",
            "schedule-binding",
            "recorded schedule.request object disagrees with external schedule request",
        )
    if sched_bind.get("requestCanonicalSha256") != sha256_bytes(canonical_json_bytes(ext_req)):
        raise DiagnosticRejection("structural_refusal", "schedule-binding", "requestCanonicalSha256 mismatch")
    if sched_bind.get("queriesCanonicalSha256") != sha256_bytes(canonical_json_bytes(ext_queries)):
        raise DiagnosticRejection("structural_refusal", "schedule-binding", "queriesCanonicalSha256 mismatch")

    expected_branch, expected_frames = derive_expected_branch_frames(ext_req)
    bt = capture.get("branchTrace")
    if (
        not isinstance(bt, dict)
        or bt.get("entryBranch") != expected_branch
        or bt.get("frames") != expected_frames
    ):
        raise DiagnosticRejection(
            "structural_refusal",
            "branch-trace-mismatch",
            f"branchTrace mismatch: expected {expected_branch!r} / {len(expected_frames)} frame(s), got {bt!r}",
        )

    ref = load_and_bind_reference_graph(
        capture,
        repo_root=repo_root,
        pin_info=pin_info,
        reference_math_core_override=reference_math_core_override,
    )

    steps = capture.get("steps")
    if not isinstance(steps, list) or len(steps) != len(ext_queries):
        raise DiagnosticRejection(
            "structural_refusal",
            "query-order-mismatch",
            f"expected {len(ext_queries)} ordered steps, got {len(steps) if isinstance(steps, list) else None}",
        )

    current_gen: int | None = None
    seen_generations: set[int] = set()
    active_clauses: list[list[int]] = []
    var_map: dict[int, int] = {}
    inv_var_map: dict[int, int] = {}
    emitted_gates_in_gen: set[int] = set()
    cumulative_needed_gates_in_gen: set[int] = set()
    calls_in_gen = 0
    expected_solves_counter = 0
    expected_total_clauses_counter = 1
    prior_gens_var_sum = 0
    last_numbers_in_gen = 1
    max_obs_clause_or_assump_var_in_gen = 1

    lifo_map: dict[int, int] = {1: 1}
    lifo_gates: set[int] = set()
    lifo_max_svar = 1
    all_steps_match_native_lifo = True

    sat_count = 0
    unsat_count = 0
    solver_free_count = 0
    demand_added_by_step: list[int] = []
    per_gen_gate_cov: dict[str, dict[str, int]] = {}
    step_verdicts: list[dict[str, Any]] = []

    for exp_q, st in zip(ext_queries, steps):
        if not isinstance(st, dict):
            raise DiagnosticRejection("structural_refusal", "step-schema", "step entry must be object")
        idx = exp_q["stepIndex"]
        if (
            st.get("stepIndex") != idx
            or st.get("renewBefore") != bool(exp_q.get("renewBefore", False))
            or st.get("rawQueryLiterals") != exp_q["rawQueryLiterals"]
        ):
            raise DiagnosticRejection(
                "structural_refusal",
                "query-order-mismatch",
                f"step {idx} metadata or rawQueryLiterals disagrees with external schedule",
            )

        raw_lits = [int(l) for l in st["rawQueryLiterals"]]
        obs = st.get("postSolveObservation")
        if not isinstance(obs, dict):
            raise DiagnosticRejection("structural_refusal", "step-schema", f"step {idx} missing postSolveObservation")

        expected_solves_counter += 1
        w_before = _parse_int(obs.get("workBefore"), f"step[{idx}].workBefore")
        w_after = _parse_int(obs.get("workAfter"), f"step[{idx}].workAfter")
        w_delta = _parse_int(obs.get("workDelta"), f"step[{idx}].workDelta")
        if w_before < 0 or w_after < w_before or w_delta != (w_after - w_before):
            raise DiagnosticRejection(
                "structural_refusal",
                "post-observation-inconsistency",
                f"step {idx} invalid work counters (before={w_before}, after={w_after}, delta={w_delta})",
            )

        has_false_const = -1 in raw_lits
        if has_false_const:
            if (
                st.get("dispatchKind") != "solver_free_false_assumption"
                or st.get("preSolveCapture") is not None
                or obs.get("solverInvoked") is not False
                or obs.get("answer") != "unsat"
            ):
                raise DiagnosticRejection(
                    "structural_refusal",
                    "solver-free-boundary-mismatch",
                    f"step {idx} contains FALSE (-1) and must return solver-free UNSAT with zero solver invocation",
                )
            expected_obs_gen = current_gen if current_gen is not None else 1
            if (
                obs.get("solverGeneration") != expected_obs_gen
                or obs.get("solvesCounter") != expected_solves_counter
                or obs.get("totalClausesCounter") != expected_total_clauses_counter
                or obs.get("numbersInGeneration") != last_numbers_in_gen
                or obs.get("emittedVariablesCounter") != (prior_gens_var_sum + last_numbers_in_gen)
                or w_delta != 0
                or obs.get("observedDecodedWitness") is not None
            ):
                raise DiagnosticRejection(
                    "structural_refusal",
                    "post-observation-inconsistency",
                    f"step {idx} solver-free postSolveObservation counters/generation inconsistent with active Blaster state",
                )
            solver_free_count += 1
            unsat_count += 1
            demand_added_by_step.append(0)
            step_verdicts.append(
                {
                    "stepIndex": idx,
                    "dispatchKind": "solver_free_false_assumption",
                    "twoWayProjectedEquivalent": True,
                    "answer": "unsat",
                }
            )
            continue

        if st.get("dispatchKind") != "solver_call" or not isinstance(st.get("preSolveCapture"), dict) or obs.get("solverInvoked") is not True:
            raise DiagnosticRejection(
                "structural_refusal",
                "solver-free-boundary-mismatch",
                f"step {idx} has no FALSE (-1) constant and must dispatch through Sat::solve",
            )

        cap = st["preSolveCapture"]
        if cap.get("capturePhase") != "before_solver_answer" or cap.get("mapperReadPhase") != EXPECTED_MAPPER_READ_PHASE:
            raise DiagnosticRejection(
                "structural_refusal",
                "capture-phase-mismatch",
                f"step {idx} preSolveCapture must attest capturePhase=='before_solver_answer' and mapperReadPhase=={EXPECTED_MAPPER_READ_PHASE!r}",
            )

        gen = _parse_int(cap.get("solverGeneration"), f"step[{idx}].solverGeneration")
        renew_before = bool(st["renewBefore"])
        if current_gen is None:
            if gen != 1 or ( cap.get("renewalTriggered") is not False and not renew_before ):
                raise DiagnosticRejection("structural_refusal", "generation-boundary-violation", f"first solver generation must be 1, got {gen}")
            if renew_before:
                # If renewal was armed before the very first solver call (`numbers == 1`, `least == 0`), `renew()` advances 1 -> 2
                raise DiagnosticRejection("structural_refusal", "generation-boundary-violation", f"expected generation 2 on first-call renewBefore, got {gen}")
            current_gen = 1
            seen_generations.add(1)
            active_clauses = []
            var_map = {1: 1}
            inv_var_map = {1: 1}
            emitted_gates_in_gen = set()
            cumulative_needed_gates_in_gen = set()
            calls_in_gen = 0
            last_numbers_in_gen = 1
            max_obs_clause_or_assump_var_in_gen = 1
            lifo_map, lifo_gates, lifo_max_svar = {1: 1}, set(), 1
            is_gen_start = True
        elif renew_before:
            if gen != current_gen + 1 or gen in seen_generations or cap.get("renewalTriggered") is not True:
                raise DiagnosticRejection(
                    "structural_refusal",
                    "generation-boundary-violation",
                    f"step {idx} requested solver renewal before call, expected fresh generation {current_gen + 1}, got gen={gen}",
                )
            prior_gens_var_sum += last_numbers_in_gen
            current_gen = gen
            seen_generations.add(gen)
            active_clauses = []
            var_map = {1: 1}
            inv_var_map = {1: 1}
            emitted_gates_in_gen = set()
            cumulative_needed_gates_in_gen = set()
            calls_in_gen = 0
            last_numbers_in_gen = 1
            max_obs_clause_or_assump_var_in_gen = 1
            lifo_map, lifo_gates, lifo_max_svar = {1: 1}, set(), 1
            is_gen_start = True
        else:
            if gen != current_gen or cap.get("renewalTriggered") is not False:
                raise DiagnosticRejection(
                    "structural_refusal",
                    "generation-boundary-violation",
                    f"step {idx} unexpectedly changed generation ({current_gen} -> {gen}) without renewBefore",
                )
            is_gen_start = False

        calls_in_gen += 1
        if cap.get("callIndexInGeneration") != calls_in_gen:
            raise DiagnosticRejection(
                "structural_refusal",
                "call-ordering-mismatch",
                f"step {idx} expected callIndexInGeneration == {calls_in_gen}, got {cap.get('callIndexInGeneration')}",
            )

        boot_clauses = cap.get("generationBootstrapClauses")
        demand_clauses = cap.get("demandAddedClauses")
        if not isinstance(boot_clauses, list) or not isinstance(demand_clauses, list):
            raise DiagnosticRejection("structural_refusal", "clause-format", f"step {idx} missing bootstrap/demand clause lists")

        if is_gen_start:
            if boot_clauses != [[1]]:
                raise DiagnosticRejection(
                    "structural_refusal",
                    "generation-boundary-violation",
                    f"step {idx} fresh generation {gen} must bootstrap with exactly [[1]], got {boot_clauses!r}",
                )
            if current_gen == 1:
                expected_total_clauses_counter += len(demand_clauses)
            else:
                expected_total_clauses_counter += len(boot_clauses) + len(demand_clauses)
        elif boot_clauses != []:
            raise DiagnosticRejection(
                "structural_refusal",
                "generation-boundary-violation",
                f"step {idx} non-bootstrap call in generation {gen} had unexpected bootstrap clauses {boot_clauses!r}",
            )
        else:
            expected_total_clauses_counter += len(demand_clauses)

        for cl in boot_clauses:
            if not isinstance(cl, list):
                raise DiagnosticRejection("structural_refusal", "clause-format", f"step {idx} non-list bootstrap clause")
            parsed_cl = [_parse_int(l, f"step[{idx}].bootClause") for l in cl]
            for l in parsed_cl:
                max_obs_clause_or_assump_var_in_gen = max(max_obs_clause_or_assump_var_in_gen, abs(l))
            active_clauses.append(parsed_cl)
        for cl in demand_clauses:
            if not isinstance(cl, list):
                raise DiagnosticRejection("structural_refusal", "clause-format", f"step {idx} non-list demand clause")
            parsed_cl = [_parse_int(l, f"step[{idx}].demandClause") for l in cl]
            for l in parsed_cl:
                max_obs_clause_or_assump_var_in_gen = max(max_obs_clause_or_assump_var_in_gen, abs(l))
            active_clauses.append(parsed_cl)
        demand_added_by_step.append(len(demand_clauses))

        if cap.get("activeClauseCount") != len(active_clauses):
            raise DiagnosticRejection(
                "structural_refusal",
                "generation-boundary-violation" if is_gen_start else "active-clause-count-mismatch",
                f"step {idx} activeClauseCount={cap.get('activeClauseCount')} disagrees with generation {gen} clause count {len(active_clauses)} (fresh solver must not inherit prior generation clauses)",
            )

        if "signedSolverAssumptions" not in cap or not isinstance(cap["signedSolverAssumptions"], list):
            raise DiagnosticRejection(
                "structural_refusal",
                "assumptions-schema-missing",
                f"step {idx} preSolveCapture missing explicit signedSolverAssumptions list",
            )
        solver_assumptions: list[int] = []
        for raw_a in cap["signedSolverAssumptions"]:
            al = _parse_int(raw_a, f"step[{idx}].signedSolverAssumptions")
            if al == 0:
                raise DiagnosticRejection("structural_refusal", "clause-format", f"step {idx} 0 literal forbidden in assumptions")
            max_obs_clause_or_assump_var_in_gen = max(max_obs_clause_or_assump_var_in_gen, abs(al))
            solver_assumptions.append(al)

        # Apply newlyMappedVariables and track any duplicate, remapping, or collision faults:
        duplicate_or_remap_violations: list[str] = []
        collision_violations: list[str] = []
        newly_mapped = cap.get("newlyMappedVariables")
        if not isinstance(newly_mapped, list):
            raise DiagnosticRejection("structural_refusal", "variable-mapping-schema", f"step {idx} missing newlyMappedVariables")

        for pair in newly_mapped:
            if not isinstance(pair, list) or len(pair) != 2:
                raise DiagnosticRejection("structural_refusal", "variable-mapping-schema", f"step {idx} invalid mapping pair {pair!r}")
            gv = _parse_int(pair[0], f"step[{idx}].newlyMappedVariables.gv")
            sv = _parse_int(pair[1], f"step[{idx}].newlyMappedVariables.sv")
            if gv < 2 or gv > ref.max_var or (gv not in ref.input_vars_set and gv not in ref.gates):
                collision_violations.append(f"unknown graph variable {gv}")
                continue
            if sv < 2:
                collision_violations.append(f"graph variable {gv} mapped to invalid solver variable {sv} (< 2)")
            if gv in var_map:
                if var_map[gv] == sv:
                    duplicate_or_remap_violations.append(
                        f"duplicate newlyMappedVariables entry for already-mapped graph variable {gv} -> {sv} in generation {gen}"
                    )
                else:
                    duplicate_or_remap_violations.append(
                        f"graph variable {gv} remapped within generation {gen} ({var_map[gv]} -> {sv})"
                    )
            if sv in inv_var_map and inv_var_map[sv] != gv:
                collision_violations.append(
                    f"non-injective collision: distinct graph variables {inv_var_map[sv]} and {gv} both mapped to solver variable {sv}"
                )
            var_map[gv] = sv
            inv_var_map.setdefault(sv, gv)
            if gv in ref.gates:
                emitted_gates_in_gen.add(gv)

        last_numbers_in_gen = max(var_map.values())

        # Independent cone reconstruction from `raw_lits` alone:
        needed_gates, needed_inputs = ref.independent_cone(raw_lits)
        cumulative_needed_gates_in_gen.update(needed_gates)

        # Run exact 2-way projected ROBDD check FIRST so any semantic difference is extracted as a concrete witness!
        robdd_res = evaluate_projected_solver_robdd(
            ref,
            raw_query_lits=raw_lits,
            active_clauses=active_clauses,
            solver_assumptions=solver_assumptions,
            var_map=var_map,
        )
        sem_diff = robdd_res["semanticDifference"]

        if collision_violations:
            raise DiagnosticRejection(
                "semantic_mismatch" if sem_diff else "structural_refusal",
                "non-injective-variable-mapping",
                f"step {idx} variable mapping violation: {'; '.join(collision_violations)}",
                semantic_difference=sem_diff,
                details={"mappingViolations": collision_violations},
            )
        if duplicate_or_remap_violations:
            raise DiagnosticRejection(
                "semantic_mismatch" if sem_diff else "structural_refusal",
                "duplicate-or-remapped-variable",
                f"step {idx} duplicate or remapped variable entry: {'; '.join(duplicate_or_remap_violations)}",
                semantic_difference=sem_diff,
                details={"mappingViolations": duplicate_or_remap_violations},
            )

        if (
            cap.get("maxSolverVariable") != last_numbers_in_gen
            or cap.get("maxObservedClauseOrAssumptionVar") != max_obs_clause_or_assump_var_in_gen
            or max_obs_clause_or_assump_var_in_gen > last_numbers_in_gen
        ):
            raise DiagnosticRejection(
                "structural_refusal",
                "variable-counter-inconsistency",
                f"step {idx} maxSolverVariable ({cap.get('maxSolverVariable')} vs {last_numbers_in_gen}) or "
                f"maxObservedClauseOrAssumptionVar ({cap.get('maxObservedClauseOrAssumptionVar')} vs {max_obs_clause_or_assump_var_in_gen}) mismatch",
            )

        # Check all needed inputs and needed gates are present in `var_map`:
        missing_mapped_inputs = sorted(v for v in needed_inputs if v not in var_map)
        missing_mapped_gates = sorted(v for v in needed_gates if v not in var_map)
        if missing_mapped_inputs:
            raise DiagnosticRejection(
                "semantic_mismatch" if sem_diff else "structural_refusal",
                "unmapped-needed-input",
                f"step {idx} missing variable mapping for needed part-input variable(s) {missing_mapped_inputs}",
                semantic_difference=sem_diff,
            )

        # Full clause-inventory accounting on `active_clauses` in generation `gen`:
        clause_multiset: dict[tuple[int, ...], int] = dict(robdd_res["clauseMultiset"])
        if robdd_res["tautologicalClauseCount"] > 0:
            raise DiagnosticRejection(
                "structural_refusal",
                "unexpected-tautological-clause",
                f"step {idx} emitted {robdd_res['tautologicalClauseCount']} tautological clause(s)",
                semantic_difference=sem_diff,
            )

        accounted_multiset: dict[tuple[int, ...], int] = {}
        if (1,) not in clause_multiset:
            raise DiagnosticRejection(
                "semantic_mismatch" if sem_diff else "structural_refusal",
                "missing-const-true-clause",
                f"step {idx} generation {gen} is missing constant-true unit clause [1]",
                semantic_difference=sem_diff,
            )
        accounted_multiset[(1,)] = 1

        def map_lit_strict(glit: int) -> int | None:
            gv = abs(glit)
            sv = var_map.get(gv)
            if sv is None:
                return None
            return sv if glit > 0 else -sv

        missing_gate_defs: list[int] = []
        incomplete_held_gates: list[int] = []
        all_gates_to_account = sorted(needed_gates | emitted_gates_in_gen)
        for gv in all_gates_to_account:
            sv = var_map.get(gv)
            g_def = ref.gates[gv]
            mapped_ops = [map_lit_strict(int(op_l)) for op_l in g_def[1:]]
            if sv is None or any(m is None for m in mapped_ops):
                if gv in needed_gates:
                    missing_gate_defs.append(gv)
                else:
                    incomplete_held_gates.append(gv)
                continue
            exp_cl_list = expected_tseitin_clause_list_for_gate(g_def, sv, lambda gl: map_lit_strict(gl) or 0)
            exp_counts: dict[tuple[int, ...], int] = {}
            for cl in exp_cl_list:
                exp_counts[cl] = exp_counts.get(cl, 0) + 1
            if all(clause_multiset.get(cl, 0) >= cnt for cl, cnt in exp_counts.items()):
                for cl, cnt in exp_counts.items():
                    accounted_multiset[cl] = accounted_multiset.get(cl, 0) + cnt
            elif gv in needed_gates:
                missing_gate_defs.append(gv)
            else:
                incomplete_held_gates.append(gv)

        if missing_gate_defs or missing_mapped_gates:
            missing_all = sorted(set(missing_gate_defs) | set(missing_mapped_gates))
            raise DiagnosticRejection(
                "semantic_mismatch" if sem_diff else "structural_refusal",
                "missing-needed-gate-definition",
                f"step {idx} missing Tseitin definition clauses for needed gate(s) {missing_all}",
                semantic_difference=sem_diff,
                details={"missingGates": missing_all},
            )
        if incomplete_held_gates:
            raise DiagnosticRejection(
                "semantic_mismatch" if sem_diff else "structural_refusal",
                "incomplete-persistent-gate-definition",
                f"step {idx} mapped persistent gate(s) {incomplete_held_gates} lack complete Tseitin clauses",
                semantic_difference=sem_diff,
            )

        extra_unaccounted = [list(cl) for cl in sorted(clause_multiset) if cl not in accounted_multiset]
        if extra_unaccounted:
            raise DiagnosticRejection(
                "semantic_mismatch" if sem_diff else "structural_refusal",
                "extra-unaccounted-persistent-clause",
                f"step {idx} active clause set contains {len(extra_unaccounted)} unaccounted persistent restriction clause(s): {extra_unaccounted[:4]}",
                semantic_difference=sem_diff,
                details={"extraClauses": extra_unaccounted},
            )

        duplicate_clauses = [
            {"clause": list(cl), "observedCount": clause_multiset[cl], "expectedCount": accounted_multiset[cl]}
            for cl in sorted(clause_multiset)
            if clause_multiset[cl] > accounted_multiset.get(cl, 0)
        ]
        if duplicate_clauses:
            raise DiagnosticRejection(
                "structural_refusal",
                "duplicate-emitted-clause",
                f"step {idx} active clause multiset contains {len(duplicate_clauses)} duplicate redundant clause(s): {duplicate_clauses[:4]}",
                details={"duplicateClauses": duplicate_clauses},
            )

        # Verify irrelevant gates stayed absent from `var_map` and `emitted_gates_in_gen`:
        unexpected_irrelevant_gates = sorted(emitted_gates_in_gen - cumulative_needed_gates_in_gen)
        if unexpected_irrelevant_gates:
            raise DiagnosticRejection(
                "structural_refusal",
                "irrelevant-gate-emitted",
                f"step {idx} emitted {len(unexpected_irrelevant_gates)} unrequested irrelevant gate(s): {unexpected_irrelevant_gates[:8]}",
                semantic_difference=sem_diff,
            )

        # Per-call signed assumption accounting (exact order, exact signs, zero stale assumptions!):
        expected_solver_assumptions = [
            map_lit_strict(l) for l in raw_lits if l != 1
        ]
        if any(x is None for x in expected_solver_assumptions) or solver_assumptions != expected_solver_assumptions:
            raise DiagnosticRejection(
                "semantic_mismatch" if sem_diff else "structural_refusal",
                "stale-or-mismatched-assumptions",
                f"step {idx} per-call signed assumptions {solver_assumptions} != expected mapped query assumptions {expected_solver_assumptions}",
                semantic_difference=sem_diff,
                details={
                    "expectedSolverAssumptions": expected_solver_assumptions,
                    "actualSolverAssumptions": solver_assumptions,
                },
            )

        # Verify 2-way ROBDD projected relation equivalence:
        if sem_diff is not None:
            raise DiagnosticRejection(
                "semantic_mismatch",
                "projected-relation-inequivalent",
                f"step {idx} projected solver formula disagreed with pre-numbering reference graph",
                semantic_difference=sem_diff,
            )

        # Cross-check post-solve observation counters, generation, answer & concrete decoded witness:
        if (
            obs.get("solverGeneration") != current_gen
            or obs.get("solvesCounter") != expected_solves_counter
            or obs.get("totalClausesCounter") != expected_total_clauses_counter
            or obs.get("numbersInGeneration") != last_numbers_in_gen
            or obs.get("emittedVariablesCounter") != (prior_gens_var_sum + last_numbers_in_gen)
        ):
            raise DiagnosticRejection(
                "structural_refusal",
                "post-observation-inconsistency",
                f"step {idx} postSolveObservation counters/generation inconsistent with active generation {current_gen}",
            )

        actual_ans = obs.get("answer")
        if actual_ans == "unknown":
            raise DiagnosticRejection(
                "structural_refusal",
                "inconclusive-solver-unknown",
                f"step {idx} recorded inconclusive solver answer 'unknown' (timeout or budget stop; diagnostic requires decisive 'sat'/'unsat' observation, no solver contradiction claimed)",
            )
        if actual_ans not in ("sat", "unsat"):
            raise DiagnosticRejection(
                "structural_refusal",
                "step-schema",
                f"step {idx} invalid postSolveObservation.answer {actual_ans!r} (expected 'sat', 'unsat', or 'unknown')",
            )

        expected_ans = "sat" if robdd_res["refSatisfiable"] else "unsat"
        if actual_ans != expected_ans:
            raise DiagnosticRejection(
                "semantic_mismatch",
                "solver-answer-contradicts-formula",
                f"step {idx} recorded solver answer {actual_ans!r} contradicts true formula satisfiability {expected_ans!r}",
            )

        if expected_ans == "sat":
            sat_count += 1
            wit = obs.get("observedDecodedWitness")
            if not isinstance(wit, dict):
                raise DiagnosticRejection("structural_refusal", "missing-sat-witness", f"step {idx} SAT observation lacks decoded witness")
            c_int = _parse_int(wit.get("c"), f"step[{idx}].witness.c")
            p_int = _parse_int(wit.get("p"), f"step[{idx}].witness.p")
            u_list = wit.get("units")
            if not isinstance(u_list, list) or len(u_list) != 1:
                raise DiagnosticRejection("structural_refusal", "witness-schema", f"step {idx} invalid witness.units")
            r_int = _parse_int(u_list[0], f"step[{idx}].witness.units[0]")
            if not (-(1 << 61) <= c_int < (1 << 61)) or not (0 <= p_int < 4) or not (0 <= r_int < 2):
                raise DiagnosticRejection("structural_refusal", "witness-domain", f"step {idx} witness part out of bit-width domain")
            c_u62 = c_int & ((1 << 62) - 1)
            in_map: dict[int, bool] = {}
            for i, gv in enumerate(ref.cycles_vars):
                in_map[gv] = bool((c_u62 >> i) & 1)
            for i, gv in enumerate(ref.pos_vars):
                in_map[gv] = bool((p_int >> i) & 1)
            in_map[ref.unit_vars[0][0]] = bool(r_int & 1)
            eval_all = ref.evaluate_concrete(in_map)
            for ql in raw_lits:
                if ql == 1:
                    continue
                q_ok = eval_all[abs(ql)] if ql > 0 else (not eval_all[abs(ql)])
                if not q_ok:
                    raise DiagnosticRejection(
                        "semantic_mismatch",
                        "witness-violates-query",
                        f"step {idx} decoded witness (c={c_int}, p={p_int}, r={r_int}) falsifies query literal {ql}",
                    )
            raw_w = 0
            for i, wl in enumerate(ref.word_lits):
                if eval_all[abs(wl)] if wl > 0 else (not eval_all[abs(wl)]):
                    raw_w |= 1 << i
            w_signed = raw_w - (1 << 64) if (raw_w & (1 << 63)) else raw_w
            conds_eval = [(eval_all[abs(cl)] if cl > 0 else (not eval_all[abs(cl)])) for cl in ref.cond_lits]
            if str(w_signed) != str(wit.get("word")) or conds_eval != wit.get("conditionsHold"):
                raise DiagnosticRejection(
                    "semantic_mismatch",
                    "witness-evaluation-mismatch",
                    f"step {idx} witness word/conditions mismatch ({wit.get('word')} vs {w_signed})",
                )
        else:
            if obs.get("observedDecodedWitness") is not None:
                raise DiagnosticRejection(
                    "structural_refusal",
                    "post-observation-inconsistency",
                    f"step {idx} UNSAT observation unexpectedly carried non-null observedDecodedWitness",
                )
            unsat_count += 1

        # Optional native LIFO numbering check (informational: arbitrary consistent renumberings are ACCEPTED!):
        lifo_map, lifo_gates, lifo_max_svar = simulate_native_lifo_numbering(
            ref, raw_lits, lifo_map, lifo_gates, lifo_max_svar
        )
        matches_lifo_here = (var_map == lifo_map)
        all_steps_match_native_lifo = all_steps_match_native_lifo and matches_lifo_here

        per_gen_gate_cov[str(current_gen)] = {
            "emittedGateCount": len(emitted_gates_in_gen),
            "omittedIrrelevantGateCount": len(ref.gates) - len(emitted_gates_in_gen),
        }

        step_verdicts.append(
            {
                "stepIndex": idx,
                "dispatchKind": "solver_call",
                "solverGeneration": current_gen,
                "neededGateCount": len(needed_gates),
                "emittedGateCountInGeneration": len(emitted_gates_in_gen),
                "omittedIrrelevantGateCountInGeneration": len(ref.gates) - len(emitted_gates_in_gen),
                "demandAddedClauseCount": len(demand_clauses),
                "activeClauseCount": len(active_clauses),
                "matchesNativeLifoNumbering": matches_lifo_here,
                "twoWayProjectedEquivalent": True,
                "answer": expected_ans,
            }
        )

    # Cross-check producer-controlled summary metadata against consumer-recomputed values:
    expected_summary = {
        "totalSteps": len(ext_queries),
        "satCount": sat_count,
        "unsatCount": unsat_count,
        "solverFreeCount": solver_free_count,
        "generationCount": len(seen_generations),
        "demandAddedClausesByStep": demand_added_by_step,
        "totalGraphBooleanGates": len(ref.gates),
        "perGenerationGateCoverage": per_gen_gate_cov,
    }
    prod_summary = capture.get("producerSummary")
    if prod_summary != expected_summary:
        raise DiagnosticRejection(
            "structural_refusal",
            "producer-metadata-inconsistency",
            f"producerSummary disagreed with independently recomputed summary: got {prod_summary!r}, expected {expected_summary!r}",
            details={"producerSummary": prod_summary, "expectedSummary": expected_summary},
        )

    any_irrelevant_absent = any(
        cov["omittedIrrelevantGateCount"] > 0 for cov in per_gen_gate_cov.values()
    )
    if not any_irrelevant_absent:
        raise DiagnosticRejection(
            "structural_refusal",
            "no-omitted-irrelevant-gates",
            "schedule did not exercise any query generation where irrelevant gates remain absent",
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "status": "accepted",
        "captureId": capture.get("captureId"),
        "scheduleId": schedule.get("scheduleId"),
        "requestId": req_id,
        "entryBranch": expected_branch,
        "workspacePinsVerified": pin_info["workspacePinsVerified"],
        "matchesNativeLifoNumbering": all_steps_match_native_lifo,
        "irrelevantGatesStayedAbsent": any_irrelevant_absent,
        "recomputedSummary": expected_summary,
        "bddTotalNodes": len(ref.bdd.nodes),
        "verifyWallMs": elapsed_ms,
        "steps": step_verdicts,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schedule", required=True, type=Path, help="External schedule JSON (`deferred-query-schedule/v1`).")
    parser.add_argument("--capture", required=True, type=Path, help="Capture JSON (`deferred-query-capture/v1`).")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Repository or isolated fixture root for pin & reference-graph resolution.",
    )
    parser.add_argument(
        "--skip-workspace-pins",
        action="store_true",
        help="Replay saved capture against pinned reference graph without checking live workspace source tree.",
    )
    args = parser.parse_args(argv)

    try:
        sched_bytes = args.schedule.read_bytes()
        schedule = json.loads(sched_bytes.decode("utf-8"))
        capture = json.loads(args.capture.read_text(encoding="utf-8"))
        verdict = verify_capture(
            schedule,
            capture,
            repo_root=args.repo_root.resolve(),
            verify_workspace_pins=not args.skip_workspace_pins,
            schedule_file_sha256=sha256_bytes(sched_bytes),
        )
    except (OSError, json.JSONDecodeError) as exc:
        print(
            json.dumps(
                {
                    "status": "rejected",
                    "kind": "structural_refusal",
                    "check": "json-load",
                    "reason": str(exc),
                },
                indent=2,
            )
        )
        return 1
    except DiagnosticRejection as exc:
        print(
            json.dumps(
                {
                    "status": "rejected",
                    "kind": exc.kind,
                    "check": exc.check,
                    "reason": exc.reason,
                    "semanticDifference": exc.semantic_difference,
                    "details": exc.details,
                },
                indent=2,
            )
        )
        return 1

    print(json.dumps(verdict, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
