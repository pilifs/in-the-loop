#!/usr/bin/env python3
"""Independent zero-subprocess offline verifier for Q207 (`java/decoder-slices`).

Trusted base: Python 3 standard library only (`argparse`, `gzip`, `hashlib`, `json`, `os`,
`pathlib`, `re`, `stat`, `sys`, `time`, `tomllib`). Imports zero `subprocess` routines, invokes
no external solver or JVM, and never infers missing source, crate, or JDK identities.

Verifies:
  1. Source, 230-file crate manifest, `Cargo.lock` (`cadical`), `Cargo.toml` (`profile.test-fast`),
     deterministic disposable patch digests, and pinned physical OpenJDK + `DecoderSliceOracle.class`
     `Class.getResourceAsStream` identity (never turning a missing or unpinned JVM into a pass).
  2. Exact 1-to-1 domain coverage and multiplicity (`bytearray(393216)` per charset) across all
     `65,536` ordered 2-byte buffers and all `6` legal `(offset, length)` pairs `[(0,0), (0,1),
     (0,2), (1,0), (1,1), (2,0)]` in lexicographic `(buffer, offset, length)` order (`393,216` per
     charset, `1,179,648` overall), rejecting any duplicate-replacing-missing or partial inventory.
  3. Exact agreement of decoded Java `String.length()` and every active UTF-16 code unit in order
     between `jvmcontract`'s emitted symbolic `Engine::decode_bytes` Boolean gate DAG and the
     batched physical-JVM reference across `StandardCharsets.UTF_8`, `US_ASCII`, and `ISO_8859_1`,
     explicitly excluding inactive backing storage (`cells[k]` for `k >= length`).
  4. Symbolic slice selection (`Blaster::shift_cells`) and symbolic cursor conditional writes
     (`decode::write`), `validSliceCond` / `sioobeCond` boundary guards, and exhaustive
     outside-slice byte non-interference across all 3 charsets.
  5. Separate targeted 4-byte symbolic controls (malformed continuations, truncated sequences,
     complete supplementary characters, and surrogate encodings) and the `StandardCharsets.UTF_16`
     engine-boundary refusal, kept strictly separate from the `1,179,648` 2-byte count.
"""

from __future__ import annotations

import argparse
import gzip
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

SPEC_SCHEMA = "decoder-slices-spec/v1"
CAPTURE_2BYTE_SCHEMA = "decoder-slices-2byte-capture/v1"
CAPTURE_4BYTE_SCHEMA = "decoder-slices-4byte-capture/v1"
CAPTURE_FAULT_SCHEMA = "decoder-slices-fault-capture/v1"

EXPECTED_PRODUCER_REL = "verification/experiments/decoder-slices/capture_decoder_slices.py"
EXPECTED_Q179_VERIFIER_REL = "verification/experiments/deferred-queries/verify_deferred.py"
EXPECTED_Q179_LANDED_COMMIT = "a04e8f0210458910c18e57bddc6a3bb25ca85389"
EXPECTED_Q118_README_REL = "verification/experiments/lean-trial-jvm/README.md"

REQUIRED_CORE_PINS = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/decode.rs",
    "lib/src/bmc/bytes.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/strings.rs",
    "lib/src/bmc/throwables.rs",
    "lib/src/interp/natives.rs",
    "verification/experiments/decoder-slices/DecoderSliceOracle.java",
)

EXPECTED_CHARSETS = ("UTF_8", "US_ASCII", "ISO_8859_1")
EXPECTED_LEGAL_2BYTE_SLICES: tuple[tuple[int, int], ...] = (
    (0, 0),
    (0, 1),
    (0, 2),
    (1, 0),
    (1, 1),
    (2, 0),
)

_DIRECT_INCLUDE_RE = re.compile(r'include_(?:bytes|str)!\(\s*"([^"]+)"\s*\)')
_MODEL_MACRO_RE = re.compile(
    r'\bmodel!\(\s*(?:(?:jbmc|checker)\s+)?"[^"]+"\s*,\s*"[^"]+"\s*,\s*"([^"]+)"'
)

# Precomputed 256-entry lookup table dilating 8 bits of a byte into 8 little-endian bytes (`0x00`/`0x01`):
_EXPAND_8_TO_64_LE: tuple[bytes, ...] = tuple(
    sum(((byte_val >> bit_k) & 1) << (8 * bit_k) for bit_k in range(8)).to_bytes(8, "little")
    for byte_val in range(256)
)

# Precomputed 65,536-bit input masks for `(b0, b1)` ordered lexicographically (`buf_idx = (b0 << 8) | b1`):
_FULL_65536_MASK: int = (1 << 65536) - 1
_JVM_RECORD_STRIDE_BYTES: int = 8
_JVM_CHARSET_BYTES: int = 393216 * _JVM_RECORD_STRIDE_BYTES
_EXPECTED_B0_COL_393216: bytes = b"".join(bytes([b0]) * (256 * 6) for b0 in range(256))
_EXPECTED_B1_COL_393216: bytes = (b"".join(bytes([b1]) * 6 for b1 in range(256))) * 256
_EXPECTED_CS_SLICE_COLS: tuple[bytes, ...] = tuple(
    bytes([((ci << 4) | s) for s in range(6)]) * 65536 for ci in range(3)
)

REQUIRED_JDK_RUNTIME_PINS = (
    "javaExecutable",
    "javacExecutable",
    "libModulesImage",
    "libjvmSo",
    "releaseFile",
)


def _build_two_byte_input_bitsets() -> tuple[tuple[int, ...], tuple[int, ...]]:
    b0_planes: list[int] = []
    for k in range(8):
        # Bit `k` of `b0` is constant across each 256-element `b1` block:
        block_ones = (1 << 256) - 1
        mask = 0
        for b0_val in range(256):
            if (b0_val >> k) & 1:
                mask |= block_ones << (b0_val * 256)
        b0_planes.append(mask)

    b1_planes: list[int] = []
    for k in range(8):
        period = 0
        for b1_val in range(256):
            if (b1_val >> k) & 1:
                period |= 1 << b1_val
        full = period
        shift = 256
        while shift < 65536:
            full |= full << shift
            shift <<= 1
        b1_planes.append(full)
    return tuple(b0_planes), tuple(b1_planes)


_B0_BITSETS_65536, _B1_BITSETS_65536 = _build_two_byte_input_bitsets()


