#!/usr/bin/env python3
"""Independent offline diagnostic and verifier for native path merges (`Engine::merge` / `absorb`, Q203).

Trusted base: Python 3 standard library only (`argparse`, `hashlib`, `json`, `os`, `pathlib`,
`re`, `stat`, `sys`, `time`, `tomllib`). Executes **zero** subprocesses, imports nothing from
`capture_merge.py` or `jvmcontract`, runs no external solver, and never infers missing source,
crate, solver, or tool identities from a nearby checkout.

Given an external merge specification (`merge-states-spec/v1`) and a captured merge record
(`merge-states-capture/v1`), this diagnostic independently:
  1. Verifies source, 230-file crate manifest, `Cargo.lock` (`cadical`), `Cargo.toml`
     (`profile.test-fast`), deterministic disposable patch digests, and tool identities.
  2. Enforces the scoped merge domain: ordinary Boolean mode (`transcript == false`,
     `takesTerms == false`), zero cycle positions (`hasCyclePositions == false`), same-shape
     predecessors (`sameShapeVerified == true`, `differentObjectShapesAlignedCount == 0`), zero
     loops, and zero unknown arrays.
  3. Evaluates the shared symbolic input map and full Boolean gate DAG (`Input`, `And`, `Xor`,
     `Ite`) via **both** a Reduced OBDD engine and complete finite-domain enumeration (`8,192`
     valuations on the 13-bit two-stage and heap specs; `65,536` ordered `(a, b) in [-128, 127]^2`
     valuations on the 16-bit compiled bytecode branch fixture).
  4. Never trusts `Path::decided`: reconstructs each predecessor's true guard from all literals in
     `cond`, proves every marked/omitted `decided` literal by universal logical implication from
     the remaining non-decided conditions (rejecting any non-implied marked fact with its first
     counterexample), verifies predecessor feasibility, non-trivial excluded inputs, and strict
     predecessor disjointness (refusing overlapping guards with incompatible tuples).
  5. Proves both:
     - **Exact Guard Union**: `guard(joined) <=> (guard(A) || guard(B))` across all `2^N` inputs,
     - **Simultaneous Joint Tuple Equality**: at every input reaching `A` (respectively `B`), the
       entire joined tuple (32-bit signed `i32`, 64-bit signed `i64`, primitive array length and
       cells, heap object fields, and symbolic reference `Choice` targets + dereferenced values)
       equals `A`'s (respectively `B`'s) tuple simultaneously.
     On any mismatch, reports the deterministic first differing input, reached arm (or `neither`),
     original predecessor state, joined state, differing slots, and any reviewer-highlighted
     valuation.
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

SPEC_SCHEMA = "merge-states-spec/v1"
CAPTURE_SCHEMA = "merge-states-capture/v1"

EXPECTED_PRODUCER_SCRIPT_REL = "verification/experiments/merge-states/capture_merge.py"
EXPECTED_Q179_VERIFIER_REL = "verification/experiments/deferred-queries/verify_deferred.py"
EXPECTED_Q179_LANDED_COMMIT = "a04e8f0210458910c18e57bddc6a3bb25ca85389"

ALLOWED_EVIDENCE_MODES = (
    "direct_constructed_engine_merge",
    "separately_evidenced_same_shape_heap_merge",
    "compiled_bytecode_branch_fixture_merged_vs_unmerged",
)

MODE_REQUIRED_SLOTS: dict[str, list[dict[str, Any]]] = {
    "direct_constructed_engine_merge": [
        {"name": "local_review_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "local_sym_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "local_sym_i64", "kind": "i64", "width": 64, "signed": True},
        {"name": "array_ref", "kind": "ref"},
        {"name": "array_length_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "array_cell0_review_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "array_cell1_sym_i32", "kind": "i32", "width": 32, "signed": True},
    ],
    "separately_evidenced_same_shape_heap_merge": [
        {"name": "local_tag_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "shared_box_ref", "kind": "ref"},
        {"name": "shared_box_field_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "selected_box_ref", "kind": "ref"},
        {"name": "selected_box_deref_value_i32", "kind": "deref_i32", "width": 32, "signed": True},
    ],
    "compiled_bytecode_branch_fixture_merged_vs_unmerged": [
        {"name": "local_review_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "array_ref", "kind": "ref"},
        {"name": "local_sym_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "array_length_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "array_cell0_review_i32", "kind": "i32", "width": 32, "signed": True},
        {"name": "array_cell1_sym_i32", "kind": "i32", "width": 32, "signed": True},
    ],
}

REQUIRED_CORE_PINS = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/bits/choices.rs",
    "lib/src/bmc/bits/bounds.rs",
    "lib/src/bmc/bits/cycles.rs",
    "lib/src/bmc/cycles.rs",
    "lib/src/bmc/sat.rs",
    "lib/src/bmc/sums.rs",
    "lib/src/classfile/writer.rs",
)

_DIRECT_INCLUDE_RE = re.compile(r'include_(?:bytes|str)!\(\s*"([^"]+)"\s*\)')
_MODEL_MACRO_RE = re.compile(
    r'\bmodel!\(\s*(?:(?:jbmc|checker)\s+)?"[^"]+"\s*,\s*"[^"]+"\s*,\s*"([^"]+)"'
)


class MergeDiagnosticRejection(Exception):
    """Structured diagnostic failure carrying concrete first-differing-input state when semantic."""

    def __init__(
        self,
        kind: str,
        check: str,
        reason: str,
        *,
        first_differing_input: dict[str, Any] | None = None,
        reviewer_highlight_observation: dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(reason)
        self.kind = kind
        self.check = check
        self.reason = reason
        self.first_differing_input = first_differing_input
        self.reviewer_highlight_observation = reviewer_highlight_observation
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
    if isinstance(val, bool) or not isinstance(val, int):
        raise MergeDiagnosticRejection("structural_refusal", "schema-parse", f"{field} must be integer, got {val!r}")
    return val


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
    found: list[tuple[tuple[str, ...], str]] = []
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
    return found


def recompute_crate_manifest_pure(repo_root: Path) -> dict[str, Any]:
    cargo_toml_path = repo_root / "lib/Cargo.toml"
    cargo_lock_path = repo_root / "lib/Cargo.lock"
    if not cargo_toml_path.is_file() or not cargo_lock_path.is_file():
        raise MergeDiagnosticRejection(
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
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "dependency-pin-mismatch",
            f"missing linked Rust module {mod_name!r} declared in {parent_rel}",
        )

    def walk(file_rel: str) -> None:
        if file_rel in seen_rs:
            return
        full_p = repo_root / file_rel
        if not full_p.is_file():
            raise MergeDiagnosticRejection(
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
                raise MergeDiagnosticRejection(
                    "provenance_or_pin_refusal",
                    "dependency-pin-mismatch",
                    f"missing compile-time embedded asset {emb_rel} referenced by {rs_rel}",
                )
            embedded.add(emb_rel)
        if Path(rs_rel).name == "models.rs":
            for cls_rel in _MODEL_MACRO_RE.findall(no_comments):
                emb_rel = f"lib/models/classes/{cls_rel}"
                if not (repo_root / emb_rel).is_file():
                    raise MergeDiagnosticRejection(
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


def _derive_expected_disposable_mod_and_bits_sha256(repo_root: Path) -> tuple[str, str, str]:
    """Independently derive expected disposable `mod.rs` (baseline & instrumented) and `bits.rs` SHA-256s."""
    bits_text = (repo_root / "lib/src/bmc/bits.rs").read_text(encoding="utf-8")
    bits_needle = "mod cycles;\n"
    if bits_text.count(bits_needle) != 1:
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "capture-artifact-pin-mismatch",
            "expected unique `mod cycles;` in lib/src/bmc/bits.rs",
        )
    exp_bits_sha = sha256_bytes(bits_text.replace(bits_needle, "mod cycles;\npub mod merge_bits_inspect;\n", 1).encode("utf-8"))

    mod_text = (repo_root / "lib/src/bmc/mod.rs").read_text(encoding="utf-8")
    exp_base_mod_sha = sha256_bytes((mod_text + "\npub mod merge_probe;\n").encode("utf-8"))

    run_needle = (
        "            if !path.resumed && path.due.is_none() && self.paths - self.aside > self.merge_after && self.guided.is_none() {\n"
        "                let frame = path.frames.last().expect(\"a frame\");"
    )
    absorb_needle = (
        "            if let Some(into) = merged.iter_mut().find(|m| same_shape(m, &path)) {\n"
        "                Self::absorb(&mut self.b, into, &path);\n"
        "                self.merges += 1;\n"
        "                continue;\n"
        "            }"
    )
    align_needle = (
        "            path.objects = theirs.into_iter().zip(&into.objects).map(|(obj, own)| obj.unwrap_or_else(|| own.clone())).collect();\n"
        "            Self::absorb(&mut self.b, into, &path);"
    )
    if mod_text.count(run_needle) != 1 or mod_text.count(absorb_needle) != 1 or mod_text.count(align_needle) != 1:
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "capture-artifact-pin-mismatch",
            "expected unique join/absorb hooks in lib/src/bmc/mod.rs",
        )
    inst_mod = (
        mod_text.replace(
            run_needle,
            "            if !path.resumed && path.due.is_none() && self.guided.is_none() {\n"
            "                if let Some(frame) = path.frames.last() {\n"
            "                    if frame.code.joins[frame.at] {\n"
            "                        let _pc = frame.pc();\n"
            "                        merge_probe::observe_join_arrival(&mut self.b, &self.params, &path, _pc);\n"
            "                        merge_probe::snapshot_blaster_graph(&self.b, &self.params);\n"
            "                    }\n"
            "                }\n"
            "            }\n"
            + run_needle,
            1,
        )
        .replace(
            absorb_needle,
            "            if let Some(into) = merged.iter_mut().find(|m| same_shape(m, &path)) {\n"
            "                let _before_into = if merge_probe::recording_enabled() { Some(into.clone()) } else { None };\n"
            "                Self::absorb(&mut self.b, into, &path);\n"
            "                self.merges += 1;\n"
            "                if let Some(ref prev_into) = _before_into {\n"
            "                    let _merges = self.merges;\n"
            "                    merge_probe::observe_same_shape_absorb(&mut self.b, &self.params, prev_into, &path, into, _merges);\n"
            "                    merge_probe::snapshot_blaster_graph(&self.b, &self.params);\n"
            "                }\n"
            "                continue;\n"
            "            }",
            1,
        )
        .replace(
            align_needle,
            "            path.objects = theirs.into_iter().zip(&into.objects).map(|(obj, own)| obj.unwrap_or_else(|| own.clone())).collect();\n"
            "            merge_probe::observe_different_shape_align();\n"
            "            Self::absorb(&mut self.b, into, &path);",
            1,
        )
        + "\npub mod merge_probe;\n"
    )
    exp_inst_mod_sha = sha256_bytes(inst_mod.encode("utf-8"))
    return exp_base_mod_sha, exp_inst_mod_sha, exp_bits_sha


class ROBDD:
    """Reduced Ordered Binary Decision Diagram engine for exact `2^N` Boolean relation checks."""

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


class GateGraphEvaluator:
    """Compiles a `Blaster` Boolean gate DAG into both a symbolic ROBDD and a vectorized `2^N` bitset table."""

    def __init__(self, spec_inputs: list[dict[str, Any]], shared_input_map: Any, gate_graph: Any) -> None:
        if not isinstance(shared_input_map, list) or len(shared_input_map) != len(spec_inputs):
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "shared-input-map-mismatch",
                f"sharedInputMap length disagrees with spec inputs ({len(spec_inputs)})",
            )
        if not isinstance(gate_graph, dict) or gate_graph.get("trueLit") != 1:
            raise MergeDiagnosticRejection("structural_refusal", "gate-graph-schema", "invalid gateGraph or trueLit != 1")
        self.max_var = _parse_int(gate_graph.get("maxVar"), "gateGraph.maxVar")
        if self.max_var < 1:
            raise MergeDiagnosticRejection("structural_refusal", "gate-graph-schema", f"invalid maxVar {self.max_var}")

        self.inputs_meta: list[dict[str, Any]] = []
        self.input_var_to_bit: dict[int, tuple[str, int]] = {}
        total_bits = 0
        for exp_in, act_in in zip(spec_inputs, shared_input_map):
            if not isinstance(act_in, dict):
                raise MergeDiagnosticRejection("structural_refusal", "shared-input-map-mismatch", "input entry must be object")
            name = exp_in["name"]
            kind = exp_in["kind"]
            bits_n = int(exp_in["bits"])
            signed = bool(exp_in["signed"])
            vars_list = act_in.get("vars")
            if (
                act_in.get("name") != name
                or act_in.get("kind") != kind
                or bool(act_in.get("signed")) != signed
                or not isinstance(vars_list, list)
                or len(vars_list) != bits_n
            ):
                raise MergeDiagnosticRejection(
                    "structural_refusal",
                    "shared-input-map-mismatch",
                    f"input {name!r} schema mismatch between spec and capture ({act_in!r} vs {exp_in!r})",
                )
            parsed_vars: list[int] = []
            for bit_idx, raw_v in enumerate(vars_list):
                v = _parse_int(raw_v, f"sharedInputMap[{name}].vars[{bit_idx}]")
                if v < 2 or v > self.max_var:
                    raise MergeDiagnosticRejection(
                        "structural_refusal",
                        "shared-input-map-mismatch",
                        f"input {name!r} variable {v} out of range 2..{self.max_var}",
                    )
                if v in self.input_var_to_bit:
                    prev_name, prev_bit = self.input_var_to_bit[v]
                    raise MergeDiagnosticRejection(
                        "structural_refusal",
                        "shared-input-map-mismatch",
                        f"non-injective shared input map: variable {v} claimed by both {prev_name}[{prev_bit}] and {name}[{bit_idx}]",
                    )
                self.input_var_to_bit[v] = (name, bit_idx)
                parsed_vars.append(v)
            self.inputs_meta.append(
                {
                    "name": name,
                    "kind": kind,
                    "bits": bits_n,
                    "signed": signed,
                    "vars": parsed_vars,
                }
            )
            total_bits += bits_n

        if total_bits > 20:
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "domain-too-large-for-full-table",
                f"total input bits {total_bits} exceeds finite enumeration limit 20",
            )
        self.total_bits = total_bits
        self.domain_size = 1 << total_bits
        self.full_mask = (1 << self.domain_size) - 1

        raw_gates = gate_graph.get("gates")
        if not isinstance(raw_gates, list):
            raise MergeDiagnosticRejection("structural_refusal", "gate-graph-schema", "gateGraph.gates must be list")

        self.gates: dict[int, tuple[Any, ...]] = {}
        for g in raw_gates:
            if not isinstance(g, list) or len(g) not in (4, 5):
                raise MergeDiagnosticRejection("structural_refusal", "gate-graph-schema", f"malformed gate {g!r}")
            gv = _parse_int(g[0], "gate.id")
            op = str(g[1])
            if gv < 2 or gv > self.max_var or gv in self.input_var_to_bit or gv in self.gates:
                raise MergeDiagnosticRejection(
                    "structural_refusal",
                    "gate-graph-schema",
                    f"invalid or colliding gate variable ID {gv}",
                )
            if op in ("and", "xor") and len(g) == 4:
                a, b = _parse_int(g[2], "gate.a"), _parse_int(g[3], "gate.b")
                if not (1 <= abs(a) < gv and 1 <= abs(b) < gv):
                    raise MergeDiagnosticRejection("structural_refusal", "gate-graph-schema", f"non-topological gate {gv}")
                self.gates[gv] = (op, a, b)
            elif op == "ite" and len(g) == 5:
                c, a, b = _parse_int(g[2], "gate.c"), _parse_int(g[3], "gate.a"), _parse_int(g[4], "gate.b")
                if not (1 <= abs(c) < gv and 1 <= abs(a) < gv and 1 <= abs(b) < gv):
                    raise MergeDiagnosticRejection("structural_refusal", "gate-graph-schema", f"non-topological ite {gv}")
                self.gates[gv] = (op, c, a, b)
            else:
                raise MergeDiagnosticRejection("structural_refusal", "gate-graph-schema", f"unsupported gate {g!r}")

        # Build deterministic lexicographic input enumeration order `0 .. 2^total_bits - 1`:
        # For each named input in `self.inputs_meta` order:
        #   - `bool`: `[0, 1]`
        #   - `i8`: signed `[-128, -127, ..., -1, 0, 1, ..., 127]`!
        # That way index `idx` in `0 .. domain_size - 1` corresponds directly to lexicographic `(in_0, in_1, ...)`!
        strides: list[int] = []
        rem = self.domain_size
        for m in self.inputs_meta:
            span = 1 << m["bits"]
            rem //= span
            strides.append(rem)
        self.strides = strides

        # Build ROBDD AND vectorized Python big-int bitset (`var_bitset[v]` has bit `idx` = 1 iff `v` is true at `idx`)!
        # Note: a 65,536-bit Python `int` bitwise `&`, `|`, `^` executes in ~2 microseconds in CPython, so evaluating
        # all 800 gates across all 65,536 `(a, b)` valuations simultaneously takes < 5 milliseconds total!
        self.bdd = ROBDD()
        self.var_bdd: dict[int, int] = {1: ROBDD.TRUE}
        self.var_bitset: dict[int, int] = {1: self.full_mask}

        # Assign ROBDD levels interleaved by bit slice (`b_i = 0, 1, ...`) so multi-word arithmetic
        # (`a + b`, `a - b`, `a ^ b`, comparisons) has linear ROBDD width instead of O(2^w) carry blowup:
        var_to_bdd_level: dict[int, int] = {}
        next_lvl = 0
        max_nbits = max((m["bits"] for m in self.inputs_meta), default=0)
        for b_i in range(max_nbits):
            for m in self.inputs_meta:
                if b_i < len(m["vars"]):
                    var_to_bdd_level[m["vars"][b_i]] = next_lvl
                    next_lvl += 1

        for m, stride in zip(self.inputs_meta, self.strides):
            nbits = m["bits"]
            signed = m["signed"]
            span = 1 << nbits
            # Build one period of `span * stride` bits, then tile across `domain_size`:
            period_len = span * stride
            all_ones_stride = (1 << stride) - 1

            for b_i, gv in enumerate(m["vars"]):
                self.var_bdd[gv] = self.bdd.var(var_to_bdd_level[gv])
                # Determine which ordinal `ord_idx in 0..span-1` has bit `b_i == 1`:
                period_mask = 0
                for ord_idx in range(span):
                    val = (ord_idx - (1 << (nbits - 1))) if signed else ord_idx
                    uval = val & ((1 << nbits) - 1)
                    if (uval >> b_i) & 1:
                        period_mask |= all_ones_stride << (ord_idx * stride)
                # Tile `period_mask` `repeats` times via geometric doubling:
                full_bset = period_mask
                cur_shift = period_len
                while cur_shift < self.domain_size:
                    full_bset |= full_bset << cur_shift
                    cur_shift <<= 1
                self.var_bitset[gv] = full_bset

        # Allocate any unused `Def::Input` slots (if any exist outside `sharedInputMap`) so dangling refs are caught:
        for v in range(2, self.max_var + 1):
            if v not in self.var_bdd and v not in self.gates:
                # Unused free input variable (e.g., an unreferenced scratch var): must NEVER be referenced by merge slots!
                pass

        for gv in sorted(self.gates):
            g_def = self.gates[gv]
            for op_l in g_def[1:]:
                if abs(op_l) not in self.var_bdd:
                    raise MergeDiagnosticRejection(
                        "structural_refusal",
                        "unmapped-input-variable-referenced",
                        f"gate {gv} references variable {abs(op_l)} absent from sharedInputMap and gates",
                    )
            if g_def[0] == "and":
                self.var_bdd[gv] = self.bdd.apply(0, self.lit_bdd(g_def[1]), self.lit_bdd(g_def[2]))
                self.var_bitset[gv] = self.lit_bitset(g_def[1]) & self.lit_bitset(g_def[2])
            elif g_def[0] == "xor":
                self.var_bdd[gv] = self.bdd.apply(2, self.lit_bdd(g_def[1]), self.lit_bdd(g_def[2]))
                self.var_bitset[gv] = self.lit_bitset(g_def[1]) ^ self.lit_bitset(g_def[2])
            else:
                self.var_bdd[gv] = self.bdd.ite(self.lit_bdd(g_def[1]), self.lit_bdd(g_def[2]), self.lit_bdd(g_def[3]))
                c_bs = self.lit_bitset(g_def[1])
                self.var_bitset[gv] = (c_bs & self.lit_bitset(g_def[2])) | ((self.full_mask ^ c_bs) & self.lit_bitset(g_def[3]))

    def check_lit_defined(self, lit: int, context: str) -> int:
        if lit == 0 or abs(lit) > self.max_var or abs(lit) not in self.var_bdd:
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "unmapped-or-invalid-literal",
                f"{context}: literal {lit} is undefined in sharedInputMap / gateGraph",
            )
        return lit

    def lit_bdd(self, lit: int) -> int:
        self.check_lit_defined(lit, "lit_bdd")
        b = self.var_bdd[abs(lit)]
        return b if lit > 0 else self.bdd.neg(b)

    def lit_bitset(self, lit: int) -> int:
        self.check_lit_defined(lit, "lit_bitset")
        bs = self.var_bitset[abs(lit)]
        return bs if lit > 0 else (self.full_mask ^ bs)

    def conj_bdd_and_bitset(self, lits: list[int], context: str) -> tuple[int, int]:
        b = ROBDD.TRUE
        bs = self.full_mask
        for raw_l in lits:
            l = self.check_lit_defined(_parse_int(raw_l, context), context)
            b = self.bdd.apply(0, b, self.lit_bdd(l))
            bs &= self.lit_bitset(l)
        # Cross-check ROBDD emptiness vs finite-domain bitset emptiness on every conjunction!
        if (b == ROBDD.FALSE) != (bs == 0):
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "robdd-enumeration-disagreement",
                f"internal inconsistency between ROBDD and finite enumeration on {context}",
            )
        return b, bs

    def first_index_in_bitset(self, bs: int) -> int:
        if bs == 0:
            raise ValueError("empty bitset")
        return (bs & -bs).bit_length() - 1

    def decode_input_at_index(self, idx: int) -> dict[str, int]:
        out: dict[str, int] = {}
        for m, stride in zip(self.inputs_meta, self.strides):
            span = 1 << m["bits"]
            ord_idx = (idx // stride) % span
            val = (ord_idx - (1 << (m["bits"] - 1))) if m["signed"] else ord_idx
            out[m["name"]] = val
        return out

    def encode_input_to_index(self, assignment: dict[str, Any]) -> int:
        idx = 0
        for m, stride in zip(self.inputs_meta, self.strides):
            val = int(assignment[m["name"]])
            ord_idx = (val + (1 << (m["bits"] - 1))) if m["signed"] else val
            span = 1 << m["bits"]
            if not (0 <= ord_idx < span):
                raise ValueError(f"assignment {m['name']}={val} out of range")
            idx += ord_idx * stride
        return idx

    def encode_input_vars_map_to_index(self, var_bits: Any, context: str) -> int:
        if not isinstance(var_bits, dict):
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "invalid-predecessor-at-merge-entry",
                f"{context}: missing or malformed firstModelInputVars snapshot",
            )
        assignment: dict[str, int] = {}
        for m in self.inputs_meta:
            raw_u = 0
            for b_i, gv in enumerate(m["vars"]):
                bval = var_bits.get(str(gv))
                if bval not in (0, 1) or isinstance(bval, bool):
                    raise MergeDiagnosticRejection(
                        "structural_refusal",
                        "invalid-predecessor-at-merge-entry",
                        f"{context}: firstModelInputVars missing binary value for input variable {gv} ({m['name']}[{b_i}])",
                    )
                if bval == 1:
                    raw_u |= 1 << b_i
            nbits = m["bits"]
            if m["signed"] and (raw_u & (1 << (nbits - 1))):
                assignment[m["name"]] = raw_u - (1 << nbits)
            else:
                assignment[m["name"]] = raw_u
        return self.encode_input_to_index(assignment)

    def eval_slot_at_index(self, slot_obj: dict[str, Any], idx: int, *, path_snap: dict[str, Any] | None = None) -> Any:
        kind = slot_obj.get("kind")
        if kind in ("i32", "i64"):
            exp_w = 32 if kind == "i32" else 64
            bits = slot_obj.get("bits")
            if slot_obj.get("width") != exp_w or slot_obj.get("signed") is not True or not isinstance(bits, list) or len(bits) != exp_w:
                raise MergeDiagnosticRejection(
                    "structural_refusal",
                    "slot-width-or-sign-mismatch",
                    f"expected signed {exp_w}-bit vector for {kind}, got width={slot_obj.get('width')}, len={len(bits) if isinstance(bits, list) else None}",
                )
            raw_u = 0
            for i, raw_l in enumerate(bits):
                l = _parse_int(raw_l, f"slot.{kind}.bits[{i}]")
                if (self.lit_bitset(l) >> idx) & 1:
                    raw_u |= 1 << i
            if raw_u & (1 << (exp_w - 1)):
                return raw_u - (1 << exp_w)
            return raw_u
        if kind == "ref":
            opts = slot_obj.get("options")
            if not isinstance(opts, list) or not opts:
                raise MergeDiagnosticRejection("structural_refusal", "slot-schema", "ref slot must have non-empty options")
            active_targets: list[Any] = []
            for opt in opts:
                g = _parse_int(opt.get("guard"), "ref.option.guard")
                if (self.lit_bitset(g) >> idx) & 1:
                    active_targets.append(opt.get("target"))
            if len(active_targets) == 1:
                return f"ref:{active_targets[0]}"
            return f"ref_invalid_active:{active_targets}"
        if kind == "deref_i32":
            if not isinstance(path_snap, dict):
                raise MergeDiagnosticRejection("structural_refusal", "slot-schema", "deref_i32 requires path_snap")
            ref_slot_name = str(slot_obj.get("refSlot") or "")
            field_name = str(slot_obj.get("field") or "")
            ref_slot = (path_snap.get("slots") or {}).get(ref_slot_name)
            heap_objs = path_snap.get("heapObjects")
            if not isinstance(ref_slot, dict) or ref_slot.get("kind") != "ref" or not isinstance(heap_objs, list):
                raise MergeDiagnosticRejection("structural_refusal", "slot-schema", f"invalid deref_i32 binding {slot_obj!r}")
            active_targets = [
                opt.get("target")
                for opt in (ref_slot.get("options") or [])
                if (self.lit_bitset(_parse_int(opt.get("guard"), "deref.guard")) >> idx) & 1
            ]
            if len(active_targets) != 1 or not isinstance(active_targets[0], int) or not (0 <= active_targets[0] < len(heap_objs)):
                return f"deref_invalid_target:{active_targets}"
            field_obj = heap_objs[active_targets[0]].get(field_name)
            if not isinstance(field_obj, dict):
                raise MergeDiagnosticRejection("structural_refusal", "slot-schema", f"missing field {field_name!r} on heap object")
            return self.eval_slot_at_index(field_obj, idx, path_snap=path_snap)
        raise MergeDiagnosticRejection("structural_refusal", "slot-schema", f"unknown slot kind {kind!r}")

    def decode_path_tuple_at_index(self, path_snap: dict[str, Any], idx: int) -> dict[str, Any]:
        slots = path_snap.get("slots")
        if not isinstance(slots, dict) or not slots:
            raise MergeDiagnosticRejection("structural_refusal", "slot-schema", "path snapshot missing non-empty slots")
        return {sname: self.eval_slot_at_index(sobj, idx, path_snap=path_snap) for sname, sobj in slots.items()}


def verify_provenance_and_pins(
    capture: dict[str, Any],
    *,
    repo_root: Path,
    verify_workspace_pins: bool,
) -> dict[str, Any]:
    prov = capture.get("provenance")
    if not isinstance(prov, dict):
        raise MergeDiagnosticRejection("provenance_or_pin_refusal", "missing-required-identity", "missing provenance object")

    if not _is_hex(prov.get("workspaceBaseRevision"), 40):
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            f"missing or invalid workspaceBaseRevision: {prov.get('workspaceBaseRevision')!r}",
        )

    core_pins = prov.get("coreSourcePins")
    if not isinstance(core_pins, dict):
        raise MergeDiagnosticRejection("provenance_or_pin_refusal", "missing-required-identity", "missing coreSourcePins")
    for req_rel in REQUIRED_CORE_PINS:
        entry = core_pins.get(req_rel)
        if not isinstance(entry, dict) or not _is_hex(entry.get("sha256"), 64) or not _is_hex(entry.get("gitSha1"), 40):
            raise MergeDiagnosticRejection(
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
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            "missing or incomplete crateCompilationUnit manifest identity",
        )

    linked_solver = prov.get("linkedSolver")
    c_lock = (linked_solver or {}).get("cargoLock") if isinstance(linked_solver, dict) else None
    if (
        not isinstance(linked_solver, dict)
        or not isinstance(c_lock, dict)
        or _nonempty_str(c_lock.get("name")) != "cadical"
        or not _nonempty_str(c_lock.get("version"))
        or not _is_hex(c_lock.get("checksum"), 64)
        or not _nonempty_str(linked_solver.get("runtimeSignature"))
    ):
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            "missing or incomplete linkedSolver CaDiCaL identity",
        )

    tools = prov.get("toolIdentities")
    if (
        not isinstance(tools, dict)
        or not _nonempty_str(tools.get("rustcVersion")).startswith("rustc ")
        or not _nonempty_str(tools.get("cargoVersion")).startswith("cargo ")
        or not _nonempty_str(tools.get("pythonVersion")).startswith("Python ")
        or not isinstance(tools.get("cargoProfile"), dict)
    ):
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            "missing or ambiguous rustc, cargo, python, or cargoProfile identity (never inferred from host)",
        )

    cargo_lock_path = repo_root / "lib/Cargo.lock"
    cargo_toml_path = repo_root / "lib/Cargo.toml"
    if not cargo_lock_path.is_file() or not cargo_toml_path.is_file():
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            f"missing lib/Cargo.lock or lib/Cargo.toml under {repo_root}",
        )
    parsed_lock = tomllib.loads(cargo_lock_path.read_text(encoding="utf-8"))
    cadical_pkgs = [p for p in parsed_lock.get("package", []) if p.get("name") == "cadical"]
    if len(cadical_pkgs) != 1:
        raise MergeDiagnosticRejection("provenance_or_pin_refusal", "linked-solver-lock-mismatch", "missing cadical in Cargo.lock")
    expected_cadical_lock = {
        "name": cadical_pkgs[0]["name"],
        "version": cadical_pkgs[0]["version"],
        "source": cadical_pkgs[0].get("source"),
        "checksum": cadical_pkgs[0].get("checksum"),
        "dependencies": list(cadical_pkgs[0].get("dependencies", [])),
    }
    if c_lock != expected_cadical_lock:
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "linked-solver-lock-mismatch",
            f"linkedSolver.cargoLock {c_lock!r} disagrees with pinned lib/Cargo.lock",
        )

    parsed_toml = tomllib.loads(cargo_toml_path.read_text(encoding="utf-8"))
    expected_profile = {
        "name": "test-fast",
        "settings": (parsed_toml.get("profile") or {}).get("test-fast") or {},
        "offline": True,
    }
    if tools.get("cargoProfile") != expected_profile:
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "cargo-profile-mismatch",
            "toolIdentities.cargoProfile disagrees with lib/Cargo.toml",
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
        or parity.get("zeroDecisionOrGraphDrift") is not True
    ):
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "uninstrumented-parity-missing",
            "capture is missing verified uninstrumented-baseline parity attestation",
        )

    prod_script_path = repo_root / EXPECTED_PRODUCER_SCRIPT_REL
    if verify_workspace_pins or prod_script_path.is_file():
        if not prod_script_path.is_file() or sha256_file(prod_script_path) != cap_changes["producerScriptSha256"]:
            raise MergeDiagnosticRejection(
                "provenance_or_pin_refusal",
                "producer-script-pin-mismatch",
                "producerScriptSha256 disagrees with capture_merge.py on disk",
            )

    var_arts = cap_changes.get("disposableVariantArtifacts")
    base_art = (var_arts or {}).get("unmodifiedBaseline") if isinstance(var_arts, dict) else None
    inst_art = (var_arts or {}).get("instrumentedCapture") if isinstance(var_arts, dict) else None
    req_hex_keys = (
        "generatedModRsSha256",
        "generatedBitsRsSha256",
        "compiledChoicesRsSha256",
        "generatedMergeBitsInspectRsSha256",
        "generatedMergeProbeRsSha256",
        "generatedProbeBinRsSha256",
        "probeBundleSha256",
        "compiledBinarySha256",
    )
    for label, exp_v, art in (
        ("unmodifiedBaseline", "unmodified-baseline", base_art),
        ("instrumentedCapture", "instrumented-capture", inst_art),
    ):
        if (
            not isinstance(art, dict)
            or art.get("variant") != exp_v
            or any(not _is_hex(art.get(k), 64) for k in req_hex_keys)
            or not isinstance(art.get("compiledBinaryBytes"), int)
            or art["compiledBinaryBytes"] <= 0
        ):
            raise MergeDiagnosticRejection(
                "provenance_or_pin_refusal",
                "capture-artifact-pin-mismatch",
                f"missing or malformed disposableVariantArtifacts.{label}",
            )
    assert isinstance(base_art, dict) and isinstance(inst_art, dict)
    if (
        base_art["compiledChoicesRsSha256"] != core_pins["lib/src/bmc/bits/choices.rs"]["sha256"]
        or inst_art["compiledChoicesRsSha256"] != core_pins["lib/src/bmc/bits/choices.rs"]["sha256"]
        or base_art["generatedBitsRsSha256"] != inst_art["generatedBitsRsSha256"]
        or base_art["generatedModRsSha256"] != parity.get("unmodifiedModRsSha256")
        or inst_art["generatedModRsSha256"] != parity.get("instrumentedModRsSha256")
        or inst_art["probeBundleSha256"] != cap_changes["probeBundleSha256"]
    ):
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "capture-artifact-pin-mismatch",
            "disposableVariantArtifacts digests disagree with coreSourcePins or parity metadata",
        )

    ref_prec = (prov.get("referencePrecedents") or {}).get("q179DeferredQueriesVerifier")
    if (
        not isinstance(ref_prec, dict)
        or ref_prec.get("landedCommit") != EXPECTED_Q179_LANDED_COMMIT
        or ref_prec.get("path") != EXPECTED_Q179_VERIFIER_REL
        or not _is_hex(ref_prec.get("sha256"), 64)
    ):
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-pin-mismatch",
            "missing or mismatched Q179 deferred-queries verifier precedent pin",
        )
    q179_path = repo_root / EXPECTED_Q179_VERIFIER_REL
    if not q179_path.is_file() or sha256_file(q179_path) != ref_prec["sha256"]:
        raise MergeDiagnosticRejection(
            "provenance_or_pin_refusal",
            "reference-pin-mismatch",
            "Q179 verify_deferred.py SHA-256 disagrees with recorded precedent pin",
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
                    changed_deps.append(f"{g_rel} (missing git object)")
                elif git_object_sha1_pure(repo_root, g_rel) != exp_git:
                    changed_deps.append(f"{g_rel} (git object mismatch)")
        live_crate = recompute_crate_manifest_pure(repo_root)
        if (
            live_crate["manifestSha256"] != crate_unit["manifestSha256"]
            or live_crate["totalFileCount"] != crate_unit["totalFileCount"]
        ):
            changed_deps.append(
                f"crateCompilationUnit ({crate_unit['totalFileCount']} / {crate_unit['manifestSha256'][:12]} != "
                f"{live_crate['totalFileCount']} / {live_crate['manifestSha256'][:12]})"
            )
        if changed_deps:
            raise MergeDiagnosticRejection(
                "provenance_or_pin_refusal",
                "reopened-by-dependency-change",
                f"saved capture {capture.get('captureId')!r} reopened by changed dependency input(s): {changed_deps}",
                details={"changedDependencies": changed_deps},
            )
        workspace_checked = True

    if (
        (repo_root / "lib/src/bmc/mod.rs").is_file()
        and (repo_root / "lib/src/bmc/bits.rs").is_file()
        and sha256_file(repo_root / "lib/src/bmc/mod.rs") == core_pins["lib/src/bmc/mod.rs"]["sha256"]
        and sha256_file(repo_root / "lib/src/bmc/bits.rs") == core_pins["lib/src/bmc/bits.rs"]["sha256"]
    ):
        exp_base_mod, exp_inst_mod, exp_bits = _derive_expected_disposable_mod_and_bits_sha256(repo_root)
        if (
            base_art["generatedModRsSha256"] != exp_base_mod
            or inst_art["generatedModRsSha256"] != exp_inst_mod
            or inst_art["generatedBitsRsSha256"] != exp_bits
        ):
            raise MergeDiagnosticRejection(
                "provenance_or_pin_refusal",
                "capture-artifact-pin-mismatch",
                "disposableVariantArtifacts generated mod.rs or bits.rs SHA-256 disagrees with deterministic patch",
            )

    return {"workspacePinsVerified": workspace_checked}


def verify_mode_scope(capture: dict[str, Any]) -> None:
    mc = capture.get("modeChecks")
    if not isinstance(mc, dict):
        raise MergeDiagnosticRejection("structural_refusal", "out-of-scope-merge-mode", "missing modeChecks block")
    if (
        mc.get("ordinaryBooleanMode") is not True
        or mc.get("transcriptModeEnabled") is not False
        or mc.get("takesTerms") is not False
        or mc.get("hasCyclePositions") is not False
        or mc.get("differentObjectShapesAlignedCount") != 0
        or mc.get("hasLoops") is not False
        or mc.get("hasUnknownArrays") is not False
    ):
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "out-of-scope-merge-mode",
            f"capture violates scoped same-shape non-cycle ordinary-Boolean merge restrictions: {mc!r}",
        )
    merges_total = _parse_int(capture.get("engineMergesTotal"), "engineMergesTotal")
    ss_cnt = _parse_int(mc.get("sameShapeAbsorbSelectedCount"), "modeChecks.sameShapeAbsorbSelectedCount")
    ss_events = mc.get("sameShapeSelectionEvents")
    if (
        merges_total < 2
        or ss_cnt != merges_total
        or not isinstance(ss_events, list)
        or len(ss_events) != merges_total
        or any(
            not isinstance(ev, dict)
            or ev.get("branchSelected") != "same_shape_direct_absorb"
            or ev.get("sameShapeVerified") is not True
            for ev in ss_events
        )
    ):
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "missing-same-shape-selection-evidence",
            f"expected live Rust same_shape_direct_absorb selection evidence for all {merges_total} merge(s), got count={ss_cnt}, events={ss_events!r}",
        )


def _verify_path_roots_and_shape(join_id: str, p_label: str, p_snap: dict[str, Any]) -> tuple[Any, ...]:
    if p_snap.get("liveRootsSurviveCollect") is not True:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "unrooted-or-dead-observed-object",
            f"{join_id}.{p_label}: observed heap/array objects must be rooted in live frame slots and survive collect()",
        )
    shape = p_snap.get("shapeSummary")
    if not isinstance(shape, dict):
        raise MergeDiagnosticRejection("structural_refusal", "missing-shape-summary", f"{join_id}.{p_label}: missing shapeSummary")
    f_cnt = _parse_int(shape.get("frameCount"), f"{join_id}.{p_label}.frameCount")
    l_kinds = shape.get("localSlotKinds")
    roots = shape.get("frameRootTargets")
    objs = shape.get("objects")
    if f_cnt < 1 or not isinstance(l_kinds, list) or not isinstance(roots, list) or not isinstance(objs, list):
        raise MergeDiagnosticRejection("structural_refusal", "missing-shape-summary", f"{join_id}.{p_label}: malformed shapeSummary")
    root_set = set(roots)
    obj_sigs: list[tuple[Any, ...]] = []
    for exp_idx, o in enumerate(objs):
        if not isinstance(o, dict) or o.get("objectIndex") != exp_idx:
            raise MergeDiagnosticRejection("structural_refusal", "missing-shape-summary", f"{join_id}.{p_label}: malformed object shape")
        if exp_idx not in root_set:
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "unrooted-or-dead-observed-object",
                f"{join_id}.{p_label}: object[{exp_idx}] ({o.get('class')}) is not rooted in any live frame slot ({roots})",
            )
        obj_sigs.append(
            (
                o.get("class"),
                bool(o.get("assumed")),
                bool(o.get("given")),
                bool(o.get("before")),
                bool(o.get("unknown")),
                tuple(o.get("fieldKeys") or ()),
                o.get("arrayElement"),
                o.get("arrayCellsLen"),
            )
        )
    return (f_cnt, tuple(tuple(fk) for fk in l_kinds if isinstance(fk, list)), tuple(obj_sigs))


def _deref_i32_bit_bdd_and_bitset(
    evaluator: GateGraphEvaluator,
    path_snap: dict[str, Any],
    path_bdd: int,
    path_bs: int,
    sobj: dict[str, Any],
    bit_i: int,
    context: str,
) -> tuple[int, int]:
    ref_slot_name = str(sobj.get("refSlot") or "")
    field_name = str(sobj.get("field") or "")
    ref_slot = (path_snap.get("slots") or {}).get(ref_slot_name)
    heap_objs = path_snap.get("heapObjects")
    if (
        sobj.get("width") != 32
        or sobj.get("signed") is not True
        or not isinstance(ref_slot, dict)
        or ref_slot.get("kind") != "ref"
        or not isinstance(heap_objs, list)
    ):
        raise MergeDiagnosticRejection("structural_refusal", "slot-schema", f"{context}: malformed deref_i32 slot")
    acc_bdd = ROBDD.FALSE
    acc_bs = 0
    for opt in ref_slot.get("options") or []:
        og = _parse_int(opt.get("guard"), f"{context}.guard")
        tgt = opt.get("target")
        if not isinstance(tgt, int) or not (0 <= tgt < len(heap_objs)):
            raise MergeDiagnosticRejection("structural_refusal", "slot-schema", f"{context}: invalid deref target {tgt!r}")
        fobj = heap_objs[tgt].get(field_name)
        if not isinstance(fobj, dict) or fobj.get("kind") != "i32" or not isinstance(fobj.get("bits"), list) or len(fobj["bits"]) != 32:
            raise MergeDiagnosticRejection("structural_refusal", "slot-schema", f"{context}: invalid deref field {field_name!r}")
        flit = _parse_int(fobj["bits"][bit_i], f"{context}.field[{bit_i}]")
        opt_bdd = evaluator.bdd.apply(0, path_bdd, evaluator.bdd.apply(0, evaluator.lit_bdd(og), evaluator.lit_bdd(flit)))
        opt_bs = path_bs & evaluator.lit_bitset(og) & evaluator.lit_bitset(flit)
        acc_bdd = evaluator.bdd.apply(1, acc_bdd, opt_bdd)
        acc_bs |= opt_bs
    if (acc_bdd == ROBDD.FALSE) != (acc_bs == 0):
        raise MergeDiagnosticRejection("structural_refusal", "robdd-enumeration-disagreement", f"{context}: ROBDD vs bitset diverged")
    return acc_bdd, acc_bs


def _observe_reviewer_highlight(
    evaluator: GateGraphEvaluator,
    highlight_spec: dict[str, Any] | None,
    pred_a: dict[str, Any],
    pred_b: dict[str, Any],
    joined: dict[str, Any],
    bs_a: int,
    bs_b: int,
    bs_joined: int,
) -> dict[str, Any] | None:
    if not isinstance(highlight_spec, dict) or "assignment" not in highlight_spec:
        return None
    try:
        h_idx = evaluator.encode_input_to_index(highlight_spec["assignment"])
    except (KeyError, ValueError):
        return None
    in_a = bool((bs_a >> h_idx) & 1)
    in_b = bool((bs_b >> h_idx) & 1)
    in_j = bool((bs_joined >> h_idx) & 1)
    reached_arm = "both_overlap" if (in_a and in_b) else ("arm_a" if in_a else ("arm_b" if in_b else "neither"))
    orig_tuple = (
        evaluator.decode_path_tuple_at_index(pred_a, h_idx)
        if in_a
        else (evaluator.decode_path_tuple_at_index(pred_b, h_idx) if in_b else None)
    )
    joined_tuple = evaluator.decode_path_tuple_at_index(joined, h_idx) if in_j else None
    return {
        "assignment": evaluator.decode_input_at_index(h_idx),
        "reachedArm": reached_arm,
        "joinedGuardHolds": in_j,
        "originalPredecessorTuple": orig_tuple,
        "joinedTuple": joined_tuple,
    }


def verify_single_join(
    evaluator: GateGraphEvaluator,
    join_rec: dict[str, Any],
    *,
    required_slots: list[dict[str, Any]],
    highlight_spec: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify predecessor validity, non-trusting decided implications, exact union guard, and simultaneous tuple equality."""
    join_id = str(join_rec.get("joinId") or join_rec.get("variantId") or "join")
    if join_rec.get("sameShapeVerified") is not True:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "out-of-scope-merge-mode",
            f"{join_id}: sameShapeVerified must be True (multi-shape heap alignment is excluded)",
        )
    preds = join_rec.get("predecessors")
    joined = join_rec.get("mergedSuccessor")
    if not isinstance(preds, list) or len(preds) != 2 or not isinstance(joined, dict):
        raise MergeDiagnosticRejection("structural_refusal", "join-schema", f"{join_id}: expected 2 predecessors and mergedSuccessor")

    pred_a, pred_b = preds[0], preds[1]
    shape_sigs: list[tuple[Any, ...]] = []
    for p_label, p_snap in (("predecessor[0]", pred_a), ("predecessor[1]", pred_b), ("mergedSuccessor", joined)):
        if not isinstance(p_snap, dict):
            raise MergeDiagnosticRejection("structural_refusal", "join-schema", f"{join_id}: {p_label} must be object")
        if p_snap.get("hasUnknownArrays") is not False or p_snap.get("hasLoops") is not False:
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "out-of-scope-merge-mode",
                f"{join_id}: {p_label} contains unknown arrays or loops",
            )
        shape_sigs.append(_verify_path_roots_and_shape(join_id, p_label, p_snap))
    if shape_sigs[0] != shape_sigs[1] or shape_sigs[0] != shape_sigs[2]:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "out-of-scope-merge-mode",
            f"{join_id}: predecessor or mergedSuccessor frame/heap shape summaries differ (not same_shape)",
        )
    if pred_a.get("hasSatisfyingModel") is not True or pred_b.get("hasSatisfyingModel") is not True:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "invalid-predecessor-at-merge-entry",
            f"{join_id}: predecessors must carry valid satisfying models at merge entry",
        )

    slots_a = pred_a.get("slots")
    slots_b = pred_b.get("slots")
    slots_j = joined.get("slots")
    req_slot_names = [rs["name"] for rs in required_slots]
    sorted_req_slot_names = sorted(req_slot_names)
    if (
        not isinstance(slots_a, dict)
        or not isinstance(slots_b, dict)
        or not isinstance(slots_j, dict)
        or sorted(slots_a.keys()) != sorted_req_slot_names
        or sorted(slots_b.keys()) != sorted_req_slot_names
        or sorted(slots_j.keys()) != sorted_req_slot_names
    ):
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "required-slot-schema-mismatch",
            f"{join_id}: predecessors and mergedSuccessor must expose exact required slots {req_slot_names}, got "
            f"a={list(slots_a.keys()) if isinstance(slots_a, dict) else None}, "
            f"b={list(slots_b.keys()) if isinstance(slots_b, dict) else None}, "
            f"j={list(slots_j.keys()) if isinstance(slots_j, dict) else None}",
        )
    for rs in required_slots:
        rs_name = rs["name"]
        for lbl, sdict in (("arm_a", slots_a), ("arm_b", slots_b), ("joined", slots_j)):
            sobj = sdict[rs_name]
            if not isinstance(sobj, dict) or sobj.get("kind") != rs["kind"]:
                raise MergeDiagnosticRejection(
                    "structural_refusal",
                    "required-slot-schema-mismatch",
                    f"{join_id}.{lbl}.{rs_name}: expected kind={rs['kind']!r}, got {sobj!r}",
                )
            if "width" in rs and (sobj.get("width") != rs["width"] or sobj.get("signed") != rs["signed"]):
                raise MergeDiagnosticRejection(
                    "structural_refusal",
                    "required-slot-schema-mismatch",
                    f"{join_id}.{lbl}.{rs_name}: expected width={rs['width']}, signed={rs['signed']}, got {sobj!r}",
                )
    slot_names = req_slot_names

    # 1. Reconstruct TRUE predecessor guards from ALL literals in `cond` (never trusting `decided`!),
    #    AND verify every marked `decided` literal by universal logical implication from remaining conditions!
    decided_explanations: list[dict[str, Any]] = []
    full_bdds: list[int] = []
    full_bsets: list[int] = []
    non_decided_bdds: list[int] = []
    pred_decided_lists: list[list[int]] = []

    for p_idx, (p_name, p_snap) in enumerate((("arm_a", pred_a), ("arm_b", pred_b))):
        cond_raw = p_snap.get("cond")
        dec_raw = p_snap.get("decided")
        if not isinstance(cond_raw, list) or not isinstance(dec_raw, list):
            raise MergeDiagnosticRejection("structural_refusal", "join-schema", f"{join_id}.{p_name}: missing cond/decided lists")
        cond_lits = [_parse_int(l, f"{join_id}.{p_name}.cond") for l in cond_raw]
        dec_lits = [_parse_int(l, f"{join_id}.{p_name}.decided") for l in dec_raw]
        pred_decided_lists.append(dec_lits)
        dec_set = set(dec_lits)
        rem_lits = [l for l in cond_lits if l not in dec_set]

        full_bdd, full_bs = evaluator.conj_bdd_and_bitset(cond_lits, f"{join_id}.{p_name}.cond")
        rem_bdd, rem_bs = evaluator.conj_bdd_and_bitset(rem_lits, f"{join_id}.{p_name}.nonDecided")
        model_idx = evaluator.encode_input_vars_map_to_index(
            p_snap.get("firstModelInputVars"),
            f"{join_id}.{p_name}",
        )
        if not ((full_bs >> model_idx) & 1):
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "invalid-predecessor-at-merge-entry",
                f"{join_id}.{p_name}: recorded predecessor Model snapshot {evaluator.decode_input_at_index(model_idx)} does NOT satisfy {p_name}.cond",
                first_differing_input={
                    "inputIndex": model_idx,
                    "input": evaluator.decode_input_at_index(model_idx),
                    "predecessor": p_name,
                },
            )
        full_bdds.append(full_bdd)
        full_bsets.append(full_bs)
        non_decided_bdds.append(rem_bdd)

        for dl in dec_lits:
            d_bdd = evaluator.lit_bdd(dl)
            d_bs = evaluator.lit_bitset(dl)
            viol_bdd = evaluator.bdd.apply(0, rem_bdd, evaluator.bdd.neg(d_bdd))
            viol_bs = rem_bs & (evaluator.full_mask ^ d_bs)
            if (viol_bdd == ROBDD.FALSE) != (viol_bs == 0):
                raise MergeDiagnosticRejection("structural_refusal", "robdd-enumeration-disagreement", "decided implication check diverged")
            if viol_bs != 0:
                first_idx = evaluator.first_index_in_bitset(viol_bs)
                raise MergeDiagnosticRejection(
                    "semantic_mismatch",
                    "invalid-marked-decided-fact",
                    f"{join_id}.{p_name}: marked decided literal {dl} is NOT implied by remaining non-decided conditions {rem_lits}",
                    first_differing_input={
                        "inputIndex": first_idx,
                        "input": evaluator.decode_input_at_index(first_idx),
                        "predecessor": p_name,
                        "remainingNonDecidedConditions": rem_lits,
                        "invalidMarkedDecidedLiteral": dl,
                        "remainingConditionsHold": True,
                        "markedDecidedLiteralHolds": False,
                    },
                )
            decided_explanations.append(
                {
                    "predecessor": p_name,
                    "markedDecidedLiteral": dl,
                    "remainingNonDecidedConditions": rem_lits,
                    "retainedInMergedDecided": dl in (joined.get("decided") or []),
                    "implicationVerifiedAllInputs": True,
                    "explanation": (
                        f"Across all {evaluator.domain_size} valuations, conjunction {rem_lits} universally implies "
                        f"literal {dl} (0 counterexamples), justifying Engine::absorb omitting {dl} from rest({p_name})."
                    ),
                }
            )

    if join_rec.get("rangeFactsAdded") != []:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "unexpected-range-facts-in-non-cycle-mode",
            f"{join_id}: ordinary Boolean merge without cycle positions must add 0 cycle range facts, got {join_rec.get('rangeFactsAdded')!r}",
        )

    bdd_a, bdd_b = full_bdds[0], full_bdds[1]
    bs_a, bs_b = full_bsets[0], full_bsets[1]
    j_cond = [_parse_int(l, f"{join_id}.joined.cond") for l in (joined.get("cond") or [])]
    bdd_j, bs_j = evaluator.conj_bdd_and_bitset(j_cond, f"{join_id}.joined.cond")

    # Verify exact retained and dropped `decided` literal sets from predecessor and successor sets (not just count!):
    j_dec = [_parse_int(l, f"{join_id}.joined.decided") for l in (joined.get("decided") or [])]
    j_dec_set = set(j_dec)
    expected_retained_dec = set(pred_decided_lists[0]) & set(pred_decided_lists[1])
    if j_dec_set != expected_retained_dec:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "dropped-decided-set-mismatch",
            f"{join_id}: joined.decided set {sorted(j_dec_set)} != intersection of predecessor decided sets {sorted(expected_retained_dec)}",
        )
    derived_dropped: list[tuple[int, int]] = [
        (0, dl) for dl in pred_decided_lists[0] if dl not in j_dec_set
    ] + [
        (1, dl) for dl in pred_decided_lists[1] if dl not in j_dec_set
    ]
    raw_dropped = join_rec.get("decidedFactsDropped")
    if not isinstance(raw_dropped, list):
        raise MergeDiagnosticRejection("structural_refusal", "dropped-decided-set-mismatch", f"{join_id}: missing decidedFactsDropped list")
    lbl0 = pred_a.get("label")
    lbl1 = pred_b.get("label")
    recorded_dropped: list[tuple[int, int]] = []
    for item in raw_dropped:
        if not isinstance(item, dict):
            raise MergeDiagnosticRejection("structural_refusal", "dropped-decided-set-mismatch", f"{join_id}: malformed decidedFactsDropped item")
        plbl = item.get("predecessor")
        dlit = _parse_int(item.get("literal"), f"{join_id}.decidedFactsDropped.literal")
        if plbl == "into" or (lbl0 is not None and plbl == lbl0) or (lbl0 is None and plbl == "arm_a"):
            pidx = 0
        elif plbl == "other" or (lbl1 is not None and plbl == lbl1) or (lbl1 is None and plbl == "arm_b"):
            pidx = 1
        else:
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "dropped-decided-set-mismatch",
                f"{join_id}: unknown predecessor label {plbl!r} in decidedFactsDropped",
            )
        recorded_dropped.append((pidx, dlit))
    if recorded_dropped != derived_dropped:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "dropped-decided-set-mismatch",
            f"{join_id}: recorded decidedFactsDropped {recorded_dropped} != exact derived set difference {derived_dropped}",
        )

    j_rem = [l for l in j_cond if l not in j_dec_set]
    _, j_rem_bs = evaluator.conj_bdd_and_bitset(j_rem, f"{join_id}.joined.nonDecided")
    for jdl in j_dec:
        if (j_rem_bs & (evaluator.full_mask ^ evaluator.lit_bitset(jdl))) != 0:
            first_idx = evaluator.first_index_in_bitset(j_rem_bs & (evaluator.full_mask ^ evaluator.lit_bitset(jdl)))
            raise MergeDiagnosticRejection(
                "semantic_mismatch",
                "invalid-marked-decided-fact",
                f"{join_id}.joined: retained decided literal {jdl} is not implied by remaining joined conditions",
                first_differing_input={
                    "inputIndex": first_idx,
                    "input": evaluator.decode_input_at_index(first_idx),
                },
            )

    highlight_obs = _observe_reviewer_highlight(
        evaluator, highlight_spec, pred_a, pred_b, joined, bs_a, bs_b, bs_j
    )

    # 2. Disjointness & non-trivial reachability checks:
    overlap_bdd = evaluator.bdd.apply(0, bdd_a, bdd_b)
    overlap_bs = bs_a & bs_b
    if (overlap_bdd != ROBDD.FALSE) or (overlap_bs != 0):
        first_idx = evaluator.first_index_in_bitset(overlap_bs)
        tup_a = evaluator.decode_path_tuple_at_index(pred_a, first_idx)
        tup_b = evaluator.decode_path_tuple_at_index(pred_b, first_idx)
        tup_j = evaluator.decode_path_tuple_at_index(joined, first_idx) if ((bs_j >> first_idx) & 1) else None
        raise MergeDiagnosticRejection(
            "semantic_mismatch" if tup_a != tup_b else "structural_refusal",
            "overlapping-predecessor-guards",
            f"{join_id}: predecessor guards overlap on {overlap_bs.bit_count()} input(s) (incompatible tuples={tup_a != tup_b})",
            first_differing_input={
                "inputIndex": first_idx,
                "input": evaluator.decode_input_at_index(first_idx),
                "reachedArm": "both_overlap",
                "armATuple": tup_a,
                "armBTuple": tup_b,
                "joinedTuple": tup_j,
                "incompatiblePayloads": tup_a != tup_b,
            },
            reviewer_highlight_observation=highlight_obs,
        )

    arm_a_count = bs_a.bit_count()
    arm_b_count = bs_b.bit_count()
    union_bdd = evaluator.bdd.apply(1, bdd_a, bdd_b)
    union_bs = bs_a | bs_b
    neither_count = evaluator.domain_size - union_bs.bit_count()
    if arm_a_count == 0 or arm_b_count == 0 or neither_count == 0:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "degenerate-guard-partition",
            f"{join_id}: require positive input counts for arm_a ({arm_a_count}), arm_b ({arm_b_count}), and neither ({neither_count})",
        )

    # 3. Exact Guard Union Check (`guard(joined) <=> (guard(A) || guard(B))`):
    guard_diff_bdd = evaluator.bdd.apply(2, bdd_j, union_bdd)
    guard_diff_bs = bs_j ^ union_bs
    if (guard_diff_bdd != ROBDD.FALSE) or (guard_diff_bs != 0):
        first_idx = evaluator.first_index_in_bitset(guard_diff_bs)
        in_a = bool((bs_a >> first_idx) & 1)
        in_b = bool((bs_b >> first_idx) & 1)
        in_j = bool((bs_j >> first_idx) & 1)
        reached = "arm_a" if in_a else ("arm_b" if in_b else "neither")
        orig_tup = (
            evaluator.decode_path_tuple_at_index(pred_a, first_idx)
            if in_a
            else (evaluator.decode_path_tuple_at_index(pred_b, first_idx) if in_b else None)
        )
        j_tup = evaluator.decode_path_tuple_at_index(joined, first_idx) if in_j else None
        direction = "over_admitted_unreachable_input" if in_j else "excluded_reachable_predecessor_input"
        raise MergeDiagnosticRejection(
            "semantic_mismatch",
            "joined-guard-not-exact-union",
            f"{join_id}: joined guard != (guard(A) || guard(B)) on {guard_diff_bs.bit_count()} input(s) ({direction})",
            first_differing_input={
                "inputIndex": first_idx,
                "input": evaluator.decode_input_at_index(first_idx),
                "mismatchKind": direction,
                "originalReachedArm": reached,
                "originalPredecessorState": {"guardHolds": in_a or in_b, "tuple": orig_tup},
                "joinedState": {"guardHolds": in_j, "tuple": j_tup},
            },
            reviewer_highlight_observation=highlight_obs,
        )

    # 4. Simultaneous Joint Tuple Value Check across all `2^N` inputs (via both ROBDD & vectorized bitsets):
    mismatch_bs_total = 0
    for sname in slot_names:
        sa = slots_a[sname]
        sb = slots_b[sname]
        sj = slots_j[sname]
        kind = sj.get("kind")
        if sa.get("kind") != kind or sb.get("kind") != kind:
            raise MergeDiagnosticRejection("structural_refusal", "slot-shape-mismatch", f"{join_id}: slot {sname} kind mismatch")

        if kind in ("i32", "i64"):
            exp_w = 32 if kind == "i32" else 64
            for lbl, sobj in (("arm_a", sa), ("arm_b", sb), ("joined", sj)):
                bits = sobj.get("bits")
                if sobj.get("width") != exp_w or sobj.get("signed") is not True or not isinstance(bits, list) or len(bits) != exp_w:
                    raise MergeDiagnosticRejection(
                        "structural_refusal",
                        "slot-width-or-sign-mismatch",
                        f"{join_id}.{lbl}.{sname}: expected signed {exp_w}-bit vector",
                    )
            for bit_i in range(exp_w):
                la = _parse_int(sa["bits"][bit_i], f"{sname}.a[{bit_i}]")
                lb = _parse_int(sb["bits"][bit_i], f"{sname}.b[{bit_i}]")
                lj = _parse_int(sj["bits"][bit_i], f"{sname}.j[{bit_i}]")
                # ROBDD check on Arm A & Arm B:
                diff_a_bdd = evaluator.bdd.apply(0, bdd_a, evaluator.bdd.apply(2, evaluator.lit_bdd(la), evaluator.lit_bdd(lj)))
                diff_b_bdd = evaluator.bdd.apply(0, bdd_b, evaluator.bdd.apply(2, evaluator.lit_bdd(lb), evaluator.lit_bdd(lj)))
                diff_a_bs = bs_a & (evaluator.lit_bitset(la) ^ evaluator.lit_bitset(lj))
                diff_b_bs = bs_b & (evaluator.lit_bitset(lb) ^ evaluator.lit_bitset(lj))
                if (diff_a_bdd != ROBDD.FALSE) != (diff_a_bs != 0) or (diff_b_bdd != ROBDD.FALSE) != (diff_b_bs != 0):
                    raise MergeDiagnosticRejection("structural_refusal", "robdd-enumeration-disagreement", f"ROBDD vs bitset diverged on {sname}")
                mismatch_bs_total |= diff_a_bs | diff_b_bs
        elif kind == "ref":
            # Verify pairwise exclusivity + exhaustiveness of `sj["options"]` on `bs_j` and exact target match on A and B:
            j_opts = sj.get("options")
            a_opts = sa.get("options")
            b_opts = sb.get("options")
            if not isinstance(j_opts, list) or not isinstance(a_opts, list) or not isinstance(b_opts, list):
                raise MergeDiagnosticRejection("structural_refusal", "slot-schema", f"{join_id}.{sname}: invalid ref options")

            covered_j = 0
            overlap_opt_j = 0
            j_map: dict[Any, int] = {}
            for opt in j_opts:
                og = _parse_int(opt.get("guard"), f"{sname}.j.guard")
                obs = evaluator.lit_bitset(og) & bs_j
                overlap_opt_j |= covered_j & obs
                covered_j |= obs
                tgt = opt.get("target")
                j_map[tgt] = j_map.get(tgt, 0) | obs
            mismatch_bs_total |= overlap_opt_j | (bs_j ^ covered_j)

            for arm_bs, arm_opts in ((bs_a, a_opts), (bs_b, b_opts)):
                covered_arm = 0
                for opt in arm_opts:
                    og = _parse_int(opt.get("guard"), f"{sname}.arm.guard")
                    obs = evaluator.lit_bitset(og) & arm_bs
                    covered_arm |= obs
                    tgt = opt.get("target")
                    mismatch_bs_total |= obs & (evaluator.full_mask ^ j_map.get(tgt, 0))
                mismatch_bs_total |= arm_bs ^ covered_arm
        elif kind == "deref_i32":
            for bit_i in range(32):
                a_bit_bdd, a_bit_bs = _deref_i32_bit_bdd_and_bitset(
                    evaluator, pred_a, bdd_a, bs_a, sa, bit_i, f"{join_id}.arm_a.{sname}[{bit_i}]"
                )
                b_bit_bdd, b_bit_bs = _deref_i32_bit_bdd_and_bitset(
                    evaluator, pred_b, bdd_b, bs_b, sb, bit_i, f"{join_id}.arm_b.{sname}[{bit_i}]"
                )
                j_on_a_bdd, j_on_a_bs = _deref_i32_bit_bdd_and_bitset(
                    evaluator, joined, bdd_a, bs_a, sj, bit_i, f"{join_id}.joined_on_a.{sname}[{bit_i}]"
                )
                j_on_b_bdd, j_on_b_bs = _deref_i32_bit_bdd_and_bitset(
                    evaluator, joined, bdd_b, bs_b, sj, bit_i, f"{join_id}.joined_on_b.{sname}[{bit_i}]"
                )
                diff_a_bdd = evaluator.bdd.apply(2, a_bit_bdd, j_on_a_bdd)
                diff_b_bdd = evaluator.bdd.apply(2, b_bit_bdd, j_on_b_bdd)
                diff_a_bs = a_bit_bs ^ j_on_a_bs
                diff_b_bs = b_bit_bs ^ j_on_b_bs
                if (diff_a_bdd != ROBDD.FALSE) != (diff_a_bs != 0) or (diff_b_bdd != ROBDD.FALSE) != (diff_b_bs != 0):
                    raise MergeDiagnosticRejection("structural_refusal", "robdd-enumeration-disagreement", f"ROBDD vs bitset diverged on {sname}")
                mismatch_bs_total |= diff_a_bs | diff_b_bs
        else:
            raise MergeDiagnosticRejection("structural_refusal", "slot-schema", f"unknown slot kind {kind!r}")

    if mismatch_bs_total != 0:
        first_idx = evaluator.first_index_in_bitset(mismatch_bs_total)
        in_a = bool((bs_a >> first_idx) & 1)
        reached = "arm_a" if in_a else "arm_b"
        orig_tup = evaluator.decode_path_tuple_at_index(pred_a if in_a else pred_b, first_idx)
        j_tup = evaluator.decode_path_tuple_at_index(joined, first_idx)
        diff_slots = [sn for sn in slot_names if orig_tup[sn] != j_tup[sn]]
        # Also test whether `j_tup` is a mixed tuple absent from BOTH `arm_a` and `arm_b` at `first_idx`!
        other_tup = evaluator.decode_path_tuple_at_index(pred_b if in_a else pred_a, first_idx)
        is_mixed_incompatible_tuple = (j_tup != orig_tup) and (j_tup != other_tup)

        raise MergeDiagnosticRejection(
            "semantic_mismatch",
            "joint-tuple-value-mismatch",
            f"{join_id}: joined state tuple disagrees with predecessor {reached} on {mismatch_bs_total.bit_count()} input(s); "
            f"first differing input {evaluator.decode_input_at_index(first_idx)} differs on slots {diff_slots} "
            f"(mixedIncompatibleTuple={is_mixed_incompatible_tuple})",
            first_differing_input={
                "inputIndex": first_idx,
                "input": evaluator.decode_input_at_index(first_idx),
                "originalReachedArm": reached,
                "differingSlots": diff_slots,
                "mixedIncompatibleTuple": is_mixed_incompatible_tuple,
                "originalPredecessorState": {"guardHolds": True, "tuple": orig_tup},
                "otherArmFormulaAtSameInput": other_tup,
                "joinedState": {"guardHolds": True, "tuple": j_tup},
            },
            reviewer_highlight_observation=highlight_obs,
        )

    # Also compute projected 4-bit core `(h, g, u, v)` counts when those 4 inputs are the leading bools:
    core_4bit_counts: dict[str, int] | None = None
    if [m["name"] for m in evaluator.inputs_meta[:4]] == ["h", "g", "u", "v"]:
        tail_factor = evaluator.domain_size // 16
        if arm_a_count % tail_factor == 0 and arm_b_count % tail_factor == 0:
            core_4bit_counts = {
                "armA": arm_a_count // tail_factor,
                "armB": arm_b_count // tail_factor,
                "neither": neither_count // tail_factor,
            }

    return {
        "joinId": join_id,
        "domainSize": evaluator.domain_size,
        "armACount": arm_a_count,
        "armBCount": arm_b_count,
        "neitherCount": neither_count,
        "core4BitCounts": core_4bit_counts,
        "slotNames": slot_names,
        "omittedOrMarkedDecidedExplanations": decided_explanations,
        "reviewerHighlightObservation": highlight_obs,
        "armABitset": bs_a,
        "armBBitset": bs_b,
        "joinedBitset": bs_j,
    }


