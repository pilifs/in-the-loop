#!/usr/bin/env python3
"""Reproducible universal 2^65 gate-graph verification and mutation controls for Q140.

Consumes Q114's landed Lean artifacts under `verification/experiments/lean-trial-lean/` read-only
and verifies — via BOTH the Lean 4.36.0 kernel under `foundational-v1` (`CycleGraphEquiv.lean`)
and an independent exhaustive 65-variable MSB-first ROBDD engine in Python — that both saved
803-entry Boolean gate graphs (`rustDagOffset0*` and `rustDagOffsetMax*`):

  1. Pass strict structural and 4-condition cycle-interface validation without default-Boolean
     repair (ruling out missing inputs 1..65, out-of-range inputs, `.unused` holes, forward/self
     references, truncated output or condition lists, and dangling output/condition literals).
  2. Agree across all 2^65 unrestricted `(c : BitVec 62, p : BitVec 2, r : BitVec 1)` assignments
     bound to `packInputBits` with `CircuitConditionsHold` (in both directions, covering all 2^64
     admitted tuples and all 2^64 rejected tuples including `p = 3` and the eight 64-bit wrapping
     edge sums) and with `CircuitReconstruct64`.
  3. Relate directly to `witness62` and Q114's universal `BitVec 64` theorem, while exposing
     interior output permutations (`42 <-> 43` swap), wrong admission mutations (both `p = 3`
     admitted and single interior tuple `42` rejected with 4 conditions intact), and 3-of-4
     redundant condition omission under fresh disposable identities separately from stale digests,
     and accepting a valid restored/transformed graph under a fresh disposable identity.

Modes:
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --verify
      Verify working-tree & Git pins of Q114 artifacts (with dirty-copy negative control), run the
      independent exhaustive 65-variable MSB-first ROBDD equivalence & counterexample engine across
      both saved graphs, all five semantic mutation/restoration cases, and ten malformed-graph
      strict-rejection controls, run `lean_kernel.check` on `cycle-graph.lean-recipe.json` (13
      declarations under `foundational-v1`), and verify all Lean trust negative controls.

  python3 verification/experiments/cycle-graph/check_cycle_graph.py --disposable-fresh-identities [--update-results]
      Test changed and restored graph semantics in Lean 4.36.0 under FRESH disposable module and
      recipe SHA-256 identities outside the checkout (separately from rejecting old digests):
      interior `42 <-> 43` output swap, 4-condition `42`-rejection wrong admission, `p = 3` wrong
      admission, 3-of-4 redundant condition omission, and valid commuted/reordered restored graph
      (including full standalone `lean_kernel.check` recipes on fresh `ExportedBridge.lean` files).

  python3 verification/experiments/cycle-graph/check_cycle_graph.py --generate
      Generate `cycle-graph.lean-recipe.json` and initial `results.json`.
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --verify --measure-repeats --update-results
      Measure a repeat full-kernel `lean_kernel.check` run and update `results.json`.
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --verify --measure-warm --update-results
      Precompile `.olean` modules and measure warm declaration/axiom inspection (`QueryEquiv.lean`).
"""
from __future__ import annotations

if not __debug__:
    raise RuntimeError(
        "check_cycle_graph.py must not run with Python assertions disabled (-O / PYTHONOPTIMIZE)"
    )

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
Q114_DIR = ROOT / "verification/experiments/lean-trial-lean"

sys.path.insert(0, str(ROOT / "lib/python"))
sys.path.insert(0, str(ROOT / "jobs"))
import lean_kernel as kernel  # noqa: E402

Q114_LANDED_COMMIT = "3a400fa58ec8bd3dba675951aa698dbf6d37660c"
TRIAL_REVISION = "3452baff566016cbe55e4701094d2ba9606e7d02"
PINNED_CYCLES_RS_SHA256 = "f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249"

EXPECTED_Q114_SHA256 = {
    "verification/experiments/lean-trial-lean/CycleEncoding.lean": (
        "9d2bdcf2d556b9082f25a7b2df030d4976864b0779bcbc6b864307b9d0778b50"
    ),
    "verification/experiments/lean-trial-lean/ExportedBridge.lean": (
        "f528325ba9eb8d5bd9cf92c6a1296df2c5db2953a08de14cfd4750d3ef83385f"
    ),
    "verification/experiments/lean-trial-lean/cycle-encoding.lean-recipe.json": (
        "e38909f6b0929f30a33c7cf0e4034e96bac05f87f088c61027a9aedf9a98190e"
    ),
    "verification/experiments/lean-trial-lean/results.json": (
        "d4388554bae65199598d4efe3a7b78f1d2339644294e42c87fe0f85ae661228c"
    ),
    "verification/experiments/lean-trial-lean/check_trial.py": (
        "976938583d3e5cca017d6ffd28afbdf2002ea0f29f90c7156cef52e657aa1923"
    ),
    "verification/experiments/lean-trial-lean/README.md": (
        "6c1ca7ff382afbd27e19f9c0a54de550d1842ae3e4addc8573d8db6434c0abe4"
    ),
}

RECIPE_ID = "jvmcontract-cycled-64-graph-equiv/v1"
ALGORITHM_ID = "jvmcontract-blaster-cycled"
CYCLE_LEAN_PATH = Q114_DIR / "CycleEncoding.lean"
BRIDGE_LEAN_PATH = Q114_DIR / "ExportedBridge.lean"
Q114_RECIPE_PATH = Q114_DIR / "cycle-encoding.lean-recipe.json"
Q114_RESULTS_PATH = Q114_DIR / "results.json"

EQUIV_LEAN_PATH = HERE / "CycleGraphEquiv.lean"
RECIPE_PATH = HERE / "cycle-graph.lean-recipe.json"
RESULTS_PATH = HERE / "results.json"

I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
FIRST_BOUND = -1537228672809129302
LAST_BOUND = 1537228672809129301

EXPECTED_FIVE_POINTS = {
    "MIN": {"c": FIRST_BOUND, "p": 2, "r": 0, "word": I64_MIN},
    "NEG1": {"c": -1, "p": 2, "r": 1, "word": -1},
    "ZERO": {"c": 0, "p": 0, "r": 0, "word": 0},
    "ONE": {"c": 0, "p": 0, "r": 1, "word": 1},
    "MAX": {"c": LAST_BOUND, "p": 0, "r": 1, "word": I64_MAX},
}

EDGE_WRAP_REJECTED_TUPLES = [
    (FIRST_BOUND, 0, 0),
    (FIRST_BOUND, 0, 1),
    (FIRST_BOUND, 1, 0),
    (FIRST_BOUND, 1, 1),
    (LAST_BOUND, 1, 0),
    (LAST_BOUND, 1, 1),
    (LAST_BOUND, 2, 0),
    (LAST_BOUND, 2, 1),
]


class StrictDagError(ValueError):
    """Raised when a gate graph fails strict well-formedness or references an undefined value."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git_blob_sha1(path: Path) -> str:
    st = os.lstat(path)
    require(stat.S_ISREG(st.st_mode), f"expected regular file for Git blob hash: {path}")
    raw = path.read_bytes()
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def scratch_base() -> Path:
    env_tmp = os.environ.get("TMPDIR")
    if env_tmp and not Path(env_tmp).resolve().is_relative_to(Path("/tmp")):
        base = Path(env_tmp)
    else:
        base = Path.home() / ".cache/in-the-loop/cycle-graph-q140"
    base.mkdir(parents=True, exist_ok=True)
    return base


def log_step(message: str) -> None:
    print(f"[check_cycle_graph] {message}", file=sys.stderr, flush=True)


def run_measured(argv: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 300) -> dict[str, Any]:
    """Run a bounded subprocess under choom -n 500 and measure wall seconds and peak RSS KiB via wait4."""
    wrapped = ["choom", "-n", "500", "--", "timeout", str(timeout), *argv]
    if shutil.which("choom") is None:
        wrapped = ["timeout", str(timeout), *argv]
    t0 = time.monotonic()
    proc = subprocess.Popen(
        wrapped, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    out_chunks: list[str] = []
    err_chunks: list[str] = []
    t_out = threading.Thread(target=lambda: out_chunks.append(proc.stdout.read()))
    t_err = threading.Thread(target=lambda: err_chunks.append(proc.stderr.read()))
    t_out.start()
    t_err.start()
    _, status, rusage = os.wait4(proc.pid, 0)
    t_out.join()
    t_err.join()
    proc.stdout.close()
    proc.stderr.close()
    wall = time.monotonic() - t0
    if os.WIFEXITED(status):
        rc = os.WEXITSTATUS(status)
    elif os.WIFSIGNALED(status):
        rc = -os.WTERMSIG(status)
    else:
        rc = 1
    return {
        "exit": rc,
        "wallSeconds": round(wall, 4),
        "peakKiB": int(rusage.ru_maxrss),
        "stdout": "".join(out_chunks),
        "stderr": "".join(err_chunks),
    }


# ---------------------------------------------------------------------------
# 1. Read-only Q114 pin verification and negative dirty-copy control
# ---------------------------------------------------------------------------


def verify_q114_pins(root: Path = ROOT, *, git_repo: Path = ROOT) -> dict[str, Any]:
    """Verify working-tree SHA-256 and Git blob SHA-1 of all landed Q114 artifacts read-only."""
    head = subprocess.check_output(["git", "-C", str(git_repo), "rev-parse", "HEAD"], text=True).strip()
    q114_present = (
        subprocess.run(
            ["git", "-C", str(git_repo), "cat-file", "-e", f"{Q114_LANDED_COMMIT}^{{commit}}"],
            capture_output=True,
        ).returncode
        == 0
    )
    files_report: dict[str, Any] = {}
    mismatches: list[str] = []
    for rel, expected_sha in EXPECTED_Q114_SHA256.items():
        target = root / rel
        require(target.is_file(), f"missing pinned Q114 artifact: {target}")
        actual_sha = sha256_file(target)
        worktree_blob = git_blob_sha1(target)
        head_blob = subprocess.check_output(
            ["git", "-C", str(git_repo), "rev-parse", f"HEAD:{rel}"], text=True
        ).strip()
        q114_blob = (
            subprocess.check_output(
                ["git", "-C", str(git_repo), "rev-parse", f"{Q114_LANDED_COMMIT}:{rel}"], text=True
            ).strip()
            if q114_present
            else None
        )
        ok = (
            actual_sha == expected_sha
            and worktree_blob == head_blob
            and (q114_blob in (None, head_blob))
        )
        if not ok:
            mismatches.append(rel)
        files_report[rel] = {
            "expectedSha256": expected_sha,
            "actualSha256": actual_sha,
            "workingTreeGitBlob": worktree_blob,
            "headGitBlob": head_blob,
            "q114CommitGitBlob": q114_blob,
            "matched": ok,
        }
    if mismatches:
        raise RuntimeError(f"Q114 pinned artifact mismatch on: {mismatches}")

    q114_recipe = json.loads((root / "verification/experiments/lean-trial-lean/cycle-encoding.lean-recipe.json").read_text())
    require(q114_recipe["id"] == "jvmcontract-cycled-64-trial/v1", "unexpected Q114 recipe id")
    require(len(q114_recipe["declarations"]) == 18, "expected 18 declarations in Q114 recipe")
    q114_mods = {m["name"]: m for m in q114_recipe["modules"]}
    require(
        q114_mods["CycleEncoding"]["sha256"]
        == EXPECTED_Q114_SHA256["verification/experiments/lean-trial-lean/CycleEncoding.lean"],
        "Q114 recipe CycleEncoding.lean digest mismatch",
    )
    require(
        q114_mods["ExportedBridge"]["sha256"]
        == EXPECTED_Q114_SHA256["verification/experiments/lean-trial-lean/ExportedBridge.lean"],
        "Q114 recipe ExportedBridge.lean digest mismatch",
    )
    return {
        "q114LandedCommit": Q114_LANDED_COMMIT,
        "q114CommitPresent": q114_present,
        "workspaceHead": head,
        "trialRevision": TRIAL_REVISION,
        "pinnedCyclesRsSha256": PINNED_CYCLES_RS_SHA256,
        "allQ114ArtifactsMatch": True,
        "files": files_report,
    }


def check_dirty_q114_input_rejected() -> dict[str, Any]:
    """Negative control: a local working-tree edit to Q114's `ExportedBridge.lean` must be rejected."""
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="dirty-q114-control-") as td:
        fake_root = Path(td)
        dst_dir = fake_root / "verification/experiments/lean-trial-lean"
        dst_dir.mkdir(parents=True)
        for rel in EXPECTED_Q114_SHA256:
            shutil.copy2(ROOT / rel, fake_root / rel)
        bridge = dst_dir / "ExportedBridge.lean"
        orig = bridge.read_text()
        bridge.write_text(orig + "\n-- dirty local comment\n")
        dirty_sha = sha256_file(bridge)
        try:
            verify_q114_pins(fake_root, git_repo=ROOT)
        except RuntimeError as exc:
            msg = str(exc)
            require("ExportedBridge.lean" in msg, f"unexpected dirty control message: {msg}")
            return {
                "status": "dirty Q114 working-tree input rejected",
                "dirtyBridgeSha256": dirty_sha,
                "error": msg,
            }
        raise RuntimeError("verify_q114_pins unexpectedly accepted a modified ExportedBridge.lean")


# ---------------------------------------------------------------------------
# 2. Exact parser & byte-for-byte round-trip serializer for ExportedBridge.lean
# ---------------------------------------------------------------------------


def nat_to_pos_lean(n: int) -> str:
    require(n >= 1, f"PosIdx requires n >= 1, got {n}")
    if n == 1:
        return ".xH"
    sub = nat_to_pos_lean(n >> 1)
    return f".xI ({sub})" if (n & 1) else f".xO ({sub})"


def lit_to_lean(lit: int) -> str:
    require(lit != 0, "DagLit cannot be 0")
    if lit > 0:
        return f".pos ({nat_to_pos_lean(lit)})"
    return f".neg ({nat_to_pos_lean(-lit)})"


def gate_to_lean(gate: tuple[Any, ...]) -> str:
    op = gate[0]
    if op == "unused":
        return ".unused"
    if op == "constTrue":
        return ".constTrue"
    if op == "input":
        return f".input ({nat_to_pos_lean(gate[1])})"
    if op == "and":
        return f".andGate ({lit_to_lean(gate[1])}) ({lit_to_lean(gate[2])})"
    if op == "xor":
        return f".xorGate ({lit_to_lean(gate[1])}) ({lit_to_lean(gate[2])})"
    if op == "ite":
        return f".iteGate ({lit_to_lean(gate[1])}) ({lit_to_lean(gate[2])}) ({lit_to_lean(gate[3])})"
    raise ValueError(f"unknown gate op: {op}")


def render_gate_list_lean(name: str, gates: list[tuple[Any, ...]]) -> str:
    inner = ", ".join(gate_to_lean(g) for g in gates)
    return f"def {name} : List GateOp := [{inner}]"


def render_lit_list_lean(name: str, lits: list[int]) -> str:
    inner = ", ".join(lit_to_lean(x) for x in lits)
    return f"def {name} : List DagLit := [{inner}]"


class _LeanExprCursor:
    def __init__(self, text: str) -> None:
        self.text = text
        self.i = 0
        self.n = len(text)

    def skip_ws(self) -> None:
        while self.i < self.n and self.text[self.i].isspace():
            self.i += 1

    def consume(self, token: str) -> None:
        self.skip_ws()
        if not self.text.startswith(token, self.i):
            snippet = self.text[self.i : self.i + 40]
            raise ValueError(f"expected {token!r} at offset {self.i}, got {snippet!r}")
        self.i += len(token)

    def peek(self) -> str:
        self.skip_ws()
        return self.text[self.i] if self.i < self.n else ""

    def read_ident(self) -> str:
        self.skip_ws()
        start = self.i
        if self.i < self.n and self.text[self.i] == ".":
            self.i += 1
        while self.i < self.n and (self.text[self.i].isalnum() or self.text[self.i] == "_"):
            self.i += 1
        if self.i == start:
            raise ValueError(f"expected identifier at offset {self.i}")
        return self.text[start : self.i]

    def parse_pos_idx(self) -> int:
        self.skip_ws()
        if self.peek() == "(":
            self.consume("(")
            val = self.parse_pos_idx()
            self.consume(")")
            return val
        tag = self.read_ident()
        if tag == ".xH":
            return 1
        if tag == ".xO":
            return 2 * self.parse_pos_idx()
        if tag == ".xI":
            return 2 * self.parse_pos_idx() + 1
        raise ValueError(f"unexpected PosIdx constructor {tag!r}")

    def parse_dag_lit(self) -> int:
        self.skip_ws()
        if self.peek() == "(":
            self.consume("(")
            val = self.parse_dag_lit()
            self.consume(")")
            return val
        tag = self.read_ident()
        if tag == ".pos":
            return self.parse_pos_idx()
        if tag == ".neg":
            return -self.parse_pos_idx()
        raise ValueError(f"unexpected DagLit constructor {tag!r}")

    def parse_gate_op(self) -> tuple[Any, ...]:
        tag = self.read_ident()
        if tag == ".unused":
            return ("unused",)
        if tag == ".constTrue":
            return ("constTrue",)
        if tag == ".input":
            return ("input", self.parse_pos_idx())
        if tag == ".andGate":
            a = self.parse_dag_lit()
            b = self.parse_dag_lit()
            return ("and", a, b)
        if tag == ".xorGate":
            a = self.parse_dag_lit()
            b = self.parse_dag_lit()
            return ("xor", a, b)
        if tag == ".iteGate":
            c = self.parse_dag_lit()
            a = self.parse_dag_lit()
            b = self.parse_dag_lit()
            return ("ite", c, a, b)
        raise ValueError(f"unexpected GateOp constructor {tag!r}")