class DecoderSliceRejection(Exception):
    """Structured diagnostic failure carrying concrete first-mismatch buffer/slice/unit when semantic."""

    def __init__(
        self,
        kind: str,
        check: str,
        reason: str,
        *,
        first_mismatch: dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(reason)
        self.kind = kind
        self.check = check
        self.reason = reason
        self.first_mismatch = first_mismatch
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
        raise DecoderSliceRejection("structural_refusal", "schema-parse", f"{field} must be int, got {val!r}")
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
                i = i + 3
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
        raise DecoderSliceRejection("provenance_or_pin_refusal", "dependency-pin-mismatch", "missing Cargo.toml/Cargo.lock")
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
        raise DecoderSliceRejection("provenance_or_pin_refusal", "dependency-pin-mismatch", f"missing Rust mod {mod_name}")

    def walk(file_rel: str) -> None:
        if file_rel in seen_rs:
            return
        full_p = repo_root / file_rel
        if not full_p.is_file():
            raise DecoderSliceRejection("provenance_or_pin_refusal", "dependency-pin-mismatch", f"missing {file_rel}")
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
                raise DecoderSliceRejection("provenance_or_pin_refusal", "dependency-pin-mismatch", f"missing asset {emb_rel}")
            embedded.add(emb_rel)
        if Path(rs_rel).name == "models.rs":
            for cls_rel in _MODEL_MACRO_RE.findall(no_comments):
                emb_rel = f"lib/models/classes/{cls_rel}"
                if not (repo_root / emb_rel).is_file():
                    raise DecoderSliceRejection("provenance_or_pin_refusal", "dependency-pin-mismatch", f"missing {emb_rel}")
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


def _bitplanes_to_bytes_65536(planes_8: list[int]) -> bytes:
    """Convert 8 65,536-bit bit-planes `planes_8[0..7]` into a 65,536-byte `bytes` array."""
    combined = 0
    for bit_k, pk in enumerate(planes_8):
        if pk:
            dilated = int.from_bytes(
                b"".join(_EXPAND_8_TO_64_LE[x] for x in pk.to_bytes(8192, "little")),
                "little",
            )
            combined |= dilated << bit_k
    return combined.to_bytes(65536, "little")


class SymbolicDecodeGraph:
    """Parses and evaluates a captured `Engine::decode_bytes` Boolean gate DAG."""

    def __init__(self, sym_cap: dict[str, Any], *, expected_param_names: tuple[str, ...]) -> None:
        input_map = sym_cap.get("inputMap")
        verified_params = sym_cap.get("verifiedEngineParams")
        gate_graph = sym_cap.get("gateGraph")
        if (
            not isinstance(input_map, list)
            or len(input_map) != len(expected_param_names)
            or not isinstance(verified_params, list)
            or len(verified_params) != len(expected_param_names)
        ):
            raise DecoderSliceRejection("structural_refusal", "input-map-mismatch", "invalid inputMap / verifiedEngineParams")
        if not isinstance(gate_graph, dict) or gate_graph.get("trueLit") != 1:
            raise DecoderSliceRejection("structural_refusal", "gate-graph-schema", "invalid gateGraph")

        self.max_var = _parse_int(gate_graph.get("maxVar"), "maxVar")
        self.param_vars: dict[str, list[int]] = {}
        seen_vars: set[int] = set()

        for idx, (exp_name, in_rec, vp_rec) in enumerate(zip(expected_param_names, input_map, verified_params)):
            exp_bits = 8 if exp_name.startswith("b") else 32
            exp_jtype = "Byte" if exp_bits == 8 else "Int"
            vars_raw = in_rec.get("vars") if isinstance(in_rec, dict) else None
            if (
                not isinstance(in_rec, dict)
                or in_rec.get("name") != exp_name
                or in_rec.get("bits") != exp_bits
                or not isinstance(vars_raw, list)
                or len(vars_raw) != exp_bits
                or not isinstance(vp_rec, dict)
                or vp_rec.get("slot") != idx
                or vp_rec.get("name") != exp_name
                or vp_rec.get("javaType") != exp_jtype
                or vp_rec.get("allBitsAreDefInput") is not True
                or vp_rec.get("rawVars") != vars_raw
            ):
                raise DecoderSliceRejection(
                    "structural_refusal",
                    "input-map-mismatch",
                    f"parameter {exp_name!r} construction binding mismatch",
                )
            pvars: list[int] = []
            for raw_v in vars_raw:
                v = _parse_int(raw_v, f"inputMap.{exp_name}")
                if v < 2 or v > self.max_var or v in seen_vars:
                    raise DecoderSliceRejection("structural_refusal", "input-map-mismatch", f"invalid/colliding input var {v}")
                seen_vars.add(v)
                pvars.append(v)
            self.param_vars[exp_name] = pvars
        self.input_var_set = seen_vars

        raw_gates = gate_graph.get("gates")
        if not isinstance(raw_gates, list):
            raise DecoderSliceRejection("structural_refusal", "gate-graph-schema", "gates must be list")

        # Keep gates in topological list order for tight evaluation loops:
        self.gates_ordered: list[tuple[int, int, int, int, int]] = []
        defined_vars = set(seen_vars) | {1}
        for g in raw_gates:
            if not isinstance(g, list) or len(g) not in (4, 5):
                raise DecoderSliceRejection("structural_refusal", "gate-graph-schema", f"bad gate {g!r}")
            gv = _parse_int(g[0], "gate.id")
            op = str(g[1])
            if gv < 2 or gv > self.max_var or gv in defined_vars:
                raise DecoderSliceRejection("structural_refusal", "gate-graph-schema", f"invalid gate id {gv}")
            if op == "and" and len(g) == 4:
                a, b = _parse_int(g[2], "a"), _parse_int(g[3], "b")
                if abs(a) not in defined_vars or abs(b) not in defined_vars or abs(a) >= gv or abs(b) >= gv:
                    raise DecoderSliceRejection("structural_refusal", "gate-graph-schema", f"bad and gate {gv}")
                self.gates_ordered.append((gv, 0, a, b, 0))
            elif op == "xor" and len(g) == 4:
                a, b = _parse_int(g[2], "a"), _parse_int(g[3], "b")
                if abs(a) not in defined_vars or abs(b) not in defined_vars or abs(a) >= gv or abs(b) >= gv:
                    raise DecoderSliceRejection("structural_refusal", "gate-graph-schema", f"bad xor gate {gv}")
                self.gates_ordered.append((gv, 1, a, b, 0))
            elif op == "ite" and len(g) == 5:
                c, a, b = _parse_int(g[2], "c"), _parse_int(g[3], "a"), _parse_int(g[4], "b")
                if (
                    abs(c) not in defined_vars
                    or abs(a) not in defined_vars
                    or abs(b) not in defined_vars
                    or abs(c) >= gv
                    or abs(a) >= gv
                    or abs(b) >= gv
                ):
                    raise DecoderSliceRejection("structural_refusal", "gate-graph-schema", f"bad ite gate {gv}")
                self.gates_ordered.append((gv, 2, c, a, b))
            else:
                raise DecoderSliceRejection("structural_refusal", "gate-graph-schema", f"unsupported gate {g!r}")
            defined_vars.add(gv)
        self.defined_vars = defined_vars

        self.valid_cond = [_parse_int(l, "validCond") for l in (sym_cap.get("validSliceCond") or [])]
        self.sioobe_cond = [_parse_int(l, "sioobeCond") for l in (sym_cap.get("sioobeCond") or [])]
        dec_str = sym_cap.get("decodedString") or {}
        self.length_bits = [_parse_int(l, "lengthBits") for l in (dec_str.get("lengthBits") or [])]
        self.char_cells_bits = [
            [_parse_int(l, "charCell") for l in cell] for cell in (dec_str.get("charCellsBits") or [])
        ]
        exp_backing = len(expected_param_names) - 2
        if (
            len(self.length_bits) != 32
            or len(self.char_cells_bits) != exp_backing
            or any(len(c) != 16 for c in self.char_cells_bits)
            or not self.valid_cond
            or not self.sioobe_cond
        ):
            raise DecoderSliceRejection("structural_refusal", "decoded-string-schema", "malformed decodedString bits")
        for l in [*self.valid_cond, *self.sioobe_cond, *self.length_bits, *(l2 for c in self.char_cells_bits for l2 in c)]:
            if abs(l) not in self.defined_vars:
                raise DecoderSliceRejection("structural_refusal", "undefined-literal", f"undefined literal {l}")

    def eval_2byte_slice_all_65536(self, off: int, len_val: int) -> dict[str, Any]:
        """Evaluate all 65,536 ordered `(b0, b1)` buffers simultaneously for a fixed `(off, len)`."""
        vals: list[int] = [0] * (self.max_var + 1)
        full = _FULL_65536_MASK
        vals[1] = full

        for bit_k, gv in enumerate(self.param_vars["b0"]):
            vals[gv] = _B0_BITSETS_65536[bit_k]
        for bit_k, gv in enumerate(self.param_vars["b1"]):
            vals[gv] = _B1_BITSETS_65536[bit_k]

        off_u32 = off & 0xFFFFFFFF
        for bit_k, gv in enumerate(self.param_vars["off"]):
            vals[gv] = full if ((off_u32 >> bit_k) & 1) else 0
        len_u32 = len_val & 0xFFFFFFFF
        for bit_k, gv in enumerate(self.param_vars["len"]):
            vals[gv] = full if ((len_u32 >> bit_k) & 1) else 0

        for gv, op, a, b, c in self.gates_ordered:
            va = vals[a] if a > 0 else (full ^ vals[-a])
            vb = vals[b] if b > 0 else (full ^ vals[-b])
            if op == 0:
                vals[gv] = va & vb
            elif op == 1:
                vals[gv] = va ^ vb
            else:
                vc = vals[c] if c > 0 else (full ^ vals[-c])
                # Note: for op==2 (`ite`), tuple is `(gv, 2, cond_lit, then_lit, else_lit)` -> `(a, b, c)`!
                vals[gv] = (va & vb) | ((full ^ va) & vc)

        def lit_bs(lit: int) -> int:
            return vals[lit] if lit > 0 else (full ^ vals[-lit])

        valid_bs = full
        for l in self.valid_cond:
            valid_bs &= lit_bs(l)
        sioobe_bs = full
        for l in self.sioobe_cond:
            sioobe_bs &= lit_bs(l)

        len_planes = [lit_bs(l) for l in self.length_bits]
        raw_c0_planes = [lit_bs(l) for l in self.char_cells_bits[0]]
        raw_c1_planes = [lit_bs(l) for l in self.char_cells_bits[1]]

        return {
            "validGuardBs": valid_bs,
            "sioobeGuardBs": sioobe_bs,
            "lenPlanes": len_planes,
            "rawCell0Planes": raw_c0_planes,
            "rawCell1Planes": raw_c1_planes,
        }

    def eval_single_point(self, assignment: dict[str, int]) -> dict[str, Any]:
        """Evaluate one concrete parameter assignment (`1`-bit mask `0`/`1`)."""
        vals: list[int] = [0] * (self.max_var + 1)
        vals[1] = 1
        for pname, pvars in self.param_vars.items():
            uval = int(assignment[pname]) & ((1 << len(pvars)) - 1)
            for bit_k, gv in enumerate(pvars):
                vals[gv] = (uval >> bit_k) & 1

        for gv, op, a, b, c in self.gates_ordered:
            va = vals[a] if a > 0 else (1 ^ vals[-a])
            vb = vals[b] if b > 0 else (1 ^ vals[-b])
            if op == 0:
                vals[gv] = va & vb
            elif op == 1:
                vals[gv] = va ^ vb
            else:
                vc = vals[c] if c > 0 else (1 ^ vals[-c])
                vals[gv] = vb if va else vc

        def lit_b(lit: int) -> int:
            return vals[lit] if lit > 0 else (1 ^ vals[-lit])

        valid_ok = all(lit_b(l) == 1 for l in self.valid_cond)
        sioobe_ok = all(lit_b(l) == 1 for l in self.sioobe_cond)
        raw_len_u32 = sum(lit_b(l) << i for i, l in enumerate(self.length_bits))
        slen = raw_len_u32 - (1 << 32) if (raw_len_u32 & (1 << 31)) else raw_len_u32
        raw_cells = [
            sum(lit_b(l) << i for i, l in enumerate(cell_lits))
            for cell_lits in self.char_cells_bits
        ]
        active_units = raw_cells[: max(0, slen)] if valid_ok else []
        return {
            "validSlice": valid_ok,
            "sioobe": sioobe_ok,
            "length": slen,
            "activeUnits": active_units,
            "rawBackingCells": raw_cells,
        }


def verify_provenance_and_pins(
    capture: dict[str, Any],
    *,
    repo_root: Path,
    verify_workspace_pins: bool,
) -> dict[str, Any]:
    prov = capture.get("provenance")
    if not isinstance(prov, dict) or not _is_hex(prov.get("workspaceBaseRevision"), 40):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "missing-required-identity", "missing workspaceBaseRevision")

    core_pins = prov.get("coreSourcePins")
    if not isinstance(core_pins, dict):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "missing-required-identity", "missing coreSourcePins")
    for req_rel in REQUIRED_CORE_PINS:
        entry = core_pins.get(req_rel)
        if not isinstance(entry, dict) or not _is_hex(entry.get("sha256"), 64) or not _is_hex(entry.get("gitSha1"), 40):
            raise DecoderSliceRejection(
                "provenance_or_pin_refusal",
                "missing-required-identity",
                f"missing required pin for {req_rel}",
            )

    crate_unit = prov.get("crateCompilationUnit")
    if (
        not isinstance(crate_unit, dict)
        or not isinstance(crate_unit.get("totalFileCount"), int)
        or crate_unit["totalFileCount"] < 150
        or not _is_hex(crate_unit.get("manifestSha256"), 64)
    ):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "missing-required-identity", "missing crateCompilationUnit")

    # Never turn a missing or unverified physical JVM into a passing domain!
    jvm_pin = prov.get("pinnedPhysicalJvm")
    rt_pins = (jvm_pin or {}).get("runtimeArtifactPins") if isinstance(jvm_pin, dict) else None
    if (
        not isinstance(jvm_pin, dict)
        or not _nonempty_str(jvm_pin.get("javaVersion"))
        or not _nonempty_str(jvm_pin.get("javaRuntimeVersion"))
        or not _nonempty_str(jvm_pin.get("javaVmName"))
        or not _nonempty_str(jvm_pin.get("javaHome"))
        or not _nonempty_str(jvm_pin.get("javacVersion")).startswith("javac ")
        or not _is_hex(jvm_pin.get("oracleClassSha256"), 64)
        or jvm_pin.get("verifiedViaGetResourceAsStream") is not True
        or not isinstance(rt_pins, dict)
        or any(
            not isinstance(rt_pins.get(rk), dict)
            or not _is_hex(rt_pins[rk].get("sha256"), 64)
            or not isinstance(rt_pins[rk].get("bytes"), int)
            or rt_pins[rk]["bytes"] <= 0
            or not _nonempty_str(rt_pins[rk].get("relativeToJavaHome"))
            for rk in REQUIRED_JDK_RUNTIME_PINS
        )
    ):
        raise DecoderSliceRejection(
            "provenance_or_pin_refusal",
            "missing-or-unverified-jvm-oracle",
            "missing or unverified pinnedPhysicalJvm / runtimeArtifactPins identity (never substituted or skipped)",
        )

    tools = prov.get("toolIdentities")
    if (
        not isinstance(tools, dict)
        or not _nonempty_str(tools.get("rustcVersion")).startswith("rustc ")
        or not _nonempty_str(tools.get("cargoVersion")).startswith("cargo ")
        or not _nonempty_str(tools.get("pythonVersion")).startswith("Python ")
        or not isinstance(tools.get("cargoProfile"), dict)
    ):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "missing-required-identity", "missing toolIdentities")

    linked_solver = prov.get("linkedSolver")
    c_lock = (linked_solver or {}).get("cargoLock") if isinstance(linked_solver, dict) else None
    if (
        not isinstance(linked_solver, dict)
        or not isinstance(c_lock, dict)
        or c_lock.get("name") != "cadical"
        or not _is_hex(c_lock.get("checksum"), 64)
        or not _nonempty_str(linked_solver.get("runtimeSignature"))
    ):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "missing-required-identity", "missing linkedSolver")

    # Cross-check Cargo.lock (`cadical`) and Cargo.toml (`profile.test-fast`) against pinned files in `repo_root`:
    cargo_lock_path = repo_root / "lib/Cargo.lock"
    cargo_toml_path = repo_root / "lib/Cargo.toml"
    if not cargo_lock_path.is_file() or not cargo_toml_path.is_file():
        raise DecoderSliceRejection(
            "provenance_or_pin_refusal",
            "missing-required-identity",
            f"missing lib/Cargo.lock or lib/Cargo.toml under {repo_root}",
        )
    parsed_lock = tomllib.loads(cargo_lock_path.read_text(encoding="utf-8"))
    cadical_pkgs = [p for p in parsed_lock.get("package", []) if p.get("name") == "cadical"]
    if len(cadical_pkgs) != 1:
        raise DecoderSliceRejection("provenance_or_pin_refusal", "linked-solver-lock-mismatch", "missing cadical in Cargo.lock")
    expected_cadical_lock = {
        "name": cadical_pkgs[0]["name"],
        "version": cadical_pkgs[0]["version"],
        "source": cadical_pkgs[0].get("source"),
        "checksum": cadical_pkgs[0].get("checksum"),
        "dependencies": list(cadical_pkgs[0].get("dependencies", [])),
    }
    if c_lock != expected_cadical_lock:
        raise DecoderSliceRejection(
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
        raise DecoderSliceRejection(
            "provenance_or_pin_refusal",
            "cargo-profile-mismatch",
            "toolIdentities.cargoProfile disagrees with pinned lib/Cargo.toml",
        )

    cap_changes = prov.get("captureChanges")
    parity = (cap_changes or {}).get("uninstrumentedBaselineParity") if isinstance(cap_changes, dict) else None
    if (
        not isinstance(cap_changes, dict)
        or cap_changes.get("producerScriptPath") != EXPECTED_PRODUCER_REL
        or not _is_hex(cap_changes.get("producerScriptSha256"), 64)
        or not isinstance(parity, dict)
        or parity.get("verified") is not True
        or parity.get("zeroGateOrOutputDrift") is not True
    ):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "uninstrumented-parity-missing", "missing baseline parity")

    prod_script = repo_root / EXPECTED_PRODUCER_REL
    if verify_workspace_pins or prod_script.is_file():
        if not prod_script.is_file() or sha256_file(prod_script) != cap_changes["producerScriptSha256"]:
            raise DecoderSliceRejection("provenance_or_pin_refusal", "producer-script-pin-mismatch", "capture_decoder_slices.py drifted")

    q179_ref = (prov.get("referencePrecedents") or {}).get("q179DeferredQueriesVerifier")
    if (
        not isinstance(q179_ref, dict)
        or q179_ref.get("landedCommit") != EXPECTED_Q179_LANDED_COMMIT
        or q179_ref.get("path") != EXPECTED_Q179_VERIFIER_REL
        or not (repo_root / EXPECTED_Q179_VERIFIER_REL).is_file()
        or sha256_file(repo_root / EXPECTED_Q179_VERIFIER_REL) != q179_ref.get("sha256")
    ):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "reference-pin-mismatch", "Q179 verify_deferred.py pin mismatch")

    workspace_checked = False
    if verify_workspace_pins:
        changed: list[str] = []
        for rel, pin_obj in core_pins.items():
            fp = repo_root / rel
            if not fp.is_file():
                changed.append(f"{rel} (missing)")
            else:
                act_sha = sha256_file(fp)
                act_git = git_object_sha1_pure(repo_root, rel)
                if act_sha != pin_obj["sha256"] or act_git != pin_obj["gitSha1"]:
                    changed.append(f"{rel} ({pin_obj['sha256'][:12]} != {act_sha[:12]})")
        live_crate = recompute_crate_manifest_pure(repo_root)
        if (
            live_crate["manifestSha256"] != crate_unit["manifestSha256"]
            or live_crate["totalFileCount"] != crate_unit["totalFileCount"]
        ):
            changed.append("crateCompilationUnit")
        if changed:
            raise DecoderSliceRejection(
                "provenance_or_pin_refusal",
                "reopened-by-dependency-change",
                f"saved decoder-slices capture reopened by dependency edit(s): {changed}",
                details={"changedDependencies": changed},
            )
        workspace_checked = True

    return {"workspacePinsVerified": workspace_checked}