def _verify_engine_params_binding(run_label: str, shared_input_map: Any, verified_params: Any) -> None:
    if not isinstance(verified_params, list) or len(verified_params) != 2 or not isinstance(shared_input_map, list) or len(shared_input_map) != 2:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "bytecode-input-vars-unverified",
            f"{run_label}: missing verifiedEngineParams for (BB)V parameters",
        )
    for idx, (exp_slot, in_entry, p_meta) in enumerate(zip((0, 1), shared_input_map, verified_params)):
        if (
            not isinstance(p_meta, dict)
            or p_meta.get("slot") != exp_slot
            or p_meta.get("javaType") != "Byte"
            or p_meta.get("wordWidth") != 32
            or p_meta.get("all8BitsAreDefInput") is not True
            or p_meta.get("signExtended32Verified") is not True
            or p_meta.get("low8Vars") != in_entry.get("vars")
        ):
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "bytecode-input-vars-unverified",
                f"{run_label}: parameter[{idx}] construction binding {p_meta!r} disagrees with sharedInputMap {in_entry!r}",
            )


def verify_stage_guards_and_join_chaining(
    mode: str,
    evaluator: GateGraphEvaluator,
    cap_joins: list[dict[str, Any]],
    verified_joins: list[dict[str, Any]],
    cap_harmless: list[dict[str, Any]],
    verified_harmless: list[dict[str, Any]],
) -> None:
    """Verify join 1 guards equal `h & g & u` / `h & !g & v` and join 2 chains directly from join 1's successor on `w`."""
    full = evaluator.full_mask
    if mode in ("direct_constructed_engine_merge", "separately_evidenced_same_shape_heap_merge"):
        if [m["name"] for m in evaluator.inputs_meta[:5]] != ["h", "g", "u", "v", "w"]:
            raise MergeDiagnosticRejection("structural_refusal", "shared-input-map-mismatch", "expected leading h, g, u, v, w inputs")
        h_bs = evaluator.lit_bitset(evaluator.inputs_meta[0]["vars"][0])
        g_bs = evaluator.lit_bitset(evaluator.inputs_meta[1]["vars"][0])
        u_bs = evaluator.lit_bitset(evaluator.inputs_meta[2]["vars"][0])
        v_bs = evaluator.lit_bitset(evaluator.inputs_meta[3]["vars"][0])
        w_bs = evaluator.lit_bitset(evaluator.inputs_meta[4]["vars"][0])
        exp_j1_a = h_bs & g_bs & u_bs
        exp_j1_b = h_bs & (full ^ g_bs) & v_bs
        exp_j2_0 = verified_joins[0]["joinedBitset"] & w_bs
        exp_j2_1 = verified_joins[0]["joinedBitset"] & (full ^ w_bs)
        unchanged_slots = (
            ("local_review_i32", "array_ref", "array_length_i32", "array_cell0_review_i32")
            if mode == "direct_constructed_engine_merge"
            else ("local_tag_i32", "shared_box_ref", "selected_box_ref", "selected_box_deref_value_i32")
        )
    else:
        # Compiled `(byte a, byte b)` fixture: `h := a >= -64`, `g := (a & 1) != 0`, `u := b >= 0`, `v := b < 32`, `w := b >= -16`
        h_bs = g_bs = u_bs = v_bs = w_bs = 0
        for idx in range(evaluator.domain_size):
            a_ord = (idx // 256) % 256
            b_ord = idx % 256
            a_val = a_ord - 128
            b_val = b_ord - 128
            bit = 1 << idx
            if a_val >= -64:
                h_bs |= bit
            if (a_val & 1) != 0:
                g_bs |= bit
            if b_val >= 0:
                u_bs |= bit
            if b_val < 32:
                v_bs |= bit
            if b_val >= -16:
                w_bs |= bit
        # In LIFO bytecode `Engine::run` order, `into` (`predecessors[0]`) is `!g` (`h & !g & v`) and `other` is `g` (`h & g & u`):
        exp_j1_a = h_bs & (full ^ g_bs) & v_bs
        exp_j1_b = h_bs & g_bs & u_bs
        # At `bytecode_join_2` (`pc=146`), `into` is `!w` and `other` is `w`:
        exp_j2_0 = verified_joins[0]["joinedBitset"] & (full ^ w_bs)
        exp_j2_1 = verified_joins[0]["joinedBitset"] & w_bs
        unchanged_slots = ("local_review_i32", "array_ref", "array_length_i32", "array_cell0_review_i32")

    j1_v = verified_joins[0]
    if j1_v["armABitset"] != exp_j1_a or j1_v["armBBitset"] != exp_j1_b:
        diff = (j1_v["armABitset"] ^ exp_j1_a) | (j1_v["armBBitset"] ^ exp_j1_b)
        first_idx = evaluator.first_index_in_bitset(diff)
        raise MergeDiagnosticRejection(
            "semantic_mismatch",
            "first-join-guard-formula-mismatch",
            f"{j1_v['joinId']}: predecessor guards do not match expected h∧g∧u and h∧¬g∧v specifications",
            first_differing_input={
                "inputIndex": first_idx,
                "input": evaluator.decode_input_at_index(first_idx),
            },
        )

    j2_v = verified_joins[1]
    if j2_v["armABitset"] != exp_j2_0 or j2_v["armBBitset"] != exp_j2_1:
        diff = (j2_v["armABitset"] ^ exp_j2_0) | (j2_v["armBBitset"] ^ exp_j2_1)
        first_idx = evaluator.first_index_in_bitset(diff)
        raise MergeDiagnosticRejection(
            "semantic_mismatch",
            "second-join-not-chained-from-first-successor",
            f"{j2_v['joinId']}: second join predecessor guards do not partition join 1's mergedSuccessor on w vs ¬w",
            first_differing_input={
                "inputIndex": first_idx,
                "input": evaluator.decode_input_at_index(first_idx),
            },
        )

    j1_succ = cap_joins[0]["mergedSuccessor"]
    for p_snap, p_bs in zip(cap_joins[1]["predecessors"], (j2_v["armABitset"], j2_v["armBBitset"])):
        carry_diff = 0
        for sname in unchanged_slots:
            s1 = j1_succ["slots"][sname]
            s2 = p_snap["slots"][sname]
            if s1["kind"] in ("i32", "i64"):
                for l1, l2 in zip(s1["bits"], s2["bits"]):
                    carry_diff |= p_bs & (evaluator.lit_bitset(int(l1)) ^ evaluator.lit_bitset(int(l2)))
            elif s1["kind"] == "ref":
                m1: dict[Any, int] = {}
                for opt in s1["options"]:
                    m1[opt.get("target")] = m1.get(opt.get("target"), 0) | (p_bs & evaluator.lit_bitset(int(opt["guard"])))
                m2: dict[Any, int] = {}
                for opt in s2["options"]:
                    m2[opt.get("target")] = m2.get(opt.get("target"), 0) | (p_bs & evaluator.lit_bitset(int(opt["guard"])))
                for tgt in set(m1) | set(m2):
                    carry_diff |= m1.get(tgt, 0) ^ m2.get(tgt, 0)
            elif s1["kind"] == "deref_i32":
                for bit_i in range(32):
                    _, bs1 = _deref_i32_bit_bdd_and_bitset(evaluator, j1_succ, ROBDD.TRUE, p_bs, s1, bit_i, "carry1")
                    _, bs2 = _deref_i32_bit_bdd_and_bitset(evaluator, p_snap, ROBDD.TRUE, p_bs, s2, bit_i, "carry2")
                    carry_diff |= bs1 ^ bs2
        if carry_diff != 0:
            first_idx = evaluator.first_index_in_bitset(carry_diff)
            raise MergeDiagnosticRejection(
                "semantic_mismatch",
                "second-join-not-chained-from-first-successor",
                f"{j2_v['joinId']}: carried slot(s) on join 2 predecessor drifted from join 1 mergedSuccessor",
                first_differing_input={
                    "inputIndex": first_idx,
                    "input": evaluator.decode_input_at_index(first_idx),
                    "join1SuccessorTuple": evaluator.decode_path_tuple_at_index(j1_succ, first_idx),
                    "join2PredecessorTuple": evaluator.decode_path_tuple_at_index(p_snap, first_idx),
                },
            )

    for act_h, vh in zip(cap_harmless, verified_harmless):
        vid = act_h["variantId"]
        exp_a, exp_b = (exp_j1_b, exp_j1_a) if vid == "harmless-predecessor-reordering" else (exp_j1_a, exp_j1_b)
        if vh["armABitset"] != exp_a or vh["armBBitset"] != exp_b:
            raise MergeDiagnosticRejection(
                "semantic_mismatch",
                "first-join-guard-formula-mismatch",
                f"{vid}: harmless control predecessor guards do not match expected h∧g∧u / h∧¬g∧v",
            )


def verify_equivalent_joined_states(
    evaluator: GateGraphEvaluator,
    baseline_joined: dict[str, Any],
     baseline_bs: int,
    variant_id: str,
    variant_joined: dict[str, Any],
    variant_bs: int,
) -> None:
    if baseline_bs != variant_bs:
        first_idx = evaluator.first_index_in_bitset(baseline_bs ^ variant_bs)
        raise MergeDiagnosticRejection(
            "semantic_mismatch",
            "harmless-variant-guard-drift",
            f"{variant_id}: reachable guard set drifted from primary join",
            first_differing_input={
                "inputIndex": first_idx,
                "input": evaluator.decode_input_at_index(first_idx),
            },
        )
    b_slots = baseline_joined["slots"]
    v_slots = variant_joined["slots"]
    diff_bs = 0
    for sname, b_sobj in b_slots.items():
        v_sobj = v_slots[sname]
        if b_sobj["kind"] in ("i32", "i64"):
            for lb, lv in zip(b_sobj["bits"], v_sobj["bits"]):
                diff_bs |= baseline_bs & (evaluator.lit_bitset(int(lb)) ^ evaluator.lit_bitset(int(lv)))
    if diff_bs != 0:
        first_idx = evaluator.first_index_in_bitset(diff_bs)
        raise MergeDiagnosticRejection(
            "semantic_mismatch",
            "harmless-variant-tuple-drift",
            f"{variant_id}: joined tuple drifted from primary join",
            first_differing_input={
                "inputIndex": first_idx,
                "input": evaluator.decode_input_at_index(first_idx),
                "primaryTuple": evaluator.decode_path_tuple_at_index(baseline_joined, first_idx),
                "variantTuple": evaluator.decode_path_tuple_at_index(variant_joined, first_idx),
            },
        )


def verify_bytecode_merged_vs_unmerged(
    spec: dict[str, Any],
    capture: dict[str, Any],
    merged_eval: GateGraphEvaluator,
    verified_joins: list[dict[str, Any]],
) -> dict[str, Any]:
    bf_spec = spec.get("bytecodeFixture") or {}
    bf_ev = capture.get("bytecodeFixtureEvidence")
    if not isinstance(bf_ev, dict):
        raise MergeDiagnosticRejection("structural_refusal", "missing-bytecode-evidence", "missing bytecodeFixtureEvidence")
    if not _is_hex(bf_ev.get("compiledClassSha256"), 64) or _parse_int(bf_ev.get("compiledClassBytes"), "classBytes") <= 0:
        raise MergeDiagnosticRejection("structural_refusal", "missing-bytecode-evidence", "missing compiledClassSha256")

    merged_run = bf_ev.get("mergedRun")
    unmerged_run = bf_ev.get("unmergedRun")
    viol_ctrl = bf_ev.get("violationControl")
    if not isinstance(merged_run, dict) or not isinstance(unmerged_run, dict) or not isinstance(viol_ctrl, dict):
        raise MergeDiagnosticRejection("structural_refusal", "missing-bytecode-evidence", "missing mergedRun/unmergedRun/violationControl")

    m_out = merged_run.get("outcome") or {}
    u_out = unmerged_run.get("outcome") or {}
    exp_m = bf_spec.get("expectedMergedCheck") or {}
    exp_u = bf_spec.get("expectedUnmergedCheck") or {}

    if m_out.get("verdict") != exp_m.get("verdict") or _parse_int(m_out.get("merges"), "merged.merges") <= 0:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "merge-did-not-occur",
            f"compiled branch fixture mergedRun must achieve expected verdict with merges > 0, got {m_out!r}",
        )
    if m_out.get("merges") != exp_m.get("merges") or merged_run.get("observedMergesCount") != m_out.get("merges"):
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "merge-count-mismatch",
            f"mergedRun merges={m_out.get('merges')} / observed={merged_run.get('observedMergesCount')} != expected {exp_m.get('merges')}",
        )
    if u_out.get("verdict") != exp_u.get("verdict") or u_out.get("merges") != 0 or unmerged_run.get("observedMergesCount") != 0:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "unmerged-baseline-invalid",
            f"unmergedRun must achieve expected verdict with 0 merges, got {u_out!r}",
        )
    if (
        (viol_ctrl.get("mergedOutcome") or {}).get("verdict") != "Violation"
        or (viol_ctrl.get("unmergedOutcome") or {}).get("verdict") != "Violation"
    ):
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "violation-control-invalid",
            "expected companion violationCheck method to report Verdict::Violation both merged and unmerged",
        )

    _verify_engine_params_binding("mergedRun", capture.get("sharedInputMap"), merged_run.get("verifiedEngineParams"))
    _verify_engine_params_binding("unmergedRun", unmerged_run.get("sharedInputMap"), unmerged_run.get("verifiedEngineParams"))

    # Independently evaluate `unmergedRun` across all 65,536 `(a, b)` pairs and compare at BOTH `join_1_pc` and `join_2_pc`!
    unmerged_eval = GateGraphEvaluator(
        spec["inputs"],
        unmerged_run.get("sharedInputMap"),
        unmerged_run.get("gateGraph"),
    )
    join_pcs = bf_ev.get("joinPcs")
    arrivals = unmerged_run.get("joinArrivals")
    if (
        not isinstance(join_pcs, list)
        or not (2 <= len(join_pcs) <= len(verified_joins))
        or not isinstance(arrivals, list)
    ):
        raise MergeDiagnosticRejection("structural_refusal", "join-pcs-mismatch", "invalid joinPcs or joinArrivals")

    pc_comparisons: list[dict[str, Any]] = []
    for j_idx, (pc, v_join, raw_join) in enumerate(
        zip(join_pcs, verified_joins[: len(join_pcs)], capture["joins"][: len(join_pcs)])
    ):
        pc_int = _parse_int(pc, f"joinPcs[{j_idx}]")
        if raw_join.get("pc") != pc_int:
            raise MergeDiagnosticRejection("structural_refusal", "join-pcs-mismatch", f"join {j_idx} pc mismatch")
        pc_arrivals = [a["pathSnapshot"] for a in arrivals if isinstance(a, dict) and a.get("pc") == pc_int]
        if len(pc_arrivals) < 2:
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "unmerged-arrivals-missing",
                f"expected >= 2 unmerged path arrivals at pc={pc_int}, found {len(pc_arrivals)}",
            )

        # Check unmerged arrivals at `pc_int` are pairwise disjoint and compute their union bitset:
        unmerged_union_bs = 0
        arr_bsets: list[int] = []
        for a_i, snap in enumerate(pc_arrivals):
            _, a_bs = unmerged_eval.conj_bdd_and_bitset(snap["cond"], f"unmerged[pc={pc_int}][{a_i}]")
            if (unmerged_union_bs & a_bs) != 0:
                first_idx = unmerged_eval.first_index_in_bitset(unmerged_union_bs & a_bs)
                raise MergeDiagnosticRejection(
                    "structural_refusal",
                    "unmerged-paths-overlap",
                    f"unmerged paths at pc={pc_int} unexpectedly overlap at {unmerged_eval.decode_input_at_index(first_idx)}",
                )
            unmerged_union_bs |= a_bs
            arr_bsets.append(a_bs)

        merged_bs = v_join["joinedBitset"]
        if merged_bs != unmerged_union_bs:
            first_idx = merged_eval.first_index_in_bitset(merged_bs ^ unmerged_union_bs)
            raise MergeDiagnosticRejection(
                "semantic_mismatch",
                "merged-vs-unmerged-reachability-mismatch",
                f"at pc={pc_int}, mergedRun guard disagrees with union of {len(pc_arrivals)} unmerged paths",
                first_differing_input={
                    "inputIndex": first_idx,
                    "input": merged_eval.decode_input_at_index(first_idx),
                    "mergedGuardHolds": bool((merged_bs >> first_idx) & 1),
                    "unmergedUnionHolds": bool((unmerged_union_bs >> first_idx) & 1),
                },
            )

        # Compare every slot bitset between `mergedRun`'s `mergedSuccessor` and the disjoint union of `unmergedRun` arrivals!
        m_succ = raw_join["mergedSuccessor"]
        diff_bs = 0
        for sname, m_sobj in m_succ["slots"].items():
            skind = m_sobj["kind"]
            if skind in ("i32", "i64"):
                exp_w = m_sobj["width"]
                for bit_i in range(exp_w):
                    m_bit_bs = merged_bs & merged_eval.lit_bitset(int(m_sobj["bits"][bit_i]))
                    u_bit_bs = 0
                    for snap, a_bs in zip(pc_arrivals, arr_bsets):
                        u_bit_bs |= a_bs & unmerged_eval.lit_bitset(int(snap["slots"][sname]["bits"][bit_i]))
                    diff_bs |= m_bit_bs ^ u_bit_bs
            elif skind == "ref":
                m_map: dict[Any, int] = {}
                for opt in m_sobj["options"]:
                    og = int(opt["guard"])
                    tgt = opt.get("target")
                    m_map[tgt] = m_map.get(tgt, 0) | (merged_bs & merged_eval.lit_bitset(og))
                u_map: dict[Any, int] = {}
                for snap, a_bs in zip(pc_arrivals, arr_bsets):
                    for opt in snap["slots"][sname]["options"]:
                        og = int(opt["guard"])
                        tgt = opt.get("target")
                        u_map[tgt] = u_map.get(tgt, 0) | (a_bs & unmerged_eval.lit_bitset(og))
                for tgt in set(m_map) | set(u_map):
                    diff_bs |= m_map.get(tgt, 0) ^ u_map.get(tgt, 0)

        if diff_bs != 0:
            first_idx = merged_eval.first_index_in_bitset(diff_bs)
            u_tup = None
            for snap, a_bs in zip(pc_arrivals, arr_bsets):
                if (a_bs >> first_idx) & 1:
                    u_tup = unmerged_eval.decode_path_tuple_at_index(snap, first_idx)
                    break
            m_tup = merged_eval.decode_path_tuple_at_index(m_succ, first_idx)
            raise MergeDiagnosticRejection(
                "semantic_mismatch",
                "merged-vs-unmerged-tuple-mismatch",
                f"at pc={pc_int}, mergedRun tuple disagrees with unmergedRun path tuple at {merged_eval.decode_input_at_index(first_idx)}",
                first_differing_input={
                    "inputIndex": first_idx,
                    "input": merged_eval.decode_input_at_index(first_idx),
                    "pc": pc_int,
                    "unmergedState": {"guardHolds": True, "tuple": u_tup},
                    "mergedState": {"guardHolds": True, "tuple": m_tup},
                },
            )

        pc_comparisons.append(
            {
                "pc": pc_int,
                "unmergedPathsCompared": len(pc_arrivals),
                "reachableInputsMatched": merged_bs.bit_count(),
                "all65536InputsMatched": True,
            }
        )

    exp_part = bf_spec.get("expectedDomainPartitionAtJoin1")
    if isinstance(exp_part, dict):
        j1 = verified_joins[0]
        if (
            j1["domainSize"] != exp_part.get("totalInputs")
            or j1["armACount"] != exp_part.get("armACount")
            or j1["armBCount"] != exp_part.get("armBCount")
            or j1["neitherCount"] != exp_part.get("neitherEarlyReturnCount")
        ):
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "domain-partition-count-mismatch",
                f"bytecode join_1 partition {j1} != expected {exp_part}",
            )

    return {
        "compiledClassSha256": bf_ev["compiledClassSha256"],
        "mergedPaths": m_out["paths"],
        "mergedMerges": m_out["merges"],
        "unmergedPaths": u_out["paths"],
        "unmergedMerges": u_out["merges"],
        "joinPointComparisons": pc_comparisons,
    }