def parse_gate_list_def(line: str, expected_name: str) -> list[tuple[Any, ...]]:
    prefix = f"def {expected_name} : List GateOp := "
    require(line.startswith(prefix), f"missing prefix {prefix!r}")
    cur = _LeanExprCursor(line[len(prefix) :])
    cur.consume("[")
    items: list[tuple[Any, ...]] = []
    if cur.peek() != "]":
        while True:
            items.append(cur.parse_gate_op())
            if cur.peek() == ",":
                cur.consume(",")
            else:
                break
    cur.consume("]")
    cur.skip_ws()
    require(cur.i == cur.n, f"trailing text in {expected_name}")
    require(render_gate_list_lean(expected_name, items) == line, f"round-trip mismatch on {expected_name}")
    return items


def parse_lit_list_def(line: str, expected_name: str) -> list[int]:
    prefix = f"def {expected_name} : List DagLit := "
    require(line.startswith(prefix), f"missing prefix {prefix!r}")
    cur = _LeanExprCursor(line[len(prefix) :])
    cur.consume("[")
    items: list[int] = []
    if cur.peek() != "]":
        while True:
            items.append(cur.parse_dag_lit())
            if cur.peek() == ",":
                cur.consume(",")
            else:
                break
    cur.consume("]")
    cur.skip_ws()
    require(cur.i == cur.n, f"trailing text in {expected_name}")
    require(render_lit_list_lean(expected_name, items) == line, f"round-trip mismatch on {expected_name}")
    return items


def parse_exported_bridge(bridge_path: Path) -> dict[str, Any]:
    """Parse both saved gate graphs and verify exact byte-for-byte round-trip serialization."""
    text = bridge_path.read_text()
    require(
        f'def pinnedCyclesRsSha256 : String := "{PINNED_CYCLES_RS_SHA256}"' in text,
        "ExportedBridge.lean is missing the pinned cycles.rs SHA-256",
    )
    lines_by_def: dict[str, str] = {}
    target_names = {
        "rustDagOffset0Defs",
        "rustDagOffset0WordLits",
        "rustDagOffset0CondLits",
        "rustDagOffsetMaxDefs",
        "rustDagOffsetMaxWordLits",
        "rustDagOffsetMaxCondLits",
    }
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        for tname in target_names:
            if stripped.startswith(f"def {tname} :"):
                require(tname not in lines_by_def, f"duplicate definition {tname}")
                lines_by_def[tname] = stripped
    require(set(lines_by_def) == target_names, f"missing DAG definitions: {target_names - set(lines_by_def)}")

    off0_defs = parse_gate_list_def(lines_by_def["rustDagOffset0Defs"], "rustDagOffset0Defs")
    off0_words = parse_lit_list_def(lines_by_def["rustDagOffset0WordLits"], "rustDagOffset0WordLits")
    off0_conds = parse_lit_list_def(lines_by_def["rustDagOffset0CondLits"], "rustDagOffset0CondLits")

    max_defs = parse_gate_list_def(lines_by_def["rustDagOffsetMaxDefs"], "rustDagOffsetMaxDefs")
    max_words = parse_lit_list_def(lines_by_def["rustDagOffsetMaxWordLits"], "rustDagOffsetMaxWordLits")
    max_conds = parse_lit_list_def(lines_by_def["rustDagOffsetMaxCondLits"], "rustDagOffsetMaxCondLits")

    canon0 = json.dumps(
        {"gates": off0_defs, "wordLits": off0_words, "condLits": off0_conds},
        separators=(",", ":"),
    ).encode("utf-8")
    canon_max = json.dumps(
        {"gates": max_defs, "wordLits": max_words, "condLits": max_conds},
        separators=(",", ":"),
    ).encode("utf-8")
    sha0 = sha256_bytes(canon0)
    sha_max = sha256_bytes(canon_max)
    require(sha0 == sha_max, "offset0 and offsetMax canonical DAG SHA-256 digests differed")

    return {
        "offset0": {"gates": off0_defs, "wordLits": off0_words, "condLits": off0_conds, "canonicalSha256": sha0},
        "offsetMax": {
            "gates": max_defs,
            "wordLits": max_words,
            "condLits": max_conds,
            "canonicalSha256": sha_max,
        },
        "graphsIdentical": (off0_defs == max_defs and off0_words == max_words and off0_conds == max_conds),
        "rawBridgeText": text,
        "rawLines": lines_by_def,
    }


def replace_bridge_dags(
    raw_bridge_text: str,
    *,
    off0_gates: list[tuple[Any, ...]],
    off0_words: list[int],
    off0_conds: list[int],
    max_gates: list[tuple[Any, ...]] | None = None,
    max_words: list[int] | None = None,
    max_conds: list[int] | None = None,
    keep_five_point_theorems: bool = True,
) -> str:
    """Build a disposable mutated `ExportedBridge.lean` text outside the checkout."""
    mg = off0_gates if max_gates is None else max_gates
    mw = off0_words if max_words is None else max_words
    mc = off0_conds if max_conds is None else max_conds
    replacements = {
        "rustDagOffset0Defs": render_gate_list_lean("rustDagOffset0Defs", off0_gates),
        "rustDagOffset0WordLits": render_lit_list_lean("rustDagOffset0WordLits", off0_words),
        "rustDagOffset0CondLits": render_lit_list_lean("rustDagOffset0CondLits", off0_conds),
        "rustDagOffsetMaxDefs": (
            "def rustDagOffsetMaxDefs : List GateOp := rustDagOffset0Defs"
            if max_gates is None
            else render_gate_list_lean("rustDagOffsetMaxDefs", mg)
        ),
        "rustDagOffsetMaxWordLits": (
            "def rustDagOffsetMaxWordLits : List DagLit := rustDagOffset0WordLits"
            if max_words is None
            else render_lit_list_lean("rustDagOffsetMaxWordLits", mw)
        ),
        "rustDagOffsetMaxCondLits": (
            "def rustDagOffsetMaxCondLits : List DagLit := rustDagOffset0CondLits"
            if max_conds is None
            else render_lit_list_lean("rustDagOffsetMaxCondLits", mc)
        ),
    }
    out_lines: list[str] = []
    skip_theorems = False
    for line in raw_bridge_text.splitlines():
        stripped = line.strip()
        if not keep_five_point_theorems and stripped.startswith("theorem rust_dag_five_points_offset0"):
            skip_theorems = True
        if skip_theorems:
            if stripped == "end ExportedBridge":
                out_lines.append("end ExportedBridge")
                skip_theorems = False
            continue
        matched_key = None
        for k in replacements:
            if stripped.startswith(f"def {k} :"):
                matched_key = k
                break
        if matched_key is not None:
            out_lines.append(replacements[matched_key])
        else:
            out_lines.append(line)
    return "\n".join(out_lines) + "\n"


# ---------------------------------------------------------------------------
# 3. Strict graph validation & zero-default-repair concrete evaluator
# ---------------------------------------------------------------------------


def validate_dag_strict(
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    *,
    num_inputs: int = 65,
    expected_word_bits: int = 64,
    expected_cond_arity: int | None = 4,
) -> dict[str, Any]:
    """Validate indexing, input coverage 1..65, topological ordering, and output/condition arity."""
    if not gates or gates[0] != ("unused",):
        raise StrictDagError("slot 0 must be ('unused',)")
    defined: set[int] = set()
    seen_inputs: dict[int, list[int]] = {}
    op_counts = {"constTrue": 0, "input": 0, "and": 0, "xor": 0, "ite": 0}

    for idx in range(1, len(gates)):
        g = gates[idx]
        op = g[0]
        if op == "unused":
            raise StrictDagError(f"unexpected .unused hole at gate index {idx}")
        if op == "constTrue":
            op_counts["constTrue"] += 1
        elif op == "input":
            bp = g[1]
            if not (1 <= bp <= num_inputs):
                raise StrictDagError(f"gate {idx} references out-of-range input bit {bp} (expected 1..{num_inputs})")
            seen_inputs.setdefault(bp, []).append(idx)
            op_counts["input"] += 1
        elif op in ("and", "xor"):
            for lit in (g[1], g[2]):
                v = abs(lit)
                if lit == 0 or v >= idx or v not in defined:
                    raise StrictDagError(f"gate {idx} ({op}) has non-topological or undefined operand {lit}")
            op_counts[op] += 1
        elif op == "ite":
            for lit in (g[1], g[2], g[3]):
                v = abs(lit)
                if lit == 0 or v >= idx or v not in defined:
                    raise StrictDagError(f"gate {idx} (ite) has non-topological or undefined operand {lit}")
            op_counts["ite"] += 1
        else:
            raise StrictDagError(f"gate {idx} has unsupported op {op!r}")
        defined.add(idx)

    missing_inputs = [bp for bp in range(1, num_inputs + 1) if bp not in seen_inputs]
    if missing_inputs:
        raise StrictDagError(f"missing required input bits: {missing_inputs}")

    if len(word_lits) != expected_word_bits:
        raise StrictDagError(f"expected {expected_word_bits} wordLits, got {len(word_lits)}")
    if len(cond_lits) == 0:
        raise StrictDagError("condLits must not be empty")
    if expected_cond_arity is not None and len(cond_lits) != expected_cond_arity:
        raise StrictDagError(
            f"cycle-interface condLits arity mismatch: expected {expected_cond_arity}, got {len(cond_lits)}"
        )

    for pos, lit in enumerate(word_lits):
        v = abs(lit)
        if lit == 0 or v not in defined:
            raise StrictDagError(f"wordLits[{pos}] = {lit} references undefined gate")
    for pos, lit in enumerate(cond_lits):
        v = abs(lit)
        if lit == 0 or v not in defined:
            raise StrictDagError(f"condLits[{pos}] = {lit} references undefined gate")

    # Compute live gate count backward from wordLits + condLits
    live: set[int] = {abs(lit) for lit in word_lits} | {abs(lit) for lit in cond_lits}
    for idx in range(len(gates) - 1, 0, -1):
        if idx in live:
            g = gates[idx]
            if g[0] in ("and", "xor"):
                live.add(abs(g[1]))
                live.add(abs(g[2]))
            elif g[0] == "ite":
                live.add(abs(g[1]))
                live.add(abs(g[2]))
                live.add(abs(g[3]))

    return {
        "totalEntries": len(gates),
        "definedGates": len(defined),
        "liveGates": len(live),
        "deadGates": len(defined) - len(live),
        "inputsSeen": len(seen_inputs),
        "opCounts": op_counts,
        "wordArity": len(word_lits),
        "condArity": len(cond_lits),
    }


def pack_input_bits_strict(c_signed_or_unsigned: int, p: int, r: int) -> dict[int, bool]:
    """Bind `(c : 62-bit, p : 2-bit, r : 1-bit)` in the exact `packInputBits` order `1..65`."""
    c_u62 = c_signed_or_unsigned & ((1 << 62) - 1)
    require(0 <= p < 4, f"p out of 2-bit range: {p}")
    require(0 <= r < 2, f"r out of 1-bit range: {r}")
    env: dict[int, bool] = {}
    for i in range(62):
        env[i + 1] = bool((c_u62 >> i) & 1)
    env[63] = bool(p & 1)
    env[64] = bool((p >> 1) & 1)
    env[65] = bool(r & 1)
    return env


def eval_dag_strict_concrete(
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    env: dict[int, bool],
    *,
    expected_cond_arity: int | None = 4,
) -> tuple[bool, int]:
    """Evaluate a DAG with zero default-Boolean fallback (`KeyError` -> `StrictDagError`)."""
    validate_dag_strict(gates, word_lits, cond_lits, expected_cond_arity=expected_cond_arity)
    vals: dict[int, bool] = {}

    def read_lit(lit: int) -> bool:
        v = abs(lit)
        if v not in vals:
            raise StrictDagError(f"literal {lit} read before gate {v} was defined")
        val = vals[v]
        return (not val) if lit < 0 else val

    for idx in range(1, len(gates)):
        g = gates[idx]
        op = g[0]
        if op == "constTrue":
            vals[idx] = True
        elif op == "input":
            bp = g[1]
            if bp not in env:
                raise StrictDagError(f"missing environment binding for input bit {bp}")
            vals[idx] = env[bp]
        elif op == "and":
            vals[idx] = read_lit(g[1]) and read_lit(g[2])
        elif op == "xor":
            vals[idx] = read_lit(g[1]) ^ read_lit(g[2])
        elif op == "ite":
            vals[idx] = read_lit(g[2]) if read_lit(g[1]) else read_lit(g[3])
        else:
            raise StrictDagError(f"unexpected gate op {op!r}")

    admitted = all(read_lit(lit) for lit in cond_lits)
    u64 = 0
    for bit_i, lit in enumerate(word_lits):
        if read_lit(lit):
            u64 |= 1 << bit_i
    signed64 = u64 - (1 << 64) if (u64 & (1 << 63)) else u64
    return admitted, signed64


# ---------------------------------------------------------------------------
# 4. Independent Exhaustive 65-Variable MSB-First ROBDD Engine
# ---------------------------------------------------------------------------


class ROBDD:
    """Canonical reduced ordered binary decision diagram over the 65 `packInputBits` inputs.

    Node encoding:
      0 -> FALSE
      1 -> TRUE
      id >= 2 -> (var_level, low_id, high_id) with 0 <= var_level < 65.
    """

    def __init__(self, num_vars: int = 65) -> None:
        self.num_vars = num_vars
        self.nodes: list[tuple[int, int, int]] = [(-1, 0, 0), (-1, 1, 1)]
        self.unique: dict[tuple[int, int, int], int] = {}
        self.and_memo: dict[tuple[int, int], int] = {}
        self.xor_memo: dict[tuple[int, int], int] = {}
        self.not_memo: dict[int, int] = {0: 1, 1: 0}
        self.ite_memo: dict[tuple[int, int, int], int] = {}

    def mk(self, var: int, low: int, high: int) -> int:
        if low == high:
            return low
        key = (var, low, high)
        nid = self.unique.get(key)
        if nid is None:
            nid = len(self.nodes)
            self.nodes.append(key)
            self.unique[key] = nid
        return nid

    def var_node(self, var: int) -> int:
        require(0 <= var < self.num_vars, f"BDD var out of range: {var}")
        return self.mk(var, 0, 1)

    def bnot(self, u: int) -> int:
        res = self.not_memo.get(u)
        if res is not None:
            return res
        v, lo, hi = self.nodes[u]
        res = self.mk(v, self.bnot(lo), self.bnot(hi))
        self.not_memo[u] = res
        return res

    def band(self, u: int, v: int) -> int:
        if u == 0 or v == 0:
            return 0
        if u == 1:
            return v
        if v == 1 or u == v:
            return u
        if u > v:
            u, v = v, u
        key = (u, v)
        res = self.and_memo.get(key)
        if res is not None:
            return res
        vu, lou, hiu = self.nodes[u]
        vv, lov, hiv = self.nodes[v]
        if vu == vv:
            res = self.mk(vu, self.band(lou, lov), self.band(hiu, hiv))
        elif vu < vv:
            res = self.mk(vu, self.band(lou, v), self.band(hiu, v))
        else:
            res = self.mk(vv, self.band(u, lov), self.band(u, hiv))
        self.and_memo[key] = res
        return res

    def bor(self, u: int, v: int) -> int:
        return self.bnot(self.band(self.bnot(u), self.bnot(v)))

    def bxor(self, u: int, v: int) -> int:
        if u == 0:
            return v
        if v == 0:
            return u
        if u == v:
            return 0
        if u == 1:
            return self.bnot(v)
        if v == 1:
            return self.bnot(u)
        if u > v:
            u, v = v, u
        key = (u, v)
        res = self.xor_memo.get(key)
        if res is not None:
            return res
        vu, lou, hiu = self.nodes[u]
        vv, lov, hiv = self.nodes[v]
        if vu == vv:
            res = self.mk(vu, self.bxor(lou, lov), self.bxor(hiu, hiv))
        elif vu < vv:
            res = self.mk(vu, self.bxor(lou, v), self.bxor(hiu, v))
        else:
            res = self.mk(vv, self.bxor(u, lov), self.bxor(u, hiv))
        self.xor_memo[key] = res
        return res

    def bite(self, c: int, t: int, e: int) -> int:
        if c == 1:
            return t
        if c == 0:
            return e
        if t == e:
            return t
        if t == 1 and e == 0:
            return c
        if t == 0 and e == 1:
            return self.bnot(c)
        key = (c, t, e)
        res = self.ite_memo.get(key)
        if res is not None:
            return res
        top = min(var for var in (self.nodes[c][0], self.nodes[t][0], self.nodes[e][0]) if var >= 0)
        cl, ch = (self.nodes[c][1], self.nodes[c][2]) if self.nodes[c][0] == top else (c, c)
        tl, th = (self.nodes[t][1], self.nodes[t][2]) if self.nodes[t][0] == top else (t, t)
        el, eh = (self.nodes[e][1], self.nodes[e][2]) if self.nodes[e][0] == top else (e, e)
        res = self.mk(top, self.bite(cl, tl, el), self.bite(ch, th, eh))
        self.ite_memo[key] = res
        return res

    def sat_count(self, root: int) -> int:
        """Exact count of satisfying assignments in `{0, 1}^num_vars`."""
        memo: dict[int, int] = {0: 0, 1: 1 << self.num_vars}

        def go(u: int) -> int:
            if u in memo:
                return memo[u]
            var, lo, hi = self.nodes[u]
            # go(child) already scales to `num_vars`; each branch fixes 1 variable (`>> 1`).
            cnt = (go(lo) + go(hi)) >> 1
            memo[u] = cnt
            return cnt

        return go(root)

    def extract_witness(self, root: int) -> dict[int, bool] | None:
        """Extract a deterministic satisfying assignment `var -> bool` if `root != 0`."""
        if root == 0:
            return None
        assign: dict[int, bool] = {}
        u = root
        while u not in (0, 1):
            var, lo, hi = self.nodes[u]
            if lo != 0:
                assign[var] = False
                u = lo
            else:
                assign[var] = True
                u = hi
        for var in range(self.num_vars):
            assign.setdefault(var, False)
        return assign