def load_and_verify_jvm_2byte_table(capture_2byte: dict[str, Any], *, repo_root: Path) -> bytes:
    ref_meta = capture_2byte.get("jvmReferenceTable")
    if not isinstance(ref_meta, dict):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "missing-or-unverified-jvm-oracle", "missing jvmReferenceTable")
    gz_rel = _nonempty_str(ref_meta.get("gzipPath"))
    if not gz_rel:
        raise DecoderSliceRejection("provenance_or_pin_refusal", "missing-or-unverified-jvm-oracle", "missing gzipPath")
    gz_path = Path(gz_rel) if Path(gz_rel).is_absolute() else (repo_root / gz_rel)
    if not gz_path.is_file():
        raise DecoderSliceRejection("provenance_or_pin_refusal", "missing-or-unverified-jvm-oracle", f"missing {gz_path}")
    gz_bytes = gz_path.read_bytes()
    if sha256_bytes(gz_bytes) != ref_meta.get("gzipSha256") or len(gz_bytes) != ref_meta.get("gzipBytes"):
        raise DecoderSliceRejection("provenance_or_pin_refusal", "jvm-table-digest-mismatch", "gzipped JVM table digest mismatch")
    raw_bytes = gzip.decompress(gz_bytes)
    if (
        len(raw_bytes) != 1179648 * _JVM_RECORD_STRIDE_BYTES
        or len(raw_bytes) != ref_meta.get("rawBinaryBytes")
        or sha256_bytes(raw_bytes) != ref_meta.get("rawBinarySha256")
        or ref_meta.get("recordStrideBytes") != _JVM_RECORD_STRIDE_BYTES
        or ref_meta.get("callSiteOrdinalsVerifiedUnique") != 1179648
        or ref_meta.get("totalRecords") != 1179648
        or ref_meta.get("perCharsetRecords") != 393216
        or ref_meta.get("illegalProbesThrewSioobe") != 27
    ):
        raise DecoderSliceRejection(
            "structural_refusal",
            "incomplete-domain-coverage",
            f"JVM 2-byte reference table incomplete or tampered (len={len(raw_bytes)})",
        )
    return raw_bytes