def verify_merge_capture(
    spec: dict[str, Any],
    capture: dict[str, Any],
    *,
    repo_root: Path,
    verify_workspace_pins: bool = True,
    spec_file_sha256: str | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()

    if not isinstance(spec, dict) or spec.get("schema") != SPEC_SCHEMA:
        raise MergeDiagnosticRejection("structural_refusal", "spec-schema", f"expected {SPEC_SCHEMA!r}")
    if not isinstance(capture, dict) or capture.get("schema") != CAPTURE_SCHEMA:
        raise MergeDiagnosticRejection("structural_refusal", "capture-schema", f"expected {CAPTURE_SCHEMA!r}")

    mode = capture.get("evidenceMode")
    if mode not in ALLOWED_EVIDENCE_MODES or mode != spec.get("evidenceMode"):
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "evidence-mode-mismatch",
            f"evidenceMode {mode!r} invalid or disagrees with spec {spec.get('evidenceMode')!r}",
        )

    pin_info = verify_provenance_and_pins(
        capture,
        repo_root=repo_root,
        verify_workspace_pins=verify_workspace_pins,
    )
    verify_mode_scope(capture)

    spec_bind = capture.get("spec")
    if (
        not isinstance(spec_bind, dict)
        or spec_bind.get("specId") != spec.get("specId")
        or spec_bind.get("definition") != spec
        or spec_bind.get("specCanonicalSha256") != sha256_bytes(canonical_json_bytes(spec))
        or (spec_file_sha256 is not None and spec_bind.get("specFileSha256") != spec_file_sha256)
    ):
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "spec-binding-mismatch",
            "recorded spec binding disagrees with external spec",
        )

    # Keep direct constructed states and compiled bytecode runs strictly distinct!
    if mode == "compiled_bytecode_branch_fixture_merged_vs_unmerged":
        if "bytecodeFixtureEvidence" not in capture:
            raise MergeDiagnosticRejection("structural_refusal", "missing-bytecode-evidence", "missing bytecodeFixtureEvidence")
    elif "bytecodeFixtureEvidence" in capture:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "mixed-evidence-modes-forbidden",
            "direct constructed / heap capture must remain distinct from compiled bytecode fixture evidence",
        )

    expected_req_slots = MODE_REQUIRED_SLOTS[mode]
    if spec.get("requiredSlots") != expected_req_slots:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "required-slot-schema-mismatch",
            f"spec.requiredSlots {spec.get('requiredSlots')!r} disagrees with mandatory slots for mode {mode!r}",
        )

    evaluator = GateGraphEvaluator(
        spec["inputs"],
        capture.get("sharedInputMap"),
        capture.get("gateGraph"),
    )

    ext_joins = spec.get("joins")
    cap_joins = capture.get("joins")
    if not isinstance(ext_joins, list) or not isinstance(cap_joins, list) or len(ext_joins) != len(cap_joins) or len(cap_joins) < 2:
        raise MergeDiagnosticRejection(
            "structural_refusal",
            "join-count-mismatch",
            f"expected {len(ext_joins) if isinstance(ext_joins, list) else '>=2'} join stages (including second join), got {len(cap_joins) if isinstance(cap_joins, list) else None}",
        )

    highlight_spec = spec.get("reviewerHighlightValuation")
    verified_joins: list[dict[str, Any]] = []
    for exp_j, act_j in zip(ext_joins, cap_joins):
        if not isinstance(act_j, dict) or act_j.get("joinId") != exp_j.get("joinId"):
            raise MergeDiagnosticRejection("structural_refusal", "join-id-mismatch", f"expected joinId {exp_j.get('joinId')!r}")
        vj = verify_single_join(evaluator, act_j, required_slots=expected_req_slots, highlight_spec=highlight_spec)
        if len(act_j.get("decidedFactsDropped") or []) != exp_j.get("expectedOmittedDecidedCount", 0):
            raise MergeDiagnosticRejection(
                "structural_refusal",
                "omitted-decided-count-mismatch",
                f"{act_j['joinId']}: omitted decided count {len(act_j.get('decidedFactsDropped') or [])} != expected {exp_j.get('expectedOmittedDecidedCount')}",
            )
        verified_joins.append(vj)

    if isinstance(highlight_spec, dict):
        j1_obs = verified_joins[0]["reviewerHighlightObservation"]
        if (
            not isinstance(j1_obs, dict)
            or j1_obs["reachedArm"] != highlight_spec.get("expectedReachedArmAtJoin1")
            or [
                j1_obs["joinedTuple"]["local_review_i32"],
                j1_obs["joinedTuple"]["array_cell0_review_i32"],
            ]
            != highlight_spec.get("expectedReviewPairAtJoin1")
            or verified_joins[0]["core4BitCounts"] != highlight_spec.get("expectedCore4BitCounts")
        ):
            raise MergeDiagnosticRejection(
                "semantic_mismatch",
                "reviewer-highlight-mismatch",
                f"reviewer highlight observation {j1_obs} / {verified_joins[0]['core4BitCounts']} != expected {highlight_spec}",
            )

    # Verify harmless control runs (if declared in spec):
    ext_harmless = spec.get("harmlessVariants") or []
    cap_harmless = capture.get("harmlessControlRuns") or []
    if len(ext_harmless) != len(cap_harmless):
        raise MergeDiagnosticRejection("structural_refusal", "harmless-controls-count-mismatch", "harmlessControlRuns count mismatch")

    harmless_verdicts: list[dict[str, Any]] = []
    verified_harmless_raw: list[dict[str, Any]] = []
    for exp_h, act_h in zip(ext_harmless, cap_harmless):
        if not isinstance(act_h, dict) or act_h.get("variantId") != exp_h.get("variantId"):
            raise MergeDiagnosticRejection("structural_refusal", "harmless-variant-id-mismatch", "variantId mismatch")
        vh = verify_single_join(evaluator, act_h, required_slots=expected_req_slots, highlight_spec=highlight_spec)
        verified_harmless_raw.append(vh)
        verify_equivalent_joined_states(
            evaluator,
            cap_joins[0]["mergedSuccessor"],
            verified_joins[0]["joinedBitset"],
            act_h["variantId"],
            act_h["mergedSuccessor"],
            vh["joinedBitset"],
        )
        harmless_verdicts.append(
            {
                "variantId": act_h["variantId"],
                "equivalentToPrimaryJoinAllInputs": True,
                "domainSize": vh["domainSize"],
            }
        )

    verify_stage_guards_and_join_chaining(
        mode,
        evaluator,
        cap_joins,
        verified_joins,
        cap_harmless,
        verified_harmless_raw,
    )

    bytecode_summary: dict[str, Any] | None = None
    if mode == "compiled_bytecode_branch_fixture_merged_vs_unmerged":
        bytecode_summary = verify_bytecode_merged_vs_unmerged(spec, capture, evaluator, verified_joins)

    # Strip internal bitsets before returning JSON report:
    public_joins = [
        {k: v for k, v in vj.items() if k not in ("joinedBitset", "armABitset", "armBBitset")}
        for vj in verified_joins
    ]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return {
        "status": "accepted",
        "captureId": capture.get("captureId"),
        "specId": spec.get("specId"),
        "evidenceMode": mode,
        "workspacePinsVerified": pin_info["workspacePinsVerified"],
        "domainSize": evaluator.domain_size,
        "bddTotalNodes": len(evaluator.bdd.nodes),
        "joinsVerified": public_joins,
        "harmlessControlsVerified": harmless_verdicts,
        "bytecodeMergedVsUnmerged": bytecode_summary,
        "verifyWallMs": elapsed_ms,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path, help="External merge spec JSON (`merge-states-spec/v1`).")
    parser.add_argument("--capture", required=True, type=Path, help="Capture JSON (`merge-states-capture/v1`).")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Repository or isolated fixture root for pin resolution.",
    )
    parser.add_argument(
        "--skip-workspace-pins",
        action="store_true",
        help="Replay saved capture offline without checking live workspace source tree.",
    )
    args = parser.parse_args(argv)

    try:
        spec_bytes = args.spec.read_bytes()
        spec = json.loads(spec_bytes.decode("utf-8"))
        capture = json.loads(args.capture.read_text(encoding="utf-8"))
        verdict = verify_merge_capture(
            spec,
            capture,
            repo_root=args.repo_root.resolve(),
            verify_workspace_pins=not args.skip_workspace_pins,
            spec_file_sha256=sha256_bytes(spec_bytes),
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
    except MergeDiagnosticRejection as exc:
        print(
            json.dumps(
                {
                    "status": "rejected",
                    "kind": exc.kind,
                    "check": exc.check,
                    "reason": exc.reason,
                    "firstDifferingInput": exc.first_differing_input,
                    "reviewerHighlightObservation": exc.reviewer_highlight_observation,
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