def msb_first_input_var_map() -> tuple[dict[int, int], dict[int, int]]:
    """Bijection between `packInputBits` indices `1..65` and ROBDD variable levels `0..64`.

    Ordering `r[0]`, then `c[61], c[60], ..., c[2], c[1], p[1], c[0], p[0]` interleaves the
    aligned bit positions of `3*c` and `p` from MSB to LSB so ripple-carry comparison/addition
    BDDs stay linear in width (measured node totals are recorded in `results.json`).
    """
    order_inputs: list[int] = [65]  # r[0]
    for k in range(61, 1, -1):
        order_inputs.append(k + 1)  # c[k]
    order_inputs.extend([2, 64, 1, 63])  # c[1], p[1], c[0], p[0]
    require(len(order_inputs) == 65 and set(order_inputs) == set(range(1, 66)), "invalid 65-input bijection")
    bp_to_var = {bp: level for level, bp in enumerate(order_inputs)}
    var_to_bp = {level: bp for level, bp in enumerate(order_inputs)}
    return bp_to_var, var_to_bp


def decode_var_assignment_to_cpr(assign: dict[int, bool], var_to_bp: dict[int, int]) -> dict[str, int]:
    bp_val = {var_to_bp[var]: bit for var, bit in assign.items()}
    c_u62 = sum((1 << i) for i in range(62) if bp_val[i + 1])
    c_signed = c_u62 - (1 << 62) if (c_u62 & (1 << 61)) else c_u62
    p_val = (1 if bp_val[63] else 0) | (2 if bp_val[64] else 0)
    r_val = 1 if bp_val[65] else 0
    return {"c": c_signed, "cUnsigned62": c_u62, "p": p_val, "r": r_val}


def build_spec_bdds(bdd: ROBDD, bp_to_var: dict[int, int]) -> dict[str, Any]:
    """Construct the exact 64-bit/65-bit `CircuitConditionsHold` and `CircuitReconstruct64` BDDs
    directly from bit-vector two's-complement definitions (independent of gate-graph structure)."""
    c_bits = [bdd.var_node(bp_to_var[i + 1]) for i in range(62)]
    p_bits = [bdd.var_node(bp_to_var[63]), bdd.var_node(bp_to_var[64])]
    r_bit = bdd.var_node(bp_to_var[65])

    def const_bits(val: int, width: int) -> list[int]:
        u = val & ((1 << width) - 1)
        return [1 if ((u >> i) & 1) else 0 for i in range(width)]

    def sext(bits: list[int], width: int) -> list[int]:
        return bits + [bits[-1]] * (width - len(bits))

    def zext(bits: list[int], width: int) -> list[int]:
        return bits + [0] * (width - len(bits))

    def add_bv(a: list[int], b: list[int], cin: int = 0) -> list[int]:
        out: list[int] = []
        carry = cin
        for ai, bi in zip(a, b):
            s = bdd.bxor(bdd.bxor(ai, bi), carry)
            carry = bdd.bor(bdd.band(ai, bi), bdd.band(carry, bdd.bxor(ai, bi)))
            out.append(s)
        return out

    def slt_bv(a: list[int], b: list[int]) -> int:
        # Signed a < b iff borrow out of MSB of (a_flipped - b_flipped), or equivalently
        # signed subtraction overflow-adjusted MSB of a + ~b + 1:
        w = len(a)
        not_b = [bdd.bnot(x) for x in b]
        diff = add_bv(a, not_b, cin=1)
        # a <s b iff (a[w-1] != b[w-1] ? a[w-1] : diff[w-1])
        same_sign = bdd.bnot(bdd.bxor(a[w - 1], b[w - 1]))
        return bdd.bite(same_sign, diff[w - 1], a[w - 1])

    def sle_bv(a: list[int], b: int | list[int]) -> int:
        bb = b if isinstance(b, list) else const_bits(b, len(a))
        return bdd.bnot(slt_bv(bb, a))

    c64 = sext(c_bits, 64)
    p64 = zext(p_bits, 64)
    r64 = zext([r_bit], 64)

    cond_c_ge_first = sle_bv(const_bits(FIRST_BOUND, 64), c64)
    cond_c_le_last = sle_bv(c64, const_bits(LAST_BOUND, 64))
    cond_p_lt_3 = slt_bv(p64, const_bits(3, 64))
    cond_r_lt_2 = slt_bv(r64, const_bits(2, 64))
    require(cond_r_lt_2 == 1, "expected zext64(r : BitVec 1) <s 2 to be tautologically TRUE")

    # 65-bit sumFitsBV: 0 + 6*sext65(c64) + 2*sext65(p64) + 1*sext65(r64)
    c65 = sext(c64, 65)
    p65 = sext(p64, 65)
    r65 = sext(r64, 65)
    c65_mul3 = add_bv(c65, [0] + c65[:64])
    c65_mul6 = [0] + c65_mul3[:64]
    p65_mul2 = [0] + p65[:64]
    all65 = add_bv(add_bv(c65_mul6, p65_mul2), r65)
    # all65 == sext65(setWidth64(all65)) iff all65[64] == all65[63]
    cond_sum_fits = bdd.bnot(bdd.bxor(all65[63], all65[64]))

    cond_hold = bdd.band(
        bdd.band(cond_c_ge_first, cond_c_le_last),
        bdd.band(bdd.band(cond_p_lt_3, cond_r_lt_2), cond_sum_fits),
    )

    # 64-bit CircuitReconstruct64: (((c64 * 3 + p64 + 0) * 2) + r64) - 0
    c64_mul3 = add_bv(c64, [0] + c64[:63])
    s64 = add_bv(c64_mul3, p64)
    s64_mul2 = [0] + s64[:63]
    word64 = add_bv(s64_mul2, r64)

    return {
        "condHold": cond_hold,
        "individualConds": {
            "firstBoundLeC": cond_c_ge_first,
            "cLeLastBound": cond_c_le_last,
            "pLt3": cond_p_lt_3,
            "sumFits65": cond_sum_fits,
        },
        "pEq3": bdd.band(p_bits[0], p_bits[1]),
        "word64": word64,
    }


def evaluate_dag_bdds(
    bdd: ROBDD,
    bp_to_var: dict[int, int],
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    *,
    expected_cond_arity: int | None = 4,
) -> dict[str, Any]:
    """Evaluate a strictly validated gate DAG symbolically in the 65-variable ROBDD."""
    shape = validate_dag_strict(gates, word_lits, cond_lits, expected_cond_arity=expected_cond_arity)
    vals: dict[int, int] = {}

    def lit_bdd(lit: int) -> int:
        u = vals[abs(lit)]
        return bdd.bnot(u) if lit < 0 else u

    for idx in range(1, len(gates)):
        g = gates[idx]
        op = g[0]
        if op == "constTrue":
            vals[idx] = 1
        elif op == "input":
            vals[idx] = bdd.var_node(bp_to_var[g[1]])
        elif op == "and":
            vals[idx] = bdd.band(lit_bdd(g[1]), lit_bdd(g[2]))
        elif op == "xor":
            vals[idx] = bdd.bxor(lit_bdd(g[1]), lit_bdd(g[2]))
        elif op == "ite":
            vals[idx] = bdd.bite(lit_bdd(g[1]), lit_bdd(g[2]), lit_bdd(g[3]))
        else:
            raise StrictDagError(f"unsupported gate op {op!r}")

    cond_nodes = [lit_bdd(lit) for lit in cond_lits]
    cond_all = 1
    for cn in cond_nodes:
        cond_all = bdd.band(cond_all, cn)
    word_nodes = [lit_bdd(lit) for lit in word_lits]
    return {
        "shape": shape,
        "condNodes": cond_nodes,
        "condAll": cond_all,
        "wordNodes": word_nodes,
    }


def check_dag_against_spec_robdd(
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    *,
    expected_cond_arity: int | None = 4,
) -> dict[str, Any]:
    """Exhaustively compare `(gates, word_lits, cond_lits)` against `zeroOffsetCircuit` across all `2^65` tuples."""
    t0 = time.monotonic()
    bdd = ROBDD(65)
    bp_to_var, var_to_bp = msb_first_input_var_map()
    spec = build_spec_bdds(bdd, bp_to_var)
    dag = evaluate_dag_bdds(
        bdd, bp_to_var, gates, word_lits, cond_lits, expected_cond_arity=expected_cond_arity
    )

    cond_diff = bdd.bxor(dag["condAll"], spec["condHold"])
    cond_cex_raw = bdd.extract_witness(cond_diff)
    cond_cex = None
    if cond_cex_raw is not None:
        cpr = decode_var_assignment_to_cpr(cond_cex_raw, var_to_bp)
        g_adm, g_word = eval_dag_strict_concrete(
            gates, word_lits, cond_lits, pack_input_bits_strict(cpr["c"], cpr["p"], cpr["r"]),
            expected_cond_arity=expected_cond_arity,
        )
        cond_cex = {**cpr, "graphAdmits": g_adm, "graphWord": g_word}

    # Check all 64 output bits both unconditionally (2^65) and on admitted tuples
    word_any_diff_uncond = 0
    word_any_diff_admitted = 0
    differing_bits_admitted: list[int] = []
    for bit_i in range(64):
        d_bit = bdd.bxor(dag["wordNodes"][bit_i], spec["word64"][bit_i])
        word_any_diff_uncond = bdd.bor(word_any_diff_uncond, d_bit)
        d_adm = bdd.band(dag["condAll"], d_bit)
        if d_adm != 0:
            differing_bits_admitted.append(bit_i)
        word_any_diff_admitted = bdd.bor(word_any_diff_admitted, d_adm)

    word_cex_raw = bdd.extract_witness(word_any_diff_admitted) or bdd.extract_witness(word_any_diff_uncond)
    word_cex = None
    if word_cex_raw is not None:
        cpr = decode_var_assignment_to_cpr(word_cex_raw, var_to_bp)
        g_adm, g_word = eval_dag_strict_concrete(
            gates, word_lits, cond_lits, pack_input_bits_strict(cpr["c"], cpr["p"], cpr["r"]),
            expected_cond_arity=expected_cond_arity,
        )
        s_word = ((cpr["c"] * 3 + cpr["p"]) * 2 + cpr["r"]) & ((1 << 64) - 1)
        if s_word & (1 << 63):
            s_word -= 1 << 64
        word_cex = {
            **cpr,
            "graphAdmits": g_adm,
            "graphWord": g_word,
            "specWord": s_word,
            "differingWordBitsOnAdmitted": differing_bits_admitted,
        }

    expected_cond_set = set(spec["individualConds"].values())
    actual_cond_set = set(dag["condNodes"])
    four_cond_predicates_match = (len( dag["condNodes"] ) == 4) and (actual_cond_set == expected_cond_set)

    admitted_count = bdd.sat_count(dag["condAll"])
    rejected_count = (1 << 65) - admitted_count
    p3_admitted_bdd = bdd.band(dag["condAll"], spec["pEq3"])
    p3_admitted_count = bdd.sat_count(p3_admitted_bdd)
    wall = round(time.monotonic() - t0, 4)

    return {
        "shape": dag["shape"],
        "bddNodeCount": len(bdd.nodes),
        "wallSeconds": wall,
        "totalInputAssignments": str(1 << 65),
        "admittedAssignmentCount": str(admitted_count),
        "rejectedAssignmentCount": str(rejected_count),
        "p3AdmittedCount": p3_admitted_count,
        "conditionsMatchAll2Pow65": cond_diff == 0,
        "fourIndividualCondPredicatesMatch": four_cond_predicates_match,
        "wordMatchesAll2Pow65": word_any_diff_uncond == 0,
        "wordMatchesOnAllAdmitted": word_any_diff_admitted == 0,
        "universalEquivalenceHolds": (
            cond_diff == 0
            and four_cond_predicates_match
            and word_any_diff_uncond == 0
            and word_any_diff_admitted == 0
            and p3_admitted_count == 0
        ),
        "conditionCounterexample": cond_cex,
        "wordCounterexample": word_cex,
    }


# ---------------------------------------------------------------------------
# 5. Registered Lean 4.36.0 Recipe & Disposable Fresh-Identity Semantic Controls
# ---------------------------------------------------------------------------