def verify_jvm_table_call_bindings(charset_idx: int, charset: str, jvm_charset_bytes: bytes) -> dict[str, Any]:
    """Verify the actual `(charsetIdx, sliceIdx, b0, b1)` argument bytes recorded inside each 8-byte JVM row."""
    if len(jvm_charset_bytes) != _JVM_CHARSET_BYTES:
        raise DecoderSliceRejection(
            "structural_refusal",
            "incomplete-domain-coverage",
            f"{charset}: expected {_JVM_CHARSET_BYTES} bytes, got {len(jvm_charset_bytes)}",
        )
    cs_slice_col = jvm_charset_bytes[0::8]
    b0_col = jvm_charset_bytes[1::8]
    b1_col = jvm_charset_bytes[2::8]

    if (
        cs_slice_col == _EXPECTED_CS_SLICE_COLS[charset_idx]
        and b0_col == _EXPECTED_B0_COL_393216
        and b1_col == _EXPECTED_B1_COL_393216
    ):
        return {
            "callArgumentsVerifiedInBinary": 393216,
            "duplicateCallTuples": 0,
            "missingCallTuples": 0,
        }

    # Detailed diagnosis when a row's bound arguments were duplicated, reordered, or replaced:
    entries: list[tuple[int, int]] = []
    for rec_i in range(393216):
        packed = cs_slice_col[rec_i]
        rec_cs = (packed >> 4) & 0x0F
        rec_sl = packed & 0x0F
        if rec_cs != charset_idx or rec_sl >= 6:
            raise DecoderSliceRejection(
                "structural_refusal",
                "out-of-domain-slice-entry",
                f"{charset}: row {rec_i} carries invalid (charsetIdx={rec_cs}, sliceIdx={rec_sl})",
            )
        b_idx = (b0_col[rec_i] << 8) | b1_col[rec_i]
        entries.append((b_idx, rec_sl))
    # Delegate to `verify_domain_inventory_multiplicity` to report exact duplicate & missing inputs:
    mult = verify_domain_inventory_multiplicity(entries)
    # If all 393,216 were unique yet not in canonical lexicographic order, refuse non-canonical table order:
    raise DecoderSliceRejection(
        "structural_refusal",
        "non-canonical-jvm-table-order",
        f"{charset}: JVM table contains all {mult['uniqueEntriesVerified']} unique inputs but out of lexicographic order",
    )


