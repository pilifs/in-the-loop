#!/usr/bin/env python3
"""Offline evidence recheck for landed Q114 (Lean) and Q118 (JVM) cycle-encoding results.

Reads the landed Q114 (`verification/experiments/lean-trial-lean/`) and Q118
(`verification/experiments/lean-trial-jvm/`) records strictly as data, derives an
independent source-route expectation from the real repository sources (`Cargo.toml`,
Rust `mod`/`use`/`include_bytes!`/`include_str!` module graph, Lean recipe module/import
DAG, and Java caller/reference routes), and reports what a specified change invalidates
across five distinct evidence slices:

  1. `q114.math_model`      — `CycleEncoding` pure Lean 4.36.0 theorems + falsification control
  2. `q114.export_binding`  — `ExportedBridge.rust_export_*` circuit-parameter & refusal bindings
  3. `q114.sampled_gates`   — `ExportedBridge.rust_dag_five_points_*` 803-gate DAG 5-point checks
  4. `q118.direct_samples`  — 451-point `Blaster::cycled` vs `CycleReference.java` JVM comparison
  5. `q118.whole_caller`    — `Whole.java` / `Cycles.java` real-JVM observations & `property::run`

Strictly offline and read-only: executes zero submitted commands, trial drivers,
compilers (`lean`, `rustc`, `cargo`, `javac`, `java`), solvers, git subprocesses, or jobs.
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
import tomllib
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]

for _helper_dir in (REPO_ROOT / "jobs", REPO_ROOT / "lib/python", REPO_ROOT / "lib/tools"):
    if str(_helper_dir) not in sys.path:
        sys.path.insert(0, str(_helper_dir))

import cost_inventory  # noqa: E402
import immutable  # noqa: E402
import lean_kernel  # noqa: E402

SCHEMA = "java-evidence-recheck/v1"
Q114_LANDED_COMMIT = "3a400fa58ec8bd3dba675951aa698dbf6d37660c"
Q118_LANDED_COMMIT = "ba5139737f9b219dea8e98a9abdd51d914f2997a"
COMMON_TRIAL_REVISION = "3452baff566016cbe55e4701094d2ba9606e7d02"

Q114_RESULTS_REL = "verification/experiments/lean-trial-lean/results.json"
Q114_RECIPE_REL = "verification/experiments/lean-trial-lean/cycle-encoding.lean-recipe.json"
Q114_CYCLE_LEAN_REL = "verification/experiments/lean-trial-lean/CycleEncoding.lean"
Q114_BRIDGE_LEAN_REL = "verification/experiments/lean-trial-lean/ExportedBridge.lean"
Q114_DRIVER_REL = "verification/experiments/lean-trial-lean/check_trial.py"

Q118_RESULTS_REL = "verification/experiments/lean-trial-jvm/results.json"
Q118_DRIVER_REL = "verification/experiments/lean-trial-jvm/run_trial.py"
Q118_CHECK_REL = "verification/experiments/lean-trial-jvm/check_trial.py"
Q118_PROBE_RS_REL = "verification/experiments/lean-trial-jvm/probe_driver.rs"
Q118_CYCLE_REF_JAVA_REL = "verification/experiments/lean-trial-jvm/CycleReference.java"

LEAN_TOOLCHAIN_REL = "lib/lean/toolchain.json"
LEAN_POLICY_REL = "lib/lean/foundational-v1.json"
LEAN_INSPECT_REL = "lib/lean/Inspect.lean"
LEAN_VALIDATOR_REL = "lib/python/lean_kernel.py"
DEFAULT_INPUT_LOCK_REL = "verification/setups/formal-verification-opportunities/input-lock.json"
WHOLE_JAVA_REL = "lib/tests/fixtures/arithmetic/Whole.java"
CYCLES_JAVA_REL = "lib/tests/fixtures/arithmetic/Cycles.java"

SLICE_ORDER = (
    "q114.math_model",
    "q114.export_binding",
    "q114.sampled_gates",
    "q118.direct_samples",
    "q118.whole_caller",
)

# Exact landed receipt file and slice-scoped canonical payload digests (Q114 @ 3a400fa58ec8, Q118 @ ba5139737f9b).
# Used to detect dropped or unsupported receipt payload variants conservatively in their affected slice scope.
LANDED_Q114_RESULTS_SHA256 = "d4388554bae65199598d4efe3a7b78f1d2339644294e42c87fe0f85ae661228c"
LANDED_Q118_RESULTS_SHA256 = "53723528cb8342c00f48a004b628dd44f9a5fbc18bde86354a68b77baf9cee25"
LANDED_Q114_LEAN_PAYLOAD_DIGEST = "21288753330d68ecde41f7aee050e76026ef45b661e9ab3539bf4f3042ecca21"
LANDED_Q114_RUST_PAYLOAD_DIGEST = "d931d3251f96c14d3d6c5d046f7d596922e0009abd823fec9291ffc587c1f204"
LANDED_Q118_DIRECT_PAYLOAD_DIGEST = "fcb60e1704a12e819442786f27a75cb9f4f3dc7ad37a27e0c8877b8b99f36e68"
LANDED_Q118_CALLER_PAYLOAD_DIGEST = "903f9ea0b2aeb4d52c72d11da233cf82d51aeeacb39fb55371b17ce5b82bb1bd"

# Pin inventories present in the original landed Q114 (3a400fa58ec8) and Q118 (ba5139737f9b) receipts.
# Used to distinguish known baseline gaps of the landed records from newly omitted pins in a modified receipt.
LANDED_Q114_GIT_OBJECT_KEYS = frozenset(
    {
        "lib/src",
        "lib/Cargo.toml",
        "lib/Cargo.lock",
        "lib/src/bmc/bits/cycles.rs",
        "lib/src/bmc/cycles.rs",
        "lib/src/bmc/bits/bounds.rs",
        WHOLE_JAVA_REL,
    }
)
LANDED_Q114_SOURCE_SHA_KEYS = frozenset(
    {
        "lib/Cargo.toml",
        "lib/Cargo.lock",
        "lib/src/bmc/bits/cycles.rs",
        "lib/src/bmc/cycles.rs",
        "lib/src/bmc/bits/bounds.rs",
        "lib/src/bmc/sums.rs",
        "lib/src/bmc/bits.rs",
        WHOLE_JAVA_REL,
    }
)
LANDED_Q118_SOURCE_SHA_KEYS = frozenset(
    {
        "lib/src/bmc/bits/cycles.rs",
        "lib/src/bmc/cycles.rs",
        "lib/src/bmc/bits/bounds.rs",
        "lib/src/bmc/sums.rs",
        "lib/src/bmc/bits.rs",
        WHOLE_JAVA_REL,
        CYCLES_JAVA_REL,
        "lib/Cargo.toml",
        "lib/Cargo.lock",
        Q118_CYCLE_REF_JAVA_REL,
        Q118_PROBE_RS_REL,
        Q118_DRIVER_REL,
        Q118_CHECK_REL,
    }
)
LANDED_Q118_GIT_OBJECT_KEYS = LANDED_Q114_GIT_OBJECT_KEYS

_DIRECT_INCLUDE_RE = re.compile(r'include_(?:bytes|str)!\(\s*"([^"]+)"\s*\)')
_MODEL_MACRO_RE = re.compile(
    r'\bmodel!\(\s*(?:(?:jbmc|checker)\s+)?"[^"]+"\s*,\s*"[^"]+"\s*,\s*"([^"]+)"'
)
_CFG_TEST_RE = re.compile(r"#\s*\[\s*cfg\s*\(\s*test\s*\)\s*\]")
_USE_TREE_RE = re.compile(r"\buse\s+((?:crate|super)(?:::[^{;\n]+|\s*::\s*\{[^}]+\}))\s*;")
_CRATE_TOK_RE = re.compile(r"\bcrate(?:::[A-Za-z_][A-Za-z0-9_]*)+")
_SUPER_TOK_RE = re.compile(r"\bsuper(?:::(?:super|[A-Za-z_][A-Za-z0-9_]*))+")
_PINNED_CYCLES_LEAN_RE = re.compile(r'def\s+pinnedCyclesRsSha256\s*:\s*String\s*:=\s*"([0-9a-f]{64})"')
_JAVA_FORNAME_RE = re.compile(r'Class\.forName\(\s*"([^"]+)"')


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _clean_str(val: Any) -> str:
    """Return stripped string if `val` is a `str`, else `""` (never crashing on `None` or non-strings)."""
    return val.strip() if isinstance(val, str) else ""


def _strip_cost_fields(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_cost_fields(v) for k, v in obj.items() if k != "cost"}
    if isinstance(obj, list):
        return [_strip_cost_fields(item) for item in obj]
    return obj


def _canonical_digest(obj: Any) -> str:
    return immutable.digest(immutable.encoded(obj))


class VirtualTree:
    """Read-only view over a base directory with optional disposable file additions, overrides, and removals."""

    def __init__(
        self,
        base_root: Path,
        *,
        overrides: dict[str, bytes | Path] | None = None,
        removed: set[str] | None = None,
    ) -> None:
        self.base_root = base_root.resolve()
        self._overrides: dict[str, bytes] = {}
        for rel, val in (overrides or {}).items():
            norm = _norm_rel(rel)
            self._overrides[norm] = val.read_bytes() if isinstance(val, Path) else bytes(val)
        self._removed: set[str] = {_norm_rel(r) for r in (removed or set())}
        for norm in list(self._overrides):
            self._removed.discard(norm)

    def _is_removed(self, norm: str) -> bool:
        return norm in self._removed or any(
            norm.startswith(rem + "/") for rem in self._removed if rem
        )

    def exists(self, rel: str) -> bool:
        norm = _norm_rel(rel)
        if self._is_removed(norm):
            return False
        if norm in self._overrides:
            return True
        if any(ov.startswith(norm + "/") for ov in self._overrides):
            return True
        p = self.base_root / norm
        if p.is_dir():
            return bool(self.list_files_under(norm))
        return p.exists()

    def is_file(self, rel: str) -> bool:
        norm = _norm_rel(rel)
        if self._is_removed(norm):
            return False
        if norm in self._overrides:
            return True
        return (self.base_root / norm).is_file()

    def is_dir(self, rel: str) -> bool:
        norm = _norm_rel(rel)
        if self._is_removed(norm) or norm in self._overrides:
            return False
        if any(ov.startswith(norm + "/") for ov in self._overrides):
            return True
        return (self.base_root / norm).is_dir() and bool(self.list_files_under(norm))

    def read_bytes(self, rel: str) -> bytes:
        norm = _norm_rel(rel)
        if not self.is_file(norm):
            raise FileNotFoundError(norm)
        if norm in self._overrides:
            return self._overrides[norm]
        return (self.base_root / norm).read_bytes()

    def read_text(self, rel: str) -> str:
        return self.read_bytes(rel).decode("utf-8")

    def read_json(self, rel: str) -> Any:
        return json.loads(self.read_bytes(rel))

    def sha256(self, rel: str) -> str:
        norm = _norm_rel(rel)
        if not self.is_file(norm):
            raise FileNotFoundError(norm)
        if norm in self._overrides:
            return sha256_bytes(self._overrides[norm])
        return sha256_file(self.base_root / norm)

    def list_files_under(self, rel_dir: str, *, skip_top_names: set[str] | None = None) -> list[str]:
        norm_dir = _norm_rel(rel_dir)
        if self._is_removed(norm_dir):
            return []
        skip = skip_top_names or set()
        found: set[str] = set()
        base_dir = self.base_root / norm_dir
        if base_dir.is_dir():
            for child in base_dir.rglob("*"):
                rel_under = child.relative_to(base_dir)
                if rel_under.parts and rel_under.parts[0] in skip:
                    continue
                if child.is_file():
                    full_rel = f"{norm_dir}/{rel_under.as_posix()}" if norm_dir else rel_under.as_posix()
                    if self.is_file(full_rel):
                        found.add(full_rel)
        prefix = f"{norm_dir}/" if norm_dir else ""
        for ov in self._overrides:
            if ov.startswith(prefix):
                sub = ov[len(prefix) :]
                first = sub.split("/", 1)[0]
                if first not in skip and self.is_file(ov):
                    found.add(ov)
        return sorted(found)

    def git_object_sha1(self, rel: str) -> str:
        """Pure-Python Git blob/tree SHA-1 matching `git rev-parse HEAD:<rel>` without running git."""
        norm = _norm_rel(rel)
        if self._is_removed(norm):
            raise FileNotFoundError(norm)
        if norm in self._overrides:
            raw = self._overrides[norm]
            return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
        disk_path = self.base_root / norm
        if disk_path.exists() and not os.path.isdir(disk_path):
            st = os.lstat(disk_path)
            if stat.S_ISLNK(st.st_mode):
                raw = os.readlink(disk_path).encode("utf-8")
                return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
            if stat.S_ISREG(st.st_mode):
                raw = disk_path.read_bytes()
                return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
        children: dict[str, str] = {}
        if disk_path.is_dir():
            for child in disk_path.iterdir():
                c_rel = f"{norm}/{child.name}" if norm else child.name
                if self._is_removed(c_rel):
                    continue
                if child.is_dir():
                    if self.list_files_under(c_rel):
                        children[child.name] = "dir"
                else:
                    children[child.name] = "disk_entry"
        prefix = f"{norm}/" if norm else ""
        for ov in self._overrides:
            if ov.startswith(prefix) and not self._is_removed(ov):
                rest = ov[len(prefix) :]
                head = rest.split("/", 1)[0]
                children[head] = "dir" if "/" in rest else "override_blob"
        if not children and not disk_path.is_dir():
            raise FileNotFoundError(norm)
        entries: list[tuple[bytes, bytes]] = []
        for name, kind in children.items():
            c_rel = f"{norm}/{name}" if norm else name
            child_hex = self.git_object_sha1(c_rel)
            if kind == "dir":
                mode = "40000"
                sort_key = f"{name}/".encode("utf-8")
            elif kind == "override_blob":
                disk_c = self.base_root / c_rel
                if disk_c.exists() and not os.path.islink(disk_c) and (os.lstat(disk_c).st_mode & stat.S_IXUSR):
                    mode = "100755"
                else:
                    mode = "100644"
                sort_key = name.encode("utf-8")
            else:
                cst = os.lstat(self.base_root / c_rel)
                if stat.S_ISLNK(cst.st_mode):
                    mode = "120000"
                elif cst.st_mode & stat.S_IXUSR:
                    mode = "100755"
                else:
                    mode = "100644"
                sort_key = name.encode("utf-8")
            rec = f"{mode} {name}\0".encode("utf-8") + bytes.fromhex(child_hex)
            entries.append((sort_key, rec))
        entries.sort(key=lambda item: item[0])
        body = b"".join(rec for _, rec in entries)
        return hashlib.sha1(f"tree {len(body)}\0".encode("ascii") + body).hexdigest()

    def lib_tree_manifest_sha256(self) -> str:
        """Pure-Python equivalent of Q118 `tree_manifest_sha256(REPO_ROOT / 'lib')`.

        Important: Q118 uses `sorted(root.rglob('*'))`, which sorts `Path` objects by path
        components (`Path('x/a') < Path('x.json')`), NOT lexicographical POSIX strings!
        """
        h = hashlib.sha256()
        rel_under_lib_list = [
            full_rel.removeprefix("lib/")
            for full_rel in self.list_files_under("lib", skip_top_names={"target"})
        ]
        for rel_under_lib in sorted(rel_under_lib_list, key=Path):
            full_rel = f"lib/{rel_under_lib}"
            h.update(rel_under_lib.encode("utf-8") + b"\0")
            h.update(self.sha256(full_rel).encode("ascii") + b"\n")
        return h.hexdigest()


def _norm_rel(rel: str) -> str:
    stripped = rel.strip().rstrip("/")
    if not stripped or stripped == ".":
        return ""
    p = Path(stripped)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError(f"expected clean repository-relative path, got {rel!r}")
    return p.as_posix()


def _strip_rust_cfg_test(src: str) -> str:
    code = cost_inventory.blank(src, strings=True)
    chars = list(code)
    pos = 0
    while match := _CFG_TEST_RE.search(code, pos):
        j = match.end()
        while j < len(code) and code[j] not in "{;":
            j += 1
        if j < len(code) and code[j] == "{":
            end = cost_inventory._match(code, j, "{", "}") + 1
        else:
            end = min(len(code), j + 1)
        for idx in range(match.start(), end):
            if chars[idx] != "\n":
                chars[idx] = " "
        pos = end
    return "".join(chars)


def _expand_rust_use_tree(expr: str) -> list[str]:
    compact = " ".join(expr.split())
    if "{" not in compact:
        return [compact.split(" as ")[0].strip()]
    prefix, rest = compact.split("{", 1)
    prefix = prefix.rstrip(": ").strip()
    body = rest.rsplit("}", 1)[0]
    expanded: list[str] = []
    for part in body.split(","):
        cleaned = part.split(" as ")[0].strip()
        if not cleaned or cleaned == "self":
            expanded.append(prefix)
        else:
            expanded.append(f"{prefix}::{cleaned}")
    return expanded


_ROUTE_CACHE: dict[tuple[str, str, str, str, str, str], dict[str, Any]] = {}


def derive_independent_routes(tree: VirtualTree) -> dict[str, Any]:
    """Derive expected source routes directly from Cargo.toml, Rust AST/module edges, Lean recipe, and Java sources."""
    cache_key: tuple[str, str, str, str, str, str] | None = None
    if not tree._overrides and not tree._removed:
        try:
            cache_key = (
                str(tree.base_root),
                tree.git_object_sha1("lib/src"),
                tree.sha256("lib/Cargo.toml"),
                tree.sha256(Q114_RECIPE_REL),
                tree.sha256(LEAN_TOOLCHAIN_REL),
                tree.sha256(Q118_CYCLE_REF_JAVA_REL) if tree.is_file(Q118_CYCLE_REF_JAVA_REL) else "",
            )
        except FileNotFoundError:
            cache_key = None
        if cache_key is not None and cache_key in _ROUTE_CACHE:
            return _ROUTE_CACHE[cache_key]

    if tree.is_file("lib/Cargo.toml"):
        cargo_toml = tomllib.loads(tree.read_text("lib/Cargo.toml"))
        lib_entry_rel = "lib/" + cargo_toml.get("lib", {}).get("path", "src/lib.rs")
        bin_entries_rel = ["lib/" + b["path"] for b in cargo_toml.get("bin", []) if "path" in b]
    else:
        lib_entry_rel = "lib/src/lib.rs"
        bin_entries_rel = ["lib/src/main.rs"]

    def resolve_child_mod(parent_rel: str, inline_path: tuple[str, ...], mod_name: str) -> tuple[str, bool]:
        p = Path(parent_rel)
        base_dir = p.parent if p.name in ("lib.rs", "main.rs", "mod.rs") else p.parent / p.stem
        for seg in inline_path:
            base_dir = base_dir / seg
        candidates = [(base_dir / f"{mod_name}.rs").as_posix(), (base_dir / mod_name / "mod.rs").as_posix()]
        for cand_rel in candidates:
            if tree.is_file(cand_rel):
                return cand_rel, True
        return candidates[0], False

    mod_to_file: dict[tuple[str, ...], str] = {}
    file_to_mod: dict[str, tuple[str, ...]] = {}
    children_of: dict[tuple[str, ...], set[tuple[str, ...]]] = {}
    missing_rust_modules: set[str] = set()

    def walk_rust_mod(file_rel: str, mod_tuple: tuple[str, ...]) -> None:
        if file_rel in file_to_mod:
            return
        if not tree.is_file(file_rel):
            missing_rust_modules.add(file_rel)
            return
        file_to_mod[file_rel] = mod_tuple
        mod_to_file[mod_tuple] = file_rel
        children_of.setdefault(mod_tuple, set())
        for item in cost_inventory.rust_items(tree.read_text(file_rel)):
            if "mod" in item:
                sub_name = item["mod"]
                inline = tuple(item["path"])
                sub_tuple = mod_tuple + inline + (sub_name,)
                children_of.setdefault(mod_tuple + inline, set()).add(sub_tuple)
                sub_rel, exists = resolve_child_mod(file_rel, inline, sub_name)
                if not exists:
                    missing_rust_modules.add(sub_rel)
                    mod_to_file[sub_tuple] = sub_rel
                    continue
                walk_rust_mod(sub_rel, sub_tuple)

    walk_rust_mod(lib_entry_rel, ())
    for idx, bin_rel in enumerate(bin_entries_rel):
        walk_rust_mod(bin_rel, (f"__bin_{idx}__",))

    embedded_by_file: dict[str, set[str]] = {}
    all_embedded_files: set[str] = set()
    for file_rel in sorted(file_to_mod):
        raw_no_comments = cost_inventory.blank(tree.read_text(file_rel), strings=False)
        local_emb: set[str] = set()
        parent_dir = Path(file_rel).parent
        for inc_rel in _DIRECT_INCLUDE_RE.findall(raw_no_comments):
            norm_inc = _resolve_relative_repo_path(parent_dir, inc_rel)
            local_emb.add(norm_inc)
        if Path(file_rel).name == "models.rs":
            for cls_rel in _MODEL_MACRO_RE.findall(raw_no_comments):
                norm_cls = _resolve_relative_repo_path(parent_dir, f"../models/classes/{cls_rel}")
                local_emb.add(norm_cls)
        if local_emb:
            embedded_by_file[file_rel] = local_emb
            all_embedded_files.update(local_emb)

    prod_edges: dict[tuple[str, ...], set[tuple[str, ...]]] = {m: set() for m in mod_to_file}
    for file_rel, mod_tuple in file_to_mod.items():
        prod_code = _strip_rust_cfg_test(tree.read_text(file_rel))
        if mod_tuple not in ((), ("bmc",)) and not (mod_tuple and mod_tuple[0].startswith("__bin_")):
            for child_mod in children_of.get(mod_tuple, ()):
                if child_mod in mod_to_file:
                    prod_edges[mod_tuple].add(child_mod)
        tokens = list(_CRATE_TOK_RE.findall(prod_code)) + list(_SUPER_TOK_RE.findall(prod_code))
        for use_match in _USE_TREE_RE.finditer(prod_code):
            tokens.extend(_expand_rust_use_tree(use_match.group(1)))
        base_mod = () if (mod_tuple and mod_tuple[0].startswith("__bin_")) else mod_tuple
        for tok in tokens:
            segs = [s.strip() for s in tok.split("::") if s.strip()]
            if not segs:
                continue
            if segs[0] == "crate":
                cand = tuple(segs[1:])
            elif segs[0] == "super":
                cur = list(base_mod)
                idx = 0
                valid = True
                while idx < len(segs) and segs[idx] == "super":
                    if not cur:
                        valid = False
                        break
                    cur.pop()
                    idx += 1
                if not valid:
                    continue
                cand = tuple(cur) + tuple(segs[idx:])
            else:
                continue
            matched = None
            for length in range(len(cand), 0, -1):
                if cand[:length] in mod_to_file:
                    matched = cand[:length]
                    break
            if matched is not None:
                prod_edges[mod_tuple].add(matched)
            elif segs[0] == "crate":
                prod_edges[mod_tuple].add(())

    def rust_closure(
        seeds: list[tuple[str, ...]],
        *,
        stop_fanout_at: set[tuple[str, ...]],
        expand_children_of: set[tuple[str, ...]] | None = None,
    ) -> set[str]:
        expand_ch = expand_children_of or set()
        seen_mods = {s for s in seeds if s in mod_to_file}
        stack = list(seen_mods)
        while stack:
            cur = stack.pop()
            if cur in expand_ch:
                for ch in children_of.get(cur, ()):
                    if ch in mod_to_file and ch not in seen_mods:
                        seen_mods.add(ch)
                        stack.append(ch)
            if cur in stop_fanout_at:
                continue
            for nxt in prod_edges.get(cur, ()):
                if nxt not in seen_mods:
                    seen_mods.add(nxt)
                    stack.append(nxt)
        files = {mod_to_file[m] for m in seen_mods}
        for f_rel in list(files):
            files.update(embedded_by_file.get(f_rel, set()))
        files.update({"lib/Cargo.toml", "lib/Cargo.lock"})
        return files

    core_cycled_rust = rust_closure(
        [("bmc", "bits"), ("bmc", "transcript"), ("bmc", "sat")],
        stop_fanout_at={(), ("bmc",), ("statement",)},
    )
    bin_seeds = [m for m in mod_to_file if m and m[0].startswith("__bin_")]
    whole_caller_rust = rust_closure(
        [("property",), ("witness",), ("bmc",), *bin_seeds],
        stop_fanout_at={()},
        expand_children_of={("bmc",)},
    )
    crate_compilation_unit = (
        set(file_to_mod.keys())
        | missing_rust_modules
        | all_embedded_files
        | {"lib/Cargo.toml", "lib/Cargo.lock"}
    )

    if tree.is_file(LEAN_TOOLCHAIN_REL):
        toolchain = tree.read_json(LEAN_TOOLCHAIN_REL)
        lock_rel = _norm_rel(toolchain.get("lock", DEFAULT_INPUT_LOCK_REL))
    else:
        toolchain = {}
        lock_rel = DEFAULT_INPUT_LOCK_REL

    if tree.is_file(Q114_RECIPE_REL):
        recipe = tree.read_json(Q114_RECIPE_REL)
        modules_by_name = {m["name"]: m for m in recipe.get("modules", [])}
        decls_by_module: dict[str, list[dict[str, Any]]] = {m["name"]: [] for m in recipe.get("modules", [])}
        for decl in recipe.get("declarations", []):
            decls_by_module.setdefault(decl["module"], []).append(decl)
        cycle_source_rel = _norm_rel(modules_by_name.get("CycleEncoding", {}).get("source", Q114_CYCLE_LEAN_REL))
        bridge_source_rel = _norm_rel(modules_by_name.get("ExportedBridge", {}).get("source", Q114_BRIDGE_LEAN_REL))
        math_decls = [d["name"] for d in decls_by_module.get("CycleEncoding", [])]
        export_binding_decls = [
            d["name"]
            for d in decls_by_module.get("ExportedBridge", [])
            if not d["name"].startswith("ExportedBridge.rust_dag_")
        ]
        sampled_gate_decls = [
            d["name"]
            for d in decls_by_module.get("ExportedBridge", [])
            if d["name"].startswith("ExportedBridge.rust_dag_")
        ]
        recipe_meta = {
            "path": Q114_RECIPE_REL,
            "id": recipe.get("id"),
            "tool": recipe.get("tool"),
            "policy": recipe.get("policy"),
            "lockPath": lock_rel,
            "modules": [
                {
                    "name": m["name"],
                    "source": _norm_rel(m["source"]),
                    "sha256": m.get("sha256"),
                    "imports": list(m.get("imports", [])),
                }
                for m in recipe.get("modules", [])
            ],
            "mathDeclarationCount": len(math_decls),
            "exportBindingDeclarationCount": len(export_binding_decls),
            "sampledGateDeclarationCount": len(sampled_gate_decls),
        }
    else:
        cycle_source_rel = Q114_CYCLE_LEAN_REL
        bridge_source_rel = Q114_BRIDGE_LEAN_REL
        math_decls = []
        export_binding_decls = []
        sampled_gate_decls = []
        recipe_meta = {
            "path": Q114_RECIPE_REL,
            "id": None,
            "tool": toolchain.get("id"),
            "policy": None,
            "lockPath": lock_rel,
            "modules": [],
            "mathDeclarationCount": 0,
            "exportBindingDeclarationCount": 0,
            "sampledGateDeclarationCount": 0,
        }

    cycle_ref_java_src = tree.read_text(Q118_CYCLE_REF_JAVA_REL) if tree.is_file(Q118_CYCLE_REF_JAVA_REL) else ""
    reflected_classes = sorted(set(_JAVA_FORNAME_RE.findall(cycle_ref_java_src)))

    lean_core_files = {
        Q114_RECIPE_REL,
        cycle_source_rel,
        LEAN_TOOLCHAIN_REL,
        LEAN_POLICY_REL,
        LEAN_INSPECT_REL,
        LEAN_VALIDATOR_REL,
        lock_rel,
    }

    slice_routes = {
        "q114.math_model": {
            "directFiles": sorted(lean_core_files),
            "conservativeFiles": [],
            "upstreamSlices": [],
            "requiredTools": ["lean"],
            "declarations": math_decls,
            "checkedBoundary": (
                "Lean kernel module `CycleEncoding` (`imports: []`) + falsification control under "
                "`foundational-v1`, `lib/lean/Inspect.lean`, `lib/python/lean_kernel.py`, and `tool:lean-4.36.0`."
            ),
        },
        "q114.export_binding": {
            "directFiles": sorted(
                {bridge_source_rel, Q114_RECIPE_REL, Q114_DRIVER_REL} | core_cycled_rust
            ),
            "conservativeFiles": sorted(crate_compilation_unit - core_cycled_rust),
            "upstreamSlices": ["q114.math_model"],
            "requiredTools": ["lean", "rustc_q114", "satSolver"],
            "declarations": export_binding_decls,
            "checkedBoundary": (
                "`ExportedBridge` (`imports: ['CycleEncoding']`) `rust_export_*` theorems + disposable "
                "`cargo test --lib bmc::bits::q114_export` over the `jvmcontract` crate (no sub-crate digest "
                "isolates `bmc::bits` from the remaining `jvmcontract` crate files)."
            ),
        },
        "q114.sampled_gates": {
            "directFiles": sorted(
                {bridge_source_rel, Q114_RECIPE_REL, Q114_DRIVER_REL} | core_cycled_rust
            ),
            "conservativeFiles": sorted(crate_compilation_unit - core_cycled_rust),
            "upstreamSlices": ["q114.math_model"],
            "requiredTools": ["lean", "rustc_q114", "satSolver"],
            "declarations": sampled_gate_decls,
            "checkedBoundary": (
                "`ExportedBridge` (`imports: ['CycleEncoding']`) `rust_dag_five_points_*` theorems over the "
                "803-gate Boolean DAGs emitted by `Blaster::cycled` at 5 boundary witnesses (`MIN, -1, 0, 1, MAX`)."
            ),
        },
        "q118.direct_samples": {
            "directFiles": sorted(
                {Q118_CYCLE_REF_JAVA_REL, Q118_PROBE_RS_REL, Q118_DRIVER_REL} | core_cycled_rust
            ),
            "conservativeFiles": sorted(crate_compilation_unit - core_cycled_rust),
            "upstreamSlices": [],
            "requiredTools": ["rustc", "javac", "jdk", "satSolver"],
            "declarations": [],
            "checkedBoundary": (
                "`CycleReference.java` (`candidates`/`reference` modes; standalone `BigInteger` reference with "
                "zero static or reflective load of `Whole`/`Cycles`) + `trial_jvm_probe direct` compiled inside "
                "the monolithic `jvmcontract` crate (`probe_driver.rs` also links `crate::{property, witness}`)."
            ),
        },
        "q118.whole_caller": {
            "directFiles": sorted(
                {
                    WHOLE_JAVA_REL,
                    CYCLES_JAVA_REL,
                    Q118_CYCLE_REF_JAVA_REL,
                    Q118_PROBE_RS_REL,
                    Q118_DRIVER_REL,
                }
                | whole_caller_rust
            ),
            "conservativeFiles": sorted(crate_compilation_unit - whole_caller_rust),
            "upstreamSlices": [],
            "requiredTools": ["rustc", "javac", "jdk", "satSolver"],
            "declarations": [],
            "checkedBoundary": (
                "`Whole.java` & `Cycles.java` compiled by `javac` and executed on the JVM (`CycleReference caller`, "
                f"reflectively loading {reflected_classes}) + `trial_jvm_probe caller` (`property::run`) + "
                "`jvmcontract` CLI (`--proof-transcript` control)."
            ),
        },
    }

    result = {
        "rustCrate": {
            "manifest": "lib/Cargo.toml",
            "libEntry": lib_entry_rel,
            "binEntries": bin_entries_rel,
            "totalRustModuleFiles": len(file_to_mod),
            "allEmbeddedFiles": sorted(all_embedded_files),
            "externalEmbeddedFiles": sorted(f for f in all_embedded_files if not f.startswith("lib/src/")),
            "internalEmbeddedFiles": sorted(f for f in all_embedded_files if f.startswith("lib/src/")),
            "coreCycledRustRouteCount": len(core_cycled_rust),
            "coreCycledRustRoute": sorted(core_cycled_rust),
            "wholeCallerRustRouteCount": len(whole_caller_rust),
            "crateCompilationUnitCount": len(crate_compilation_unit),
            "missingRustModules": sorted(missing_rust_modules),
        },
        "leanRecipe": recipe_meta,
        "javaRoutes": {
            "cycleReferencePath": Q118_CYCLE_REF_JAVA_REL,
            "callerOnlyReflectedClasses": reflected_classes,
            "callerFixtures": [WHOLE_JAVA_REL, CYCLES_JAVA_REL],
        },
        "slices": slice_routes,
    }
    if cache_key is not None:
        _ROUTE_CACHE[cache_key] = result
    return result


def _resolve_relative_repo_path(parent_dir: Path, rel_target: str) -> str:
    combined = list(parent_dir.parts)
    for part in Path(rel_target).parts:
        if part in ("", "."):
            continue
        if part == "..":
            if not combined:
                raise ValueError(f"path escapes repository root: {parent_dir} / {rel_target}")
            combined.pop()
        else:
            combined.append(part)
    return "/".join(combined)


def audit_pin_inventories(
    q114_results: dict[str, Any],
    q118_results: dict[str, Any],
    routes: dict[str, Any],
) -> dict[str, Any]:
    """Compare Q114 and Q118 recorded pins against the independently derived source routes."""
    q114_rev = q114_results.get("revision") if isinstance(q114_results.get("revision"), dict) else {}
    q114_git_map = q114_rev.get("gitObjects") if isinstance(q114_rev.get("gitObjects"), dict) else {}
    q114_sha_map = q114_rev.get("sourceSha256") if isinstance(q114_rev.get("sourceSha256"), dict) else {}
    q114_git_objs = set(q114_git_map.keys())
    q114_sha_files = set(q114_sha_map.keys())
    q114_covered_by_tree = set()
    if "lib/src" in q114_git_objs:
        for sl in ("q114.export_binding", "q114.sampled_gates"):
            for f in routes["slices"][sl]["directFiles"] + routes["slices"][sl]["conservativeFiles"]:
                if f.startswith("lib/src/"):
                    q114_covered_by_tree.add(f)

    q114_lean_pinned = set(routes["slices"]["q114.math_model"]["directFiles"]) | {Q114_BRIDGE_LEAN_REL}
    q114_effectively_pinned = q114_sha_files | q114_covered_by_tree | q114_lean_pinned

    q114_expected_union = (
        set(routes["slices"]["q114.math_model"]["directFiles"])
        | set(routes["slices"]["q114.export_binding"]["directFiles"])
        | set(routes["slices"]["q114.export_binding"]["conservativeFiles"])
    )
    q114_omitted = sorted(q114_expected_union - q114_effectively_pinned)
    q114_overpinned = sorted(q114_sha_files - q114_expected_union)
    q114_new_git_omissions = sorted(LANDED_Q114_GIT_OBJECT_KEYS - q114_git_objs)
    q114_new_sha_omissions = sorted(LANDED_Q114_SOURCE_SHA_KEYS - q114_sha_files)

    q118_lock = q118_results.get("evidence_lock") if isinstance(q118_results.get("evidence_lock"), dict) else {}
    q118_sha_map = q118_lock.get("source_sha256") if isinstance(q118_lock.get("source_sha256"), dict) else {}
    q118_rev_eq = (
        q118_results.get("revision_equivalence")
        if isinstance(q118_results.get("revision_equivalence"), dict)
        else {}
    )
    q118_git_map = (
        q118_rev_eq.get("git_objects_at_head")
        if isinstance(q118_rev_eq.get("git_objects_at_head"), dict)
        else {}
    )
    q118_sha_files = set(q118_sha_map.keys())
    q118_git_objs = set(q118_git_map.keys())
    q118_expected_direct_caller = set(routes["slices"]["q118.whole_caller"]["directFiles"])
    q118_expected_union = (
        set(routes["slices"]["q118.direct_samples"]["directFiles"])
        | set(routes["slices"]["q118.direct_samples"]["conservativeFiles"])
        | q118_expected_direct_caller
        | set(routes["slices"]["q118.whole_caller"]["conservativeFiles"])
    )
    q118_omitted_direct_caller = sorted(q118_expected_direct_caller - q118_sha_files)
    q118_omitted_all = sorted(q118_expected_union - q118_sha_files)
    q118_non_route_pinned = sorted(q118_sha_files - q118_expected_union)
    q118_new_sha_omissions = sorted(LANDED_Q118_SOURCE_SHA_KEYS - q118_sha_files)
    q118_new_git_omissions = sorted(LANDED_Q118_GIT_OBJECT_KEYS - q118_git_objs)

    return {
        "q114": {
            "gitObjectPins": sorted(q114_git_objs),
            "sourceSha256Pins": sorted(q114_sha_files),
            "leanKernelPins": sorted(q114_lean_pinned),
            "omittedFromPins": q114_omitted,
            "omittedCount": len(q114_omitted),
            "newOmissionsFromLandedInventory": sorted(set(q114_new_git_omissions) | set(q114_new_sha_omissions)),
            "overPinnedNonRouteFiles": q114_overpinned,
            "uncheckedRecordedFields": [
                "revision.rustcVersion (recorded in results.json, never compared against live rustc in verify_trial_revision)"
            ],
            "structuralGaps": [
                "check_trial.py (containing RUST_EXPORTER_SOURCE and BRANCH_PROBE_HOOK) has no SHA-256 pin in results.json.",
                "47 compile-time embedded external assets (lib/models/** and lib/solvers/bitwuzla/build.json) lie outside lib/src and outside EXPECTED_SOURCE_SHA256.",
                "modelId hashes the combined 2-module recipe (CycleEncoding + ExportedBridge), coupling pure theorem identity to regenerated Rust bridge exports.",
                "results.json strips the 803-entry gate DAG arrays (retaining gatesCount=803); ExportedBridge.lean checks the 803-gate DAG at only 5 boundary inputs.",
                "verify_trial_revision over-pins Whole.java even though prepare_disposable_lib never copies or compiles Whole.java.",
            ],
        },
        "q118": {
            "checkedSourceSha256Pins": sorted(q118_sha_files),
            "checkedSourceSha256Count": len(q118_sha_files),
            "omittedDirectCallerRouteFilesCount": len(q118_omitted_direct_caller),
            "omittedDirectCallerRouteSample": q118_omitted_direct_caller[:20],
            "isPropertyRsOmitted": "lib/src/property.rs" in q118_omitted_direct_caller,
            "omittedTotalCrateAndAssetFilesCount": len(q118_omitted_all),
            "newOmissionsFromLandedInventory": sorted(set(q118_new_sha_omissions) | set(q118_new_git_omissions)),
            "nonExecutionPinnedFiles": q118_non_route_pinned,
            "uncheckedRecordedFields": [
                "evidence_lock.checkout_lib_tree_sha256 (recorded as a single collapsed hash with no file manifest, ignored by verify_evidence_freshness, and walks all files on disk under lib/ excluding only target/ — including untracked caches, lib/tests/, lib/tools/, and lib/benchmark/)",
                "revision_equivalence.git_objects_at_head['lib/src'] (recorded in results.json, ignored by verify_evidence_freshness)",
                "evidence_lock.tools.javac (recorded as 'javac 25.0.5', ignored by verify_evidence_freshness)",
                "evidence_lock.tools.jdk.{java_version,java_runtime_version,java_vm_name,java_vm_version,java_vendor} (recorded nested fields ignored by verify_evidence_freshness, which reads only outer tools.java_runtime_version)",
                "evidence_lock.compiled_class_sha256 (Whole.class, Cycles.class, CycleReference.class recorded from deleted scratch paths)",
            ],
            "freshnessFunctionDefects": [
                "verify_evidence_freshness checks only 13 files in evidence_lock.source_sha256, missing lib/src/property.rs and 210+ other Rust/model files on the caller route.",
                "verify_evidence_freshness uses `if actual_jdk and ...` and `if actual_rustc and ...`, treating empty/missing tool version strings as FRESH instead of blocking.",
            ],
        },
    }


def validate_saved_records(prior_tree: VirtualTree) -> dict[str, Any]:
    """Validate internal integrity and slice-level payload digests of the saved Q114 and Q118 receipts."""
    q114_issues: list[str] = []
    q114_doc: dict[str, Any] | None = None
    q114_exact_landed_file = False
    if not prior_tree.is_file(Q114_RESULTS_REL):
        q114_issues.append(f"missing saved Q114 receipt {Q114_RESULTS_REL}")
    else:
        try:
            q114_exact_landed_file = prior_tree.sha256(Q114_RESULTS_REL) == LANDED_Q114_RESULTS_SHA256
            parsed114 = prior_tree.read_json(Q114_RESULTS_REL)
            if isinstance(parsed114, dict):
                q114_doc = parsed114
            else:
                q114_issues.append("Q114 receipt root must be a JSON object")
        except Exception as exc:  # noqa: BLE001
            q114_issues.append(f"unparseable Q114 receipt: {exc}")

    slice_payload_status: dict[str, dict[str, Any]] = {
        s: {"state": "intact", "reason": None} for s in SLICE_ORDER
    }

    if q114_doc is not None:
        if q114_doc.get("schema") != "q114-lean-trial-results/v1":
            q114_issues.append(f"unexpected Q114 schema {q114_doc.get('schema')!r}")
        rev = q114_doc.get("revision")
        if not isinstance(rev, dict):
            q114_issues.append("Q114 revision block is missing or not an object")
            rev = {}
        if rev.get("trialRevision") != COMMON_TRIAL_REVISION:
            q114_issues.append(f"unexpected Q114 trialRevision {rev.get('trialRevision')!r}")
        if not rev.get("allObjectsMatch") or not rev.get("workingTreeBytesVerified"):
            q114_issues.append("Q114 revision block does not attest matching trial objects and working-tree bytes")
        if not isinstance(rev.get("gitObjects"), dict) or not isinstance(rev.get("sourceSha256"), dict):
            q114_issues.append("Q114 revision block is missing gitObjects or sourceSha256 maps")

        lean_sec = q114_doc.get("lean")
        if not isinstance(lean_sec, dict):
            q114_issues.append("Q114 lean block is missing or not an object")
            lean_sec = {}

        tool_obj = lean_sec.get("tool")
        if (
            not isinstance(tool_obj, dict)
            or not _clean_str(tool_obj.get("id"))
            or not _clean_str(tool_obj.get("version"))
            or len(_clean_str(tool_obj.get("executableSha256"))) != 64
            or not isinstance(tool_obj.get("tree"), dict)
            or len(_clean_str(tool_obj["tree"].get("sha256"))) != 64
        ):
            q114_issues.append("Q114 lean.tool block is missing or incomplete")

        policy_obj = lean_sec.get("policy")
        if not isinstance(policy_obj, dict) or not isinstance(policy_obj.get("allowed"), list):
            q114_issues.append("Q114 lean.policy block is missing or malformed")
            allowed: set[str] = set()
        else:
            allowed = {a for a in policy_obj["allowed"] if isinstance(a, str)}

        decls = lean_sec.get("declarations")
        if not isinstance(decls, list) or lean_sec.get("checkedCount") != 18 or len(decls) != 18:
            q114_issues.append(
                f"expected 18 checked declarations in Q114 receipt, got {len(decls) if isinstance(decls, list) else type(decls).__name__}"
            )
            decls = decls if isinstance(decls, list) else []
        seen_decl_pairs: set[tuple[str, str]] = set()
        for idx, d in enumerate(decls):
            if not isinstance(d, dict):
                q114_issues.append(f"declaration[{idx}] is not an object")
                continue
            d_name = d.get("name")
            d_mod = d.get("module")
            if not isinstance(d_name, str) or not isinstance(d_mod, str):
                q114_issues.append(f"declaration[{idx}] missing string name/module")
                continue
            pair = (d_name, d_mod)
            if pair in seen_decl_pairs:
                q114_issues.append(f"duplicate checked declaration {pair!r} in Q114 receipt")
            seen_decl_pairs.add(pair)
            deps = d.get("dependencies")
            if not isinstance(deps, dict):
                q114_issues.append(f"declaration {d_name!r} has non-map dependencies={deps!r}")
                continue
            bad_axioms = [
                ax
                for ax, kind in deps.items()
                if not isinstance(ax, str)
                or ax not in allowed
                or kind != "foundational"
                or lean_kernel.dependency(ax, {"allowed": list(allowed)}) != "foundational"
            ]
            if d.get("status") != "checked" or bad_axioms:
                q114_issues.append(f"declaration {d_name!r} not foundational-checked in Q114 receipt")

        neg_all = lean_sec.get("negativeControls") if isinstance(lean_sec.get("negativeControls"), dict) else {}
        neg = neg_all.get("registeredFalseProposition") if isinstance(neg_all.get("registeredFalseProposition"), dict) else {}
        if neg.get("status") != "false proposition rejected":
            q114_issues.append("Q114 registered false proposition control did not reject")
        reg_sha = lean_sec.get("registrationSha256")
        mod_sha = lean_sec.get("modelId")
        if not isinstance(reg_sha, str) or len(reg_sha) != 64:
            q114_issues.append(f"invalid Q114 registrationSha256 {reg_sha!r}")
        if not isinstance(mod_sha, str) or len(mod_sha) != 64:
            q114_issues.append(f"invalid Q114 modelId {mod_sha!r}")
        if prior_tree.is_file(Q114_RECIPE_REL) and isinstance(reg_sha, str) and len(reg_sha) == 64:
            try:
                prior_rec = prior_tree.read_json(Q114_RECIPE_REL)
            except Exception as exc:  # noqa: BLE001
                q114_issues.append(f"unparseable recipe {Q114_RECIPE_REL}: {exc}")
            else:
                if isinstance(prior_rec, dict) and _canonical_digest(prior_rec) == reg_sha:
                    rec_pairs = [
                        (r.get("name"), r.get("module"))
                        for r in (prior_rec.get("declarations") or [])
                        if isinstance(r, dict)
                    ]
                    doc_pairs = [(d.get("name"), d.get("module")) for d in decls if isinstance(d, dict)]
                    if doc_pairs != rec_pairs:
                        q114_issues.append(
                            f"Q114 checked declarations mismatch bound recipe inventory ({doc_pairs} != {rec_pairs})"
                        )

        if not q114_issues:
            q114_lean_payload = {
                "schema": q114_doc.get("schema"),
                "trial": q114_doc.get("trial"),
                "tool": lean_sec.get("tool"),
                "policy": lean_sec.get("policy"),
                "registrationSha256": reg_sha,
                "modelId": mod_sha,
                "checkedCount": lean_sec.get("checkedCount"),
                "declarations": decls,
                "negativeControls": lean_sec.get("negativeControls"),
            }
            try:
                lean_payload_ok = _canonical_digest(q114_lean_payload) == LANDED_Q114_LEAN_PAYLOAD_DIGEST
            except Exception:  # noqa: BLE001
                lean_payload_ok = False
            if not lean_payload_ok:
                slice_payload_status["q114.math_model"] = {
                    "state": "unsupported_variant",
                    "reason": "Saved Q114 `lean` payload differs from the landed Q114 (`3a400fa58ec8`) proof record.",
                }

            disp_rust = q114_doc.get("disposableRust")
            if (
                not isinstance(disp_rust, dict)
                or not isinstance(disp_rust.get("uninstrumented"), dict)
                or not isinstance(disp_rust.get("branchProbe"), dict)
            ):
                missing_parts = [
                    part
                    for part in ("uninstrumented", "branchProbe")
                    if not isinstance(disp_rust, dict) or not isinstance(disp_rust.get(part), dict)
                ]
                for sl in ("q114.export_binding", "q114.sampled_gates"):
                    slice_payload_status[sl] = {
                        "state": "missing_section",
                        "reason": (
                            f"Saved Q114 receipt is missing required `disposableRust` section(s): {missing_parts}."
                        ),
                    }
            else:
                try:
                    rust_payload_ok = (
                        _canonical_digest(_strip_cost_fields(disp_rust)) == LANDED_Q114_RUST_PAYLOAD_DIGEST
                    )
                except Exception:  # noqa: BLE001
                    rust_payload_ok = False
                if not rust_payload_ok:
                    for sl in ("q114.export_binding", "q114.sampled_gates"):
                        slice_payload_status[sl] = {
                            "state": "unsupported_variant",
                            "reason": (
                                "Saved Q114 `disposableRust` export/mutation payload differs from the landed "
                                "Q114 (`3a400fa58ec8`) record; conservatively withholding reuse."
                            ),
                        }

    q118_issues: list[str] = []
    q118_doc: dict[str, Any] | None = None
    q118_exact_landed_file = False
    if not prior_tree.is_file(Q118_RESULTS_REL):
        q118_issues.append(f"missing saved Q118 receipt {Q118_RESULTS_REL}")
    else:
        try:
            q118_exact_landed_file = prior_tree.sha256(Q118_RESULTS_REL) == LANDED_Q118_RESULTS_SHA256
            parsed118 = prior_tree.read_json(Q118_RESULTS_REL)
            if isinstance(parsed118, dict):
                q118_doc = parsed118
            else:
                q118_issues.append("Q118 receipt root must be a JSON object")
        except Exception as exc:  # noqa: BLE001
            q118_issues.append(f"unparseable Q118 receipt: {exc}")

    if q118_doc is not None:
        if q118_doc.get("schema") != "lean-trial-jvm/v2":
            q118_issues.append(f"unexpected Q118 schema {q118_doc.get('schema')!r}")
        if q118_doc.get("probe_status") != "COMPLETE":
            q118_issues.append(f"Q118 probe_status is {q118_doc.get('probe_status')!r}, expected COMPLETE")
        rev_eq = q118_doc.get("revision_equivalence")
        if not isinstance(rev_eq, dict):
            q118_issues.append("Q118 revision_equivalence is missing or not an object")
            rev_eq = {}
        if rev_eq.get("common_trial_revision") != COMMON_TRIAL_REVISION or not rev_eq.get("all_inputs_identical_to_trial_revision"):
            q118_issues.append("Q118 revision_equivalence does not attest trial-revision equivalence")
        if not isinstance(rev_eq.get("git_objects_at_head"), dict):
            q118_issues.append("Q118 revision_equivalence.git_objects_at_head is missing or not an object")
        sample = q118_doc.get("sample") if isinstance(q118_doc.get("sample"), dict) else {}
        lock = q118_doc.get("evidence_lock")
        if not isinstance(lock, dict) or not isinstance(lock.get("source_sha256"), dict) or not isinstance(lock.get("tools"), dict):
            q118_issues.append("Q118 evidence_lock is missing source_sha256 or tools map")
            lock = lock if isinstance(lock, dict) else {}
        if sample.get("total_unique_inputs") != 451 or not _clean_str(sample.get("inputs_sha256")) or sample.get("inputs_sha256") != lock.get("sample_sha256"):
            q118_issues.append("Q118 451-point sample digest mismatch inside receipt")
        dc_root = q118_doc.get("direct_comparison") if isinstance(q118_doc.get("direct_comparison"), dict) else {}
        dc = dc_root.get("production_untouched_cycles_rs") if isinstance(dc_root.get("production_untouched_cycles_rs"), dict) else {}
        for key in ("offset_0", "offset_i64_max"):
            row_obj = dc.get(key) if isinstance(dc.get(key), dict) else {}
            cls_obj = row_obj.get("classification") if isinstance(row_obj.get("classification"), dict) else {}
            cat = cls_obj.get("category")
            if cat != "SAMPLE_AGREEMENT":
                q118_issues.append(f"Q118 direct production {key} category is {cat!r}, expected SAMPLE_AGREEMENT")
        cc_root = q118_doc.get("caller_comparison") if isinstance(q118_doc.get("caller_comparison"), dict) else {}
        prod_checks = cc_root.get("production_checks")
        if not isinstance(prod_checks, list) or len(prod_checks) != 18:
            q118_issues.append(
                f"expected 18 Q118 caller production_checks, got {len(prod_checks) if isinstance(prod_checks, list) else type(prod_checks).__name__}"
            )

        if not q118_issues:
            if not isinstance(q118_doc.get("distinguishing_controls"), dict):
                slice_payload_status["q118.direct_samples"] = {
                    "state": "missing_section",
                    "reason": "Saved Q118 receipt is missing required `distinguishing_controls` block.",
                }
            else:
                try:
                    direct_ok = (
                        _canonical_digest(
                            {
                                "sample": q118_doc.get("sample"),
                                "direct_comparison": q118_doc.get("direct_comparison"),
                                "distinguishing_controls": q118_doc.get("distinguishing_controls"),
                            }
                        )
                        == LANDED_Q118_DIRECT_PAYLOAD_DIGEST
                    )
                except Exception:  # noqa: BLE001
                    direct_ok = False
                if not direct_ok:
                    slice_payload_status["q118.direct_samples"] = {
                        "state": "unsupported_variant",
                        "reason": (
                            "Saved Q118 `sample`/`direct_comparison`/`distinguishing_controls` payload differs "
                            "from the landed Q118 (`ba5139737f9b`) record; conservatively withholding reuse."
                        ),
                    }
            try:
                caller_ok = (
                    _canonical_digest({"caller_comparison": q118_doc.get("caller_comparison")})
                    == LANDED_Q118_CALLER_PAYLOAD_DIGEST
                )
            except Exception:  # noqa: BLE001
                caller_ok = False
            if not caller_ok:
                slice_payload_status["q118.whole_caller"] = {
                    "state": "unsupported_variant",
                    "reason": (
                        "Saved Q118 `caller_comparison` payload differs from the landed Q118 (`ba5139737f9b`) "
                        "record; conservatively withholding reuse."
                    ),
                }

    q114_lean_meta = (q114_doc or {}).get("lean")
    q114_lean_meta = q114_lean_meta if isinstance(q114_lean_meta, dict) else {}
    q118_lock_meta = (q118_doc or {}).get("evidence_lock")
    q118_lock_meta = q118_lock_meta if isinstance(q118_lock_meta, dict) else {}

    return {
        "q114": {
            "retainableAsHistoricalEvidence": len(q114_issues) == 0,
            "exactLandedReceiptSha256Matched": q114_exact_landed_file,
            "landedCommit": Q114_LANDED_COMMIT,
            "pinnedTrialRevision": COMMON_TRIAL_REVISION,
            "modelId": q114_lean_meta.get("modelId"),
            "registrationSha256": q114_lean_meta.get("registrationSha256"),
            "scopeNote": (
                "Universal 2^64 Lean kernel proof on abstract EmittedCircuit parameters (`CycleEncoding` & "
                "`ExportedBridge.rust_export_*`), plus 5-point gate-DAG check (`MIN, -1, 0, 1, MAX`)."
            ),
            "issues": q114_issues,
            "document": q114_doc,
        },
        "q118": {
            "retainableAsHistoricalEvidence": len(q118_issues) == 0,
            "exactLandedReceiptSha256Matched": q118_exact_landed_file,
            "landedCommit": Q118_LANDED_COMMIT,
            "pinnedTrialRevision": COMMON_TRIAL_REVISION,
            "sampleSha256": q118_lock_meta.get("sample_sha256"),
            "pinnedTools": q118_lock_meta.get("tools"),
            "scopeNote": (
                "451 / 2^64 (~2.445e-17) deterministic sample agreement on direct `Blaster::cycled` requests "
                "(non-extrapolable to all 2^64 inputs) plus 18 `Whole`/`Cycles` caller property & witness checks."
            ),
            "issues": q118_issues,
            "document": q118_doc,
        },
        "slicePayloadStatus": slice_payload_status,
    }


def _validate_recipe_against_tree(tree: VirtualTree, recipe: dict[str, Any]) -> None:
    """Validate Lean recipe structure and pins against `tree` without reading global checkout paths."""
    toolchain = tree.read_json(LEAN_TOOLCHAIN_REL)
    policy = tree.read_json(LEAN_POLICY_REL)
    if (
        recipe.get("schema") != "lean-kernel-recipe/v1"
        or recipe.get("policy") != policy.get("id")
        or recipe.get("tool") != toolchain.get("id")
    ):
        raise ValueError("unsupported recipe schema, trust policy, or Lean tool id")
    modules = recipe.get("modules") or []
    declarations = recipe.get("declarations") or []
    names = [m["name"] for m in modules]
    decl_names = [d["name"] for d in declarations]
    if (
        not names
        or not decl_names
        or len(names) != len(set(names))
        or len(decl_names) != len(set(decl_names))
        or not all(lean_kernel.IDENT.fullmatch(n) for n in names + decl_names)
        or any("." not in n for n in decl_names)
        or "Inspect" in names
    ):
        raise ValueError("register distinct fully qualified declarations and module names")
    for idx, mod in enumerate(modules):
        if set(mod.get("imports", [])) - set(names[:idx]):
            raise ValueError("declare local imports before their consumer")
        if ("source" in mod) == ("generator" in mod):
            raise ValueError("register one source or generator for each module")
        if any(not isinstance(u, str) or not lean_kernel.IDENT.fullmatch(u) for u in mod.get("universes", [])):
            raise ValueError("module universes must be Lean identifiers")
    control = recipe.get("control") or {}
    if any(d.get("module") not in names for d in declarations) or control.get("module") not in names:
        raise ValueError("unknown module in declaration or control")
    if any(not isinstance(imp, str) or not lean_kernel.IDENT.fullmatch(imp) for imp in control.get("imports", [])):
        raise ValueError("control imports must be Lean identifiers")


def _compute_lean_ident_inputs(tree: VirtualTree, recipe: dict[str, Any], tool_obj: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": "lean-model-input/v1",
        "recipe": recipe["id"],
        "algorithm": recipe["algorithm"],
        "modules": [{k: v for k, v in m.items() if k != "source"} for m in recipe["modules"]],
        "declarations": recipe["declarations"],
        "control": recipe["control"],
        "parameters": recipe["parameters"],
        "options": ["-j1"],
        "tool": tool_obj,
        "policy": tree.read_json(LEAN_POLICY_REL),
        "validatorSha256": tree.sha256(LEAN_VALIDATOR_REL),
        "inspectorSha256": tree.sha256(LEAN_INSPECT_REL),
    }


def _project_recipe_for_math_model(recipe: dict[str, Any]) -> dict[str, Any]:
    """Project `ident_inputs`-relevant fields of `CycleEncoding` (including `id`, `algorithm`, `parameters`)."""
    cycle_mods = [m for m in recipe.get("modules", []) if m.get("name") == "CycleEncoding"]
    cycle_decls = [d for d in recipe.get("declarations", []) if d.get("module") == "CycleEncoding"]
    return {
        "schema": recipe.get("schema"),
        "id": recipe.get("id"),
        "algorithm": recipe.get("algorithm"),
        "parameters": recipe.get("parameters"),
        "tool": recipe.get("tool"),
        "policy": recipe.get("policy"),
        "modules": [{k: v for k, v in m.items()} for m in cycle_mods],
        "declarations": cycle_decls,
        "control": recipe.get("control"),
    }


def _project_recipe_for_bridge_slice(recipe: dict[str, Any], *, dag_only: bool) -> dict[str, Any]:
    bridge_mods = [m for m in recipe.get("modules", []) if m.get("name") == "ExportedBridge"]
    bridge_decls = [
        d
        for d in recipe.get("declarations", [])
        if d.get("module") == "ExportedBridge"
        and (d.get("name", "").startswith("ExportedBridge.rust_dag_") == dag_only)
    ]
    return {
        "schema": recipe.get("schema"),
        "id": recipe.get("id"),
        "algorithm": recipe.get("algorithm"),
        "parameters": recipe.get("parameters"),
        "tool": recipe.get("tool"),
        "policy": recipe.get("policy"),
        "modules": [{k: v for k, v in m.items()} for m in bridge_mods],
        "declarations": bridge_decls,
    }


def _evaluate_tools(
    q114_doc: dict[str, Any],
    q118_doc: dict[str, Any],
    candidate_tree: VirtualTree | None,
    candidate_tools: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    """Evaluate tool identities (`lean`, `rustc_q114`, `rustc`, `javac`, `jdk`, `satSolver`) offline.

    Cross-checks internal consistency of recorded tool blocks inside Q114/Q118 as well as all
    candidate tool fields (`javaVersion`, `javaRuntimeVersion`, `javaVmName`, `javaVmVersion`,
    `javaVendor`, lock tree digest, `javac`, `rustc`, `lean`, `satSolver`). Any missing, empty,
    or contradictory identity becomes `missing_or_ambiguous` (never a positive decision).
    """
    q114_lean = q114_doc.get("lean") if isinstance(q114_doc.get("lean"), dict) else {}
    expected_lean = q114_lean.get("tool") if isinstance(q114_lean.get("tool"), dict) else {}
    q114_rev = q114_doc.get("revision") if isinstance(q114_doc.get("revision"), dict) else {}
    expected_rustc_q114 = _clean_str(q114_rev.get("rustcVersion"))
    q118_lock = q118_doc.get("evidence_lock") if isinstance(q118_doc.get("evidence_lock"), dict) else {}
    q118_tools = q118_lock.get("tools") if isinstance(q118_lock.get("tools"), dict) else {}
    expected_rustc_q118 = _clean_str(q118_tools.get("rustc"))
    expected_javac = _clean_str(q118_tools.get("javac"))
    expected_jdk = q118_tools.get("jdk")
    expected_jdk_rt_outer = _clean_str(q118_tools.get("java_runtime_version"))
    expected_sat = _clean_str(q118_tools.get("sat_solver"))

    statuses: dict[str, dict[str, Any]] = {}

    if not isinstance(candidate_tools, dict):
        for t_name in ("lean", "rustc_q114", "rustc", "javac", "jdk", "satSolver"):
            statuses[t_name] = {
                "state": "missing_or_ambiguous",
                "reason": f"no explicit candidate tool-identity manifest supplied for `{t_name}` (offline check refuses to assume host tools)",
            }
        return statuses

    # 1. Lean 4.36.0 identity + lock cross-check
    cand_lean = candidate_tools.get("lean")
    if (
        not expected_lean
        or not isinstance(cand_lean, dict)
        or not _clean_str(cand_lean.get("id"))
        or not _clean_str(cand_lean.get("version"))
        or not _clean_str(cand_lean.get("executableSha256"))
        or not isinstance(cand_lean.get("tree"), dict)
    ):
        statuses["lean"] = {
            "state": "missing_or_ambiguous",
            "reason": "recorded or candidate `lean` tool identity is missing required `id`, `version`, `executableSha256`, or `tree` fields",
        }
    else:
        lean_diffs = []
        for field in ("id", "version", "executableSha256", "tree"):
            if cand_lean.get(field) != expected_lean.get(field):
                lean_diffs.append(f"lean.{field}: expected {expected_lean.get(field)!r}, got {cand_lean.get(field)!r}")
        if candidate_tree is not None and candidate_tree.is_file(LEAN_TOOLCHAIN_REL):
            tc = candidate_tree.read_json(LEAN_TOOLCHAIN_REL)
            lock_rel = _norm_rel(_clean_str(tc.get("lock"))) if isinstance(tc, dict) else ""
            if not lock_rel or not candidate_tree.is_file(lock_rel):
                statuses["lean"] = {
                    "state": "missing_or_ambiguous",
                    "reason": f"Lean toolchain lock `{lock_rel}` referenced by `{LEAN_TOOLCHAIN_REL}` is missing",
                }
            else:
                actual_lock_sha = candidate_tree.sha256(lock_rel)
                if actual_lock_sha != tc.get("lockSha256"):
                    lean_diffs.append(
                        f"toolchain.json lockSha256 mismatch ({tc.get('lockSha256')} != {actual_lock_sha})"
                    )
                lock_doc = candidate_tree.read_json(lock_rel)
                if not isinstance(lock_doc, dict) or lock_doc.get("state") != "pinned" or lock_doc.get("problems"):
                    statuses["lean"] = {
                        "state": "missing_or_ambiguous",
                        "reason": f"input lock `{lock_rel}` is not cleanly pinned (state={(lock_doc if isinstance(lock_doc, dict) else {}).get('state')!r})",
                    }
                else:
                    matching = [
                        e
                        for e in (lock_doc.get("entries") or [])
                        if isinstance(e, dict) and e.get("id") == tc.get("id")
                    ]
                    if len(matching) != 1:
                        statuses["lean"] = {
                            "state": "missing_or_ambiguous",
                            "reason": f"input lock `{lock_rel}` lacks unique entry for {tc.get('id')!r}",
                        }
                    elif matching[0].get("tree") != cand_lean.get("tree"):
                        lean_diffs.append(
                            f"input-lock tree {matching[0].get('tree')!r} != candidate lean.tree {cand_lean.get('tree')!r}"
                        )
        if "lean" not in statuses:
            statuses["lean"] = (
                {"state": "changed", "reason": "; ".join(lean_diffs)}
                if lean_diffs
                else {"state": "agreed", "reason": f"pinned {expected_lean['id']} ({expected_lean['executableSha256'][:12]}) matched"}
            )

    # 2. rustc identity (checked separately against Q114 `revision.rustcVersion` and Q118 `evidence_lock.tools.rustc`,
    #    plus lock/tree consistency against `input-lock.json` whenever `lockId` or `treeSha256` is supplied)
    cand_rustc = candidate_tools.get("rustc")
    rustc_ver = (
        _clean_str(cand_rustc.get("version"))
        if isinstance(cand_rustc, dict)
        else _clean_str(cand_rustc)
    )
    rustc_lock_issue = (
        _check_tool_lock_tree(candidate_tree, cand_rustc, tool_label="rustc")
        if isinstance(cand_rustc, dict)
        else None
    )
    for key_name, rec_ver in (("rustc_q114", expected_rustc_q114), ("rustc", expected_rustc_q118)):
        if not rec_ver:
            statuses[key_name] = {
                "state": "missing_or_ambiguous",
                "reason": f"recorded `{key_name}` identity is missing in saved receipt",
            }
        elif not rustc_ver or rustc_ver.lower() in ("unknown", "ambiguous"):
            statuses[key_name] = {
                "state": "missing_or_ambiguous",
                "reason": "candidate `rustc` version identity is missing or ambiguous",
            }
        elif rustc_lock_issue is not None:
            statuses[key_name] = {
                "state": "missing_or_ambiguous",
                "reason": rustc_lock_issue,
            }
        elif rustc_ver != rec_ver:
            statuses[key_name] = {
                "state": "changed",
                "reason": f"rustc changed: recorded {rec_ver!r} -> candidate {rustc_ver!r}",
            }
        else:
            statuses[key_name] = {"state": "agreed", "reason": f"rustc matched ({rec_ver})"}

    # 3. javac identity
    cand_javac = candidate_tools.get("javac")
    javac_ver = (
        _clean_str(cand_javac.get("version"))
        if isinstance(cand_javac, dict)
        else _clean_str(cand_javac)
    )
    if not expected_javac:
        statuses["javac"] = {
            "state": "missing_or_ambiguous",
            "reason": "recorded `evidence_lock.tools.javac` is missing in Q118 receipt",
        }
    elif not javac_ver or javac_ver.lower() in ("unknown", "ambiguous"):
        statuses["javac"] = {
            "state": "missing_or_ambiguous",
            "reason": "candidate `javac` version identity is missing or ambiguous",
        }
    elif javac_ver != expected_javac:
        statuses["javac"] = {
            "state": "changed",
            "reason": f"javac changed: recorded {expected_javac!r} -> candidate {javac_ver!r}",
        }
    else:
        statuses["javac"] = {"state": "agreed", "reason": f"javac matched ({expected_javac})"}

    # 4. JDK runtime & VM/vendor identity (cross-checking Q118's outer vs nested recorded JDK fields AND candidate fields)
    rec_jdk_contradictions = _check_q118_recorded_jdk_consistency(q118_doc)
    cand_jdk = candidate_tools.get("jdk")
    if rec_jdk_contradictions:
        statuses["jdk"] = {
            "state": "missing_or_ambiguous",
            "reason": "contradictory or incomplete recorded JDK identity in Q118 receipt: "
            + "; ".join(rec_jdk_contradictions),
        }
    elif not isinstance(cand_jdk, dict):
        statuses["jdk"] = {
            "state": "missing_or_ambiguous",
            "reason": "candidate `jdk` identity object is missing",
        }
    else:
        assert isinstance(expected_jdk, dict)
        required_cand_jdk_fields = (
            ("javaVersion", "java_version"),
            ("javaRuntimeVersion", "java_runtime_version"),
            ("javaVmName", "java_vm_name"),
            ("javaVmVersion", "java_vm_version"),
            ("javaVendor", "java_vendor"),
        )
        missing_cand_fields = [
            c_key
            for c_key, _ in required_cand_jdk_fields
            if not _clean_str(cand_jdk.get(c_key))
            or _clean_str(cand_jdk.get(c_key)).lower() in ("unknown", "ambiguous")
        ]
        if missing_cand_fields:
            statuses["jdk"] = {
                "state": "missing_or_ambiguous",
                "reason": f"candidate `jdk` is missing or ambiguous on required field(s): {missing_cand_fields}",
            }
        else:
            j_ver = _clean_str(cand_jdk.get("javaVersion"))
            rt_ver = _clean_str(cand_jdk.get("javaRuntimeVersion"))
            vm_ver = _clean_str(cand_jdk.get("javaVmVersion"))
            if not rt_ver.startswith(j_ver) or not vm_ver.startswith(j_ver) or rt_ver != vm_ver:
                statuses["jdk"] = {
                    "state": "missing_or_ambiguous",
                    "reason": (
                        f"conflicting candidate JDK version fields: javaVersion={j_ver!r}, "
                        f"javaRuntimeVersion={rt_ver!r}, javaVmVersion={vm_ver!r}"
                    ),
                }
            else:
                jdk_diffs = []
                for c_key, r_key in required_cand_jdk_fields:
                    c_val = _clean_str(cand_jdk.get(c_key))
                    r_val = _clean_str(expected_jdk.get(r_key))
                    if c_val != r_val:
                        jdk_diffs.append(f"jdk.{c_key}: recorded {r_val!r} -> candidate {c_val!r}")
                if rt_ver != expected_jdk_rt_outer:
                    jdk_diffs.append(
                        f"tools.java_runtime_version: recorded {expected_jdk_rt_outer!r} -> candidate {rt_ver!r}"
                    )
                jdk_lock_issue = _check_tool_lock_tree(candidate_tree, cand_jdk, tool_label="jdk")
                if jdk_lock_issue is not None:
                    statuses["jdk"] = {
                        "state": "missing_or_ambiguous",
                        "reason": jdk_lock_issue,
                    }
                if "jdk" not in statuses:
                    statuses["jdk"] = (
                        {"state": "changed", "reason": "; ".join(jdk_diffs)}
                        if jdk_diffs
                        else {
                            "state": "agreed",
                            "reason": f"JDK matched ({expected_jdk_rt_outer}, {expected_jdk['java_vendor']}, {expected_jdk['java_vm_name']})",
                        }
                    )

    # 5. Bundled SAT solver signature
    cand_sat = candidate_tools.get("satSolver")
    sat_sig = (
        _clean_str(cand_sat.get("signature"))
        if isinstance(cand_sat, dict)
        else _clean_str(cand_sat)
    )
    if not expected_sat or not sat_sig or sat_sig.lower() in ("unknown", "ambiguous"):
        statuses["satSolver"] = {
            "state": "missing_or_ambiguous",
            "reason": "recorded or candidate `satSolver` identity is missing or ambiguous",
        }
    elif sat_sig != expected_sat:
        statuses["satSolver"] = {
            "state": "changed",
            "reason": f"SAT solver changed: recorded {expected_sat!r} -> candidate {sat_sig!r}",
        }
    else:
        statuses["satSolver"] = {"state": "agreed", "reason": f"SAT solver matched ({expected_sat})"}

    return statuses


def _check_q118_recorded_jdk_consistency(q118_doc: dict[str, Any]) -> list[str]:
    """Cross-check outer `tools.java_runtime_version`, nested `tools.jdk`, and run-level `jdk` records in Q118."""
    issues: list[str] = []
    lock = q118_doc.get("evidence_lock") if isinstance(q118_doc.get("evidence_lock"), dict) else {}
    tools = lock.get("tools") if isinstance(lock.get("tools"), dict) else {}
    outer_rt = _clean_str(tools.get("java_runtime_version"))
    rec_jdk = tools.get("jdk")
    if not outer_rt:
        issues.append("missing outer tools.java_runtime_version")
    if not isinstance(rec_jdk, dict):
        issues.append("missing nested tools.jdk object")
        return issues
    for req_key in ("java_version", "java_runtime_version", "java_vm_name", "java_vm_version", "java_vendor"):
        if not _clean_str(rec_jdk.get(req_key)):
            issues.append(f"missing tools.jdk.{req_key}")
    if issues:
        return issues
    nested_rt = _clean_str(rec_jdk.get("java_runtime_version"))
    nested_jv = _clean_str(rec_jdk.get("java_version"))
    nested_vmv = _clean_str(rec_jdk.get("java_vm_version"))
    if outer_rt != nested_rt:
        issues.append(
            f"outer tools.java_runtime_version={outer_rt!r} != nested tools.jdk.java_runtime_version={nested_rt!r}"
        )
    if not nested_rt.startswith(nested_jv) or nested_vmv != nested_rt:
        issues.append(
            f"inconsistent nested tools.jdk versions (java_version={nested_jv!r}, java_runtime_version={nested_rt!r}, java_vm_version={nested_vmv!r})"
        )
    # Also check embedded `jdk` blocks in direct_comparison and caller_comparison
    embedded_jdks: list[tuple[str, Any]] = [
        (
            "caller_comparison.jvm_direct_observations.jdk",
            ((q118_doc.get("caller_comparison") or {}).get("jvm_direct_observations") or {}).get("jdk"),
        ),
    ]
    dc_prod = ((q118_doc.get("direct_comparison") or {}).get("production_untouched_cycles_rs")) or {}
    for req_label in ("offset_0", "offset_i64_max"):
        embedded_jdks.append(
            (
                f"direct_comparison.production_untouched_cycles_rs.{req_label}.jvm_reference.jdk",
                ((dc_prod.get(req_label) or {}).get("jvm_reference") or {}).get("jdk"),
            )
        )
    for loc, blk in embedded_jdks:
        if isinstance(blk, dict):
            for k in ("java_version", "java_runtime_version", "java_vm_name", "java_vm_version", "java_vendor"):
                if blk.get(k) != rec_jdk.get(k):
                    issues.append(f"{loc}.{k}={blk.get(k)!r} != tools.jdk.{k}={rec_jdk.get(k)!r}")
    return issues


def _check_tool_lock_tree(tree: VirtualTree | None, cand_tool: dict[str, Any], *, tool_label: str) -> str | None:
    """Validate optional `lockId` / `treeSha256` fields on a candidate tool manifest against `input-lock.json`.

    Returns an explanation string when the supplied lock/tree fields are incomplete, unresolvable, or
    contradict the pinned `input-lock.json` entry (blocking positive reuse as `missing_or_ambiguous`),
    or `None` when consistent.
    """
    has_lock_key = "lockId" in cand_tool and cand_tool.get("lockId") is not None
    has_tree_key = "treeSha256" in cand_tool and cand_tool.get("treeSha256") is not None
    if not has_lock_key and not has_tree_key:
        return None
    lock_id = _clean_str(cand_tool.get("lockId"))
    tree_sha = _clean_str(cand_tool.get("treeSha256"))
    if not lock_id or not tree_sha:
        return (
            f"candidate `{tool_label}` supplies incomplete lock/tree identity "
            f"(lockId={cand_tool.get('lockId')!r}, treeSha256={cand_tool.get('treeSha256')!r})"
        )
    if tree is None:
        return f"cannot verify candidate `{tool_label}.lockId` {lock_id!r} without a repository tree"
    lock_rel = DEFAULT_INPUT_LOCK_REL
    if tree.is_file(LEAN_TOOLCHAIN_REL):
        tc_obj = tree.read_json(LEAN_TOOLCHAIN_REL)
        if isinstance(tc_obj, dict):
            lock_rel = _norm_rel(_clean_str(tc_obj.get("lock")) or DEFAULT_INPUT_LOCK_REL)
    if not lock_rel or not tree.is_file(lock_rel):
        return f"input lock `{lock_rel}` needed to verify `{tool_label}.lockId` {lock_id!r} is missing"
    lock_doc = tree.read_json(lock_rel)
    if not isinstance(lock_doc, dict) or lock_doc.get("state") != "pinned" or lock_doc.get("problems"):
        return f"input lock `{lock_rel}` is not cleanly pinned for `{tool_label}.lockId` {lock_id!r}"
    matches = [
        e for e in (lock_doc.get("entries") or []) if isinstance(e, dict) and e.get("id") == lock_id
    ]
    if len(matches) != 1:
        return f"candidate `{tool_label}.lockId` {lock_id!r} could not be uniquely resolved in `{lock_rel}`"
    pinned_tree_sha = _clean_str((matches[0].get("tree") or {}).get("sha256")) if isinstance(matches[0].get("tree"), dict) else ""
    if pinned_tree_sha != tree_sha:
        return (
            f"contradictory candidate `{tool_label}` lock/tree identity: `{lock_id}` pins tree "
            f"{pinned_tree_sha[:12]}... in `{lock_rel}`, but candidate `{tool_label}.treeSha256` is {tree_sha[:12]}..."
        )
    return None


def _collect_receipt_pin_divergences(
    target_tree: VirtualTree,
    hint_tree: VirtualTree,
    q114_doc: dict[str, Any],
    q118_doc: dict[str, Any],
) -> dict[str, Any]:
    """Cross-check `target_tree` against Q114 and Q118 cryptographic pins independently (never overwriting)."""
    q114_changed: set[str] = set()
    q114_removed: set[str] = set()
    q118_changed: set[str] = set()
    q118_removed: set[str] = set()
    cross_conflicts: list[dict[str, Any]] = []

    q114_rev = q114_doc.get("revision") if isinstance(q114_doc.get("revision"), dict) else {}
    q114_sha_map = q114_rev.get("sourceSha256") if isinstance(q114_rev.get("sourceSha256"), dict) else {}
    q114_git_map = q114_rev.get("gitObjects") if isinstance(q114_rev.get("gitObjects"), dict) else {}
    q114_lean = q114_doc.get("lean") if isinstance(q114_doc.get("lean"), dict) else {}
    q114_tool = q114_lean.get("tool") if isinstance(q114_lean.get("tool"), dict) else {}

    q118_lock = q118_doc.get("evidence_lock") if isinstance(q118_doc.get("evidence_lock"), dict) else {}
    q118_sha_map = q118_lock.get("source_sha256") if isinstance(q118_lock.get("source_sha256"), dict) else {}
    q118_rev_eq = (
        q118_doc.get("revision_equivalence")
        if isinstance(q118_doc.get("revision_equivalence"), dict)
        else {}
    )
    q118_git_map = (
        q118_rev_eq.get("git_objects_at_head")
        if isinstance(q118_rev_eq.get("git_objects_at_head"), dict)
        else {}
    )

    # 1. Q114 SHA-256 pins (checked independently of Q118)
    for p_rel, exp_sha in q114_sha_map.items():
        if not target_tree.is_file(p_rel):
            q114_removed.add(p_rel)
        elif not isinstance(exp_sha, str) or target_tree.sha256(p_rel) != exp_sha:
            q114_changed.add(p_rel)

    # 2. Q118 SHA-256 pins (checked independently of Q114)
    for p_rel, exp_sha in q118_sha_map.items():
        if not target_tree.is_file(p_rel):
            q118_removed.add(p_rel)
        elif not isinstance(exp_sha, str) or target_tree.sha256(p_rel) != exp_sha:
            q118_changed.add(p_rel)

    # 3. Lean recipe, modules, policy, toolchain, and modelId pins (for Q114)
    if target_tree.is_file(Q114_RECIPE_REL):
        try:
            rec_doc = target_tree.read_json(Q114_RECIPE_REL)
        except Exception:  # noqa: BLE001
            q114_changed.add(Q114_RECIPE_REL)
            rec_doc = None
        if isinstance(rec_doc, dict):
            for mod in rec_doc.get("modules") or []:
                if isinstance(mod, dict) and isinstance(mod.get("source"), str):
                    m_rel = _norm_rel(mod["source"])
                    m_sha = mod.get("sha256")
                    if not target_tree.is_file(m_rel):
                        q114_removed.add(m_rel)
                    elif not isinstance(m_sha, str) or target_tree.sha256(m_rel) != m_sha:
                        q114_changed.add(m_rel)
    else:
        q114_removed.add(Q114_RECIPE_REL)
        rec_doc = None

    if target_tree.is_file(LEAN_POLICY_REL):
        if target_tree.read_json(LEAN_POLICY_REL) != q114_lean.get("policy"):
            q114_changed.add(LEAN_POLICY_REL)
    else:
        q114_removed.add(LEAN_POLICY_REL)

    if not target_tree.is_file(LEAN_TOOLCHAIN_REL):
        q114_removed.add(LEAN_TOOLCHAIN_REL)
    else:
        tc_doc = target_tree.read_json(LEAN_TOOLCHAIN_REL)
        if not isinstance(tc_doc, dict) or tc_doc.get("id") != q114_tool.get("id") or tc_doc.get("executableSha256") != q114_tool.get("executableSha256"):
            q114_changed.add(LEAN_TOOLCHAIN_REL)
        lock_rel = _norm_rel(_clean_str(tc_doc.get("lock")) or DEFAULT_INPUT_LOCK_REL) if isinstance(tc_doc, dict) else DEFAULT_INPUT_LOCK_REL
        if not lock_rel or not target_tree.is_file(lock_rel):
            q114_removed.add(lock_rel or DEFAULT_INPUT_LOCK_REL)
        elif isinstance(tc_doc, dict) and target_tree.sha256(lock_rel) != tc_doc.get("lockSha256"):
            q114_changed.add(lock_rel)

    for k_rel in (LEAN_INSPECT_REL, LEAN_VALIDATOR_REL):
        if not target_tree.is_file(k_rel):
            q114_removed.add(k_rel)

    if isinstance(rec_doc, dict):
        if _canonical_digest(rec_doc) != q114_lean.get("registrationSha256"):
            q114_changed.add(Q114_RECIPE_REL)
        elif (
            q114_tool
            and target_tree.is_file(LEAN_POLICY_REL)
            and target_tree.is_file(LEAN_INSPECT_REL)
            and target_tree.is_file(LEAN_VALIDATOR_REL)
        ):
            ident_obj = _compute_lean_ident_inputs(target_tree, rec_doc, q114_tool)
            if _canonical_digest(ident_obj) != q114_lean.get("modelId"):
                for k_rel in (LEAN_INSPECT_REL, LEAN_VALIDATOR_REL):
                    if hint_tree.is_file(k_rel) and target_tree.sha256(k_rel) != hint_tree.sha256(k_rel):
                        q114_changed.add(k_rel)
                if not ({LEAN_INSPECT_REL, LEAN_VALIDATOR_REL, LEAN_POLICY_REL} & q114_changed):
                    q114_changed.update({LEAN_INSPECT_REL, LEAN_VALIDATOR_REL})

    # 4. Q114 Git tree/blob pins (checked independently of Q118, including internal field consistency)
    for rel_key, obj in q114_git_map.items():
        exp_sha1 = obj.get("expected") if isinstance(obj, dict) else None
        internal_ok = (
            isinstance(obj, dict)
            and isinstance(exp_sha1, str)
            and obj.get("matched") is True
            and all(
                obj.get(f) in (None, exp_sha1)
                for f in ("inWorkingTree", "atWorkspaceBase", "atTrialRevision")
            )
        )
        if not target_tree.exists(rel_key):
            q114_removed.add("lib/src/lib.rs" if rel_key == "lib/src" else rel_key)
        elif not internal_ok or target_tree.git_object_sha1(rel_key) != exp_sha1:
            q114_changed.add("lib/src/<dirty-vs-receipt-tree-pin>" if rel_key == "lib/src" else rel_key)

    # 5. Q118 Git tree/blob pins (checked independently of Q114 — never masked by Q114!)
    for rel_key, exp_sha1 in q118_git_map.items():
        if not target_tree.exists(rel_key):
            q118_removed.add("lib/src/lib.rs" if rel_key == "lib/src" else rel_key)
        elif not isinstance(exp_sha1, str) or target_tree.git_object_sha1(rel_key) != exp_sha1:
            q118_changed.add("lib/src/<dirty-vs-receipt-tree-pin>" if rel_key == "lib/src" else rel_key)

    # 6. Cross-receipt pin conflict detection when both receipts name the same common trial revision
    if (
        q114_rev.get("trialRevision") == COMMON_TRIAL_REVISION
        and q118_rev_eq.get("common_trial_revision") == COMMON_TRIAL_REVISION
    ):
        for shared_sha_path in sorted(set(q114_sha_map) & set(q118_sha_map)):
            v114 = q114_sha_map.get(shared_sha_path)
            v118 = q118_sha_map.get(shared_sha_path)
            if v114 != v118:
                cross_conflicts.append(
                    {
                        "kind": "sourceSha256",
                        "path": shared_sha_path,
                        "commonTrialRevision": COMMON_TRIAL_REVISION,
                        "q114Value": v114,
                        "q118Value": v118,
                    }
                )
        for shared_git_path in sorted(set(q114_git_map) & set(q118_git_map)):
            g114_obj = q114_git_map.get(shared_git_path)
            v114 = g114_obj.get("expected") if isinstance(g114_obj, dict) else g114_obj
            v118 = q118_git_map.get(shared_git_path)
            if v114 != v118:
                cross_conflicts.append(
                    {
                        "kind": "gitObjectSha1",
                        "path": shared_git_path,
                        "commonTrialRevision": COMMON_TRIAL_REVISION,
                        "q114Value": v114,
                        "q118Value": v118,
                    }
                )

    return {
        "q114Changed": q114_changed,
        "q114Removed": q114_removed,
        "q118Changed": q118_changed,
        "q118Removed": q118_removed,
        "crossReceiptPinConflicts": cross_conflicts,
    }


def simulate_existing_freshness_checks(
    q114_doc: dict[str, Any],
    q118_doc: dict[str, Any],
    *,
    prior_tree: VirtualTree,
    candidate_tree: VirtualTree | None,
    change_set: dict[str, Any] | None,
    candidate_tools: dict[str, Any] | None,
) -> dict[str, Any]:
    """Evaluate what Q114's `verify_trial_revision`+`lean_kernel` and Q118's `verify_evidence_freshness` see."""
    q114_rev = q114_doc.get("revision") if isinstance(q114_doc.get("revision"), dict) else {}
    q114_git_raw = q114_rev.get("gitObjects") if isinstance(q114_rev.get("gitObjects"), dict) else {}
    q114_git_expected = {
        k: v.get("expected") for k, v in q114_git_raw.items() if isinstance(v, dict) and isinstance(v.get("expected"), str)
    }
    q114_sha_expected = dict(q114_rev.get("sourceSha256") if isinstance(q114_rev.get("sourceSha256"), dict) else {})
    q118_lock = q118_doc.get("evidence_lock") if isinstance(q118_doc.get("evidence_lock"), dict) else {}
    q118_sha_expected = dict(q118_lock.get("source_sha256") if isinstance(q118_lock.get("source_sha256"), dict) else {})
    q114_lean = q114_doc.get("lean") if isinstance(q114_doc.get("lean"), dict) else {}
    q118_tools = q118_lock.get("tools") if isinstance(q118_lock.get("tools"), dict) else {}

    def path_state(rel: str, expected_sha256: str | None = None) -> str:
        if candidate_tree is not None:
            if not candidate_tree.exists(rel):
                return "missing"
            if expected_sha256 is not None and candidate_tree.is_file(rel):
                return "agreed" if candidate_tree.sha256(rel) == expected_sha256 else "changed"
            return "present"
        assert change_set is not None
        removed = {_norm_rel(p) for p in change_set.get("removedPaths", [])}
        changed = {_norm_rel(p) for p in change_set.get("changedPaths", [])} | {
            _norm_rel(p) for p in change_set.get("addedPaths", [])
        }
        if rel in removed or any(rel.startswith(r + "/") for r in removed if r) or not prior_tree.exists(rel):
            return "missing"
        if (
            rel in changed
            or any(c.startswith(rel + "/") for c in changed if rel)
            or any(rel.startswith(c + "/") for c in changed if c)
        ):
            return "changed"
        if expected_sha256 is not None and prior_tree.is_file(rel) and prior_tree.sha256(rel) != expected_sha256:
            return "changed"
        return "agreed"

    # Q114 `verify_trial_revision` simulation
    q114_rev_triggers: list[str] = []
    for rel, exp_git in q114_git_expected.items():
        if candidate_tree is not None:
            if not candidate_tree.exists(rel):
                q114_rev_triggers.append(f"missing_git_object:{rel}")
            elif candidate_tree.git_object_sha1(rel) != exp_git:
                q114_rev_triggers.append(f"git_object_mismatch:{rel}")
        else:
            st = path_state(rel)
            if st != "agreed":
                q114_rev_triggers.append(f"{st}:{rel}")
            elif prior_tree.exists(rel) and prior_tree.git_object_sha1(rel) != exp_git:
                q114_rev_triggers.append(f"git_object_mismatch:{rel}")
    for rel, exp_sha in q114_sha_expected.items():
        st = path_state(rel, exp_sha)
        if st != "agreed":
            q114_rev_triggers.append(f"{st}_sha256:{rel}")

    # Q114 `lean_kernel` pin check simulation
    q114_lean_triggers: list[str] = []
    active_tree = candidate_tree if candidate_tree is not None else prior_tree
    for rel in (
        Q114_RECIPE_REL,
        Q114_CYCLE_LEAN_REL,
        Q114_BRIDGE_LEAN_REL,
        LEAN_POLICY_REL,
        LEAN_INSPECT_REL,
        LEAN_VALIDATOR_REL,
        LEAN_TOOLCHAIN_REL,
    ):
        st = path_state(rel) if candidate_tree is None else ("agreed" if active_tree.is_file(rel) else "missing")
        if st == "missing" or not active_tree.is_file(rel):
            q114_lean_triggers.append(f"missing_lean_input:{rel}")
        elif candidate_tree is None and st == "changed":
            q114_lean_triggers.append(f"changed_lean_input:{rel}")
    if not q114_lean_triggers:
        cand_recipe = active_tree.read_json(Q114_RECIPE_REL)
        try:
            _validate_recipe_against_tree(active_tree, cand_recipe)
        except Exception as exc:  # noqa: BLE001
            q114_lean_triggers.append(f"recipe_invalid:{exc}")
        for mod in cand_recipe.get("modules", []):
            m_rel = _norm_rel(mod["source"])
            if not active_tree.is_file(m_rel):
                q114_lean_triggers.append(f"missing_module:{m_rel}")
            elif active_tree.sha256(m_rel) != mod.get("sha256"):
                q114_lean_triggers.append(f"stale_module_digest:{m_rel}")
        cand_lean_tool = candidate_tools.get("lean") if isinstance(candidate_tools, dict) else None
        if isinstance(cand_lean_tool, dict) and all(
            k in cand_lean_tool for k in ("id", "version", "executableSha256", "tree")
        ):
            cand_model_id = _canonical_digest(_compute_lean_ident_inputs(active_tree, cand_recipe, cand_lean_tool))
            if cand_model_id != q114_lean.get("modelId"):
                q114_lean_triggers.append(f"modelId_changed:{cand_model_id[:12]}")
        else:
            q114_lean_triggers.append("lean_tool_unavailable_or_ambiguous")
        cand_reg = _canonical_digest(cand_recipe)
        if cand_reg != q114_lean.get("registrationSha256"):
            q114_lean_triggers.append(f"registrationSha256_changed:{cand_reg[:12]}")

    # Q118 `verify_evidence_freshness` EXACT simulation (preserving its 13-file list, outer-only JDK string, and `if actual_jdk:` bug!)
    q118_triggers: list[str] = []
    for rel, exp_sha in q118_sha_expected.items():
        st = path_state(rel, exp_sha)
        if st == "missing":
            q118_triggers.append(f"missing:{rel}")
        elif st == "changed":
            q118_triggers.append(f"source_changed:{rel}")

    cand_jdk_rt = ""
    cand_rustc_v = ""
    if isinstance(candidate_tools, dict):
        jdk_obj = candidate_tools.get("jdk")
        if isinstance(jdk_obj, dict):
            cand_jdk_rt = _clean_str(jdk_obj.get("javaRuntimeVersion"))
        rustc_obj = candidate_tools.get("rustc")
        if isinstance(rustc_obj, dict):
            cand_rustc_v = _clean_str(rustc_obj.get("version"))
        elif isinstance(rustc_obj, str):
            cand_rustc_v = _clean_str(rustc_obj)

    rec_jdk_rt = _clean_str(q118_tools.get("java_runtime_version"))
    rec_rustc = _clean_str(q118_tools.get("rustc"))
    if cand_jdk_rt and cand_jdk_rt != rec_jdk_rt:
        q118_triggers.append(f"jdk_changed:{rec_jdk_rt} -> {cand_jdk_rt}")
    if cand_rustc_v and cand_rustc_v != rec_rustc:
        q118_triggers.append(f"rustc_changed:{rec_rustc} -> {cand_rustc_v}")

    unchecked_lib_tree_match: bool | None = None
    actual_lib_tree_sha: str | None = None
    if candidate_tree is not None and candidate_tree.exists("lib"):
        actual_lib_tree_sha = candidate_tree.lib_tree_manifest_sha256()
        unchecked_lib_tree_match = (
            actual_lib_tree_sha == q118_lock.get("checkout_lib_tree_sha256")
        )

    return {
        "q114VerifyTrialRevision": {
            "status": "REJECTED" if q114_rev_triggers else "PASSED",
            "triggers": q114_rev_triggers,
        },
        "q114LeanKernelPins": {
            "status": "REJECTED" if q114_lean_triggers else "PASSED",
            "triggers": q114_lean_triggers,
        },
        "q118VerifyEvidenceFreshness": {
            "status": "STALE_EVIDENCE" if q118_triggers else "FRESH",
            "recheckRequired": bool(q118_triggers),
            "triggers": q118_triggers,
            "uncheckedCheckoutLibTreeSha256Matched": unchecked_lib_tree_match,
            "actualCheckoutLibTreeSha256": actual_lib_tree_sha,
            "recordedCheckoutLibTreeSha256": q118_lock.get("checkout_lib_tree_sha256"),
        },
    }


def settling_check_spec(slice_id: str, q114_doc: dict[str, Any], q118_doc: dict[str, Any]) -> dict[str, Any]:
    """Return exact inputs, scratch-preserving command, expected observation, authority level, and measured budget."""
    q114_lean = q114_doc.get("lean") if isinstance(q114_doc.get("lean"), dict) else {}
    q114_costs = q114_lean.get("costs") if isinstance(q114_lean.get("costs"), dict) else {}
    q114_rust = q114_doc.get("disposableRust") if isinstance(q114_doc.get("disposableRust"), dict) else {}
    q118_costs = q118_doc.get("costs") if isinstance(q118_doc.get("costs"), dict) else {}

    if slice_id == "q114.math_model":
        return {
            "authority": "inline_capped_probe_5m_4g (and Filip proof intake before admitting new theorem/policy pins)",
            "inputs": [
                Q114_RECIPE_REL,
                Q114_CYCLE_LEAN_REL,
                LEAN_POLICY_REL,
                LEAN_INSPECT_REL,
                LEAN_VALIDATOR_REL,
                LEAN_TOOLCHAIN_REL,
                f"{DEFAULT_INPUT_LOCK_REL} (tool:lean-4.36.0)",
            ],
            "command": (
                "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 "
                "choom -n 500 -- timeout 300 "
                "python3 -B -c 'import os, sys; from pathlib import Path; sys.path.insert(0, \"lib/python\"); "
                "import lean_kernel as k; base = Path(os.environ.get(\"TMPDIR\") or (Path.home() / \".cache/in-the-loop\")); "
                "out = base / \"q143-lean-kernel-check\"; "
                "rec = k.check(k.load(Path(\"verification/experiments/lean-trial-lean/cycle-encoding.lean-recipe.json\")), out); "
                "raise SystemExit(0 if rec[\"firstBlocker\"] is None and rec[\"control\"][\"status\"] == \"false proposition rejected\" else 1)'"
            ),
            "prerequisiteNote": (
                "`check_trial.py --verify` checks hardcoded original `3452baff5660` commit and working-tree pins up front "
                "and prints summary keys (`status`, `mode`, `checkedDeclarations`, `modelId`, timings — without "
                "`registeredFalseProposition.status` in stdout JSON), so evaluating a changed Lean candidate without "
                "modifying landed Q114 artifacts runs `lean_kernel.check` into fresh scratch (`out / 'model.json'`)."
            ),
            "expectedObservation": (
                "Scratch `model.json` under `${TMPDIR:-$HOME/.cache/in-the-loop}/q143-lean-kernel-check/model.json` "
                "with `run == 'completed'`, `firstBlocker == null`, `control.status == 'false proposition rejected'`, "
                "and all 11 `CycleEncoding.*` declarations `status == 'checked'` using only `foundational-v1` axioms."
            ),
            "resources": {
                "wallSeconds": q114_costs.get("initialFullKernelCheckSeconds", 45.48),
                "warmInspectSeconds": q114_costs.get("warmPrecompiledInspectSeconds", 2.72),
                "peakRssMiB": round(q114_costs.get("initialFullKernelCheckPeakKiB", 1626792) / 1024.0, 2),
                "cap": "5 min wall, 4 GiB RAM, 0 swap, choom -n 500",
            },
        }
    if slice_id in ("q114.export_binding", "q114.sampled_gates"):
        target_note = (
            "all 5 `ExportedBridge.rust_export_*` declarations `checked` and disposable Rust circuit/branch/refusal "
            "exports matching `ExportedBridge.lean`"
            if slice_id == "q114.export_binding"
            else "both `ExportedBridge.rust_dag_five_points_*` declarations `checked` and 803-gate Boolean DAGs "
            "in `ExportedBridge.lean` matching uninstrumented + branch-probed `Blaster.defs`"
        )
        uninst_obj = q114_rust.get("uninstrumented") if isinstance(q114_rust.get("uninstrumented"), dict) else {}
        uninst_cost = uninst_obj.get("cost") if isinstance(uninst_obj.get("cost"), dict) else {}
        bp_obj = q114_rust.get("branchProbe") if isinstance(q114_rust.get("branchProbe"), dict) else {}
        bp_cost = bp_obj.get("cost") if isinstance(bp_obj.get("cost"), dict) else {}
        return {
            "authority": "inline_capped_probe_5m_4g + Filip proof intake for updated candidate pins (run in scratch copy to preserve landed Q114 files)",
            "inputs": [
                "lib/Cargo.toml",
                "lib/Cargo.lock",
                "lib/src/**",
                "lib/models/**",
                "lib/solvers/bitwuzla/build.json",
                Q114_DRIVER_REL,
                Q114_BRIDGE_LEAN_REL,
                Q114_CYCLE_LEAN_REL,
                Q114_RECIPE_REL,
            ],
            "command": (
                "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 "
                "choom -n 500 -- timeout 300 "
                "python3 \"${TMPDIR:-$HOME/.cache/in-the-loop}/q143-q114-candidate/verification/experiments/lean-trial-lean/check_trial.py\" "
                "--verify --with-rust-mutations"
            ),
            "prerequisiteNote": (
                "`check_trial.py --verify` always enforces hardcoded `3452baff5660` commit and working-tree SHA-256 pins "
                "up front (`verify_trial_revision()`), and `--generate` overwrites `ExportedBridge.lean`, recipe, and "
                "`results.json` in place. A changed Rust candidate stops at that prerequisite until run inside an "
                "isolated scratch copy (`${TMPDIR:-$HOME/.cache/in-the-loop}/q143-q114-candidate`) with updated reviewed "
                "pins admitted by Filip's proof intake, keeping landed Q114 evidence untouched."
            ),
            "expectedObservation": (
                f"Stdout JSON with `status == 'ok'`, `mode == 'verify+rust'`, `checkedDeclarations == 18`, "
                f"and `rustMutationsChecked == true` (internal negative controls must pass without error, and {target_note})."
            ),
            "resources": {
                "uninstrumentedExportSeconds": uninst_cost.get("wallSeconds", 16.44),
                "branchProbeSeconds": bp_cost.get("wallSeconds", 32.51),
                "fullVerifyWithRustSeconds": 134.0,
                "peakRssMiB": round(
                    max(
                        bp_cost.get("peakKiB", 2304672),
                        q114_costs.get("initialFullKernelCheckPeakKiB", 1626792),
                    )
                    / 1024.0,
                    2,
                ),
                "cap": "5 min wall, 4 GiB RAM, 0 swap, choom -n 500",
            },
        }
    if slice_id == "q118.direct_samples":
        return {
            "authority": "inline_capped_probe_5m_4g",
            "inputs": [
                "lib/Cargo.toml",
                "lib/Cargo.lock",
                "lib/src/**",
                Q118_PROBE_RS_REL,
                Q118_CYCLE_REF_JAVA_REL,
                Q118_DRIVER_REL,
            ],
            "command": (
                "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 "
                "choom -n 500 -- timeout 300 "
                "python3 verification/experiments/lean-trial-jvm/run_trial.py "
                "--out \"${TMPDIR:-$HOME/.cache/in-the-loop}/q143-new-results.json\""
            ),
            "prerequisiteNote": (
                "`run_trial.py` defaults `--out` to `verification/experiments/lean-trial-jvm/results.json` (overwriting "
                "it even when a run stops incomplete/open), so `--out` MUST point to fresh scratch outside the checkout."
            ),
            "expectedObservation": (
                "Scratch JSON `${TMPDIR:-$HOME/.cache/in-the-loop}/q143-new-results.json` has `probe_status == 'COMPLETE'` "
                "and `direct_comparison.production_untouched_cycles_rs` `offset_0` (`ordinary_direct`) & `offset_i64_max` "
                "(`fallback_zero_origin`) both classify as `SAMPLE_AGREEMENT` across all 451 deterministic inputs (`00082bcf...`)."
            ),
            "resources": {
                "fullSuiteWallSeconds": q118_costs.get("total_suite_wall_seconds", 54.84),
                "warmRepeatBothRequestsSeconds": q118_costs.get("warm_repeat_direct_both_requests_seconds", 1.92),
                "singleRustProbePeakRssMiB": q118_costs.get("warm_single_request_rust_probe_peak_rss_mib", 40.29),
                "singleJvmRefPeakRssMiB": q118_costs.get("warm_single_request_jvm_reference_peak_rss_mib", 54.62),
                "buildAndLinkPeakRssMiB": q118_costs.get("build_and_link_peak_rss_mib", 1805.73),
                "cap": "5 min wall, 4 GiB RAM, 0 swap, choom -n 500",
            },
        }
    return {
        "authority": "inline_capped_probe_5m_4g",
        "inputs": [
            "lib/Cargo.toml",
            "lib/Cargo.lock",
            "lib/src/** (including lib/src/property.rs)",
            "lib/models/**",
            "lib/solvers/bitwuzla/build.json",
            WHOLE_JAVA_REL,
            CYCLES_JAVA_REL,
            Q118_CYCLE_REF_JAVA_REL,
            Q118_PROBE_RS_REL,
            Q118_DRIVER_REL,
        ],
        "command": (
            "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 "
            "choom -n 500 -- timeout 300 "
            "python3 verification/experiments/lean-trial-jvm/run_trial.py "
            "--out \"${TMPDIR:-$HOME/.cache/in-the-loop}/q143-new-results.json\""
        ),
        "prerequisiteNote": (
            "`run_trial.py` defaults `--out` to `verification/experiments/lean-trial-jvm/results.json` (overwriting "
            "it even when a run stops incomplete/open), so `--out` MUST point to fresh scratch outside the checkout."
        ),
        "expectedObservation": (
            "Scratch JSON `${TMPDIR:-$HOME/.cache/in-the-loop}/q143-new-results.json` has `probe_status == 'COMPLETE'`, "
            "`caller_comparison.jvm_direct_observations.whole_three_point_check` matching `[true, true, true]` "
            "and `[true, false, false]` at `[-2400001, -2400000, -1]`, all 18 `production_checks` matching real-JVM "
            "outcomes with confirmed shrunk & unshrunk witnesses, and `--proof-transcript` disabling cycle selection."
        ),
        "resources": {
            "fullSuiteWallSeconds": q118_costs.get("total_suite_wall_seconds", 54.84),
            "jvmCallerAndReplaySeconds": q118_costs.get("jvm_caller_and_witness_replay_seconds", 0.103),
            "buildAndLinkPeakRssMiB": q118_costs.get("build_and_link_peak_rss_mib", 1805.73),
            "cap": "5 min wall, 4 GiB RAM, 0 swap, choom -n 500",
        },
    }


def _slice_inventory_coverage(
    slice_id: str,
    route_files: set[str],
    q114_doc: dict[str, Any],
    q118_doc: dict[str, Any],
    lock_rel: str,
) -> dict[str, Any]:
    """Classify unpinned route files into newly omitted pins vs known gaps in the original landed records."""
    if slice_id.startswith("q114."):
        q114_git = set((q114_doc.get("revision") or {}).get("gitObjects", {}).keys())
        q114_sha = set((q114_doc.get("revision") or {}).get("sourceSha256", {}).keys())
        lean_bound = {
            Q114_RECIPE_REL,
            Q114_CYCLE_LEAN_REL,
            Q114_BRIDGE_LEAN_REL,
            LEAN_POLICY_REL,
            LEAN_INSPECT_REL,
            LEAN_VALIDATOR_REL,
            LEAN_TOOLCHAIN_REL,
            lock_rel,
        }
        pinned_now = set(q114_sha) | lean_bound
        if "lib/src" in q114_git:
            pinned_now.update(f for f in route_files if f.startswith("lib/src/"))
        pinned_now.update(f for f in q114_git if f != "lib/src")

        landed_pinned = set(LANDED_Q114_SOURCE_SHA_KEYS) | lean_bound | {
            f for f in route_files if f.startswith("lib/src/")
        }
        unpinned_now = sorted(route_files - pinned_now)
        new_omissions = sorted((route_files & landed_pinned) - pinned_now)
        known_gaps = sorted(set(unpinned_now) - set(new_omissions))
        return {
            "unpinnedRouteFilesCount": len(unpinned_now),
            "knownBaselineGapsCount": len(known_gaps),
            "knownBaselineGapsSample": known_gaps[:12],
            "newReceiptInventoryOmissions": new_omissions,
            "authenticPriorRequiredForUnpinnedInputs": len(known_gaps) > 0,
        }

    q118_sha = set((q118_doc.get("evidence_lock") or {}).get("source_sha256", {}).keys())
    q118_git = set(((q118_doc.get("revision_equivalence") or {}).get("git_objects_at_head") or {}).keys())
    unpinned_in_checked_lock = sorted(route_files - q118_sha)

    # Any route file that was in Q118's landed 13-file `source_sha256` list OR covered by Q118's landed
    # `git_objects_at_head` (`lib/src`, etc.) and is now missing from those respective receipt dicts is a new omission.
    missing_from_landed_sha = (route_files & set(LANDED_Q118_SOURCE_SHA_KEYS)) - q118_sha
    missing_from_landed_git: set[str] = set()
    if "lib/src" not in q118_git:
        missing_from_landed_git.update(f for f in route_files if f.startswith("lib/src/"))
    for k in LANDED_Q118_GIT_OBJECT_KEYS - {"lib/src"}:
        if k in route_files and k not in q118_git:
            missing_from_landed_git.add(k)

    new_omissions = sorted(missing_from_landed_sha | missing_from_landed_git)
    known_gaps = sorted(set(unpinned_in_checked_lock) - set(new_omissions))
    return {
        "unpinnedRouteFilesCount": len(unpinned_in_checked_lock),
        "knownBaselineGapsCount": len(known_gaps),
        "knownBaselineGapsSample": known_gaps[:12],
        "newReceiptInventoryOmissions": new_omissions,
        "authenticPriorRequiredForUnpinnedInputs": len(known_gaps) > 0,
    }


def evaluate_recheck(
    *,
    prior_tree: VirtualTree,
    prior_tools: dict[str, Any] | None,
    candidate_tree: VirtualTree | None = None,
    candidate_tools: dict[str, Any] | None = None,
    change_set: dict[str, Any] | None = None,
    label: str = "comparison",
    strict_receipt_pins: bool = False,
) -> dict[str, Any]:
    """Compare candidate inputs or a declared change set against landed Q114 and Q118 evidence."""
    if (candidate_tree is None) == (change_set is None):
        raise ValueError("supply exactly one of `candidate_tree` (explicit snapshot) or `change_set`")

    historical = validate_saved_records(prior_tree)
    slice_payload_status = historical.pop("slicePayloadStatus")
    if not historical["q114"]["retainableAsHistoricalEvidence"] or not historical["q118"]["retainableAsHistoricalEvidence"]:
        return {
            "schema": SCHEMA,
            "label": label,
            "status": "invalid_saved_evidence_record",
            "historicalEvidence": {
                k: {kk: vv for kk, vv in v.items() if kk != "document"} for k, v in historical.items()
            },
            "error": {
                "q114Issues": historical["q114"]["issues"],
                "q118Issues": historical["q118"]["issues"],
            },
        }

    q114_doc = historical["q114"]["document"]
    q118_doc = historical["q118"]["document"]
    routes = derive_independent_routes(prior_tree)
    cand_routes = derive_independent_routes(candidate_tree) if candidate_tree is not None else routes
    inventory_audit = audit_pin_inventories(q114_doc, q118_doc, routes)

    if candidate_tree is not None:
        input_mode = "explicit_prior_and_candidate_inputs"
        completeness = "complete_snapshot"
        completeness_limit = (
            "Full file-byte SHA-256 comparison across every derived route file in `prior_tree` and `candidate_tree`, "
            "paired with explicit offline tool-identity manifests (`prior_tools` and `candidate_tools`). "
            "For route inputs unpinned in the original landed receipts (such as Q114's `check_trial.py` and "
            "embedded `lib/models/**` assets, or Q118's unpinned `lib/models/**` assets), byte equality across "
            "`prior_tree` and `candidate_tree` relies on `prior_tree` being an authentic landed snapshot "
            "(pass `--strict-receipt-pins` to withhold positive reuse on known baseline gaps too)."
        )
        effective_tools = candidate_tools
    else:
        assert change_set is not None
        input_mode = "declared_change_set"
        completeness = str(change_set.get("completeness") or "unspecified")
        completeness_limit = (
            "Declared change-set mode (`completeness='complete_against_prior'`): cross-checks `prior_tree` against "
            "all cryptographic pins in Q114 and Q118 receipts and relies on `prior_tree` + caller declaration that "
            "no unmentioned repository file or tool changed. If `completeness` is not `'complete_against_prior'`, "
            "positive reuse is withheld (`unknown_dependency_coverage`)."
        )
        if "candidateTools" in change_set:
            effective_tools = change_set["candidateTools"]
        elif "changedTools" in change_set and prior_tools is not None:
            merged_tools = json.loads(json.dumps(prior_tools))
            for k, v in (change_set.get("changedTools") or {}).items():
                merged_tools[k] = v
            effective_tools = merged_tools
        else:
            effective_tools = prior_tools

    tool_eval = _evaluate_tools(q114_doc, q118_doc, candidate_tree or prior_tree, effective_tools)
    existing_checks = simulate_existing_freshness_checks(
        q114_doc,
        q118_doc,
        prior_tree=prior_tree,
        candidate_tree=candidate_tree,
        change_set=change_set,
        candidate_tools=effective_tools,
    )

    universe_paths: set[str] = set()
    for r_obj in (routes, cand_routes):
        for sl_info in r_obj["slices"].values():
            universe_paths.update(sl_info["directFiles"])
            universe_paths.update(sl_info["conservativeFiles"])
    q114_rev_obj = q114_doc.get("revision") if isinstance(q114_doc.get("revision"), dict) else {}
    q114_sha_obj = q114_rev_obj.get("sourceSha256") if isinstance(q114_rev_obj.get("sourceSha256"), dict) else {}
    q118_lock_obj = q118_doc.get("evidence_lock") if isinstance(q118_doc.get("evidence_lock"), dict) else {}
    q118_sha_obj = q118_lock_obj.get("source_sha256") if isinstance(q118_lock_obj.get("source_sha256"), dict) else {}
    universe_paths.update(q114_sha_obj.keys())
    universe_paths.update(q118_sha_obj.keys())

    base_changed_paths: set[str] = set()
    base_removed_paths: set[str] = set()
    added_paths: set[str] = set()
    unresolved_declared_dirs: set[str] = set()

    if candidate_tree is not None:
        for p in sorted(universe_paths):
            in_prior = prior_tree.is_file(p)
            in_cand = candidate_tree.is_file(p)
            if not in_cand:
                # Missing in candidate (including missing in BOTH prior and candidate!) MUST block dependent slices.
                base_removed_paths.add(p)
            elif not in_prior and in_cand:
                added_paths.add(p)
            elif prior_tree.sha256(p) != candidate_tree.sha256(p):
                base_changed_paths.add(p)
        base_removed_paths.update(cand_routes["rustCrate"]["missingRustModules"])
        for p in candidate_tree.list_files_under("lib/src"):
            if not prior_tree.is_file(p):
                added_paths.add(p)
        pin_div = _collect_receipt_pin_divergences(candidate_tree, prior_tree, q114_doc, q118_doc)
    else:
        assert change_set is not None
        raw_changed = [_norm_rel(p) for p in change_set.get("changedPaths", [])]
        raw_removed = [_norm_rel(p) for p in change_set.get("removedPaths", [])]
        raw_added = [_norm_rel(p) for p in change_set.get("addedPaths", [])]

        for item in raw_changed:
            if not item:
                unresolved_declared_dirs.add(".")
                continue
            matches = [u for u in universe_paths if u == item or u.startswith(item + "/")]
            if matches:
                base_changed_paths.update(matches)
            else:
                base_changed_paths.add(item)
                if prior_tree.is_dir(item):
                    unresolved_declared_dirs.add(item)
        for item in raw_removed:
            if not item:
                unresolved_declared_dirs.add(".")
                continue
            matches = [u for u in universe_paths if u == item or u.startswith(item + "/")]
            if matches:
                base_removed_paths.update(matches)
            else:
                base_removed_paths.add(item)
                if prior_tree.is_dir(item):
                    unresolved_declared_dirs.add(item)
        for item in raw_added:
            if not item:
                unresolved_declared_dirs.add(".")
                continue
            matches = [u for u in universe_paths if u == item or u.startswith(item + "/")]
            if matches:
                added_paths.update(matches)
            else:
                added_paths.add(item)

        # Missing required route files in `prior_tree` (unless added by `added_paths`) + receipt-pin cross-check on `prior_tree`!
        for p in sorted(universe_paths):
            if not prior_tree.is_file(p) and p not in added_paths:
                base_removed_paths.add(p)
        base_removed_paths.update(set(routes["rustCrate"]["missingRustModules"]) - added_paths)
        pin_div = _collect_receipt_pin_divergences(prior_tree, prior_tree, q114_doc, q118_doc)

    q114_changed_paths = set(base_changed_paths) | set(pin_div["q114Changed"])
    q114_removed_paths = set(base_removed_paths) | (set(pin_div["q114Removed"]) - added_paths)
    q118_changed_paths = set(base_changed_paths) | set(pin_div["q118Changed"])
    q118_removed_paths = set(base_removed_paths) | (set(pin_div["q118Removed"]) - added_paths)
    cross_pin_conflicts = pin_div["crossReceiptPinConflicts"]

    for ch_set, rm_set in ((q114_changed_paths, q114_removed_paths), (q118_changed_paths, q118_removed_paths)):
        if any(
            p.startswith("lib/src/")
            for p in (ch_set - {"lib/src/<dirty-vs-receipt-tree-pin>"}) | rm_set | added_paths
        ):
            ch_set.discard("lib/src/<dirty-vs-receipt-tree-pin>")

    changed_paths = q114_changed_paths | q118_changed_paths
    removed_paths = q114_removed_paths | q118_removed_paths

    # Fine-grained projection check on `cycle-encoding.lean-recipe.json` (including `id`, `algorithm`, `parameters`)
    recipe_math_changed = Q114_RECIPE_REL in changed_paths
    recipe_export_binding_changed = Q114_RECIPE_REL in changed_paths
    recipe_sampled_gates_changed = Q114_RECIPE_REL in changed_paths
    recipe_validation_error: str | None = None
    bridge_pin_mismatch: str | None = None

    if candidate_tree is not None and candidate_tree.is_file(Q114_RECIPE_REL) and prior_tree.is_file(Q114_RECIPE_REL):
        prior_recipe = prior_tree.read_json(Q114_RECIPE_REL)
        prior_recipe_anchored = (
            immutable.digest(immutable.encoded(prior_recipe)) == q114_doc["lean"]["registrationSha256"]
        )
        try:
            cand_recipe = candidate_tree.read_json(Q114_RECIPE_REL)
            _validate_recipe_against_tree(candidate_tree, cand_recipe)
        except Exception as exc:  # noqa: BLE001
            recipe_validation_error = str(exc)
            recipe_math_changed = True
            recipe_export_binding_changed = True
            recipe_sampled_gates_changed = True
        else:
            cand_cycle_mods = [m for m in cand_recipe.get("modules", []) if m.get("name") == "CycleEncoding"]
            cand_ctrl = cand_recipe.get("control") or {}
            cycle_boundary_intact = (
                prior_recipe_anchored
                and len(cand_cycle_mods) == 1
                and cand_cycle_mods[0].get("imports") == []
                and cand_ctrl.get("module") == "CycleEncoding"
                and not cand_ctrl.get("imports")
            )
            recipe_math_changed = (not cycle_boundary_intact) or (
                _project_recipe_for_math_model(prior_recipe) != _project_recipe_for_math_model(cand_recipe)
            )
            recipe_export_binding_changed = (not prior_recipe_anchored) or (
                _project_recipe_for_bridge_slice(prior_recipe, dag_only=False)
                != _project_recipe_for_bridge_slice(cand_recipe, dag_only=False)
            )
            recipe_sampled_gates_changed = (not prior_recipe_anchored) or (
                _project_recipe_for_bridge_slice(prior_recipe, dag_only=True)
                != _project_recipe_for_bridge_slice(cand_recipe, dag_only=True)
            )

    active_tree_for_bridge = candidate_tree if candidate_tree is not None else prior_tree
    if active_tree_for_bridge.is_file(Q114_BRIDGE_LEAN_REL) and active_tree_for_bridge.is_file("lib/src/bmc/bits/cycles.rs"):
        bridge_txt = active_tree_for_bridge.read_text(Q114_BRIDGE_LEAN_REL)
        pin_m = _PINNED_CYCLES_LEAN_RE.search(bridge_txt)
        actual_cycles_sha = active_tree_for_bridge.sha256("lib/src/bmc/bits/cycles.rs")
        if not pin_m:
            bridge_pin_mismatch = "ExportedBridge.lean is missing `def pinnedCyclesRsSha256`"
        elif pin_m.group(1) != actual_cycles_sha:
            bridge_pin_mismatch = (
                f"ExportedBridge.lean pins cycles.rs={pin_m.group(1)[:12]}, candidate has {actual_cycles_sha[:12]}"
            )

    checked_q114_decl_map = {
        d.get("name"): d
        for d in (q114_doc.get("lean") or {}).get("declarations", [])
        if isinstance(d, dict) and isinstance(d.get("name"), str)
    }

    slice_decisions: dict[str, dict[str, Any]] = {}
    partial_change_set = (input_mode == "declared_change_set" and completeness != "complete_against_prior")
    lock_rel = routes["leanRecipe"]["lockPath"]

    for slice_id in SLICE_ORDER:
        owner_key = "q114" if slice_id.startswith("q114.") else "q118"
        rec_changed_paths = q114_changed_paths if owner_key == "q114" else q118_changed_paths
        rec_removed_paths = q114_removed_paths if owner_key == "q114" else q118_removed_paths
        payload_info = slice_payload_status[slice_id]

        sl_route = routes["slices"][slice_id]
        cand_sl_route = cand_routes["slices"][slice_id]
        direct_set = set(sl_route["directFiles"]) | set(cand_sl_route["directFiles"])
        cons_set = (set(sl_route["conservativeFiles"]) | set(cand_sl_route["conservativeFiles"])) - direct_set
        expected_decls = list(dict.fromkeys([*sl_route["declarations"], *cand_sl_route["declarations"]]))

        inv_cov = _slice_inventory_coverage(slice_id, direct_set | cons_set, q114_doc, q118_doc, lock_rel)
        new_receipt_omissions = inv_cov["newReceiptInventoryOmissions"]

        missing_files = sorted(p for p in (direct_set | cons_set) if p in rec_removed_paths)
        direct_changed = sorted(
            p
            for p in direct_set
            if p in rec_changed_paths
            and not (
                p == Q114_RECIPE_REL
                and (
                    (slice_id == "q114.math_model" and not recipe_math_changed)
                    or (slice_id == "q114.export_binding" and not recipe_export_binding_changed)
                    or (slice_id == "q114.sampled_gates" and not recipe_sampled_gates_changed)
                )
            )
        )
        cons_changed = sorted(p for p in cons_set if p in rec_changed_paths)
        if slice_id != "q114.math_model" and "lib/src/<dirty-vs-receipt-tree-pin>" in rec_changed_paths:
            cons_changed = sorted(set(cons_changed) | {"lib/src/<dirty-vs-receipt-tree-pin>"})
        added_in_crate = sorted(
            p
            for p in (added_paths | rec_changed_paths)
            if (
                p in ("lib/src", "lib/models", "lib/solvers")
                or p.startswith(("lib/src/", "lib/models/", "lib/solvers/"))
            )
            and p not in direct_set
            and p not in cons_set
        )
        if slice_id != "q114.math_model" and added_in_crate:
            cons_changed = sorted(set(cons_changed) | set(added_in_crate))

        sibling_recipe_only = (
            Q114_RECIPE_REL in rec_changed_paths
            and slice_id in ("q114.export_binding", "q114.sampled_gates")
            and Q114_RECIPE_REL not in direct_changed
        )

        relevant_cross_conflicts = [
            c
            for c in cross_pin_conflicts
            if c["path"] in (direct_set | cons_set)
            or (c["path"] == "lib/src" and slice_id != "q114.math_model")
        ]

        missing_checked_decls = [
            d_name
            for d_name in expected_decls
            if d_name not in checked_q114_decl_map
            or checked_q114_decl_map[d_name].get("status") != "checked"
            or not isinstance(checked_q114_decl_map[d_name].get("dependencies"), dict)
        ]

        missing_tools = [
            t for t in sl_route["requiredTools"] if tool_eval[t]["state"] == "missing_or_ambiguous"
        ]
        changed_tools = [
            t for t in sl_route["requiredTools"] if tool_eval[t]["state"] == "changed"
        ]

        upstream_blockers = [
            u
            for u in sl_route["upstreamSlices"]
            if slice_decisions[u]["candidateJustification"] != "justified_on_new_inputs"
        ]

        reasons: list[str] = []
        evidence_refs: list[str] = []
        conservative = False
        conservatism_reason: str | None = None

        if payload_info["state"] == "missing_section":
            justification = "missing_input_blocks_reuse"
            pin_state = "missing_input"
            reasons.append(str(payload_info["reason"]))
            evidence_refs.append(Q114_RESULTS_REL if owner_key == "q114" else Q118_RESULTS_REL)
        elif missing_files or missing_tools:
            justification = "missing_input_blocks_reuse"
            pin_state = "missing_input" if missing_files else "ambiguous_identity"
            if missing_files:
                reasons.append(f"Removed or missing required route input(s): {missing_files}.")
                evidence_refs.extend(missing_files)
            if missing_tools:
                reasons.extend(tool_eval[t]["reason"] for t in missing_tools)
                evidence_refs.extend(f"tool:{t}" for t in missing_tools)
        elif upstream_blockers and any(
            slice_decisions[u]["candidateJustification"] == "missing_input_blocks_reuse"
            for u in upstream_blockers
        ):
            justification = "missing_input_blocks_reuse"
            pin_state = "missing_input"
            reasons.append(
                f"Upstream dependency {upstream_blockers} is blocked by a missing or ambiguous input; "
                "uncertainty carries through `ExportedBridge`'s `imports: ['CycleEncoding']` boundary."
            )
            evidence_refs.extend(upstream_blockers)
        elif payload_info["state"] == "unsupported_variant":
            justification = "unknown_dependency_coverage"
            pin_state = "unknown_coverage"
            conservative = True
            conservatism_reason = str(payload_info["reason"])
            reasons.append(conservatism_reason)
            evidence_refs.append(Q114_RESULTS_REL if owner_key == "q114" else Q118_RESULTS_REL)
        elif recipe_validation_error and slice_id.startswith("q114."):
            justification = "revalidation_required"
            pin_state = "changed"
            reasons.append(f"Invalid Lean recipe `{Q114_RECIPE_REL}`: {recipe_validation_error}.")
            evidence_refs.append(Q114_RECIPE_REL)
        elif missing_checked_decls:
            justification = "revalidation_required"
            pin_state = "changed"
            reasons.append(
                f"Declaration(s) {missing_checked_decls} required by `{slice_id}` are absent or unchecked in Q114 receipt."
            )
            evidence_refs.append(Q114_RESULTS_REL)
        elif direct_changed or changed_tools or (
            bridge_pin_mismatch and slice_id in ("q114.export_binding", "q114.sampled_gates")
        ):
            justification = "revalidation_required"
            if slice_id.startswith("q118."):
                q118_pinned = set(q118_sha_obj.keys())
                unpinned_hits = [p for p in direct_changed if p not in q118_pinned]
                pin_state = "unpinned_route_change" if unpinned_hits else "changed"
            else:
                q114_pinned = (
                    set(q114_sha_obj.keys())
                    | {
                        Q114_RECIPE_REL,
                        Q114_CYCLE_LEAN_REL,
                        Q114_BRIDGE_LEAN_REL,
                        LEAN_POLICY_REL,
                        LEAN_INSPECT_REL,
                        LEAN_VALIDATOR_REL,
                        LEAN_TOOLCHAIN_REL,
                    }
                )
                unpinned_hits = [
                    p for p in direct_changed if p not in q114_pinned and not p.startswith("lib/src/")
                ]
                pin_state = "unpinned_route_change" if unpinned_hits else "changed"

            if direct_changed:
                reasons.append(f"Direct route input(s) changed or diverged from `{owner_key.upper()}` receipt pin: {direct_changed}.")
                evidence_refs.extend(direct_changed)
            if relevant_cross_conflicts:
                reasons.append(
                    f"Cross-receipt pin disagreement at common trial revision `{COMMON_TRIAL_REVISION[:12]}`: "
                    f"{[c['path'] for c in relevant_cross_conflicts]}."
                )
            if changed_tools:
                reasons.extend(tool_eval[t]["reason"] for t in changed_tools)
                evidence_refs.extend(f"tool:{t}" for t in changed_tools)
            if bridge_pin_mismatch and slice_id in ("q114.export_binding", "q114.sampled_gates"):
                reasons.append(bridge_pin_mismatch)
                evidence_refs.append(Q114_BRIDGE_LEAN_REL)
            if upstream_blockers:
                reasons.append(
                    f"Also depends on invalidated upstream slice(s) {upstream_blockers} via `imports: ['CycleEncoding']`."
                )
                evidence_refs.extend(upstream_blockers)
        elif upstream_blockers:
            up_justs = {slice_decisions[u]["candidateJustification"] for u in upstream_blockers}
            if "unknown_dependency_coverage" in up_justs:
                justification = "unknown_dependency_coverage"
                pin_state = "unknown_coverage"
            else:
                justification = "revalidation_required"
                pin_state = "changed"
            conservative = True
            conservatism_reason = (
                f"`{slice_id}`'s own bridge assertions did not change, but `ExportedBridge` imports `CycleEncoding` "
                f"and runs under the same Lean kernel/trust policy, so uncertainty from {upstream_blockers} "
                "propagates across the import boundary until re-checked."
            )
            reasons.append(conservatism_reason)
            evidence_refs.extend(upstream_blockers)
        elif cons_changed or sibling_recipe_only:
            justification = "revalidation_required"
            conservative = True
            if cons_changed:
                pin_state = (
                    "unpinned_route_change"
                    if any(
                        p not in q118_sha_obj and p != "lib/src/<dirty-vs-receipt-tree-pin>"
                        for p in cons_changed
                    )
                    and slice_id.startswith("q118.")
                    else "changed"
                )
                conservatism_reason = (
                    f"Changed or pin-divergent input(s) {cons_changed} lie outside `{slice_id}`'s "
                    f"{routes['rustCrate']['coreCycledRustRouteCount']}-file core `Blaster::cycled` "
                    "semantic route, or reflect a receipt `lib/src` Git-tree pin mismatch inside the monolithic "
                    "`jvmcontract` Cargo compilation unit (`lib/Cargo.toml` + `include_bytes!`/`include_str!` assets). "
                    "Without a separate checked sub-crate or per-export circuit boundary, selective reuse from a path "
                    "list alone is refused."
                )
                evidence_refs.extend(cons_changed)
                if relevant_cross_conflicts:
                    reasons.append(
                        f"Cross-receipt pin disagreement at common trial revision `{COMMON_TRIAL_REVISION[:12]}`: "
                        f"{[c['path'] for c in relevant_cross_conflicts]}."
                    )
            else:
                pin_state = "changed"
                conservatism_reason = (
                    f"`{Q114_RECIPE_REL}` changed only in the sibling `ExportedBridge` theorem group, which leaves "
                    f"`{slice_id}`'s own Lean declarations untouched but alters Q114's combined `registrationSha256` "
                    "and `modelId`."
                )
                evidence_refs.append(Q114_RECIPE_REL)
            reasons.insert(0, conservatism_reason)
        elif new_receipt_omissions:
            justification = "unknown_dependency_coverage"
            pin_state = "unknown_coverage"
            reasons.append(
                f"Receipt pin inventory omits required dependency pin(s) {new_receipt_omissions} that were present "
                "in the landed baseline record, leaving dependency coverage unverified."
            )
            evidence_refs.extend(new_receipt_omissions)
        elif strict_receipt_pins and inv_cov["knownBaselineGapsCount"] > 0:
            justification = "unknown_dependency_coverage"
            pin_state = "unknown_coverage"
            reasons.append(
                f"`--strict-receipt-pins` is enabled and `{slice_id}` has {inv_cov['knownBaselineGapsCount']} "
                f"known unpinned route input(s) in the original landed receipt (sample: "
                f"{inv_cov['knownBaselineGapsSample'][:4]}), which cannot be cryptographically verified from "
                "the saved receipt alone."
            )
            evidence_refs.extend(inv_cov["knownBaselineGapsSample"][:4])
        elif partial_change_set or unresolved_declared_dirs:
            justification = "unknown_dependency_coverage"
            pin_state = "unknown_coverage"
            if unresolved_declared_dirs:
                reasons.append(
                    f"Declared change set contains unresolved directory entry(ies) {sorted(unresolved_declared_dirs)}."
                )
                evidence_refs.extend(sorted(unresolved_declared_dirs))
            else:
                reasons.append(
                    f"Declared change set has `completeness={completeness!r}` (not `'complete_against_prior'`), "
                    "so uninspected route inputs and tool identities have unknown dependency coverage."
                )
                evidence_refs.append("change_set.completeness")
        else:
            justification = "justified_on_new_inputs"
            pin_state = "agreed"
            reasons.append(
                f"All checked inputs, declaration/import boundaries, and required tool identities "
                f"({sl_route['requiredTools']}) for `{slice_id}` agree with the landed record."
            )
            if inv_cov["knownBaselineGapsCount"] > 0:
                reasons.append(
                    f"Relies on `prior_tree` supplying authentic landed bytes for {inv_cov['knownBaselineGapsCount']} "
                    "route input(s) left unpinned by the original landed receipt."
                )
            if slice_id == "q114.math_model" and (changed_paths or changed_tools):
                reasons.append(
                    "A changed Rust/JVM/bridge pin does not refute a pure Lean theorem: `CycleEncoding` has "
                    "`imports: []` and its kernel-checked declarations, control, parameters, policy, inspector, "
                    "validator, and Lean 4.36.0 toolchain are unchanged."
                )
            evidence_refs.append(Q114_RESULTS_REL if slice_id.startswith("q114.") else Q118_RESULTS_REL)

        slice_retainable = (
            historical[owner_key]["retainableAsHistoricalEvidence"]
            and payload_info["state"] == "intact"
        )
        slice_decisions[slice_id] = {
            "slice": slice_id,
            "record": owner_key.upper(),
            "landedCommit": historical[owner_key]["landedCommit"],
            "pinAgreement": pin_state,
            "retainableAsHistoricalEvidence": slice_retainable,
            "historicalScope": historical[owner_key]["scopeNote"],
            "candidateJustification": justification,
            "conservative": conservative,
            "conservatismReason": conservatism_reason,
            "propagatedFrom": upstream_blockers,
            "checkedBoundary": sl_route["checkedBoundary"],
            "inventoryCoverage": inv_cov,
            "directChangedInputs": direct_changed,
            "conservativeChangedInputs": cons_changed,
            "missingInputs": missing_files,
            "missingOrAmbiguousTools": missing_tools,
            "changedTools": changed_tools,
            "crossReceiptPinConflicts": relevant_cross_conflicts,
            "reasons": reasons,
            "evidenceReferences": sorted(dict.fromkeys(evidence_refs)),
            "settlingCheck": (
                None
                if justification == "justified_on_new_inputs"
                else settling_check_spec(slice_id, q114_doc, q118_doc)
            ),
        }

    freshness_diagnostics = _diagnose_existing_freshness_gaps(existing_checks, slice_decisions)

    justified_slices = [s for s in SLICE_ORDER if slice_decisions[s]["candidateJustification"] == "justified_on_new_inputs"]
    reval_slices = [s for s in SLICE_ORDER if slice_decisions[s]["candidateJustification"] == "revalidation_required"]
    blocked_slices = [s for s in SLICE_ORDER if slice_decisions[s]["candidateJustification"] == "missing_input_blocks_reuse"]
    unknown_slices = [s for s in SLICE_ORDER if slice_decisions[s]["candidateJustification"] == "unknown_dependency_coverage"]

    return {
        "schema": SCHEMA,
        "label": label,
        "inputMode": input_mode,
        "strictReceiptPins": strict_receipt_pins,
        "completeness": completeness,
        "completenessLimit": completeness_limit,
        "observedDiff": {
            "changedPaths": sorted(changed_paths),
            "addedPaths": sorted(added_paths),
            "removedPaths": sorted(removed_paths),
            "crossReceiptPinConflicts": cross_pin_conflicts,
            "toolEvaluations": tool_eval,
        },
        "historicalEvidence": {
            k: {kk: vv for kk, vv in v.items() if kk != "document"} for k, v in historical.items()
        },
        "existingFreshnessChecks": existing_checks,
        "existingFreshnessDiagnostics": freshness_diagnostics,
        "slices": slice_decisions,
        "summary": {
            "justifiedOnNewInputs": justified_slices,
            "revalidationRequired": reval_slices,
            "conservativeRevalidationSlices": [s for s in reval_slices if slice_decisions[s]["conservative"]],
            "missingInputBlocksReuse": blocked_slices,
            "unknownDependencyCoverage": unknown_slices,
        },
        "derivedRouteSummary": {
            "rustCrate": {
                "totalRustModuleFiles": routes["rustCrate"]["totalRustModuleFiles"],
                "externalEmbeddedCount": len(routes["rustCrate"]["externalEmbeddedFiles"]),
                "coreCycledRustRouteCount": routes["rustCrate"]["coreCycledRustRouteCount"],
                "wholeCallerRustRouteCount": routes["rustCrate"]["wholeCallerRustRouteCount"],
                "crateCompilationUnitCount": routes["rustCrate"]["crateCompilationUnitCount"],
            },
            "leanRecipe": routes["leanRecipe"],
            "javaRoutes": routes["javaRoutes"],
        },
        "inventoryAudit": inventory_audit,
        "recommendedMinimalEvidenceAdditions": recommended_evidence_additions(),
    }


def _diagnose_existing_freshness_gaps(
    existing: dict[str, Any],
    slices: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    diagnostics: list[dict[str, Any]] = []

    q118_fresh = existing["q118VerifyEvidenceFreshness"]["status"] == "FRESH"
    q118_not_justified = [
        s
        for s in ("q118.direct_samples", "q118.whole_caller")
        if slices[s]["candidateJustification"]
        in ("revalidation_required", "missing_input_blocks_reuse", "unknown_dependency_coverage")
    ]
    if q118_fresh and q118_not_justified:
        diagnostics.append(
            {
                "check": "Q118 verify_evidence_freshness",
                "finding": "LACKS_INFORMATION_FALSE_FRESH",
                "affectedSlices": q118_not_justified,
                "explanation": (
                    "Q118 `verify_evidence_freshness` reported `FRESH` (`recheck_required=False`) because it checks "
                    "only `evidence_lock.source_sha256` plus non-empty outer `java_runtime_version` and `rustc` "
                    "strings, missing omitted caller-route Rust/model files, `javac`, nested `jdk` VM/vendor/runtime "
                    "contradictions, receipt pin deletions, and empty/missing tool identities."
                ),
            }
        )

    if (
        not q118_fresh
        and slices["q118.direct_samples"]["candidateJustification"] == "justified_on_new_inputs"
        and slices["q118.whole_caller"]["candidateJustification"] == "revalidation_required"
    ):
        diagnostics.append(
            {
                "check": "Q118 verify_evidence_freshness",
                "finding": "COARSE_WHOLE_RECEIPT_INVALIDATION",
                "affectedSlices": ["q118.direct_samples"],
                "explanation": (
                    "Q118 `verify_evidence_freshness` invalidated the entire Q118 record as one unit even though "
                    "`q118.direct_samples` (`CycleReference` standalone `BigInteger` reference + `Blaster::cycled`) "
                    "has no dependency on `Whole.java` or `Cycles.java`."
                ),
            }
        )

    if existing["q118VerifyEvidenceFreshness"]["uncheckedCheckoutLibTreeSha256Matched"] is False and all(
        slices[s]["candidateJustification"] == "justified_on_new_inputs"
        for s in ("q118.direct_samples", "q118.whole_caller")
    ):
        diagnostics.append(
            {
                "check": "Q118 evidence_lock.checkout_lib_tree_sha256",
                "finding": "UNCHECKED_OVERBROAD_LIB_TREE_DRIFT",
                "affectedSlices": [],
                "explanation": (
                    "Q118's unchecked `checkout_lib_tree_sha256` walks every file on disk under `lib/` (excluding "
                    "only `target/`, with no saved file manifest, so untracked files such as `__pycache__`, "
                    "`lib/tests/`, `lib/tools/`, and `lib/benchmark/` all alter it) and differs from the saved "
                    "digest even while `lib/src` Git tree SHA-1 (`39443d9cc4...`) and checked route files match."
                ),
            }
        )

    q114_rev_passed = existing["q114VerifyTrialRevision"]["status"] == "PASSED"
    q114_lean_passed = existing["q114LeanKernelPins"]["status"] == "PASSED"
    q114_bridge_bad = [
        s
        for s in ("q114.export_binding", "q114.sampled_gates")
        if slices[s]["candidateJustification"]
        in ("revalidation_required", "missing_input_blocks_reuse", "unknown_dependency_coverage")
    ]
    if q114_rev_passed and q114_lean_passed and q114_bridge_bad:
        diagnostics.append(
            {
                "check": "Q114 verify_trial_revision + lean_kernel",
                "finding": "LACKS_INFORMATION_UNPINNED_PRODUCER_OR_TOOL_INPUT",
                "affectedSlices": q114_bridge_bad,
                "explanation": (
                    "Q114's `verify_trial_revision` and `lean_kernel` pin checks both passed even though an unpinned "
                    "Rust compile-time embedded asset (`lib/models/**` or `lib/solvers/bitwuzla/build.json`), "
                    "`check_trial.py`, receipt pin coverage, or `rustcVersion` changed or was missing."
                ),
            }
        )

    if not q114_rev_passed and slices["q114.math_model"]["candidateJustification"] == "justified_on_new_inputs":
        over_all = all(
            slices[s]["candidateJustification"] == "justified_on_new_inputs"
            for s in ("q114.math_model", "q114.export_binding", "q114.sampled_gates")
        )
        diagnostics.append(
            {
                "check": "Q114 verify_trial_revision",
                "finding": (
                    "OVERBROAD_NON_ROUTE_PIN_TRIGGER"
                    if over_all
                    else "COARSE_TRIAL_PIN_HIDES_SURVIVING_LEAN_THEOREM"
                ),
                "affectedSlices": (
                    ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                    if over_all
                    else ["q114.math_model"]
                ),
                "explanation": (
                    "`verify_trial_revision` failed on over-pinned `Whole.java`, which Q114 never copies or compiles."
                    if over_all
                    else "`verify_trial_revision` aborts before Lean checking when a Rust pin changes, whereas "
                    "`q114.math_model` (`CycleEncoding`, `imports: []`) remains kernel-justified without Rust."
                ),
            }
        )

    return diagnostics


def recommended_evidence_additions() -> list[dict[str, str]]:
    """Small, non-invasive receipt additions that would resolve observed pin & conservatism gaps."""
    return [
        {
            "id": "add-1-per-module-lean-model-id",
            "targetRecord": "Q114 results.json / cycle-encoding.lean-recipe.json",
            "gap": "Monolithic `modelId` couples `CycleEncoding` (`imports: []`) to `ExportedBridge`.",
            "minimalAddition": (
                "Record a per-module kernel input digest (`moduleModelIds.CycleEncoding` and "
                "`moduleModelIds.ExportedBridge`) alongside the recipe `modelId`, plus `check_trial.py` SHA-256 "
                "and an explicit `rustcVersion` comparison in `verify_trial_revision`."
            ),
        },
        {
            "id": "add-2-complete-gate-dag-digest-in-q114",
            "targetRecord": "Q114 results.json",
            "gap": "`results.json` strips the 803-gate arrays and `ExportedBridge` checks the gate DAG at 5 points only.",
            "minimalAddition": (
                "Record canonical SHA-256 digests of `(defs, wordLits, condLits)` for `offset0` and `offsetMax` in "
                "`results.json`, allowing an immediate export-equality short-circuit when conservative `lib/src` edits "
                "leave the emitted circuit unchanged."
            ),
        },
        {
            "id": "add-3-crate-and-embedded-asset-manifest-in-q118",
            "targetRecord": "Q118 results.json / verify_evidence_freshness",
            "gap": (
                "`verify_evidence_freshness` checks only 13 files (missing `lib/src/property.rs` and 47 embedded "
                "`lib/models` / `lib/solvers` assets), ignores `javac` and nested `jdk` VM/vendor fields, treats "
                "empty tool versions as `FRESH`, and `checkout_lib_tree_sha256` walks untracked/non-crate files "
                "under `lib/` with no saved manifest."
            ),
            "minimalAddition": (
                "Replace the unchecked `lib/`-wide digest with a checked Cargo crate input manifest covering "
                "`lib/Cargo.toml`, `lib/Cargo.lock`, `lib/src/**`, `lib/models/**`, and "
                "`lib/solvers/bitwuzla/build.json`; require non-empty consistent `rustc`, `javac`, and full `jdk` "
                "fields (or `input-lock.json` JDK tree digest); and scope `Whole.java`/`Cycles.java` to "
                "`caller_comparison`."
            ),
        },
        {
            "id": "add-4-subcrate-or-rlib-boundary-for-bmc-bits",
            "targetRecord": "lib/Cargo.toml (future architectural option, out of scope here)",
            "gap": (
                "Edits to caller-only modules such as `lib/src/property.rs` conservatively require re-running "
                "the `Blaster::cycled` export/direct probe because `jvmcontract` builds as one Cargo crate."
            ),
            "minimalAddition": (
                "If selective skip of `Blaster::cycled` probes across caller edits is desired later, extract "
                "`bmc::bits` + `sums` + `sat` into a dependency sub-crate with its own checked source-tree pin."
            ),
        },
    ]


def render_markdown_report(result: dict[str, Any]) -> str:
    """Render a concise maintainer-readable Markdown summary of a single recheck evaluation."""
    if result.get("status") == "invalid_saved_evidence_record":
        return (
            f"# Evidence Recheck (`{result['label']}`)\n\n"
            f"- **Status**: `invalid_saved_evidence_record`\n"
            f"- **Errors**: `{json.dumps(result['error'])}`\n"
        )
    lines = [
        f"# Evidence Recheck — `{result['label']}`",
        "",
        f"- **Input mode**: `{result['inputMode']}` (`completeness={result['completeness']}`, `strictReceiptPins={result['strictReceiptPins']}`)",
        f"- **Completeness limit**: {result['completenessLimit']}",
        f"- **Changed paths**: `{result['observedDiff']['changedPaths']}`",
        f"- **Removed paths**: `{result['observedDiff']['removedPaths']}`",
        f"- **Added paths**: `{result['observedDiff']['addedPaths']}`",
        "",
        "## Slice Decisions",
        "",
        "| Slice | Historical Evidence | Candidate Decision | Conservative? | Pin State | Primary Reason |",
        "|---|---|---|---|---|---|",
    ]
    for s_id in SLICE_ORDER:
        s = result["slices"][s_id]
        hist = "retainable" if s["retainableAsHistoricalEvidence"] else "invalid"
        cons = "yes" if s["conservative"] else "no"
        reason = s["reasons"][0].replace("|", "\\|")
        lines.append(
            f"| `{s_id}` | `{hist}` | `{s['candidateJustification']}` | `{cons}` | `{s['pinAgreement']}` | {reason} |"
        )
    if result["existingFreshnessDiagnostics"]:
        lines.extend(["", "## Existing Freshness Check Diagnostics", ""])
        for diag in result["existingFreshnessDiagnostics"]:
            lines.append(
                f"- **{diag['check']}** -> `{diag['finding']}` (slices `{diag['affectedSlices']}`): {diag['explanation']}"
            )
    settling = [
        (s_id, result["slices"][s_id]["settlingCheck"])
        for s_id in SLICE_ORDER
        if result["slices"][s_id]["settlingCheck"] is not None
    ]
    if settling:
        lines.extend(["", "## Minimal Settling Checks", ""])
        for s_id, chk in settling:
            lines.append(f"- **`{s_id}`** (`{chk['authority']}`): `{chk['command']}`")
            lines.append(f"  - Expected: {chk['expectedObservation']}")
            lines.append(f"  - Resources: `{json.dumps(chk['resources'])}`")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prior-root",
        type=Path,
        default=REPO_ROOT,
        help="Prior repository checkout or fixture root containing landed Q114 and Q118 receipts (default: checkout root)",
    )
    parser.add_argument(
        "--prior-tools",
        type=Path,
        default=HERE / "fixtures/baseline-tools.json",
        help="Explicit offline prior tool-identity JSON manifest",
    )
    parser.add_argument(
        "--candidate-root",
        type=Path,
        default=None,
        help="Candidate repository checkout or isolated fixture root for full snapshot comparison",
    )
    parser.add_argument(
        "--candidate-tools",
        type=Path,
        default=None,
        help="Explicit offline candidate tool-identity JSON manifest (required for positive tool-dependent decisions in snapshot mode)",
    )
    parser.add_argument(
        "--change-set",
        type=Path,
        default=None,
        help="Declared change-set JSON file (mutually exclusive with --candidate-root)",
    )
    parser.add_argument(
        "--strict-receipt-pins",
        action="store_true",
        help="Withhold positive reuse (`unknown_dependency_coverage`) even for known baseline gaps left unpinned by the original landed receipts",
    )
    parser.add_argument("--label", default="cli-comparison", help="Label for this comparison report")
    parser.add_argument("--markdown", action="store_true", help="Print Markdown table instead of JSON")
    parser.add_argument("--out", type=Path, default=None, help="Optional output file path")
    args = parser.parse_args(argv)

    if args.candidate_root is not None and args.change_set is not None:
        parser.error("pass either --candidate-root or --change-set, not both")

    prior_tree = VirtualTree(args.prior_root)
    prior_tools = json.loads(args.prior_tools.read_bytes()) if args.prior_tools and args.prior_tools.is_file() else None

    if args.change_set is not None:
        change_set = json.loads(args.change_set.read_bytes())
        result = evaluate_recheck(
            prior_tree=prior_tree,
            prior_tools=prior_tools,
            change_set=change_set,
            label=args.label,
            strict_receipt_pins=args.strict_receipt_pins,
        )
    else:
        cand_root = args.candidate_root if args.candidate_root is not None else args.prior_root
        cand_tools = (
            json.loads(args.candidate_tools.read_bytes())
            if args.candidate_tools is not None
            else None
        )
        result = evaluate_recheck(
            prior_tree=prior_tree,
            prior_tools=prior_tools,
            candidate_tree=VirtualTree(cand_root),
            candidate_tools=cand_tools,
            label=args.label,
            strict_receipt_pins=args.strict_receipt_pins,
        )

    rendered = render_markdown_report(result) if args.markdown else (json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 1 if result.get("status") == "invalid_saved_evidence_record" else 0


if __name__ == "__main__":
    raise SystemExit(main())