def build_recipe() -> dict[str, Any]:
    return {
        "schema": "lean-kernel-recipe/v1",
        "tool": "tool:lean-4.36.0",
        "policy": "foundational-v1",
        "id": RECIPE_ID,
        "algorithm": ALGORITHM_ID,
        "property": (
            "Universal 2^65 part-bit gate-graph equivalence (two-way CircuitConditionsHold and "
            "64-bit CircuitReconstruct64 agreement, strict zero-default-repair well-formedness, "
            "p = 3 and edge-sum rejection, unique witness62 bijection, and interior 42 <-> 43 "
            "output-swap / wrong-admission / 3-of-4 condition-omission / restored-graph controls) "
            "for Q114's saved Blaster::cycled Boolean gate DAGs"
        ),
        "parameters": {
            "width": 64,
            "cycleSize": 3,
            "unitSize": 2,
            "unitConstant": 0,
            "partBitWidths": {"cycleBits": 62, "posBits": 2, "unitBits": 1, "totalInputBits": 65},
            "offsets": [0, "9223372036854775807"],
            "q114LandedCommit": Q114_LANDED_COMMIT,
            "trialRevision": TRIAL_REVISION,
        },
        "modules": [
            {
                "name": "CycleEncoding",
                "source": "verification/experiments/lean-trial-lean/CycleEncoding.lean",
                "sha256": sha256_file(CYCLE_LEAN_PATH),
                "imports": [],
                "open": ["CycleEncoding"],
            },
            {
                "name": "ExportedBridge",
                "source": "verification/experiments/lean-trial-lean/ExportedBridge.lean",
                "sha256": sha256_file(BRIDGE_LEAN_PATH),
                "imports": ["CycleEncoding"],
                "open": ["CycleEncoding", "ExportedBridge"],
            },
            {
                "name": "CycleGraphEquiv",
                "source": "verification/experiments/cycle-graph/CycleGraphEquiv.lean",
                "sha256": sha256_file(EQUIV_LEAN_PATH),
                "imports": ["CycleEncoding", "ExportedBridge"],
                "open": ["CycleEncoding", "ExportedBridge", "CycleGraphEquiv"],
            },
        ],
        "declarations": [
            {
                "name": "CycleGraphEquiv.strict_eval_agrees_with_q114_eval",
                "module": "CycleGraphEquiv",
                "type": (
                    "∀ (defs : List GateOp) (wordLits condLits : List DagLit), "
                    "wellFormedDag 65 defs wordLits condLits = true → "
                    "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "evalDagStrict 65 defs wordLits condLits (packEnvStrict c p r) = "
                    "some (condLits.all (readLit (evalDag defs (packInputBits c p r))), "
                    "evalWord64 (evalDag defs (packInputBits c p r)) wordLits)"
                ),
            },
            {
                "name": "CycleGraphEquiv.offset0_and_offsetMax_dags_identical",
                "module": "CycleGraphEquiv",
                "type": (
                    "rustDagOffsetMaxDefs = rustDagOffset0Defs ∧ "
                    "rustDagOffsetMaxWordLits = rustDagOffset0WordLits ∧ "
                    "rustDagOffsetMaxCondLits = rustDagOffset0CondLits ∧ "
                    "rustExportedOffset0 = zeroOffsetCircuit ∧ "
                    "rustExportedOffsetMax = zeroOffsetCircuit"
                ),
            },
            {
                "name": "CycleGraphEquiv.offset0_dag_well_formed",
                "module": "CycleGraphEquiv",
                "type": (
                    "wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits = true ∧ "
                    "wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits = true"
                ),
            },
            {
                "name": "CycleGraphEquiv.offsetMax_dag_well_formed",
                "module": "CycleGraphEquiv",
                "type": (
                    "wellFormedDag 65 rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits = true ∧ "
                    "wellFormedCycleInterface rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits = true"
                ),
            },
            {
                "name": "CycleGraphEquiv.malformed_graphs_rejected_without_default_repair",
                "module": "CycleGraphEquiv",
                "type": (
                    "wellFormedDag 65 malformedMissingInput65Defs dummy64WordLits [.pos .xH] = false ∧ "
                    "evalDagStrict 65 malformedMissingInput65Defs dummy64WordLits [.pos .xH] (packEnvStrict 0 0 0) = none ∧ "
                    "wellFormedDag 65 malformedForwardRefDefs dummy64WordLits [.pos .xH] = false ∧ "
                    "evalDagStrict 65 malformedForwardRefDefs dummy64WordLits [.pos .xH] (packEnvStrict 0 0 0) = none ∧ "
                    "wellFormedDag 65 rustDagOffset0Defs (rustDagOffset0WordLits.take 63 ++ [.pos (posOfNat 900)]) rustDagOffset0CondLits = false ∧ "
                    "wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits [.pos (posOfNat 900)] = false ∧ "
                    "wellFormedDag 65 rustDagOffset0Defs omittedLastWordLits rustDagOffset0CondLits = false ∧ "
                    "evalDagStrict 65 rustDagOffset0Defs omittedLastWordLits rustDagOffset0CondLits (packEnvStrict 0 0 0) = none ∧ "
                    "wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits [] = false ∧ "
                    "evalDagStrict 65 rustDagOffset0Defs rustDagOffset0WordLits [] (packEnvStrict 0 0 0) = none ∧ "
                    "wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = true ∧ "
                    "wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = false ∧ "
                    "omittedFirstCondLits ≠ rustDagOffset0CondLits"
                ),
            },
            {
                "name": "CycleGraphEquiv.verifyCycleGraph_sound",
                "module": "CycleGraphEquiv",
                "type": (
                    "∀ (defs : List GateOp) (wordLits condLits : List DagLit), "
                    "verifyCycleGraph defs wordLits condLits = true → "
                    "wellFormedCycleInterface defs wordLits condLits = true ∧ "
                    "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "let vals := evalDag defs (packInputBits c p r); "
                    "condLits.all (readLit vals) = CircuitConditionsHold zeroOffsetCircuit c p r ∧ "
                    "evalWord64 vals wordLits = CircuitReconstruct64 zeroOffsetCircuit c p r"
                ),
            },
            {
                "name": "CycleGraphEquiv.offset0_graph_iff_conditions_and_reconstruct",
                "module": "CycleGraphEquiv",
                "type": (
                    "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "let vals := evalDag rustDagOffset0Defs (packInputBits c p r); "
                    "rustDagOffset0CondLits.all (readLit vals) = CircuitConditionsHold rustExportedOffset0 c p r ∧ "
                    "evalWord64 vals rustDagOffset0WordLits = CircuitReconstruct64 rustExportedOffset0 c p r"
                ),
            },
            {
                "name": "CycleGraphEquiv.offsetMax_graph_iff_conditions_and_reconstruct",
                "module": "CycleGraphEquiv",
                "type": (
                    "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "let vals := evalDag rustDagOffsetMaxDefs (packInputBits c p r); "
                    "rustDagOffsetMaxCondLits.all (readLit vals) = CircuitConditionsHold rustExportedOffsetMax c p r ∧ "
                    "evalWord64 vals rustDagOffsetMaxWordLits = CircuitReconstruct64 rustExportedOffsetMax c p r"
                ),
            },
            {
                "name": "CycleGraphEquiv.rejected_tuples_p3_and_edge_sums",
                "module": "CycleGraphEquiv",
                "type": (
                    "(∀ (c : BitVec 62) (r : BitVec 1), "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits c (3 : BitVec 2) r = false ∧ "
                    "dagAdmits rustDagOffsetMaxDefs rustDagOffsetMaxCondLits c (3 : BitVec 2) r = false) ∧ "
                    "(let cFirst : BitVec 62 := BitVec.ofInt 62 (-1537228672809129302); "
                    "let cLast : BitVec 62 := BitVec.ofInt 62 1537228672809129301; "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cFirst 0 0 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cFirst 0 1 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cFirst 1 0 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cFirst 1 1 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cLast 1 0 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cLast 1 1 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cLast 2 0 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cLast 2 1 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits (BitVec.ofInt 62 (-1537228672809129303)) 2 1 = false ∧ "
                    "dagAdmits rustDagOffset0Defs rustDagOffset0CondLits (BitVec.ofInt 62 1537228672809129302) 0 0 = false)"
                ),
            },
            {
                "name": "CycleGraphEquiv.offset0_dag_accepts_every_signed64_uniquely",
                "module": "CycleGraphEquiv",
                "type": (
                    "∀ (x : BitVec 64), "
                    "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits x = true ∧ "
                    "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "(let vals := evalDag rustDagOffset0Defs (packInputBits c p r); "
                    "rustDagOffset0CondLits.all (readLit vals) = true ∧ "
                    "evalWord64 vals rustDagOffset0WordLits = x) ↔ "
                    "(c, p, r) = witness62 x"
                ),
            },
            {
                "name": "CycleGraphEquiv.offsetMax_dag_accepts_every_signed64_uniquely",
                "module": "CycleGraphEquiv",
                "type": (
                    "∀ (x : BitVec 64), "
                    "dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits x = true ∧ "
                    "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "(let vals := evalDag rustDagOffsetMaxDefs (packInputBits c p r); "
                    "rustDagOffsetMaxCondLits.all (readLit vals) = true ∧ "
                    "evalWord64 vals rustDagOffsetMaxWordLits = x) ↔ "
                    "(c, p, r) = witness62 x"
                ),
            },
            {
                "name": "CycleGraphEquiv.control_swap_42_43_exposes_interior_permutation",
                "module": "CycleGraphEquiv",
                "type": (
                    "wellFormedDag 65 swap42And43Defs swap42And43WordLits rustDagOffset0CondLits = true ∧ "
                    "dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits (BitVec.ofInt 64 I64_MIN) = true ∧ "
                    "dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits (BitVec.ofInt 64 (-1)) = true ∧ "
                    "dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits (BitVec.ofInt 64 0) = true ∧ "
                    "dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits (BitVec.ofInt 64 1) = true ∧ "
                    "dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits (BitVec.ofInt 64 I64_MAX) = true ∧ "
                    "dagAdmits swap42And43Defs rustDagOffset0CondLits 7 0 0 = true ∧ "
                    "dagAdmits swap42And43Defs rustDagOffset0CondLits 7 0 1 = true ∧ "
                    "evalWord64 (evalDag swap42And43Defs (packInputBits 7 0 0)) swap42And43WordLits = (43 : BitVec 64) ∧ "
                    "evalWord64 (evalDag swap42And43Defs (packInputBits 7 0 1)) swap42And43WordLits = (42 : BitVec 64) ∧ "
                    "verifyCycleGraph swap42And43Defs swap42And43WordLits rustDagOffset0CondLits = false ∧ "
                    "¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "dagAdmits swap42And43Defs rustDagOffset0CondLits c p r = true → "
                    "evalWord64 (evalDag swap42And43Defs (packInputBits c p r)) swap42And43WordLits = "
                    "CircuitReconstruct64 rustExportedOffset0 c p r)"
                ),
            },
            {
                "name": "CycleGraphEquiv.control_wrong_admission_and_restored_graph",
                "module": "CycleGraphEquiv",
                "type": (
                    "wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = true ∧ "
                    "wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = false ∧ "
                    "verifyCycleGraph rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = false ∧ "
                    "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits (BitVec.ofInt 64 I64_MIN) = true ∧ "
                    "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits (BitVec.ofInt 64 (-1)) = true ∧ "
                    "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits (BitVec.ofInt 64 0) = true ∧ "
                    "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits (BitVec.ofInt 64 1) = true ∧ "
                    "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits (BitVec.ofInt 64 I64_MAX) = true ∧ "
                    "dagAdmits rustDagOffset0Defs wrongAdmissionCondLits 0 3 0 = true ∧ "
                    "verifyCycleGraph rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = false ∧ "
                    "¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "dagAdmits rustDagOffset0Defs wrongAdmissionCondLits c p r = "
                    "CircuitConditionsHold rustExportedOffset0 c p r) ∧ "
                    "restoredOffset0Defs ≠ rustDagOffset0Defs ∧ "
                    "restoredOffset0CondLits ≠ rustDagOffset0CondLits ∧ "
                    "verifyCycleGraph restoredOffset0Defs rustDagOffset0WordLits restoredOffset0CondLits = true ∧ "
                    "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                    "let vals := evalDag restoredOffset0Defs (packInputBits c p r); "
                    "restoredOffset0CondLits.all (readLit vals) = CircuitConditionsHold rustExportedOffset0 c p r ∧ "
                    "evalWord64 vals rustDagOffset0WordLits = CircuitReconstruct64 rustExportedOffset0 c p r)"
                ),
            },
        ],
        "control": {
            "module": "CycleGraphEquiv",
            "proposition": (
                "CycleGraphEquiv.wellFormedDag 65 CycleGraphEquiv.malformedForwardRefDefs "
                "CycleGraphEquiv.dummy64WordLits [CycleEncoding.DagLit.pos CycleEncoding.PosIdx.xH] = true"
            ),
        },
    }


def validate_recipe_matches_expected(recipe: dict[str, Any]) -> None:
    expected = build_recipe()
    exp_names = [d["name"] for d in expected["declarations"]]
    got_names = [d.get("name") for d in recipe.get("declarations", [])]
    if got_names != exp_names:
        missing = [n for n in exp_names if n not in got_names]
        extra = [n for n in got_names if n not in exp_names]
        raise RuntimeError(
            f"recipe declaration list mismatch (expected {len(exp_names)}, got {len(got_names)}; "
            f"missing={missing}, extra={extra})"
        )
    require(
        recipe.get("declarations") == expected["declarations"],
        "recipe declaration statements or modules differ from build_recipe()",
    )
    require(
        recipe.get("control") == expected["control"],
        "recipe negative control differs from build_recipe()",
    )
    require(recipe == expected, "recipe metadata or module pins differ from build_recipe()")


def check_omitted_recipe_declaration_rejected() -> dict[str, Any]:
    shrunk = build_recipe()
    omitted = "CycleGraphEquiv.offsetMax_graph_iff_conditions_and_reconstruct"
    shrunk["declarations"] = [d for d in shrunk["declarations"] if d["name"] != omitted]
    try:
        validate_recipe_matches_expected(shrunk)
    except RuntimeError as exc:
        msg = str(exc)
        require(omitted in msg, f"unexpected error for omitted declaration: {msg}")
        return {"status": "omitted recipe declaration rejected", "omittedDeclaration": omitted, "error": msg}
    raise RuntimeError("validate_recipe_matches_expected unexpectedly accepted a shrunk recipe")


def build_mutated_dags(parsed: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Construct the concrete mutated & restored DAGs for disposable fresh-identity testing."""
    base_gates: list[tuple[Any, ...]] = list(parsed["offset0"]["gates"])
    base_words: list[int] = list(parsed["offset0"]["wordLits"])
    base_conds: list[int] = list(parsed["offset0"]["condLits"])

    # Helper to append a detector AND-chain over literal list `det_lits`
    def append_and_chain(gates_in: list[tuple[Any, ...]], det_lits: list[int]) -> tuple[list[tuple[Any, ...]], int]:
        g = list(gates_in)
        require(len(det_lits) >= 2, "expected >= 2 detector literals")
        g.append(("and", det_lits[0], det_lits[1]))
        prev = len(g) - 1
        for lit in det_lits[2:]:
            g.append(("and", prev, lit))
            prev = len(g) - 1
        return g, prev

    # c == 7 (bits 0,1,2 = 1 at gates 2,3,4; bits 3..61 = 0 at gates 5..63) and p == 0 (gates 365,366 = 0)
    c7_p0_lits = [2, 3, 4] + [-(5 + i) for i in range(59)] + [-365, -366]

    # 1. Well-formed interior 42 <-> 43 swap: XOR word[0] (gate 801 = r[0]) with det(c == 7 && p == 0)
    swap_gates, det_c7_p0 = append_and_chain(base_gates, c7_p0_lits)
    swap_gates.append(("xor", 801, det_c7_p0))
    flip_idx = len(swap_gates) - 1
    swap_words = [flip_idx] + base_words[1:]

    # 2a. Wrong admission bit admitting p = 3 (dropping -368)
    admit_p3_conds = [lit for lit in base_conds if lit != -368]

    # 2b. Wrong admission bit rejecting ONLY interior tuple 42 (c=7, p=0, r=0) while keeping 4 condLits!
    c7_p0_r0_lits = c7_p0_lits + [-801]
    rej42_gates, det_42 = append_and_chain(base_gates, c7_p0_r0_lits)
    # Conjoin -det_42 into condition 4 (+802) so condLits still has arity 4!
    rej42_gates.append(("and", 802, -det_42))
    cond4_without_42 = len(rej42_gates) - 1
    rej42_conds = base_conds[:3] + [cond4_without_42]

    # 3. Omitted first condition literal (-214, lower cycle bound), leaving 3 of 4 conditions
    omit_first_conds = base_conds[1:]

    # 4. Valid restored / transformed graph: commute every and/xor operand + reverse condLits
    restored_gates: list[tuple[Any, ...]] = []
    for g in base_gates:
        if g[0] in ("and", "xor"):
            restored_gates.append((g[0], g[2], g[1]))
        else:
            restored_gates.append(g)
    restored_conds = list(reversed(base_conds))

    return {
        "swap42And43": {"gates": swap_gates, "wordLits": swap_words, "condLits": base_conds},
        "wrongAdmissionAdmitP3": {"gates": base_gates, "wordLits": base_words, "condLits": admit_p3_conds},
        "wrongAdmissionReject42": {"gates": rej42_gates, "wordLits": base_words, "condLits": rej42_conds},
        "omittedFirstCond": {"gates": base_gates, "wordLits": base_words, "condLits": omit_first_conds},
        "restoredTransformed": {"gates": restored_gates, "wordLits": base_words, "condLits": restored_conds},
    }


DISPOSABLE_UNIVERSAL_CLAIM_LEAN = """import CycleEncoding
import ExportedBridge
import CycleGraphEquiv

namespace DisposableUniversalClaim
open CycleEncoding ExportedBridge CycleGraphEquiv

set_option maxRecDepth 32768
set_option maxHeartbeats 800000

theorem disp_offset0_verify :
    verifyCycleGraph rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits = true := by
  decide

theorem disp_offsetMax_verify :
    verifyCycleGraph rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits = true := by
  decide

theorem disp_offset0_universal (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    let vals := evalDag rustDagOffset0Defs (packInputBits c p r)
    rustDagOffset0CondLits.all (readLit vals) = CircuitConditionsHold zeroOffsetCircuit c p r ∧
    evalWord64 vals rustDagOffset0WordLits = CircuitReconstruct64 zeroOffsetCircuit c p r :=
  (verifyCycleGraph_sound _ _ _ disp_offset0_verify).2 c p r

theorem disp_offsetMax_universal (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    let vals := evalDag rustDagOffsetMaxDefs (packInputBits c p r)
    rustDagOffsetMaxCondLits.all (readLit vals) = CircuitConditionsHold zeroOffsetCircuit c p r ∧
    evalWord64 vals rustDagOffsetMaxWordLits = CircuitReconstruct64 zeroOffsetCircuit c p r :=
  (verifyCycleGraph_sound _ _ _ disp_offsetMax_verify).2 c p r

end DisposableUniversalClaim
"""


def run_disposable_fresh_identity_controls(
    parsed: dict[str, Any],
    *,
    installation: tuple[Path, dict[str, Any]],
    reusable_warm_dir: Path | None = None,
) -> dict[str, Any]:
    """Test changed semantics with FRESH disposable module/recipe identities separately from old digests.

    To avoid recompiling the 2,350-line `CycleGraphEquiv` proof library five extra times, each
    disposable check uses `CycleEncoding.lean` + a freshly hashed mutated `ExportedBridge.lean` +
    a fresh disposable `CycleGraphEquivCore.lean` (or full `lean_kernel.check` on `CycleGraphEquiv`
    for the valid restored graph, and `lean_kernel.check` on Q114's 5-point recipe vs a fresh
    universal-claim recipe!). Wait — let's check how fast a self-contained disposable Lean module
    runs through `lean_kernel.check`!
    """
    muts = build_mutated_dags(parsed)

    # First, run the exhaustive 65-variable ROBDD check on every mutated & restored graph!
    robdd_swap = check_dag_against_spec_robdd(
        muts["swap42And43"]["gates"],
        muts["swap42And43"]["wordLits"],
        muts["swap42And43"]["condLits"],
    )
    require(
        robdd_swap["conditionsMatchAll2Pow65"] is True
        and robdd_swap["fourIndividualCondPredicatesMatch"] is True
        and robdd_swap["admittedAssignmentCount"] == str(1 << 64)
        and robdd_swap["wordMatchesOnAllAdmitted"] is False
        and robdd_swap["universalEquivalenceHolds"] is False
        and robdd_swap["wordCounterexample"] is not None
        and robdd_swap["wordCounterexample"]["c"] == 7
        and robdd_swap["wordCounterexample"]["p"] == 0
        and robdd_swap["wordCounterexample"]["r"] in (0, 1),
        f"unexpected ROBDD result for 42<->43 swap: {robdd_swap}",
    )

    robdd_admit_p3 = check_dag_against_spec_robdd(
        muts["wrongAdmissionAdmitP3"]["gates"],
        muts["wrongAdmissionAdmitP3"]["wordLits"],
        muts["wrongAdmissionAdmitP3"]["condLits"],
        expected_cond_arity=None,
    )
    require(
        robdd_admit_p3["conditionsMatchAll2Pow65"] is False
        and robdd_admit_p3["p3AdmittedCount"] > 0
        and robdd_admit_p3["universalEquivalenceHolds"] is False
        and robdd_admit_p3["conditionCounterexample"] is not None
        and robdd_admit_p3["conditionCounterexample"]["p"] == 3,
        f"unexpected ROBDD result for wrongAdmissionAdmitP3: {robdd_admit_p3}",
    )

    robdd_rej42 = check_dag_against_spec_robdd(
        muts["wrongAdmissionReject42"]["gates"],
        muts["wrongAdmissionReject42"]["wordLits"],
        muts["wrongAdmissionReject42"]["condLits"],
        expected_cond_arity=4,
    )
    require(
        robdd_rej42["shape"]["condArity"] == 4
        and robdd_rej42["conditionsMatchAll2Pow65"] is False
        and robdd_rej42["admittedAssignmentCount"] == str((1 << 64) - 1)
        and robdd_rej42["p3AdmittedCount"] == 0
        and robdd_rej42["universalEquivalenceHolds"] is False
        and robdd_rej42["conditionCounterexample"] is not None
        and robdd_rej42["conditionCounterexample"]["c"] == 7
        and robdd_rej42["conditionCounterexample"]["p"] == 0
        and robdd_rej42["conditionCounterexample"]["r"] == 0,
        f"unexpected ROBDD result for wrongAdmissionReject42: {robdd_rej42}",
    )

    robdd_omit_first = check_dag_against_spec_robdd(
        muts["omittedFirstCond"]["gates"],
        muts["omittedFirstCond"]["wordLits"],
        muts["omittedFirstCond"]["condLits"],
        expected_cond_arity=None,
    )
    # Conjunction truth table across all 2^65 tuples IS unchanged, yet 4-condition interface fails!
    require(
        robdd_omit_first["conditionsMatchAll2Pow65"] is True
        and robdd_omit_first["fourIndividualCondPredicatesMatch"] is False
        and robdd_omit_first["universalEquivalenceHolds"] is False,
        f"unexpected ROBDD result for omittedFirstCond: {robdd_omit_first}",
    )
    try:
        validate_dag_strict(
            muts["omittedFirstCond"]["gates"],
            muts["omittedFirstCond"]["wordLits"],
            muts["omittedFirstCond"]["condLits"],
            expected_cond_arity=4,
        )
    except StrictDagError as exc:
        omit_first_strict_err = str(exc)
    else:
        raise RuntimeError("validate_dag_strict(expected_cond_arity=4) unexpectedly accepted 3 condLits")

    robdd_restored = check_dag_against_spec_robdd(
        muts["restoredTransformed"]["gates"],
        muts["restoredTransformed"]["wordLits"],
        muts["restoredTransformed"]["condLits"],
        expected_cond_arity=4,
    )
    require(
        robdd_restored["universalEquivalenceHolds"] is True
        and robdd_restored["admittedAssignmentCount"] == str(1 << 64),
        f"restored graph failed ROBDD universal equivalence: {robdd_restored}",
    )

    # Extract the standalone `CycleEncoding`-only core of `CycleGraphEquiv.lean` (Sections 1, 2
    # up to `offset0_and_offsetMax_dags_identical`, and 3 up to `/-! ## 4.`) so fresh disposable
    # bridge modules compile against `CycleGraphEquivCore.olean` (~11s) with zero references to
    # Q114's original `ExportedBridge`.
    equiv_full_src = EQUIV_LEAN_PATH.read_text()
    sec2_bridge_marker = "theorem offset0_and_offsetMax_dags_identical"
    sec3_marker = "/-! ## 3."
    sec4_marker = "/-! ## 4. Main Q140 theorems"
    require(
        sec2_bridge_marker in equiv_full_src
        and sec3_marker in equiv_full_src
        and sec4_marker in equiv_full_src,
        "missing expected section markers in CycleGraphEquiv.lean",
    )
    s_pre = equiv_full_src.split(sec2_bridge_marker, 1)[0]
    s_sec3 = sec3_marker + equiv_full_src.split(sec3_marker, 1)[1].split(sec4_marker, 1)[0]
    standalone_core = (
        (s_pre + s_sec3 + "\nend CycleGraphEquiv\n")
        .replace("import ExportedBridge\n", "", 1)
        .replace("open CycleEncoding ExportedBridge", "open CycleEncoding", 1)
    )

    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="fresh-id-controls-") as td:
        base_td = Path(td)
        lean_exe, _ = installation
        policy = kernel.load(ROOT / "lib/lean/foundational-v1.json")

        shared_dir = base_td / "shared-oleans"
        shared_dir.mkdir()
        lean_env = {
            "HOME": str(shared_dir),
            "PATH": f"{lean_exe.parent}:/usr/bin:/bin",
            "LEAN_PATH": str(shared_dir),
            "LEAN_SYSROOT": str(lean_exe.parents[1]),
            "LC_ALL": "C.UTF-8",
        }
        shutil.copy2(ROOT / "lib/lean/Inspect.lean", shared_dir / "Inspect.lean")
        shutil.copy2(CYCLE_LEAN_PATH, shared_dir / "CycleEncoding.lean")
        (shared_dir / "CycleGraphEquivCore.lean").write_text(standalone_core)
        for mod_name in ("Inspect", "CycleEncoding", "CycleGraphEquivCore"):
            rc_mod = run_measured(
                [str(lean_exe), "-j1", "-o", f"{mod_name}.olean", f"{mod_name}.lean"],
                cwd=shared_dir,
                env=lean_env,
            )
            require(
                rc_mod["exit"] == 0,
                f"failed compiling shared {mod_name}:\n{rc_mod['stdout']}\n{rc_mod['stderr']}",
            )

        def write_fresh_bridge_module(
            mod_tag: str,
            dag_data: dict[str, Any],
            *,
            five_pt_mode: str = "none",
            counterexample: tuple[int, int, int, str] | None = None,
        ) -> tuple[str, str, float]:
            eb_name = f"FreshBridge_{mod_tag}"
            extra_thm = ""
            if five_pt_mode == "all5":
                extra_thm += (
                    "\ntheorem five_points_survive :\n"
                    "    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 I64_MIN) = true ∧\n"
                    "    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 (-1)) = true ∧\n"
                    "    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 0) = true ∧\n"
                    "    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 1) = true ∧\n"
                    "    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 I64_MAX) = true := by\n"
                    "  decide\n"
                )
            elif five_pt_mode == "zero_vs_42":
                extra_thm += (
                    "\ntheorem boundary_zero_survives_and_42_rejected :\n"
                    "    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 0) = true ∧\n"
                    "    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 42) = false := by\n"
                    "  decide\n"
                )
            if counterexample is not None:
                cx, px, rx, kind = counterexample
                if kind == "word":
                    extra_thm += (
                        "\ntheorem semantic_inequiv :\n"
                        "    ¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),\n"
                        "        let vals := evalDag rustDagOffset0Defs (packInputBits c p r)\n"
                        "        rustDagOffset0CondLits.all (readLit vals) = true →\n"
                        "        evalWord64 vals rustDagOffset0WordLits =\n"
                        "          CircuitReconstruct64 zeroOffsetCircuit c p r) := by\n"
                        "  intro hall\n"
                        f"  have h := hall (BitVec.ofInt 62 ({cx})) ({px} : BitVec 2) ({rx} : BitVec 1)\n"
                        "  revert h\n"
                        "  decide\n"
                    )
                else:
                    extra_thm += (
                        "\ntheorem semantic_inequiv :\n"
                        "    ¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),\n"
                        "        rustDagOffset0CondLits.all\n"
                        "          (readLit (evalDag rustDagOffset0Defs (packInputBits c p r))) =\n"
                        "          CircuitConditionsHold zeroOffsetCircuit c p r) := by\n"
                        "  intro hall\n"
                        f"  have h := hall (BitVec.ofInt 62 ({cx})) ({px} : BitVec 2) ({rx} : BitVec 1)\n"
                        "  revert h\n"
                        "  decide\n"
                    )
            eb_text = (
                "import CycleEncoding\n"
                f"namespace {eb_name}\n"
                "open CycleEncoding\n"
                "set_option maxRecDepth 32768\n"
                "set_option maxHeartbeats 800000\n"
                + render_gate_list_lean("rustDagOffset0Defs", dag_data["gates"])
                + "\n"
                + render_lit_list_lean("rustDagOffset0WordLits", dag_data["wordLits"])
                + "\n"
                + render_lit_list_lean("rustDagOffset0CondLits", dag_data["condLits"])
                + "\n"
                + extra_thm
                + f"end {eb_name}\n"
            )
            eb_file = shared_dir / f"{eb_name}.lean"
            eb_file.write_text(eb_text)
            fresh_sha = sha256_file(eb_file)
            require(
                fresh_sha != EXPECTED_Q114_SHA256["verification/experiments/lean-trial-lean/ExportedBridge.lean"],
                f"{eb_name}: unexpectedly matched original ExportedBridge.lean SHA-256",
            )
            rc_eb = run_measured(
                [str(lean_exe), "-j1", "-o", f"{eb_name}.olean", f"{eb_name}.lean"],
                cwd=shared_dir,
                env=lean_env,
            )
            require(
                rc_eb["exit"] == 0,
                f"failed compiling {eb_name}:\n{rc_eb['stdout']}\n{rc_eb['stderr']}",
            )
            return eb_name, fresh_sha, rc_eb["wallSeconds"]

        def run_fresh_bridge_refutation(
            mod_tag: str,
            dag_data: dict[str, Any],
            *,
            five_pt_mode: str = "none",
            counterexample: tuple[int, int, int, str] | None = None,
        ) -> dict[str, Any]:
            # Distinguish sufficient-recognizer rejection (`verifyCycleGraph = false`) from actual
            # semantic inequivalence (`¬ ∀ c p r, ...` proved inside `FreshBridge_<mod_tag>` when
            # `counterexample` is provided):
            eb_name, fresh_sha, eb_wall = write_fresh_bridge_module(
                mod_tag, dag_data, five_pt_mode=five_pt_mode, counterexample=counterexample
            )
            claim_file = shared_dir / f"Claim_{mod_tag}.lean"
            claim_file.write_text(
                f"import CycleEncoding\nimport {eb_name}\nimport CycleGraphEquivCore\n"
                "open CycleEncoding CycleGraphEquiv\n"
                "set_option maxRecDepth 32768\n"
                "set_option maxHeartbeats 800000\n"
                f"theorem must_fail : verifyCycleGraph {eb_name}.rustDagOffset0Defs "
                f"{eb_name}.rustDagOffset0WordLits {eb_name}.rustDagOffset0CondLits = true := by decide\n"
            )
            rc_cl = run_measured([str(lean_exe), "-j1", claim_file.name], cwd=shared_dir, env=lean_env)
            combined = rc_cl["stdout"] + rc_cl["stderr"]
            refuted = rc_cl["exit"] == 1 and "Tactic `decide` proved that the proposition" in combined
            require(refuted, f"expected Lean kernel decide refutation for {mod_tag}, got:\n{rc_cl}")

            sem_inequiv_proved = counterexample is not None
            cex_info = (
                {
                    "c": counterexample[0],
                    "p": counterexample[1],
                    "r": counterexample[2],
                    "discrepancy": counterexample[3],
                }
                if counterexample is not None
                else None
            )
            out_rec: dict[str, Any] = {
                "scope": "supplemental disposable control (distinct from the 13 registered recipe declarations)",
                "freshBridgeModule": eb_name,
                "freshBridgeSha256": fresh_sha,
                "boundarySurvivalMode": five_pt_mode,
                "recognizerClaimExitCode": rc_cl["exit"],
                "sufficientRecognizerRejected": refuted,
                "semanticInequivalenceCheckedByInspector": False,
                "kernelCounterexample": cex_info,
                "inspectorChecks": {},
                "wallSeconds": round(eb_wall + rc_cl["wallSeconds"], 4),
            }
            if counterexample is None:
                out_rec["predicateConjunctionSemanticallyEquivalent"] = True
                out_rec["note"] = (
                    "3-of-4 condition omission rejected by 4-condition cycle-interface arity and "
                    "sufficient recognizer; 65-variable conjunction predicate remains semantically equivalent"
                )
            return out_rec

        def five_points_type_for(eb_name: str) -> str:
            return (
                f"dagAcceptsWitness {eb_name}.rustDagOffset0Defs {eb_name}.rustDagOffset0WordLits {eb_name}.rustDagOffset0CondLits (BitVec.ofInt 64 I64_MIN) = true ∧ "
                f"dagAcceptsWitness {eb_name}.rustDagOffset0Defs {eb_name}.rustDagOffset0WordLits {eb_name}.rustDagOffset0CondLits (BitVec.ofInt 64 (-1)) = true ∧ "
                f"dagAcceptsWitness {eb_name}.rustDagOffset0Defs {eb_name}.rustDagOffset0WordLits {eb_name}.rustDagOffset0CondLits (BitVec.ofInt 64 0) = true ∧ "
                f"dagAcceptsWitness {eb_name}.rustDagOffset0Defs {eb_name}.rustDagOffset0WordLits {eb_name}.rustDagOffset0CondLits (BitVec.ofInt 64 1) = true ∧ "
                f"dagAcceptsWitness {eb_name}.rustDagOffset0Defs {eb_name}.rustDagOffset0WordLits {eb_name}.rustDagOffset0CondLits (BitVec.ofInt 64 I64_MAX) = true"
            )

        def word_inequiv_type_for(eb_name: str) -> str:
            return (
                f"¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                f"let vals := evalDag {eb_name}.rustDagOffset0Defs (packInputBits c p r); "
                f"{eb_name}.rustDagOffset0CondLits.all (readLit vals) = true → "
                f"evalWord64 vals {eb_name}.rustDagOffset0WordLits = CircuitReconstruct64 zeroOffsetCircuit c p r)"
            )

        def cond_inequiv_type_for(eb_name: str) -> str:
            return (
                f"¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                f"{eb_name}.rustDagOffset0CondLits.all "
                f"(readLit (evalDag {eb_name}.rustDagOffset0Defs (packInputBits c p r))) = "
                f"CircuitConditionsHold zeroOffsetCircuit c p r)"
            )

        log_step("disposable fresh-identity control 1/5: swap-42-43")
        lean_swap = run_fresh_bridge_refutation(
            "Swap42And43", muts["swap42And43"], five_pt_mode="all5", counterexample=(7, 0, 0, "word")
        )
        log_step("disposable fresh-identity control 2/5: reject-42")
        lean_rej42 = run_fresh_bridge_refutation(
            "Reject42", muts["wrongAdmissionReject42"], five_pt_mode="zero_vs_42", counterexample=(7, 0, 0, "cond")
        )
        log_step("disposable fresh-identity control 3/5: admit-p3")
        lean_admit_p3 = run_fresh_bridge_refutation(
            "AdmitP3", muts["wrongAdmissionAdmitP3"], counterexample=(0, 3, 0, "cond")
        )
        log_step("disposable fresh-identity control 4/5: omit-first-cond")
        lean_omit_first = run_fresh_bridge_refutation("OmitFirstCond", muts["omittedFirstCond"])

        log_step("disposable fresh-identity control 5/5: restored-valid + Inspect.lean verification of all supplemental claims")
        eb_rest, fresh_rest_sha, eb_rest_wall = write_fresh_bridge_module(
            "RestoredValid", muts["restoredTransformed"], five_pt_mode="all5"
        )
        claim_rest = "Claim_RestoredValid"
        claim_rest_file = shared_dir / f"{claim_rest}.lean"
        claim_rest_file.write_text(
            f"import CycleEncoding\nimport {eb_rest}\nimport CycleGraphEquivCore\n"
            f"namespace {claim_rest}\n"
            "open CycleEncoding CycleGraphEquiv\n"
            "set_option maxRecDepth 32768\n"
            "set_option maxHeartbeats 800000\n"
            f"theorem disp_verify : verifyCycleGraph {eb_rest}.rustDagOffset0Defs "
            f"{eb_rest}.rustDagOffset0WordLits {eb_rest}.rustDagOffset0CondLits = true := by decide\n"
            "theorem disp_universal (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :\n"
            f"    let vals := evalDag {eb_rest}.rustDagOffset0Defs (packInputBits c p r)\n"
            f"    {eb_rest}.rustDagOffset0CondLits.all (readLit vals) = CircuitConditionsHold zeroOffsetCircuit c p r ∧\n"
            f"    evalWord64 vals {eb_rest}.rustDagOffset0WordLits = CircuitReconstruct64 zeroOffsetCircuit c p r :=\n"
            "  (verifyCycleGraph_sound _ _ _ disp_verify).2 c p r\n"
            f"end {claim_rest}\n"
        )
        rc_rest_cl = run_measured(
            [str(lean_exe), "-j1", "-o", f"{claim_rest}.olean", claim_rest_file.name],
            cwd=shared_dir,
            env=lean_env,
        )
        require(
            rc_rest_cl["exit"] == 0,
            f"valid restored claim failed to compile:\n{rc_rest_cl['stdout']}\n{rc_rest_cl['stderr']}",
        )

        # Verify ALL 7 supplemental disposable theorems via Inspect.lean (`#registered_theorem`)
        # for exact expected statement types and foundational-v1 transitive axioms (never relying on
        # `lean` exit code 0 alone!):
        rest_univ_type = (
            f"∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            f"let vals := evalDag {eb_rest}.rustDagOffset0Defs (packInputBits c p r); "
            f"{eb_rest}.rustDagOffset0CondLits.all (readLit vals) = CircuitConditionsHold zeroOffsetCircuit c p r ∧ "
            f"evalWord64 vals {eb_rest}.rustDagOffset0WordLits = CircuitReconstruct64 zeroOffsetCircuit c p r"
        )
        rej42_boundary_type = (
            "dagAcceptsWitness FreshBridge_Reject42.rustDagOffset0Defs "
            "FreshBridge_Reject42.rustDagOffset0WordLits FreshBridge_Reject42.rustDagOffset0CondLits "
            "(BitVec.ofInt 64 0) = true ∧ "
            "dagAcceptsWitness FreshBridge_Reject42.rustDagOffset0Defs "
            "FreshBridge_Reject42.rustDagOffset0WordLits FreshBridge_Reject42.rustDagOffset0CondLits "
            "(BitVec.ofInt 64 42) = false"
        )
        supplemental_queries = [
            ("FreshBridge_Swap42And43.five_points_survive", five_points_type_for("FreshBridge_Swap42And43")),
            ("FreshBridge_Swap42And43.semantic_inequiv", word_inequiv_type_for("FreshBridge_Swap42And43")),
            ("FreshBridge_Reject42.boundary_zero_survives_and_42_rejected", rej42_boundary_type),
            ("FreshBridge_Reject42.semantic_inequiv", cond_inequiv_type_for("FreshBridge_Reject42")),
            ("FreshBridge_AdmitP3.semantic_inequiv", cond_inequiv_type_for("FreshBridge_AdmitP3")),
            (f"{claim_rest}.disp_universal", rest_univ_type),
            (f"{eb_rest}.five_points_survive", five_points_type_for(eb_rest)),
        ]
        query_all_file = shared_dir / "Query_SupplementalDisposable.lean"
        query_all_file.write_text(
            "import Inspect\n"
            "import FreshBridge_Swap42And43\n"
            "import FreshBridge_Reject42\n"
            "import FreshBridge_AdmitP3\n"
            f"import {claim_rest}\n"
            f"open CycleEncoding CycleGraphEquiv {claim_rest}\n"
            + "\n".join(f"#registered_theorem {qname} : ({qtype})" for qname, qtype in supplemental_queries)
            + "\n"
        )
        rc_q = run_measured([str(lean_exe), "-j1", query_all_file.name], cwd=shared_dir, env=lean_env)
        require(
            rc_q["exit"] == 0,
            f"Inspect.lean query failed on supplemental disposable claims:\n{rc_q['stdout']}\n{rc_q['stderr']}",
        )
        facts = [
            json.loads(ln.removeprefix("ITL_THEOREM "))
            for ln in (rc_q["stdout"] + rc_q["stderr"]).splitlines()
            if ln.startswith("ITL_THEOREM ")
        ]
        require(
            [f["name"] for f in facts] == [qn for qn, _ in supplemental_queries]
            and all(f["statement"] == "matched" for f in facts),
            f"supplemental Inspect.lean facts mismatch: {facts}",
        )
        inspected_by_name: dict[str, dict[str, Any]] = {}
        for (qname, qtype), fact in zip(supplemental_queries, facts):
            deps = {ax: kernel.dependency(ax, policy) for ax in sorted(set(fact["axioms"]))}
            require(
                set(deps.values()) <= {"foundational"},
                f"non-foundational axioms in supplemental disposable claim {qname}: {deps}",
            )
            inspected_by_name[qname] = {
                "type": qtype,
                "statement": fact["statement"],
                "dependencies": deps,
            }

        lean_swap["semanticInequivalenceCheckedByInspector"] = True
        lean_swap["inspectorChecks"] = {
            "FreshBridge_Swap42And43.five_points_survive": inspected_by_name[
                "FreshBridge_Swap42And43.five_points_survive"
            ],
            "FreshBridge_Swap42And43.semantic_inequiv": inspected_by_name[
                "FreshBridge_Swap42And43.semantic_inequiv"
            ],
        }
        lean_rej42["semanticInequivalenceCheckedByInspector"] = True
        lean_rej42["inspectorChecks"] = {
            "FreshBridge_Reject42.boundary_zero_survives_and_42_rejected": inspected_by_name[
                "FreshBridge_Reject42.boundary_zero_survives_and_42_rejected"
            ],
            "FreshBridge_Reject42.semantic_inequiv": inspected_by_name[
                "FreshBridge_Reject42.semantic_inequiv"
            ],
        }
        lean_admit_p3["semanticInequivalenceCheckedByInspector"] = True
        lean_admit_p3["inspectorChecks"] = {
            "FreshBridge_AdmitP3.semantic_inequiv": inspected_by_name[
                "FreshBridge_AdmitP3.semantic_inequiv"
            ]
        }
        lean_restored: dict[str, Any] = {
            "scope": "supplemental disposable control (distinct from the 13 registered recipe declarations)",
            "freshBridgeModule": eb_rest,
            "freshBridgeSha256": fresh_rest_sha,
            "fivePointsCheckedByInspector": True,
            "universalEquivalenceCheckedByInspector": True,
            "inspectorChecks": {
                f"{claim_rest}.disp_universal": inspected_by_name[f"{claim_rest}.disp_universal"],
                f"{eb_rest}.five_points_survive": inspected_by_name[f"{eb_rest}.five_points_survive"],
            },
            "wallSeconds": round(eb_rest_wall + rc_rest_cl["wallSeconds"] + rc_q["wallSeconds"], 4),
        }

        # Also run full standalone `lean_kernel.check` on fresh disposable `lean-kernel-recipe/v1`
        # packages with freshly hashed `ExportedBridge.lean` files for `swap-42-43` (semantic
        # rejection with 5-point `ExportedBridge` compilation passing) and `restored-valid`
        # (end-to-end `lean_kernel.check` acceptance under `foundational-v1`).
        def run_standalone_disposable_recipe(label: str, dag_data: dict[str, Any]) -> dict[str, Any]:
            log_step(f"standalone fresh-identity lean_kernel.check recipe: {label}")
            case_root = base_td / f"recipe-{label}"
            (case_root / "q114").mkdir(parents=True)
            (case_root / "q140").mkdir(parents=True)
            ce_dst = case_root / "q114/CycleEncoding.lean"
            eb_dst = case_root / "q114/ExportedBridge.lean"
            eq_dst = case_root / "q140/CycleGraphEquivCore.lean"
            cl_dst = case_root / "q140/DisposableUniversalClaim.lean"

            shutil.copy2(CYCLE_LEAN_PATH, ce_dst)
            eb_dst.write_text(
                replace_bridge_dags(
                    parsed["rawBridgeText"],
                    off0_gates=dag_data["gates"],
                    off0_words=dag_data["wordLits"],
                    off0_conds=dag_data["condLits"],
                    keep_five_point_theorems=True,
                )
            )
            eq_dst.write_text(standalone_core)
            cl_dst.write_text(
                DISPOSABLE_UNIVERSAL_CLAIM_LEAN.replace("import CycleGraphEquiv", "import CycleGraphEquivCore", 1)
            )
            fresh_eb_sha = sha256_file(eb_dst)
            disp_recipe = {
                "schema": "lean-kernel-recipe/v1",
                "tool": "tool:lean-4.36.0",
                "policy": "foundational-v1",
                "id": f"q140-disposable-recipe-{label}/v1",
                "algorithm": ALGORITHM_ID,
                "property": f"disposable fresh-identity recipe check ({label})",
                "parameters": {"case": label},
                "modules": [
                    {
                        "name": "CycleEncoding",
                        "source": "q114/CycleEncoding.lean",
                        "sha256": sha256_file(ce_dst),
                        "imports": [],
                        "open": ["CycleEncoding"],
                    },
                    {
                        "name": "ExportedBridge",
                        "source": "q114/ExportedBridge.lean",
                        "sha256": fresh_eb_sha,
                        "imports": ["CycleEncoding"],
                        "open": ["CycleEncoding", "ExportedBridge"],
                    },
                    {
                        "name": "CycleGraphEquivCore",
                        "source": "q140/CycleGraphEquivCore.lean",
                        "sha256": sha256_file(eq_dst),
                        "imports": ["CycleEncoding"],
                        "open": ["CycleEncoding", "CycleGraphEquiv"],
                    },
                    {
                        "name": "DisposableUniversalClaim",
                        "source": "q140/DisposableUniversalClaim.lean",
                        "sha256": sha256_file(cl_dst),
                        "imports": ["CycleEncoding", "ExportedBridge", "CycleGraphEquivCore"],
                        "open": ["CycleEncoding", "ExportedBridge", "CycleGraphEquiv", "DisposableUniversalClaim"],
                    },
                ],
                "declarations": [
                    {
                        "name": "ExportedBridge.rust_dag_five_points_offset0",
                        "module": "ExportedBridge",
                        "type": (
                            "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 I64_MIN) = true ∧ "
                            "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 (-1)) = true ∧ "
                            "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 0) = true ∧ "
                            "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 1) = true ∧ "
                            "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 I64_MAX) = true"
                        ),
                    },
                    {
                        "name": "DisposableUniversalClaim.disp_offset0_universal",
                        "module": "DisposableUniversalClaim",
                        "type": (
                            "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                            "let vals := evalDag rustDagOffset0Defs (packInputBits c p r); "
                            "rustDagOffset0CondLits.all (readLit vals) = CircuitConditionsHold zeroOffsetCircuit c p r ∧ "
                            "evalWord64 vals rustDagOffset0WordLits = CircuitReconstruct64 zeroOffsetCircuit c p r"
                        ),
                    },
                    {
                        "name": "DisposableUniversalClaim.disp_offsetMax_universal",
                        "module": "DisposableUniversalClaim",
                        "type": (
                            "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                            "let vals := evalDag rustDagOffsetMaxDefs (packInputBits c p r); "
                            "rustDagOffsetMaxCondLits.all (readLit vals) = CircuitConditionsHold zeroOffsetCircuit c p r ∧ "
                            "evalWord64 vals rustDagOffsetMaxWordLits = CircuitReconstruct64 zeroOffsetCircuit c p r"
                        ),
                    },
                ],
                "control": {
                    "module": "CycleEncoding",
                    "proposition": (
                        "CycleEncoding.CircuitReconstruct64 CycleEncoding.zeroOffsetCircuit "
                        "(-1 : BitVec 62) (2 : BitVec 2) (0 : BitVec 1) = (-1 : BitVec 64)"
                    ),
                },
            }
            res_rec = kernel.check(
                disp_recipe, case_root / "out", root=case_root, installation=installation
            )
            eb_exit = res_rec.get("logs", {}).get("compile-ExportedBridge", {}).get("exit")
            claim_stdout_path = case_root / "out/compile-DisposableUniversalClaim.stdout"
            claim_msg = claim_stdout_path.read_text() if claim_stdout_path.is_file() else ""
            return {
                "recipeId": disp_recipe["id"],
                "freshExportedBridgeSha256": fresh_eb_sha,
                "exportedBridgeFivePointsExit": eb_exit,
                "run": res_rec["run"],
                "firstBlocker": res_rec["firstBlocker"],
                "passed": (res_rec["run"] == "completed" and res_rec["firstBlocker"] is None),
                "kernelDecideRefutationObserved": (
                    "Tactic `decide` proved that the proposition" in claim_msg
                ),
            }

        recipe_swap = run_standalone_disposable_recipe("swap-42-43", muts["swap42And43"])
        require(
            recipe_swap["exportedBridgeFivePointsExit"] == 0
            and recipe_swap["passed"] is False
            and recipe_swap["run"] == "completed"
            and recipe_swap["kernelDecideRefutationObserved"] is True,
            f"unexpected standalone disposable recipe result for swap-42-43: {recipe_swap}",
        )
        recipe_restored = run_standalone_disposable_recipe("restored-valid", muts["restoredTransformed"])
        require(
            recipe_restored["exportedBridgeFivePointsExit"] == 0 and recipe_restored["passed"] is True,
            f"unexpected standalone disposable recipe result for restored-valid: {recipe_restored}",
        )
        lean_swap["standaloneFreshRecipe"] = recipe_swap
        lean_restored["standaloneFreshRecipe"] = recipe_restored

    return {
        "interiorSwap42And43": {"leanFreshIdentity": lean_swap, "robdd": robdd_swap},
        "wrongAdmissionAdmitP3": {"leanFreshIdentity": lean_admit_p3, "robdd": robdd_admit_p3},
        "wrongAdmissionReject42": {"leanFreshIdentity": lean_rej42, "robdd": robdd_rej42},
        "omittedRedundantFirstCondition": {
            "leanFreshIdentity": lean_omit_first,
            "robdd": robdd_omit_first,
            "strictCycleInterfaceRejection": omit_first_strict_err,
        },
        "validRestoredCommutedReordered": {"leanFreshIdentity": lean_restored, "robdd": robdd_restored},
    }


def run_malformed_graph_controls(parsed: dict[str, Any]) -> dict[str, Any]:
    """Verify strict rejection (without default-Boolean repair) of malformed or incomplete graphs."""
    base_gates = parsed["offset0"]["gates"]
    base_words = parsed["offset0"]["wordLits"]
    base_conds = parsed["offset0"]["condLits"]

    cases = {
        "missingInput65": (
            [("unused",), ("constTrue",)] + [("input", i) for i in range(1, 65)],
            [1] * 64,
            [1, 1, 1, 1],
            "missing required input bits: [65]",
        ),
        "outOfRangeInput66": (
            [("unused",), ("constTrue",)] + [("input", i) for i in range(1, 66)] + [("input", 66)],
            [1] * 64,
            [1, 1, 1, 1],
            "out-of-range input bit 66",
        ),
        "unusedSlotHole": (
            [("unused",), ("constTrue",), ("unused",)] + [("input", i) for i in range(1, 66)],
            [1] * 64,
            [1, 1, 1, 1],
            "unexpected .unused hole",
        ),
        "forwardReference": (
            [("unused",), ("constTrue",)] + [("input", i) for i in range(1, 66)] + [("and", 68, 1), ("and", 1, 1)],
            [1] * 64,
            [1, 1, 1, 1],
            "non-topological or undefined operand 68",
        ),
        "selfReference": (
            [("unused",), ("constTrue",)] + [("input", i) for i in range(1, 66)] + [("xor", 67, 1)],
            [1] * 64,
            [1, 1, 1, 1],
            "non-topological or undefined operand 67",
        ),
        "danglingOutputLiteral": (
            base_gates,
            base_words[:63] + [900],
            base_conds,
            "wordLits[63] = 900 references undefined gate",
        ),
        "danglingConditionLiteral": (
            base_gates,
            base_words,
            base_conds[:3] + [-900],
            "condLits[3] = -900 references undefined gate",
        ),
        "omittedOutputLiteral63Of64": (
            base_gates,
            base_words[:63],
            base_conds,
            "expected 64 wordLits, got 63",
        ),
        "emptyConditionList": (
            base_gates,
            base_words,
            [],
            "condLits must not be empty",
        ),
        "omittedConditionLiteral3Of4": (
            base_gates,
            base_words,
            base_conds[1:],
            "cycle-interface condLits arity mismatch: expected 4, got 3",
        ),
    }

    report: dict[str, Any] = {}
    env0 = pack_input_bits_strict(0, 0, 0)
    for name, (g, w, c, expected_substr) in cases.items():
        try:
            eval_dag_strict_concrete(g, w, c, env0, expected_cond_arity=4)
        except StrictDagError as exc:
            msg = str(exc)
            require(expected_substr in msg, f"malformed control {name} failed with unexpected error: {msg}")
            report[name] = {"rejectedWithoutDefaultRepair": True, "error": msg}
        else:
            raise RuntimeError(f"malformed control {name} was unexpectedly accepted!")
    return report


# ---------------------------------------------------------------------------
# 6. Main Lean Kernel Runner & Standard Trust Policy Negative Controls
# ---------------------------------------------------------------------------


def run_robdd_semantic_controls(parsed: dict[str, Any]) -> dict[str, Any]:
    """Run the fast (<50 ms) exhaustive 65-variable ROBDD checks on all 5 mutated/restored graphs."""
    muts = build_mutated_dags(parsed)
    robdd_swap = check_dag_against_spec_robdd(
        muts["swap42And43"]["gates"], muts["swap42And43"]["wordLits"], muts["swap42And43"]["condLits"]
    )
    require(
        robdd_swap["conditionsMatchAll2Pow65"] is True
        and robdd_swap["admittedAssignmentCount"] == str(1 << 64)
        and robdd_swap["wordMatchesOnAllAdmitted"] is False
        and robdd_swap["wordCounterexample"] is not None
        and robdd_swap["wordCounterexample"]["c"] == 7
        and robdd_swap["wordCounterexample"]["p"] == 0,
        f"unexpected ROBDD swap42And43 result: {robdd_swap}",
    )
    robdd_admit_p3 = check_dag_against_spec_robdd(
        muts["wrongAdmissionAdmitP3"]["gates"],
        muts["wrongAdmissionAdmitP3"]["wordLits"],
        muts["wrongAdmissionAdmitP3"]["condLits"],
        expected_cond_arity=None,
    )
    require(
        robdd_admit_p3["conditionsMatchAll2Pow65"] is False
        and robdd_admit_p3["p3AdmittedCount"] > 0
        and robdd_admit_p3["conditionCounterexample"] is not None
        and robdd_admit_p3["conditionCounterexample"]["p"] == 3,
        f"unexpected ROBDD admitP3 result: {robdd_admit_p3}",
    )
    robdd_rej42 = check_dag_against_spec_robdd(
        muts["wrongAdmissionReject42"]["gates"],
        muts["wrongAdmissionReject42"]["wordLits"],
        muts["wrongAdmissionReject42"]["condLits"],
        expected_cond_arity=4,
    )
    require(
        robdd_rej42["admittedAssignmentCount"] == str((1 << 64) - 1)
        and robdd_rej42["conditionCounterexample"] is not None
        and robdd_rej42["conditionCounterexample"]["c"] == 7
        and robdd_rej42["conditionCounterexample"]["p"] == 0
        and robdd_rej42["conditionCounterexample"]["r"] == 0,
        f"unexpected ROBDD reject42 result: {robdd_rej42}",
    )
    robdd_omit_first = check_dag_against_spec_robdd(
        muts["omittedFirstCond"]["gates"],
        muts["omittedFirstCond"]["wordLits"],
        muts["omittedFirstCond"]["condLits"],
        expected_cond_arity=None,
    )
    require(
        robdd_omit_first["conditionsMatchAll2Pow65"] is True
        and robdd_omit_first["fourIndividualCondPredicatesMatch"] is False
        and robdd_omit_first["universalEquivalenceHolds"] is False,
        f"unexpected ROBDD omitFirstCond result: {robdd_omit_first}",
    )
    robdd_restored = check_dag_against_spec_robdd(
        muts["restoredTransformed"]["gates"],
        muts["restoredTransformed"]["wordLits"],
        muts["restoredTransformed"]["condLits"],
        expected_cond_arity=4,
    )
    require(robdd_restored["universalEquivalenceHolds"] is True, f"ROBDD restored failed: {robdd_restored}")
    return {
        "interiorSwap42And43": robdd_swap,
        "wrongAdmissionAdmitP3": robdd_admit_p3,
        "wrongAdmissionReject42": robdd_rej42,
        "omittedRedundantFirstCondition": robdd_omit_first,
        "validRestoredCommutedReordered": robdd_restored,
    }


def run_lean_kernel_and_controls(
    recipe: dict[str, Any],
    *,
    parsed: dict[str, Any],
    dirty_q114_control: dict[str, Any],
    omitted_decl_control: dict[str, Any],
    measure_repeats: bool = False,
    measure_warm: bool = False,
    with_disposable_fresh_identities: bool = False,
) -> dict[str, Any]:
    lean_exe, tool_info = kernel.resolve()
    installation = (lean_exe, tool_info)

    one_shot_code = (
        "import json, sys; from pathlib import Path; "
        f"sys.path.insert(0, {str(ROOT / 'lib/python')!r}); "
        f"sys.path.insert(0, {str(ROOT / 'jobs')!r}); "
        "import lean_kernel as k; "
        "rec = json.loads(Path(sys.argv[1]).read_text()); "
        "m = k.check(rec, Path(sys.argv[2])); "
        "(Path(sys.argv[2]) / 'result-summary.json').write_text(json.dumps(m))"
    )
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="lean-q140-check-") as td:
        rec_tmp = Path(td) / "recipe.json"
        rec_tmp.write_text(json.dumps(recipe))
        dest1 = Path(td) / "attempt1"
        sub_env = {**os.environ, "TMPDIR": str(scratch_base())}
        if measure_warm and not measure_repeats:
            log_step("phase 2 (measure-warm): precompiling warm .olean cache and timing QueryEquiv.lean")
            inputs = kernel.ident_inputs(recipe, tool_info)
            computed_model_id = kernel.key(inputs)
            reg_sha = kernel.key(recipe)
            warm_dir = Path(td) / "warm"
            warm_dir.mkdir()
            lean_env = {
                "HOME": str(warm_dir),
                "PATH": f"{lean_exe.parent}:/usr/bin:/bin",
                "LEAN_PATH": str(warm_dir),
                "LEAN_SYSROOT": str(lean_exe.parents[1]),
                "LC_ALL": "C.UTF-8",
            }
            for src_path, local_name in [
                (ROOT / "lib/lean/Inspect.lean", "Inspect.lean"),
                (CYCLE_LEAN_PATH, "CycleEncoding.lean"),
                (BRIDGE_LEAN_PATH, "ExportedBridge.lean"),
                (EQUIV_LEAN_PATH, "CycleGraphEquiv.lean"),
            ]:
                shutil.copy2(src_path, warm_dir / local_name)
                res_c = run_measured(
                    [str(lean_exe), "-j1", "-o", local_name.replace(".lean", ".olean"), local_name],
                    cwd=warm_dir,
                    env=lean_env,
                )
                require(
                    res_c["exit"] == 0,
                    f"failed precompiling {local_name}:\n{res_c['stdout']}\n{res_c['stderr']}",
                )
            equiv_mod = next(m for m in recipe["modules"] if m["name"] == "CycleGraphEquiv")
            prefix = "import Inspect\nimport CycleGraphEquiv\n" + "".join(
                f"open {n}\n" for n in equiv_mod.get("open", [])
            )
            query_src = (
                prefix
                + "\n".join(
                    f'#registered_theorem {r["name"]} : ({r["type"]})' for r in recipe["declarations"]
                )
                + "\n"
            )
            (warm_dir / "QueryEquiv.lean").write_text(query_src)
            warm_inspect = run_measured([str(lean_exe), "-j1", "QueryEquiv.lean"], cwd=warm_dir, env=lean_env)
            require(
                warm_inspect["exit"] == 0,
                f"QueryEquiv.lean failed:\n{warm_inspect['stdout']}\n{warm_inspect['stderr']}",
            )
            policy = kernel.load(ROOT / "lib/lean/foundational-v1.json")
            facts = [
                json.loads(ln.removeprefix("ITL_THEOREM "))
                for ln in (warm_inspect["stdout"] + warm_inspect["stderr"]).splitlines()
                if ln.startswith("ITL_THEOREM ")
            ]
            require(len(facts) == len(recipe["declarations"]), "warm query declaration count mismatch")
            decls_out = []
            for r_decl, fact in zip(recipe["declarations"], facts):
                require(fact["statement"] == "matched", f"warm statement mismatch on {r_decl['name']}")
                deps = {ax: kernel.dependency(ax, policy) for ax in sorted(set(fact["axioms"]))}
                require(set(deps.values()) <= {"foundational"}, f"unexpected axiom in {r_decl['name']}: {deps}")
                decls_out.append(
                    {"name": r_decl["name"], "module": r_decl["module"], "status": "checked", "dependencies": deps}
                )
            log_step(f"warm inspect done in {warm_inspect['wallSeconds']}s (peak {warm_inspect['peakKiB']} KiB)")
            return {
                "tool": tool_info,
                "policy": policy,
                "modelId": computed_model_id,
                "registrationSha256": reg_sha,
                "checkedCount": len(decls_out),
                "declarations": decls_out,
                "negativeControls": None,
                "disposableFreshIdentityControls": None,
                "costs": {
                    "initialFullKernelCheckSeconds": None,
                    "initialFullKernelCheckPeakKiB": None,
                    "repeatFullKernelCheckSeconds": None,
                    "repeatFullKernelCheckPeakKiB": None,
                    "warmPrecompiledInspectSeconds": warm_inspect["wallSeconds"],
                    "warmPrecompiledInspectPeakKiB": warm_inspect["peakKiB"],
                },
            }

        log_step("phase 2: running main lean_kernel.check on cycle-graph.lean-recipe.json")
        cold_sub = run_measured(
            [sys.executable, "-c", one_shot_code, str(rec_tmp), str(dest1)], cwd=ROOT, env=sub_env
        )
        if cold_sub["exit"] != 0:
            raise RuntimeError(f"initial lean_kernel subprocess failed:\n{cold_sub['stderr']}")
        model1 = json.loads((dest1 / "result-summary.json").read_text())
        if model1["run"] != "completed" or model1["firstBlocker"] is not None:
            raise RuntimeError(f"lean_kernel.check failed:\n{json.dumps(model1, indent=2)}")
        require(
            all(d["status"] == "checked" for d in model1["declarations"]),
            "not all registered Q140 declarations checked",
        )
        require(
            model1["control"]["status"] == "false proposition rejected",
            f"unexpected negative control status: {model1['control']}",
        )
        log_step(f"phase 2 done in {cold_sub['wallSeconds']}s (peak {cold_sub['peakKiB']} KiB)")

        wall1 = cold_sub["wallSeconds"]
        peak1 = cold_sub["peakKiB"]
        wall2 = None
        peak2 = None
        warm_inspect_wall = None
        warm_inspect_peak = None

        if measure_repeats:
            wall2 = wall1
            peak2 = peak1
            wall1 = None
            peak1 = None
            return {
                "tool": tool_info,
                "policy": kernel.load(ROOT / "lib/lean/foundational-v1.json"),
                "modelId": model1["modelId"],
                "registrationSha256": model1["registrationSha256"],
                "checkedCount": len(model1["declarations"]),
                "declarations": [
                    {
                        "name": d["name"],
                        "module": d["module"],
                        "status": d["status"],
                        "dependencies": d["dependencies"],
                    }
                    for d in model1["declarations"]
                ],
                "negativeControls": None,
                "disposableFreshIdentityControls": None,
                "costs": {
                    "initialFullKernelCheckSeconds": wall1,
                    "initialFullKernelCheckPeakKiB": peak1,
                    "repeatFullKernelCheckSeconds": wall2,
                    "repeatFullKernelCheckPeakKiB": peak2,
                    "warmPrecompiledInspectSeconds": None,
                    "warmPrecompiledInspectPeakKiB": None,
                },
            }

        # Trust Control A: Malformed negative-control import rejected as "missing import"
        bad_import_recipe = {
            **recipe,
            "id": RECIPE_ID + "-bad-import",
            "modules": [recipe["modules"][0]],
            "declarations": [
                {
                    "name": "CycleEncoding.offset0_preserves_all_signed64",
                    "module": "CycleEncoding",
                    "type": "PreservesAllSigned64 specOffset0",
                }
            ],
            "control": {
                "module": "CycleEncoding",
                "imports": ["MalformedNonExistentImport"],
                "proposition": "(0 : BitVec 8) = 1",
            },
        }
        bad_import_model = kernel.check(bad_import_recipe, Path(td) / "bad-import", installation=installation)
        require(
            bad_import_model["control"]["status"] == "missing import"
            and bad_import_model["firstBlocker"] is not None,
            f"malformed import control unexpected result: {bad_import_model}",
        )

        # Trust Control B: Proof hole (`sorry`) flagged as `{"sorryAx": "proof hole"}`
        hole_root = Path(td) / "hole-root"
        (hole_root / "hole").mkdir(parents=True)
        hole_lean = hole_root / "hole/HoleControl.lean"
        hole_lean.write_text("namespace HoleControl\ntheorem fake : (1 : Int) = 2 := by sorry\nend HoleControl\n")
        hole_recipe = {
            "schema": "lean-kernel-recipe/v1",
            "tool": "tool:lean-4.36.0",
            "policy": "foundational-v1",
            "id": "q140-hole-control/v1",
            "algorithm": "control",
            "property": "control",
            "parameters": {},
            "modules": [
                {
                    "name": "HoleControl",
                    "source": "hole/HoleControl.lean",
                    "sha256": sha256_file(hole_lean),
                    "imports": [],
                    "open": [],
                }
            ],
            "declarations": [{"name": "HoleControl.fake", "module": "HoleControl", "type": "(1 : Int) = 2"}],
            "control": {"module": "HoleControl", "proposition": "(1 : Int) = 2"},
        }
        hole_model = kernel.check(hole_recipe, Path(td) / "hole-out", root=hole_root, installation=installation)
        require(
            hole_model["declarations"][0]["status"] == "additional dependency"
            and hole_model["declarations"][0]["dependencies"] == {"sorryAx": "proof hole"},
            f"proof hole control unexpected result: {hole_model}",
        )

        # Trust Control C: Native evaluation (`native_decide`) flagged as `"native evaluation"`
        nat_lean = hole_root / "hole/NativeControl.lean"
        nat_lean.write_text(
            "namespace NativeControl\ntheorem bv : ((1 : BitVec 8) + 1 == 2) = true := by native_decide\nend NativeControl\n"
        )
        nat_recipe = {
            "schema": "lean-kernel-recipe/v1",
            "tool": "tool:lean-4.36.0",
            "policy": "foundational-v1",
            "id": "q140-native-control/v1",
            "algorithm": "control",
            "property": "control",
            "parameters": {},
            "modules": [
                {
                    "name": "NativeControl",
                    "source": "hole/NativeControl.lean",
                    "sha256": sha256_file(nat_lean),
                    "imports": [],
                    "open": [],
                }
            ],
            "declarations": [
                {"name": "NativeControl.bv", "module": "NativeControl", "type": "((1 : BitVec 8) + 1 == 2) = true"}
            ],
            "control": {"module": "NativeControl", "proposition": "(1 : BitVec 8) = 0"},
        }
        nat_model = kernel.check(nat_recipe, Path(td) / "nat-out", root=hole_root, installation=installation)
        require(
            nat_model["declarations"][0]["status"] == "additional dependency"
            and "native evaluation" in nat_model["declarations"][0]["dependencies"].values(),
            f"native_decide control unexpected result: {nat_model}",
        )

        # Trust Control D: Stale / mismatched Q114 `ExportedBridge.lean` digest rejected as `"missing inputs"`
        stale_recipe = {
            **recipe,
            "modules": [
                recipe["modules"][0],
                {**recipe["modules"][1], "sha256": "0" * 64},
                recipe["modules"][2],
            ],
        }
        stale_model = kernel.check(stale_recipe, Path(td) / "stale-out", installation=installation)
        require(
            stale_model["run"] == "missing inputs"
            and "ExportedBridge.lean" in (stale_model["firstBlocker"] or ""),
            f"stale digest control unexpected result: {stale_model}",
        )

        # Trust Control E: Missing theorem declaration flagged as `"missing statement"`
        missing_decl_recipe = {
            **hole_recipe,
            "id": "q140-missing-decl-control/v1",
            "declarations": [
                {"name": "HoleControl.missing_theorem", "module": "HoleControl", "type": "(1 : Int) = 1"}
            ],
        }
        missing_decl_model = kernel.check(
            missing_decl_recipe, Path(td) / "missing-decl-out", root=hole_root, installation=installation
        )
        require(
            missing_decl_model["declarations"][0]["status"] == "missing statement"
            and missing_decl_model["firstBlocker"] == "HoleControl.missing_theorem: missing statement",
            f"missing declaration control unexpected result: {missing_decl_model}",
        )

        disposable_semantic_controls = None
        if with_disposable_fresh_identities:
            disposable_semantic_controls = run_disposable_fresh_identity_controls(
                parsed, installation=installation
            )

    return {
        "tool": tool_info,
        "policy": kernel.load(ROOT / "lib/lean/foundational-v1.json"),
        "modelId": model1["modelId"],
        "registrationSha256": model1["registrationSha256"],
        "checkedCount": len(model1["declarations"]),
        "declarations": [
            {
                "name": d["name"],
                "module": d["module"],
                "status": d["status"],
                "dependencies": d["dependencies"],
            }
            for d in model1["declarations"]
        ],
        "negativeControls": {
            "registeredFalseProposition": {
                "proposition": model1["control"]["proposition"],
                "status": model1["control"]["status"],
            },
            "malformedImportRejected": {
                "status": bad_import_model["control"]["status"],
                "firstBlocker": bad_import_model["firstBlocker"],
            },
            "proofHoleDetected": {
                "status": hole_model["declarations"][0]["status"],
                "dependencies": hole_model["declarations"][0]["dependencies"],
            },
            "nativeEvaluationDetected": {
                "status": nat_model["declarations"][0]["status"],
                "dependencies": nat_model["declarations"][0]["dependencies"],
            },
            "staleQ114GraphDigestRejected": {
                "run": stale_model["run"],
                "firstBlocker": stale_model["firstBlocker"],
            },
            "missingLeanDeclarationDetected": {
                "status": missing_decl_model["declarations"][0]["status"],
                "firstBlocker": missing_decl_model["firstBlocker"],
            },
            "omittedRecipeDeclarationRejected": omitted_decl_control,
            "dirtyQ114InputRejected": dirty_q114_control,
        },
        "disposableFreshIdentityControls": disposable_semantic_controls,
        "costs": {
            "initialFullKernelCheckSeconds": wall1,
            "initialFullKernelCheckPeakKiB": peak1,
            "repeatFullKernelCheckSeconds": wall2,
            "repeatFullKernelCheckPeakKiB": peak2,
            "warmPrecompiledInspectSeconds": warm_inspect_wall,
            "warmPrecompiledInspectPeakKiB": warm_inspect_peak,
        },
    }


def verify_stored_results_identity(
    stored: dict[str, Any], *, model_id: str, registration_sha256: str
) -> None:
    """Require both `modelId` and `registrationSha256` to match before updating `results.json`."""
    old_lean = stored.get("lean", {})
    require(
        old_lean.get("modelId") == model_id,
        f"refusing --update-results: stored modelId {old_lean.get('modelId')!r} "
        f"differs from checked modelId {model_id!r}; run --generate instead",
    )
    require(
        old_lean.get("registrationSha256") == registration_sha256,
        f"refusing --update-results: stored registrationSha256 {old_lean.get('registrationSha256')!r} "
        f"differs from checked registrationSha256 {registration_sha256!r}; run --generate instead",
    )


def merge_updated_results(stored: dict[str, Any], lean_results: dict[str, Any]) -> dict[str, Any]:
    verify_stored_results_identity(
        stored,
        model_id=lean_results["modelId"],
        registration_sha256=lean_results["registrationSha256"],
    )
    updated = json.loads(json.dumps(stored))
    updated["lean"]["negativeControls"] = lean_results["negativeControls"]
    if lean_results.get("disposableFreshIdentityControls") is not None:
        updated["lean"]["disposableFreshIdentityControls"] = lean_results["disposableFreshIdentityControls"]
    for k, v in lean_results["costs"].items():
        if v is not None:
            updated["lean"]["costs"][k] = v
    return updated


def merge_disposable_controls_into_results(
    stored: dict[str, Any],
    *,
    model_id: str,
    registration_sha256: str,
    disp_controls: dict[str, Any],
    disp_wall: float,
) -> dict[str, Any]:
    verify_stored_results_identity(stored, model_id=model_id, registration_sha256=registration_sha256)
    updated = json.loads(json.dumps(stored))
    updated["lean"]["disposableFreshIdentityControls"] = disp_controls
    updated["lean"].setdefault("costs", {})["disposableFreshIdentitySuiteSeconds"] = disp_wall
    return updated


def check_mismatched_results_update_rejected(lean_results: dict[str, Any]) -> dict[str, Any]:
    bad_model = {
        "lean": {"modelId": "0" * 64, "registrationSha256": lean_results["registrationSha256"], "costs": {}}
    }
    bad_reg = {"lean": {"modelId": lean_results["modelId"], "registrationSha256": "f" * 64, "costs": {}}}
    for label, candidate in (("modelId", bad_model), ("registrationSha256", bad_reg)):
        for fn_name, updater in (
            ("merge_updated_results", lambda c: merge_updated_results(c, lean_results)),
            (
                "merge_disposable_controls_into_results",
                lambda c: merge_disposable_controls_into_results(
                    c,
                    model_id=lean_results["modelId"],
                    registration_sha256=lean_results["registrationSha256"],
                    disp_controls={},
                    disp_wall=0.0,
                ),
            ),
        ):
            try:
                updater(candidate)
            except RuntimeError as exc:
                require(f"stored {label}" in str(exc), f"unexpected error in {fn_name} for {label}: {exc}")
            else:
                raise RuntimeError(f"{fn_name} unexpectedly accepted mismatched {label}")
    return {
        "status": (
            "mismatched modelId and registrationSha256 updates rejected across both "
            "normal and disposable-fresh-identities update paths"
        )
    }


def run_saved_graph_robdd_and_point_suite(parsed: dict[str, Any]) -> dict[str, Any]:
    """Run the 65-variable ROBDD equivalence check and concrete boundary/rejection checks on both Q114 DAGs."""
    robdd_off0 = check_dag_against_spec_robdd(
        parsed["offset0"]["gates"],
        parsed["offset0"]["wordLits"],
        parsed["offset0"]["condLits"],
        expected_cond_arity=4,
    )
    require(
        robdd_off0["universalEquivalenceHolds"] is True
        and robdd_off0["admittedAssignmentCount"] == str(1 << 64)
        and robdd_off0["rejectedAssignmentCount"] == str(1 << 64)
        and robdd_off0["p3AdmittedCount"] == 0,
        f"offset0 ROBDD equivalence check failed: {robdd_off0}",
    )

    robdd_max = check_dag_against_spec_robdd(
        parsed["offsetMax"]["gates"],
        parsed["offsetMax"]["wordLits"],
        parsed["offsetMax"]["condLits"],
        expected_cond_arity=4,
    )
    require(
        robdd_max["universalEquivalenceHolds"] is True
        and robdd_max["admittedAssignmentCount"] == str(1 << 64)
        and robdd_max["rejectedAssignmentCount"] == str(1 << 64)
        and robdd_max["p3AdmittedCount"] == 0,
        f"offsetMax ROBDD equivalence check failed: {robdd_max}",
    )

    # Verify concrete strict evaluations on the 5 Q114 points, interior 42 & 43, p=3, and 8 edge sums
    for req_key in ("offset0", "offsetMax"):
        g = parsed[req_key]["gates"]
        w = parsed[req_key]["wordLits"]
        c = parsed[req_key]["condLits"]
        for pt_name, exp in EXPECTED_FIVE_POINTS.items():
            adm, word = eval_dag_strict_concrete(
                g, w, c, pack_input_bits_strict(exp["c"], exp["p"], exp["r"])
            )
            require(adm is True and word == exp["word"], f"{req_key} failed {pt_name}: {(adm, word)}")
        for interior_c, interior_p, interior_r, interior_word in [(7, 0, 0, 42), (7, 0, 1, 43)]:
            adm, word = eval_dag_strict_concrete(
                g, w, c, pack_input_bits_strict(interior_c, interior_p, interior_r)
            )
            require(adm is True and word == interior_word, f"{req_key} failed interior {interior_word}")
        for edge_c, edge_p, edge_r in EDGE_WRAP_REJECTED_TUPLES:
            adm, _ = eval_dag_strict_concrete(g, w, c, pack_input_bits_strict(edge_c, edge_p, edge_r))
            require(adm is False, f"{req_key} unexpectedly admitted wrapping edge sum {(edge_c, edge_p, edge_r)}")
        for sample_c in (FIRST_BOUND, -1, 0, 7, LAST_BOUND):
            for sample_r in (0, 1):
                adm, _ = eval_dag_strict_concrete(g, w, c, pack_input_bits_strict(sample_c, 3, sample_r))
                require(adm is False, f"{req_key} unexpectedly admitted p=3 at {(sample_c, 3, sample_r)}")

    malformed_controls = run_malformed_graph_controls(parsed)
    robdd_semantic_controls = run_robdd_semantic_controls(parsed)
    return {
        "graphsIdentical": parsed["graphsIdentical"],
        "offset0CanonicalDagSha256": parsed["offset0"]["canonicalSha256"],
        "offsetMaxCanonicalDagSha256": parsed["offsetMax"]["canonicalSha256"],
        "offset0Robdd": robdd_off0,
        "offsetMaxRobdd": robdd_max,
        "robddSemanticMutationControls": robdd_semantic_controls,
        "malformedGraphControls": malformed_controls,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--generate",
        action="store_true",
        help="Generate cycle-graph.lean-recipe.json and initial results.json",
    )
    ap.add_argument(
        "--verify",
        action="store_true",
        help="Verify Q114 pins, 65-variable ROBDD equivalence + mutation controls, Lean recipe, and trust controls",
    )
    ap.add_argument(
        "--disposable-fresh-identities",
        action="store_true",
        help="Run isolated fresh-SHA-256 disposable Lean module & recipe checks for changed/restored semantics",
    )
    ap.add_argument(
        "--measure-repeats",
        action="store_true",
        help="Measure a repeat full-kernel lean_kernel.check run",
    )
    ap.add_argument(
        "--measure-warm",
        action="store_true",
        help="Precompile .olean files and measure warm precompiled declaration/axiom inspection",
    )
    ap.add_argument(
        "--update-results",
        action="store_true",
        help="Merge measured repeat/warm timings or disposable fresh-identity Lean checks into results.json",
    )
    args = ap.parse_args()
    if not args.generate and not args.verify and not args.disposable_fresh_identities:
        args.verify = True

    q114_pins = verify_q114_pins()
    dirty_q114_control = check_dirty_q114_input_rejected()
    parsed = parse_exported_bridge(BRIDGE_LEAN_PATH)
    robdd_suite = run_saved_graph_robdd_and_point_suite(parsed)

    if args.disposable_fresh_identities and not args.verify and not args.generate:
        recipe = kernel.load(RECIPE_PATH)
        validate_recipe_matches_expected(recipe)
        lean_exe, tool_info = kernel.resolve()
        expected_reg_sha = kernel.key(recipe)
        expected_model_id = kernel.key(kernel.ident_inputs(recipe, tool_info))
        if args.update_results:
            require(RESULTS_PATH.is_file(), f"--update-results requires existing {RESULTS_PATH}; run --generate first")
            verify_stored_results_identity(
                json.loads(RESULTS_PATH.read_text()),
                model_id=expected_model_id,
                registration_sha256=expected_reg_sha,
            )
        mismatched_ctrl = check_mismatched_results_update_rejected(
            {"modelId": expected_model_id, "registrationSha256": expected_reg_sha}
        )
        t_disp0 = time.monotonic()
        disp_controls = run_disposable_fresh_identity_controls(parsed, installation=(lean_exe, tool_info))
        disp_wall = round(time.monotonic() - t_disp0, 4)
        if args.update_results:
            stored = json.loads(RESULTS_PATH.read_text())
            merged = merge_disposable_controls_into_results(
                stored,
                model_id=expected_model_id,
                registration_sha256=expected_reg_sha,
                disp_controls=disp_controls,
                disp_wall=disp_wall,
            )
            merged["lean"].setdefault("negativeControls", {})["mismatchedResultsUpdateRejected"] = mismatched_ctrl
            RESULTS_PATH.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n")
        print(
            json.dumps(
                {
                    "status": "ok",
                    "mode": "disposable-fresh-identities",
                    "modelId": expected_model_id,
                    "wallSeconds": disp_wall,
                    "controlsChecked": list(disp_controls.keys()),
                    "swap42And43SemanticInequivalenceCheckedByInspector": disp_controls["interiorSwap42And43"][
                        "leanFreshIdentity"
                    ]["semanticInequivalenceCheckedByInspector"],
                    "reject42SemanticInequivalenceCheckedByInspector": disp_controls["wrongAdmissionReject42"][
                        "leanFreshIdentity"
                    ]["semanticInequivalenceCheckedByInspector"],
                    "omittedFirstCondPredicateStillAgreesWhileRecognizerRejects": disp_controls[
                        "omittedRedundantFirstCondition"
                    ]["leanFreshIdentity"]["predicateConjunctionSemanticallyEquivalent"],
                    "standaloneSwapRecipeRejectedBySufficientRecognizer": (
                        not disp_controls["interiorSwap42And43"]["leanFreshIdentity"]["standaloneFreshRecipe"][
                            "passed"
                        ]
                    ),
                    "standaloneRestoredRecipeAccepted": disp_controls["validRestoredCommutedReordered"][
                        "leanFreshIdentity"
                    ]["standaloneFreshRecipe"]["passed"],
                },
                indent=2,
            )
        )
        return

    if args.generate:
        recipe = build_recipe()
        RECIPE_PATH.write_text(json.dumps(recipe, indent=2, ensure_ascii=False) + "\n")
    else:
        recipe = kernel.load(RECIPE_PATH)
        validate_recipe_matches_expected(recipe)
        if args.update_results:
            require(RESULTS_PATH.is_file(), f"--update-results requires existing {RESULTS_PATH}; run --generate first")
            _, pre_tool = kernel.resolve()
            verify_stored_results_identity(
                json.loads(RESULTS_PATH.read_text()),
                model_id=kernel.key(kernel.ident_inputs(recipe, pre_tool)),
                registration_sha256=kernel.key(recipe),
            )
    omitted_decl_control = check_omitted_recipe_declaration_rejected()

    lean_results = run_lean_kernel_and_controls(
        recipe,
        parsed=parsed,
        dirty_q114_control=dirty_q114_control,
        omitted_decl_control=omitted_decl_control,
        measure_repeats=args.measure_repeats,
        measure_warm=args.measure_warm,
        with_disposable_fresh_identities=args.disposable_fresh_identities,
    )
    mismatched_update_ctrl = check_mismatched_results_update_rejected(lean_results)
    if lean_results.get("negativeControls") is not None:
        lean_results["negativeControls"]["mismatchedResultsUpdateRejected"] = mismatched_update_ctrl

    summary = {
        "schema": "q140-cycle-graph-equiv-results/v1",
        "handoff": "Q140 · java/cycle-graph · Edition 1",
        "q114Inputs": q114_pins,
        "robddEquivalence": robdd_suite,
        "lean": lean_results,
    }

    if args.update_results and RESULTS_PATH.is_file():
        stored = json.loads(RESULTS_PATH.read_text())
        old_lean = stored.get("lean", {})
        if not lean_results.get("negativeControls"):
            lean_results["negativeControls"] = old_lean.get("negativeControls", {})
        if not lean_results.get("disposableFreshIdentityControls"):
            lean_results["disposableFreshIdentityControls"] = old_lean.get(
                "disposableFreshIdentityControls", {}
            )
        merged = merge_updated_results(stored, lean_results)
        RESULTS_PATH.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n")
    elif args.generate:
        RESULTS_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(
        json.dumps(
            {
                "status": "ok",
                "mode": "generate" if args.generate else "verify",
                "q114ArtifactsVerified": q114_pins["allQ114ArtifactsMatch"],
                "graphsIdentical": robdd_suite["graphsIdentical"],
                "canonicalDagSha256": robdd_suite["offset0CanonicalDagSha256"],
                "robddUniversalEquivalenceOffset0": robdd_suite["offset0Robdd"]["universalEquivalenceHolds"],
                "robddUniversalEquivalenceOffsetMax": robdd_suite["offsetMaxRobdd"][
                    "universalEquivalenceHolds"
                ],
                "robddBddNodes": robdd_suite["offset0Robdd"]["bddNodeCount"],
                "robddWallSeconds": robdd_suite["offset0Robdd"]["wallSeconds"],
                "checkedLeanDeclarations": lean_results["checkedCount"],
                "modelId": lean_results["modelId"],
                "initialFullKernelCheckSeconds": lean_results["costs"]["initialFullKernelCheckSeconds"],
                "repeatFullKernelCheckSeconds": lean_results["costs"]["repeatFullKernelCheckSeconds"],
                "warmPrecompiledInspectSeconds": lean_results["costs"]["warmPrecompiledInspectSeconds"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