def verify_domain_inventory_multiplicity(
    domain_entries: list[tuple[int, int]] | None,
) -> dict[str, Any]:
    """Explicitly account 1-to-1 for all 65,536 buffers x 6 legal (off, len) pairs = 393,216 entries.

    If `domain_entries` is None, enumerates the canonical lexicographic `(buf_idx in 0..65535, slice_idx in 0..5)`
    inventory; otherwise validates a caller-supplied inventory (catching duplicated-replacing-missing at constant
    393,216 total count, stopped/truncated traversals, and out-of-domain items!).
    """
    counts = bytearray(393216)
    total_seen = 0
    duplicate_count = 0
    first_duplicate: dict[str, Any] | None = None

    iterator = (
        ((b_idx, s_idx) for b_idx in range(65536) for s_idx in range(6))
        if domain_entries is None
        else domain_entries
    )

    for b_idx, s_idx in iterator:
        if not (0 <= b_idx < 65536 and 0 <= s_idx < 6):
            raise DecoderSliceRejection(
                "structural_refusal",
                "out-of-domain-slice-entry",
                f"invalid (buf_idx={b_idx}, slice_idx={s_idx}) outside 65536 x 6 legal 2-byte domain",
            )
        flat = b_idx * 6 + s_idx
        total_seen += 1
        prev = counts[flat]
        if prev >= 1:
            duplicate_count += 1
            if first_duplicate is None:
                off, ln = EXPECTED_LEGAL_2BYTE_SLICES[s_idx]
                first_duplicate = {
                    "buffer": [(b_idx >> 8) & 0xFF, b_idx & 0xFF],
                    "offset": off,
                    "length": ln,
                }
            if prev < 255:
                counts[flat] = prev + 1
        else:
            counts[flat] = 1

    missing_count = counts.count(0)
    if duplicate_count > 0 and missing_count > 0:
        first_miss_flat = counts.index(0)
        mb = first_miss_flat // 6
        ms = first_miss_flat % 6
        moff, mln = EXPECTED_LEGAL_2BYTE_SLICES[ms]
        raise DecoderSliceRejection(
            "structural_refusal",
            "duplicate-and-missing-domain-coverage",
            f"inventory has total_seen={total_seen} (constant=393216={total_seen == 393216}), "
            f"but {duplicate_count} duplicate(s) replaced {missing_count} missing input(s)",
            details={
                "totalSeen": total_seen,
                "duplicateCount": duplicate_count,
                "missingCount": missing_count,
                "firstDuplicate": first_duplicate,
                "firstMissing": {"buffer": [(mb >> 8) & 0xFF, mb & 0xFF], "offset": moff, "length": mln},
            },
        )
    if missing_count > 0 or total_seen != 393216 or duplicate_count > 0:
        raise DecoderSliceRejection(
            "structural_refusal",
            "incomplete-domain-coverage",
            f"domain traversal incomplete or non-unique: totalSeen={total_seen}, missing={missing_count}, duplicates={duplicate_count}",
            details={"totalSeen": total_seen, "missingCount": missing_count, "duplicateCount": duplicate_count},
        )

    return {
        "uniqueEntriesVerified": 393216,
        "duplicateEntries": 0,
        "missingEntries": 0,
        "allMultiplicitiesEqualOne": True,
    }


def compare_charset_2byte_against_jvm(
    charset: str,
    graph: SymbolicDecodeGraph,
    jvm_charset_bytes: bytes,
    *,
    charset_idx: int | None = None,
    illegal_probes: list[list[int]],
    include_inactive_backing_cells: bool = False,
    domain_override: list[tuple[int, int]] | None = None,
) -> dict[str, Any]:
    """Compare all 393,216 lexicographic `(buffer, offset, length)` 2-byte slices of `charset` against JVM."""
    if len(jvm_charset_bytes) != _JVM_CHARSET_BYTES:
        raise DecoderSliceRejection("structural_refusal", "incomplete-domain-coverage", f"bad JVM slice size for {charset}")

    resolved_ci = EXPECTED_CHARSETS.index(charset) if charset_idx is None else charset_idx
    jvm_bind_report = verify_jvm_table_call_bindings(resolved_ci, charset, jvm_charset_bytes)
    mult_report = verify_domain_inventory_multiplicity(domain_override)

    # Verify illegal `(offset, length)` boundary probes take `sioobe` (`!validSlice`):
    for off, ln in illegal_probes:
        pt = graph.eval_single_point({"b0": 0x41, "b1": 0x42, "off": int(off), "len": int(ln)})
        if pt["validSlice"] or not pt["sioobe"]:
            raise DecoderSliceRejection(
                "semantic_mismatch",
                "illegal-slice-bounds-not-rejected",
                f"{charset}: illegal slice (off={off}, len={ln}) failed to take StringIndexOutOfBoundsException branch: {pt}",
            )

    full = _FULL_65536_MASK
    total_changed_cases = 0
    first_lex_mismatch: tuple[int, int] | None = None

    # Keep decoded byte planes per slice so we can also prove exhaustive outside-slice non-interference!
    slice_decoded_planes: list[tuple[bytes, bytes, bytes, bytes, bytes]] = []
    inactive_backing_example_observed = False

    for s_idx, (off, ln) in enumerate(EXPECTED_LEGAL_2BYTE_SLICES):
        ev = graph.eval_2byte_slice_all_65536(off, ln)
        if ev["validGuardBs"] != full or ev["sioobeGuardBs"] != 0:
            raise DecoderSliceRejection(
                "semantic_mismatch",
                "legal-slice-falsely-rejected",
                f"{charset}: legal slice (off={off}, len={ln}) rejected on some 2-byte buffer(s)",
            )

        len_planes = ev["lenPlanes"]
        if any(lp != 0 for lp in len_planes[2:]):
            raise DecoderSliceRejection(
                "semantic_mismatch",
                "decoded-length-out-of-range",
                f"{charset}: slice ({off}, {ln}) emitted decoded UTF-16 length >= 4",
            )
        b0_len, b1_len = len_planes[0], len_planes[1]
        if (b0_len & b1_len) != 0:
            raise DecoderSliceRejection(
                "semantic_mismatch",
                "decoded-length-out-of-range",
                f"{charset}: slice ({off}, {ln}) emitted decoded UTF-16 length == 3 on 2-byte buffer",
            )

        active0_mask = full if include_inactive_backing_cells else (b0_len | b1_len)
        active1_mask = full if include_inactive_backing_cells else b1_len

        u0_planes = [p & active0_mask for p in ev["rawCell0Planes"]]
        u1_planes = [p & active1_mask for p in ev["rawCell1Planes"]]

        if (off, ln) == (0, 1) and charset in ("US_ASCII", "ISO_8859_1"):
            # Confirm concrete existence of non-zero inactive backing cell `cells[1] == 0x0042` at `[0x41, 0x42]`:
            idx_4142 = (0x41 << 8) | 0x42
            raw_c1_val = sum(((ev["rawCell1Planes"][k] >> idx_4142) & 1) << k for k in range(16))
            if raw_c1_val == 0x0042:
                inactive_backing_example_observed = True

        rust_len_b = _bitplanes_to_bytes_65536([b0_len, b1_len, 0, 0, 0, 0, 0, 0])
        rust_u0_hi = _bitplanes_to_bytes_65536(u0_planes[8:16])
        rust_u0_lo = _bitplanes_to_bytes_65536(u0_planes[0:8])
        rust_u1_hi = _bitplanes_to_bytes_65536(u1_planes[8:16])
        rust_u1_lo = _bitplanes_to_bytes_65536(u1_planes[0:8])
        slice_decoded_planes.append((rust_len_b, rust_u0_hi, rust_u0_lo, rust_u1_hi, rust_u1_lo))

        base_off = s_idx * 8 + 3
        jvm_len_b = jvm_charset_bytes[base_off::48]
        jvm_u0_hi = jvm_charset_bytes[base_off + 1 :: 48]
        jvm_u0_lo = jvm_charset_bytes[base_off + 2 :: 48]
        jvm_u1_hi = jvm_charset_bytes[base_off + 3 :: 48]
        jvm_u1_lo = jvm_charset_bytes[base_off + 4 :: 48]

        if (
            rust_len_b != jvm_len_b
            or rust_u0_hi != jvm_u0_hi
            or rust_u0_lo != jvm_u0_lo
            or rust_u1_hi != jvm_u1_hi
            or rust_u1_lo != jvm_u1_lo
        ):
            for buf_idx in range(65536):
                if (
                    rust_len_b[buf_idx] != jvm_len_b[buf_idx]
                    or rust_u0_hi[buf_idx] != jvm_u0_hi[buf_idx]
                    or rust_u0_lo[buf_idx] != jvm_u0_lo[buf_idx]
                    or rust_u1_hi[buf_idx] != jvm_u1_hi[buf_idx]
                    or rust_u1_lo[buf_idx] != jvm_u1_lo[buf_idx]
                ):
                    total_changed_cases += 1
                    cand = (buf_idx, s_idx)
                    if first_lex_mismatch is None or cand < first_lex_mismatch:
                        first_lex_mismatch = cand

    if first_lex_mismatch is not None:
        fb_idx, fs_idx = first_lex_mismatch
        foff, fln = EXPECTED_LEGAL_2BYTE_SLICES[fs_idx]
        rl_b, ru0h, ru0l, ru1h, ru1l = slice_decoded_planes[fs_idx]
        r_len = rl_b[fb_idx]
        r_raw_pair = [(ru0h[fb_idx] << 8) | ru0l[fb_idx], (ru1h[fb_idx] << 8) | ru1l[fb_idx]]
        r_units = r_raw_pair if include_inactive_backing_cells else r_raw_pair[:r_len]

        j_pos = (fb_idx * 6 + fs_idx) * 8 + 3
        j_len = jvm_charset_bytes[j_pos]
        j_raw_pair = [
            (jvm_charset_bytes[j_pos + 1] << 8) | jvm_charset_bytes[j_pos + 2],
            (jvm_charset_bytes[j_pos + 3] << 8) | jvm_charset_bytes[j_pos + 4],
        ]
        j_units = j_raw_pair if include_inactive_backing_cells else j_raw_pair[:j_len]

        diff_unit_idx: int | None = None
        for uk in range(min(len(r_units), len(j_units))):
            if r_units[uk] != j_units[uk]:
                diff_unit_idx = uk
                break
        if diff_unit_idx is None and len(r_units) != len(j_units):
            diff_unit_idx = min(len(r_units), len(j_units))

        b0_v = (fb_idx >> 8) & 0xFF
        b1_v = fb_idx & 0xFF
        raise DecoderSliceRejection(
            "semantic_mismatch",
            "inactive-backing-storage-compared" if include_inactive_backing_cells else "two-byte-slice-decode-mismatch",
            f"{charset}: {total_changed_cases} / 393216 slice(s) differed from physical JVM; "
            f"first lexicographic mismatch at buffer=[0x{b0_v:02x}, 0x{b1_v:02x}], offset={foff}, length={fln}, "
            f"unitIndex={diff_unit_idx}, expected={j_units}, actual={r_units}",
            first_mismatch={
                "charset": charset,
                "buffer": [b0_v, b1_v],
                "bufferHex": f"{b0_v:02x}{b1_v:02x}",
                "offset": foff,
                "length": fln,
                "differingUnitIndex": diff_unit_idx,
                "expectedLength": j_len,
                "actualLength": r_len,
                "expectedUnits": j_units,
                "actualUnits": r_units,
                "expectedUnitAtDiff": j_units[diff_unit_idx] if (diff_unit_idx is not None and diff_unit_idx < len(j_units)) else None,
                "actualUnitAtDiff": r_units[diff_unit_idx] if (diff_unit_idx is not None and diff_unit_idx < len(r_units)) else None,
                "totalChangedCases": total_changed_cases,
            },
        )

    # Exhaustive outside-slice non-interference proof across all 65,536 `(b0, b1)` pairs:
    # 1. Empty slices `(0,0)` [idx 0], `(1,0)` [idx 3], `(2,0)` [idx 5]: all 5 active byte-planes must be 65,536 zeros!
    zero_65536 = bytes(65536)
    for empty_idx in (0, 3, 5):
        if any(plane != zero_65536 for plane in slice_decoded_planes[empty_idx]):
            raise DecoderSliceRejection("semantic_mismatch", "outside-slice-interference", f"{charset}: empty slice {empty_idx} depended on buffer bytes")

    # 2. Slice `(0, 1)` [idx 1, active byte `b0`, outside byte `b1`]:
    #    For every `b0 in 0..255`, the 256-byte block `[b0*256 : (b0+1)*256]` must be constant (`bytes([v]) * 256`)!
    for plane in slice_decoded_planes[1]:
        for b0_v in range(256):
            blk = plane[b0_v * 256 : (b0_v + 1) * 256]
            if blk != bytes([blk[0]]) * 256:
                raise DecoderSliceRejection(
                    "semantic_mismatch",
                    "outside-slice-interference",
                    f"{charset}: slice (0,1) depended on outside trailing byte b1 at b0=0x{b0_v:02x}",
                )

    # 3. Slice `(1, 1)` [idx 4, active byte `b1`, outside byte `b0`]:
    #    Every 256-byte block `[b0*256 : (b0+1)*256]` must equal the first block `plane[0:256]`!
    for plane in slice_decoded_planes[4]:
        first_period = plane[0:256] * 256
        if plane != first_period:
            raise DecoderSliceRejection(
                "semantic_mismatch",
                "outside-slice-interference",
                f"{charset}: slice (1,1) depended on outside leading byte b0",
            )

    return {
        "charset": charset,
        "comparisonsVerified": 393216,
        "jvmCallBindingReport": jvm_bind_report,
        "multiplicity": mult_report,
        "outsideSliceNonInterferenceProvedAll65536": True,
        "inactiveBackingCellObservedAndExcluded": inactive_backing_example_observed,
    }


def verify_production_captures(
    spec: dict[str, Any],
    capture_2byte: dict[str, Any],
    capture_4byte: dict[str, Any],
    *,
    repo_root: Path,
    verify_workspace_pins: bool = True,
    spec_file_sha256: str | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    if spec.get("schema") != SPEC_SCHEMA:
        raise DecoderSliceRejection("structural_refusal", "spec-schema", f"expected {SPEC_SCHEMA}")
    if capture_2byte.get("schema") != CAPTURE_2BYTE_SCHEMA:
        raise DecoderSliceRejection("structural_refusal", "capture-schema", f"expected {CAPTURE_2BYTE_SCHEMA}")
    if capture_4byte.get("schema") != CAPTURE_4BYTE_SCHEMA or capture_4byte.get("excludedFromTwoByteExhaustiveCount") is not True:
        raise DecoderSliceRejection(
            "structural_refusal",
            "longer-cases-not-separated",
            "targeted 4-byte capture must carry excludedFromTwoByteExhaustiveCount=True",
        )

    for cap_doc in (capture_2byte, capture_4byte):
        sb = cap_doc.get("specBinding")
        if (
            not isinstance(sb, dict)
            or sb.get("specId") != spec.get("specId")
            or sb.get("specCanonicalSha256") != sha256_bytes(canonical_json_bytes(spec))
            or (spec_file_sha256 is not None and sb.get("specFileSha256") != spec_file_sha256)
        ):
            raise DecoderSliceRejection("structural_refusal", "spec-binding-mismatch", "specBinding mismatch")

    pin_info = verify_provenance_and_pins(capture_2byte, repo_root=repo_root, verify_workspace_pins=verify_workspace_pins)
    verify_provenance_and_pins(capture_4byte, repo_root=repo_root, verify_workspace_pins=verify_workspace_pins)
    if capture_2byte.get("provenance") != capture_4byte.get("provenance"):
        raise DecoderSliceRejection(
            "provenance_or_pin_refusal",
            "cross-capture-provenance-mismatch",
            "2-byte and 4-byte captures disagree on provenance (oracleClassSha256, source revision, or tool/JDK pins)",
        )

    jvm_2byte_raw = load_and_verify_jvm_2byte_table(capture_2byte, repo_root=repo_root)

    dom_spec = spec["exhaustiveTwoByteDomain"]
    if (
        tuple(dom_spec["charsets"]) != EXPECTED_CHARSETS
        or tuple(tuple(p) for p in dom_spec["legalSlices"]) != EXPECTED_LEGAL_2BYTE_SLICES
        or dom_spec["comparisonsPerCharset"] != 393216
        or dom_spec["totalComparisons"] != 1179648
    ):
        raise DecoderSliceRejection("structural_refusal", "domain-spec-mismatch", "unexpected exhaustive domain spec")

    charsets_cap = capture_2byte.get("charsets")
    if not isinstance(charsets_cap, dict) or set(charsets_cap.keys()) != set(EXPECTED_CHARSETS):
        raise DecoderSliceRejection("structural_refusal", "missing-charset-capture", "expected UTF_8, US_ASCII, ISO_8859_1")

    graphs_2byte: dict[str, SymbolicDecodeGraph] = {}
    charset_reports: list[dict[str, Any]] = []
    stride_cs = _JVM_CHARSET_BYTES

    for ci, cs in enumerate(EXPECTED_CHARSETS):
        cs_cap = charsets_cap[cs]
        counters = cs_cap.get("symbolicExerciseCounters") or {}
        if _parse_int(counters.get("shiftCellsSymbolicBitSteps"), f"{cs}.shiftCellsSymbolicBitSteps") < 1:
            raise DecoderSliceRejection(
                "structural_refusal",
                "symbolic-slice-selection-not-exercised",
                f"{cs}: shift_cells symbolic bit selection was not exercised",
            )
        if cs == "UTF_8" and _parse_int(counters.get("writeSymbolicCursorCalls"), "UTF_8.writeSymbolicCursorCalls") < 1:
            raise DecoderSliceRejection(
                "structural_refusal",
                "symbolic-conditional-writes-not-exercised",
                "UTF_8: decode::write symbolic-cursor conditional store branch was not exercised",
            )

        g = SymbolicDecodeGraph(cs_cap, expected_param_names=("b0", "b1", "off", "len"))
        graphs_2byte[cs] = g
        cs_jvm = jvm_2byte_raw[ci * stride_cs : (ci + 1) * stride_cs]
        rep = compare_charset_2byte_against_jvm(
            cs,
            g,
            cs_jvm,
            illegal_probes=dom_spec["illegalSliceProbes"],
        )
        charset_reports.append(rep)

    # Check reviewer `lc-r-4`'s `q207-predictions` 2-byte boundary predictions directly on the symbolic graphs:
    rev_preds = (spec.get("reviewerPredictions") or {}).get("twoByteBoundaryExpectations") or []
    for pred in rev_preds:
        g = graphs_2byte[pred["charset"]]
        pt = g.eval_single_point(
            {
                "b0": int(pred["buffer"][0]),
                "b1": int(pred["buffer"][1]),
                "off": int(pred["offset"]),
                "len": int(pred["length"]),
            }
        )
        if not pt["validSlice"] or pt["activeUnits"] != pred["expectedUnits"]:
            raise DecoderSliceRejection(
                "semantic_mismatch",
                "reviewer-prediction-mismatch",
                f"reviewer boundary prediction {pred['id']} failed: got {pt}, expected {pred['expectedUnits']}",
            )

    # Verify strictly separated 4-byte symbolic `UTF_8` controls + physical-JVM 4-byte observations:
    sym4 = capture_4byte.get("fourByteUtf8Symbolic")
    if not isinstance(sym4, dict):
        raise DecoderSliceRejection("structural_refusal", "missing-4byte-symbolic", "missing fourByteUtf8Symbolic")
    c4 = sym4.get("symbolicExerciseCounters") or {}
    if _parse_int(c4.get("shiftCellsSymbolicBitSteps"), "4byte.shift") < 2 or _parse_int(c4.get("writeSymbolicCursorCalls"), "4byte.write") < 4:
        raise DecoderSliceRejection(
            "structural_refusal",
            "symbolic-conditional-writes-not-exercised",
            f"4-byte UTF_8 symbolic capture did not exercise multi-bit shift_cells and symbolic cursor writes: {c4}",
        )
    graph4 = SymbolicDecodeGraph(sym4, expected_param_names=("b0", "b1", "b2", "b3", "off", "len"))

    jvm4_list = capture_4byte.get("jvmTargetedObservations")
    spec4_list = spec.get("targetedLongerFourByteCases") or []
    if not isinstance(jvm4_list, list) or len(jvm4_list) != len(spec4_list):
        raise DecoderSliceRejection("structural_refusal", "targeted-4byte-count-mismatch", "targeted 4-byte observation count mismatch")
    jvm4_by_id = {row["caseId"]: row for row in jvm4_list if isinstance(row, dict) and "caseId" in row}

    required_categories = {"malformed_continuation", "truncated_sequence", "supplementary_character", "surrogate_encoding"}
    seen_categories: set[str] = set()
    targeted_verified = 0
    for sc in spec4_list:
        cid = sc["caseId"]
        seen_categories.add(sc["category"])
        jrow = jvm4_by_id.get(cid)
        if not isinstance(jrow, dict) or jrow.get("status") != "OK":
            raise DecoderSliceRejection("structural_refusal", "missing-targeted-jvm-row", f"missing JVM row for {cid}")
        buf4 = sc["buffer"]
        pt4 = graph4.eval_single_point(
            {
                "b0": int(buf4[0]),
                "b1": int(buf4[1]),
                "b2": int(buf4[2]),
                "b3": int(buf4[3]),
                "off": int(sc["offset"]),
                "len": int(sc["length"]),
            }
        )
        if (
            not pt4["validSlice"]
            or pt4["length"] != jrow["jvmLength"]
            or pt4["activeUnits"] != jrow["jvmUnits"]
            or pt4["activeUnits"] != sc["expectedUnits"]
        ):
            raise DecoderSliceRejection(
                "semantic_mismatch",
                "targeted-longer-slice-mismatch",
                f"targeted 4-byte case {cid!r} mismatch: symbolic={pt4}, jvm={jrow}, expected={sc['expectedUnits']}",
                first_mismatch={
                    "caseId": cid,
                    "buffer": buf4,
                    "offset": sc["offset"],
                    "length": sc["length"],
                    "jvmUnits": jrow["jvmUnits"],
                    "rustUnits": pt4["activeUnits"],
                },
            )
        targeted_verified += 1

    if seen_categories != required_categories:
        raise DecoderSliceRejection("structural_refusal", "missing-targeted-category", f"missing categories {required_categories - seen_categories}")

    # Verify `StandardCharsets.UTF_16` engine-boundary refusal:
    ref_spec = spec["engineBoundaryRefusal"]
    utf16_obs = capture_4byte.get("utf16BoundaryRefusal")
    exp_sub = ref_spec["expectedProblemSubstring"]
    if (
        not isinstance(utf16_obs, dict)
        or utf16_obs.get("publicBmcCheckVerdict") != ref_spec["expectedVerdict"]
        or exp_sub not in str(utf16_obs.get("directStepRefusal") or "")
        or exp_sub not in str(utf16_obs.get("publicBmcCheckProblem") or "")
    ):
        raise DecoderSliceRejection(
            "structural_refusal",
            "utf16-boundary-refusal-missing",
            f"StandardCharsets.UTF_16 engine-boundary refusal not preserved: {utf16_obs!r}",
        )

    total_comps = sum(r["comparisonsVerified"] for r in charset_reports)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "status": "accepted",
        "workspacePinsVerified": pin_info["workspacePinsVerified"],
        "exhaustiveTwoByteTotalComparisons": total_comps,
        "perCharsetReports": charset_reports,
        "reviewerPredictionsVerifiedCount": len(rev_preds),
        "separateTargetedFourByteVerifiedCount": targeted_verified,
        "utf16EngineBoundaryRefusalVerified": True,
        "verifyWallMs": elapsed_ms,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--spec",
        type=Path,
        default=Path(__file__).resolve().parent / "specs" / "decoder-slices-spec.json",
        help="Specification JSON (`decoder-slices-spec/v1`).",
    )
    parser.add_argument(
        "--capture-2byte",
        type=Path,
        default=Path(__file__).resolve().parent / "captures" / "production-2byte.capture.json",
        help="2-byte symbolic production capture JSON.",
    )
    parser.add_argument(
        "--capture-4byte",
        type=Path,
        default=Path(__file__).resolve().parent / "captures" / "targeted-4byte-and-boundary.capture.json",
        help="Separate 4-byte targeted & UTF-16 boundary capture JSON.",
    )
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--skip-workspace-pins", action="store_true")
    args = parser.parse_args(argv)

    try:
        spec_bytes = args.spec.read_bytes()
        spec = json.loads(spec_bytes.decode("utf-8"))
        cap2 = json.loads(args.capture_2byte.read_text(encoding="utf-8"))
        cap4 = json.loads(args.capture_4byte.read_text(encoding="utf-8"))
        verdict = verify_production_captures(
            spec,
            cap2,
            cap4,
            repo_root=args.repo_root.resolve(),
            verify_workspace_pins=not args.skip_workspace_pins,
            spec_file_sha256=sha256_bytes(spec_bytes),
        )
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "rejected", "kind": "structural_refusal", "check": "io-or-json", "reason": str(exc)}, indent=2))
        return 1
    except DecoderSliceRejection as exc:
        print(
            json.dumps(
                {
                    "status": "rejected",
                    "kind": exc.kind,
                    "check": exc.check,
                    "reason": exc.reason,
                    "firstMismatch": exc.first_mismatch,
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
