#!/usr/bin/env python3
"""Reproducible kernel-checked and ROBDD verification of Q117's reconstructed eager solver clauses (Q178).

Connects Q140's kernel-checked Boolean gate graphs (`verification/experiments/cycle-graph/`,
consuming Q114's `verification/experiments/lean-trial-lean/` read-only) to Q117's retained
2,515-clause eager Tseitin CNF stream (`verification/experiments/lean-trial-certificate/`,
SHA-256 `0c49d5b935d2f509ab630e5693e0ea38ab89e59ae7f8234a94b796b67a872ede`) across all `2^65`
input assignments and across all satisfying extensions to gate variables, via BOTH:

  1. The Lean 4.36.0 kernel under `foundational-v1` (`GateClauseEquiv.lean`, 13 registered
     declarations in `gate-clauses.lean-recipe.json`, zero `bv_decide`, `native_decide`, or
     `sorry`), and
  2. An independent pure-Python 65-variable topological ROBDD clause evaluator and semantic-witness
     extractor (with slack choice variables on under-constrained gates, zero external SAT solver).

All Q114, Q117, and Q140 artifacts are consumed strictly read-only and verified by working-tree
SHA-256 and Git blob SHA-1 before any check runs.

Modes:
  python3 verification/experiments/gate-clauses/check_gate_clauses.py --verify
      Verify working-tree & Git pins of Q114, Q117, Q140, and reference Rust/Lean sources (with
      dirty-copy rejection controls for all three upstream packages), verify byte-for-byte
      `ExportedBridge.lean` and DIMACS `2,515`-clause round-trip serialization and Q117 digest
      correspondence (`0c49d5b9...`), run the independent `2^65` topological ROBDD clause engine
      and semantic-witness controls (excluded valuations, weakened definitions, reordered
      equivalent clauses, wrong request/branch attribution, omitted constraints, extra assertions,
      and restorations), run `lean_kernel.check` on `gate-clauses.lean-recipe.json`, and run all
      Lean trust negative controls.

  python3 verification/experiments/gate-clauses/check_gate_clauses.py --disposable-fresh-identities [--update-results]
      Test changed and restored clause/graph semantics in Lean 4.36.0 under FRESH disposable
      module and recipe SHA-256 identities outside the checkout (verified through `Inspect.lean`
      `#registered_theorem` for exact proposition types and `foundational-v1` transitive axioms).

  python3 verification/experiments/gate-clauses/check_gate_clauses.py --check-disposable-cnf FILE
      Evaluate any custom disposable DIMACS CNF file (e.g., crafted during independent review)
      against the saved 803-slot gate graph across all `2^65` input assignments, separating exact
      byte/digest identity from semantic equality and extracting an explicit verified 802-variable
      semantic witness for any excluded input or inconsistent observable condition/output/parts64.

  python3 verification/experiments/gate-clauses/check_gate_clauses.py --generate
      Generate `gate-clauses.lean-recipe.json` and initial `results.json`.
  python3 verification/experiments/gate-clauses/check_gate_clauses.py --verify --measure-repeats --update-results
      Measure a repeat full-kernel `lean_kernel.check` run and update `results.json`.
  python3 verification/experiments/gate-clauses/check_gate_clauses.py --verify --measure-warm --update-results
      Precompile `.olean` modules and measure warm declaration/axiom inspection (`QueryClauses.lean`).
"""
from __future__ import annotations

if not __debug__:
    raise RuntimeError(
        "check_gate_clauses.py must not run with Python assertions disabled (-O / PYTHONOPTIMIZE)"
    )

import argparse
import copy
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
Q117_DIR = ROOT / "verification/experiments/lean-trial-certificate"
Q140_DIR = ROOT / "verification/experiments/cycle-graph"

sys.path.insert(0, str(ROOT / "lib/python"))
sys.path.insert(0, str(ROOT / "jobs"))
sys.path.insert(0, str(Q117_DIR))
import lean_kernel as kernel  # noqa: E402
import verify_certificate as q117_consumer  # noqa: E402

Q114_LANDED_COMMIT = "3a400fa58ec8bd3dba675951aa698dbf6d37660c"
Q117_LANDED_COMMIT = "dac7605d095e8c0533a45c3fe3109e348a4ee3af"
Q140_LANDED_COMMIT = "bd3242dbc0909adbdff1d3e9b07095a70b960f11"
TRIAL_REVISION = "3452baff566016cbe55e4701094d2ba9606e7d02"

EXPECTED_Q117_CLAUSE_COUNT = 2515
EXPECTED_Q117_GATE_CLAUSE_COUNT = 2514
EXPECTED_Q117_ADMITTED_CLAUSE_COUNT = 2519
EXPECTED_Q117_CNF_SHA256 = "0c49d5b935d2f509ab630e5693e0ea38ab89e59ae7f8234a94b796b67a872ede"
EXPECTED_Q117_COMPLETE_CIRCUIT_SHA256 = "c60416d7bdf0e2d5eecd0f773c387669f4c99ab495b90d88978934362320600e"
EXPECTED_Q117_MATH_CORE_SHA256 = "76d2281cc3ed877b185c633116163ebd0e75f74d11c9d53b36b0cbf54068abd0"
EXPECTED_Q140_CANONICAL_DAG_SHA256 = "d545cabe0d6781569787f1f02af181d609e9cc18b0eceeb38e4b09a2fd6fba51"

PINNED_INPUT_ARTIFACTS: dict[str, tuple[str, str]] = {
    # (expected_sha256, landed_commit)
    "verification/experiments/lean-trial-lean/CycleEncoding.lean": (
        "9d2bdcf2d556b9082f25a7b2df030d4976864b0779bcbc6b864307b9d0778b50",
        Q114_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-lean/ExportedBridge.lean": (
        "f528325ba9eb8d5bd9cf92c6a1296df2c5db2953a08de14cfd4750d3ef83385f",
        Q114_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-lean/cycle-encoding.lean-recipe.json": (
        "e38909f6b0929f30a33c7cf0e4034e96bac05f87f088c61027a9aedf9a98190e",
        Q114_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-certificate/certificates/shared-math-core.json": (
        "01fdf2dcc05fbec4b329b4069421ca1fa62da8a2b1efa52a5604e842964a357c",
        Q117_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-certificate/certificates/offset-zero.cert.json": (
        "6944e5e1c8428cd48577aa183bd1340a17c18836e12d4855a76ee220564ff99b",
        Q117_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-certificate/certificates/offset-i64-max.cert.json": (
        "879392e4f57d1b167a229a9236f1b3e2d7265a05051786b4158616496535b32a",
        Q117_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-certificate/certificates/offset-i64-max-reused-math.cert.json": (
        "d026b598391f0e66c2f350ea5dd364d130f397c2c6c122344f0aed4e6145e1a0",
        Q117_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-certificate/requests/offset-zero.json": (
        "eb12fbd577100a6b3025474f14d4dcccffdfc22377fc3ad91b406d72c38b72e0",
        Q117_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-certificate/requests/offset-i64-max.json": (
        "9714be4f62549a2ca41c1b4063d44d7f242932329375affb9af048925f1d69dc",
        Q117_LANDED_COMMIT,
    ),
    "verification/experiments/lean-trial-certificate/verify_certificate.py": (
        "89a0669d8632cc1f8ed14f899b8693f52a834a7c4bbc75f75d2ad2b8e091f703",
        Q117_LANDED_COMMIT,
    ),
    "verification/experiments/cycle-graph/CycleGraphEquiv.lean": (
        "88c0ab0ad7df1b6f139fd785eb611ad9e935076065d764805b8198c36bff5c33",
        Q140_LANDED_COMMIT,
    ),
    "verification/experiments/cycle-graph/cycle-graph.lean-recipe.json": (
        "eff973b21da76916482f0c60e1b8e42d1a5113f31f633f5822f3e6ef6181b537",
        Q140_LANDED_COMMIT,
    ),
    "lib/src/bmc/bits.rs": (
        "ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc",
        Q114_LANDED_COMMIT,
    ),
    "lib/src/bmc/bits/cycles.rs": (
        "f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249",
        Q114_LANDED_COMMIT,
    ),
    "lib/lean/foundational-v1.json": (
        "1f90f4d442ccf2e4450f6b10d07eec296995b7139c8765d9bec8ae968738521f",
        Q114_LANDED_COMMIT,
    ),
    "lib/lean/Inspect.lean": (
        "f9d38d84d65c4ea109d070cd7c309ee04d2c1fb39e38386c6676469c7f156706",
        Q114_LANDED_COMMIT,
    ),
    "lib/lean/toolchain.json": (
        "9f7950c8eabae71b3a9ba267e0602af94483fc2bf05599f93d56d13c75378d95",
        Q114_LANDED_COMMIT,
    ),
}

RECIPE_ID = "jvmcontract-cycled-64-gate-clauses/v1"
ALGORITHM_ID = "jvmcontract-blaster-cycled"

CYCLE_LEAN_PATH = Q114_DIR / "CycleEncoding.lean"
BRIDGE_LEAN_PATH = Q114_DIR / "ExportedBridge.lean"
GRAPH_EQUIV_LEAN_PATH = Q140_DIR / "CycleGraphEquiv.lean"

CLAUSE_EQUIV_LEAN_PATH = HERE / "GateClauseEquiv.lean"
EXPECTED_CLAUSES_LEAN_PATH = HERE / "ExpectedQ117Clauses.lean"
RECIPE_PATH = HERE / "gate-clauses.lean-recipe.json"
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


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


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
        base = Path.home() / ".cache/in-the-loop/gate-clauses-q178"
    base.mkdir(parents=True, exist_ok=True)
    return base


def log_step(message: str) -> None:
    print(f"[check_gate_clauses] {message}", file=sys.stderr, flush=True)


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
# 1. Read-Only Multi-Stage Pin Verification (Q114, Q117, Q140, Rust/Lean)
# ---------------------------------------------------------------------------


def verify_all_input_pins(root: Path = ROOT, *, git_repo: Path = ROOT) -> dict[str, Any]:
    """Verify working-tree SHA-256 and Git blob SHA-1 of Q114, Q117, Q140, and Rust/Lean pins."""
    head = subprocess.check_output(["git", "-C", str(git_repo), "rev-parse", "HEAD"], text=True).strip()
    commit_present: dict[str, bool] = {}
    for cid in (Q114_LANDED_COMMIT, Q117_LANDED_COMMIT, Q140_LANDED_COMMIT):
        commit_present[cid] = (
            subprocess.run(
                ["git", "-C", str(git_repo), "cat-file", "-e", f"{cid}^{{commit}}"],
                capture_output=True,
            ).returncode
            == 0
        )

    files_report: dict[str, Any] = {}
    mismatches: list[str] = []
    for rel, (expected_sha, landed_cid) in PINNED_INPUT_ARTIFACTS.items():
        target = root / rel
        require(target.is_file(), f"missing pinned input artifact: {target}")
        actual_sha = sha256_file(target)
        worktree_blob = git_blob_sha1(target)
        head_blob = subprocess.check_output(
            ["git", "-C", str(git_repo), "rev-parse", f"HEAD:{rel}"], text=True
        ).strip()
        landed_blob = (
            subprocess.check_output(
                ["git", "-C", str(git_repo), "rev-parse", f"{landed_cid}:{rel}"], text=True
            ).strip()
            if commit_present[landed_cid]
            else None
        )
        ok = (
            actual_sha == expected_sha
            and worktree_blob == head_blob
            and (landed_blob in (None, head_blob))
        )
        if not ok:
            mismatches.append(rel)
        files_report[rel] = {
            "expectedSha256": expected_sha,
            "actualSha256": actual_sha,
            "workingTreeGitBlob": worktree_blob,
            "headGitBlob": head_blob,
            "landedCommit": landed_cid,
            "landedCommitGitBlob": landed_blob,
            "unchangedAtBase": (landed_blob in (None, head_blob)),
            "matched": ok,
        }
    if mismatches:
        raise RuntimeError(f"Pinned Q114/Q117/Q140 input artifact mismatch on: {mismatches}")

    return {
        "workspaceHead": head,
        "trialRevision": TRIAL_REVISION,
        "q114LandedCommit": Q114_LANDED_COMMIT,
        "q117LandedCommit": Q117_LANDED_COMMIT,
        "q140LandedCommit": Q140_LANDED_COMMIT,
        "landedCommitsPresent": commit_present,
        "allPinnedInputsUnchangedAndMatched": True,
        "files": files_report,
    }


def check_dirty_upstream_inputs_rejected() -> dict[str, Any]:
    """Negative controls: local working-tree edits to Q114, Q117, or Q140 inputs must be rejected."""
    targets = {
        "dirtyQ114ExportedBridge": "verification/experiments/lean-trial-lean/ExportedBridge.lean",
        "dirtyQ117SharedMathCore": "verification/experiments/lean-trial-certificate/certificates/shared-math-core.json",
        "dirtyQ140CycleGraphEquiv": "verification/experiments/cycle-graph/CycleGraphEquiv.lean",
    }
    results: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="dirty-upstream-ctrl-") as td:
        fake_root = Path(td)
        for rel in PINNED_INPUT_ARTIFACTS:
            dst = fake_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dst)

        for label, rel in targets.items():
            f = fake_root / rel
            orig_bytes = f.read_bytes()
            try:
                f.write_bytes(orig_bytes + b"\n")
                dirty_sha = sha256_file(f)
                try:
                    verify_all_input_pins(fake_root, git_repo=ROOT)
                except RuntimeError as exc:
                    msg = str(exc)
                    require(rel in msg, f"unexpected dirty control error for {label}: {msg}")
                    results[label] = {
                        "status": "dirty upstream input rejected",
                        "target": rel,
                        "dirtySha256": dirty_sha,
                        "error": msg,
                    }
                else:
                    raise RuntimeError(f"verify_all_input_pins unexpectedly accepted modified {rel}")
            finally:
                f.write_bytes(orig_bytes)
    return results


# ---------------------------------------------------------------------------
# 2. Exact Parser & Byte-for-Byte Round-Trip Serializer for ExportedBridge.lean
#    and DIMACS Clause Stream + Q114 <-> Q117 Graph/Formula Reconciliation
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


def render_clause_list_lean(name: str, clauses: list[list[int]]) -> str:
    rows = ["[" + ", ".join(lit_to_lean(x) for x in cl) + "]" for cl in clauses]
    return f"def {name} : List Clause := [{', '.join(rows)}]"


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
            return ("and", self.parse_dag_lit(), self.parse_dag_lit())
        if tag == ".xorGate":
            return ("xor", self.parse_dag_lit(), self.parse_dag_lit())
        if tag == ".iteGate":
            return ("ite", self.parse_dag_lit(), self.parse_dag_lit(), self.parse_dag_lit())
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
    """Parse both Q114 gate graphs and verify exact byte-for-byte round-trip serialization."""
    text = bridge_path.read_text()
    target_names = {
        "rustDagOffset0Defs",
        "rustDagOffset0WordLits",
        "rustDagOffset0CondLits",
        "rustDagOffsetMaxDefs",
        "rustDagOffsetMaxWordLits",
        "rustDagOffsetMaxCondLits",
    }
    lines_by_def: dict[str, str] = {}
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
        {"gates": off0_defs, "wordLits": off0_words, "condLits": off0_conds}, separators=(",", ":")
    ).encode("utf-8")
    canon_max = json.dumps(
        {"gates": max_defs, "wordLits": max_words, "condLits": max_conds}, separators=(",", ":")
    ).encode("utf-8")
    sha0 = sha256_bytes(canon0)
    sha_max = sha256_bytes(canon_max)
    require(
        sha0 == EXPECTED_Q140_CANONICAL_DAG_SHA256 and sha_max == EXPECTED_Q140_CANONICAL_DAG_SHA256,
        f"canonical DAG SHA-256 mismatch: {sha0} vs {EXPECTED_Q140_CANONICAL_DAG_SHA256}",
    )
    return {
        "offset0": {"gates": off0_defs, "wordLits": off0_words, "condLits": off0_conds, "canonicalSha256": sha0},
        "offsetMax": {"gates": max_defs, "wordLits": max_words, "condLits": max_conds, "canonicalSha256": sha_max},
        "graphsIdentical": (off0_defs == max_defs and off0_words == max_words and off0_conds == max_conds),
        "rawBridgeText": text,
    }


SAVED_INPUT_VAR_TO_BP: dict[int, int] = {
    **{2 + i: 1 + i for i in range(62)},
    365: 63,
    366: 64,
    801: 65,
}


def validate_saved_and_xor_layout(gates: list[tuple[Any, ...]]) -> None:
    """Enforce the exact 803-slot numbered input layout and AND/XOR-only gate scope of Q114/Q117."""
    if len(gates) != 803 or gates[0] != ("unused",) or gates[1] != ("constTrue",):
        raise ValueError(
            f"unsupported DAG header/length ({len(gates)} slots): Q178 scope is limited to the 803-slot saved layout"
        )
    seen_inputs: dict[int, int] = {}
    for v in range(2, len(gates)):
        g = gates[v]
        op = g[0]
        if op == "input":
            bp = int(g[1])
            if SAVED_INPUT_VAR_TO_BP.get(v) != bp:
                raise ValueError(
                    f"unsupported numbered input binding at var {v} -> bit {bp} "
                    f"(expected {SAVED_INPUT_VAR_TO_BP.get(v)!r})"
                )
            seen_inputs[v] = bp
        elif op == "and":
            a, b = int(g[1]), int(g[2])
            if not (1 <= abs(a) < v and 1 <= abs(b) < v):
                raise ValueError(f"non-topological AND operand at gate {v}: {g}")
        elif op == "xor":
            x, y = int(g[1]), int(g[2])
            if not (1 <= x < v and 1 <= y < v):
                raise ValueError(f"non-positive or non-topological XOR operand at gate {v}: {g}")
        elif op == "ite":
            raise ValueError(
                f"unsupported gate op 'ite' at gate {v}: Q178 scope is limited to the AND/XOR gate kinds of the two saved graphs"
            )
        else:
            raise ValueError(f"unsupported gate op at {v}: {op!r}")
    if seen_inputs != SAVED_INPUT_VAR_TO_BP:
        raise ValueError("missing required numbered input slots for saved 62/2/1 layout")


def reconstruct_eager_formula_from_dag(
    gates: list[tuple[Any, ...]], extra_clauses: list[list[int]] | None = None
) -> dict[str, Any]:
    """Exact mirror of `GateClauseEquiv.reconstructEagerFormula` (`lib/src/bmc/bits.rs:845-855`),
    scoped strictly to the numbered 803-slot AND/XOR layout of the two saved circuits."""
    validate_saved_and_xor_layout(gates)
    true_clause = [1]
    gate_clauses: list[list[int]] = []
    for v in range(2, len(gates)):
        g = gates[v]
        op = g[0]
        if op == "input":
            continue
        elif op == "and":
            a, b = int(g[1]), int(g[2])
            gate_clauses.extend([[-v, a], [-v, b], [v, -a, -b]])
        elif op == "xor":
            x, y = int(g[1]), int(g[2])
            gate_clauses.extend([[-v, x, y], [-v, -x, -y], [v, -x, y], [v, x, -y]])
        else:
            raise ValueError(f"unexpected gate op at {v}: {op!r}")
    extra = [list(cl) for cl in (extra_clauses or [])]
    stream = [true_clause, *gate_clauses, *extra]
    return {
        "trueClause": true_clause,
        "gateClauses": gate_clauses,
        "extraClauses": extra,
        "stream": stream,
    }


def serialize_dimacs_stream(clauses: list[list[int]]) -> str:
    """Serialize `clauses` in exact `Transcript::clause` / Q117 `clause_lines` format (`l1 l2 0\\n`)."""
    lines: list[str] = []
    for cl in clauses:
        if cl:
            lines.append(" ".join(str(int(l)) for l in cl) + " 0\n")
        else:
            lines.append("0\n")
    return "".join(lines)


def parse_dimacs_stream(text: str) -> list[list[int]]:
    """Strict line-by-line parser for DIMACS clause lines (ignoring optional `c` / `p` header lines)."""
    clauses: list[list[int]] = []
    for line_no, raw in enumerate(text.splitlines(keepends=False), start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("c ") or stripped == "c" or stripped.startswith("p "):
            continue
        toks = stripped.split()
        require(toks[-1] == "0", f"line {line_no}: missing trailing 0 terminator in {raw!r}")
        lits: list[int] = []
        for tok in toks[:-1]:
            lit = int(tok, 10)
            require(lit != 0, f"line {line_no}: embedded 0 literal in {raw!r}")
            lits.append(lit)
        clauses.append(lits)
    return clauses


def render_expected_q117_clauses_lean(clauses: list[list[int]]) -> str:
    """Render `ExpectedQ117Clauses.lean` using constructor-form `Int.ofNat` / `Int.negSucc` literals."""
    def int_lit(n: int) -> str:
        require(n != 0, "DIMACS clause literal cannot be 0")
        return f"Int.ofNat {n}" if n > 0 else f"Int.negSucc {-n - 1}"

    rows = ["  [" + ", ".join(int_lit(x) for x in cl) + "]" for cl in clauses]
    return (
        "import CycleEncoding\nimport ExportedBridge\nimport CycleGraphEquiv\nimport GateClauseEquiv\n\n"
        "namespace ExpectedQ117Clauses\n"
        "open CycleEncoding ExportedBridge CycleGraphEquiv GateClauseEquiv\n\n"
        "set_option maxRecDepth 32768\n"
        "set_option maxHeartbeats 800000\n\n"
        "def dagLitToInt : DagLit → Int\n"
        "  | .pos v => Int.ofNat v.toNat\n"
        "  | .neg v => Int.negSucc (v.toNat - 1)\n\n"
        "def expectedQ117ClauseStream : List (List Int) := [\n"
        + ",\n".join(rows)
        + "\n]\n\n"
        "theorem saved_streams_match_q117_ordered_clauses :\n"
        "    offset0EagerFormula.stream.map (fun cl => cl.map dagLitToInt) = expectedQ117ClauseStream ∧\n"
        "    offsetMaxEagerFormula.stream.map (fun cl => cl.map dagLitToInt) = expectedQ117ClauseStream := by\n"
        "  have h0 : offset0EagerFormula.stream.map (fun cl => cl.map dagLitToInt) = expectedQ117ClauseStream := by decide\n"
        "  refine ⟨h0, ?_⟩\n"
        "  rw [saved_requests_layout_identity_and_clause_counts.2.2.1]\n"
        "  exact h0\n\n"
        "end ExpectedQ117Clauses\n"
    )


def parse_expected_q117_clauses_lean(text: str) -> list[list[int]]:
    """Parse `expectedQ117ClauseStream` from `ExpectedQ117Clauses.lean` and enforce byte-for-byte round-trip."""
    marker = "def expectedQ117ClauseStream : List (List Int) := [\n"
    require(marker in text, "missing expectedQ117ClauseStream header in ExpectedQ117Clauses.lean")
    after = text.split(marker, 1)[1]
    body, _ = after.split("\n]\n", 1)
    clauses: list[list[int]] = []
    for idx, raw_row in enumerate(body.split(",\n")):
        row = raw_row.strip()
        require(row.startswith("[") and row.endswith("]"), f"malformed clause row {idx}: {raw_row!r}")
        inner = row[1:-1].strip()
        cl: list[int] = []
        if inner:
            for item in inner.split(", "):
                if item.startswith("Int.ofNat "):
                    val = int(item.removeprefix("Int.ofNat "), 10)
                    require(val >= 1, f"expected positive Int.ofNat in row {idx}, got {val}")
                    cl.append(val)
                elif item.startswith("Int.negSucc "):
                    k = int(item.removeprefix("Int.negSucc "), 10)
                    require(k >= 0, f"expected non-negative Int.negSucc in row {idx}, got {k}")
                    cl.append(-(k + 1))
                else:
                    raise ValueError(f"unexpected literal constructor in row {idx}: {item!r}")
        clauses.append(cl)
    require(
        render_expected_q117_clauses_lean(clauses) == text,
        "ExpectedQ117Clauses.lean byte-for-byte round-trip mismatch",
    )
    return clauses


def verify_q117_correspondence(parsed_bridge: dict[str, Any]) -> dict[str, Any]:
    """Reconcile Q114/Q140's saved gate graphs with Q117's certificates, requests, and CNF digest."""
    req_zero_path = Q117_DIR / "requests/offset-zero.json"
    req_max_path = Q117_DIR / "requests/offset-i64-max.json"
    cert_zero_path = Q117_DIR / "certificates/offset-zero.cert.json"
    cert_max_path = Q117_DIR / "certificates/offset-i64-max.cert.json"
    cert_reused_path = Q117_DIR / "certificates/offset-i64-max-reused-math.cert.json"
    shared_mc_path = Q117_DIR / "certificates/shared-math-core.json"

    # 1. Run Q117's own independent consumer read-only on all three saved positive certificates
    ver_zero = q117_consumer.verify(req_zero_path, cert_zero_path)
    ver_max = q117_consumer.verify(req_max_path, cert_max_path)
    ver_reused = q117_consumer.verify(req_max_path, cert_reused_path)
    require(
        ver_zero.get("status") == "accepted"
        and ver_max.get("status") == "accepted"
        and ver_reused.get("status") == "accepted",
        f"Q117 consumer failed on saved certificates: {(ver_zero, ver_max, ver_reused)}",
    )

    shared_mc = json.loads(shared_mc_path.read_text())
    cert_zero = json.loads(cert_zero_path.read_text())
    cert_max = json.loads(cert_max_path.read_text())
    cert_reused = json.loads(cert_reused_path.read_text())

    mc_sha = sha256_bytes(canonical_json_bytes(shared_mc))
    require(mc_sha == EXPECTED_Q117_MATH_CORE_SHA256, f"shared mathCoreSha256 mismatch: {mc_sha}")
    require(
        sha256_bytes(canonical_json_bytes(cert_zero["mathCore"])) == mc_sha
        and sha256_bytes(canonical_json_bytes(cert_max["mathCore"])) == mc_sha
        and cert_reused["mathCoreSha256"] == mc_sha,
        "Q117 inline and shared mathCore digests differed",
    )

    circ = shared_mc["circuit"]
    comp_circ_sha = sha256_bytes(canonical_json_bytes(circ))
    require(
        comp_circ_sha == EXPECTED_Q117_COMPLETE_CIRCUIT_SHA256,
        f"completeCircuitSha256 mismatch: {comp_circ_sha}",
    )

    # 2. Verify exact 1-to-1 structural identity between Q117 `circuit` and Q114 `ExportedBridge.lean`
    max_var = int(circ["maxVar"])
    require(max_var == 802 and circ["trueLit"] == 1, f"unexpected maxVar/trueLit: {max_var}, {circ['trueLit']}")
    cycle_vars = list(circ["inputs"]["cycles"])
    pos_vars = list(circ["inputs"]["position"])
    unit_vars = list(circ["inputs"]["units"][0])
    require(
        cycle_vars == list(range(2, 64))
        and pos_vars == [365, 366]
        and circ["inputs"]["units"] == [[801]],
        "Q117 input variable layout differs from GateClauseEquiv.savedInputLayout",
    )
    require(
        circ["partsBits64"]["cycles"] == cycle_vars + [63, 63]
        and circ["partsBits64"]["position"] == pos_vars + [-1] * 62
        and circ["partsBits64"]["units"] == [unit_vars + [-1] * 63],
        "Q117 partsBits64 differs from GateClauseEquiv.InputLayout.*Parts64",
    )

    reconstructed_gates: list[tuple[Any, ...] | None] = [("unused",), ("constTrue",)] + [None] * (max_var - 1)
    ordered_inputs = cycle_vars + pos_vars + unit_vars
    for bp1, var_id in enumerate(ordered_inputs, start=1):
        require(reconstructed_gates[var_id] is None, f"duplicate variable slot {var_id}")
        reconstructed_gates[var_id] = ("input", bp1)
    for row in circ["gates"]:
        var_id, op = int(row[0]), str(row[1])
        require(reconstructed_gates[var_id] is None, f"duplicate gate/input slot {var_id}")
        if op == "xor":
            require(int(row[2]) > 0 and int(row[3]) > 0, f"non-positive xor operand at gate {var_id}: {row}")
        reconstructed_gates[var_id] = (op, *(int(x) for x in row[2:]))
    require(all(g is not None for g in reconstructed_gates), "unaccounted variable slot in 1..802")

    g0 = parsed_bridge["offset0"]["gates"]
    w0 = parsed_bridge["offset0"]["wordLits"]
    c0 = parsed_bridge["offset0"]["condLits"]
    require(
        reconstructed_gates == g0
        and reconstructed_gates == parsed_bridge["offsetMax"]["gates"]
        and circ["word"] == w0
        and circ["conditions"] == c0
        and circ["extraClauses"] == [],
        "Q117 circuit does not match Q114/Q140 ExportedBridge.lean 1-to-1",
    )

    # 3. Verify exact clause stream reconstruction, DIMACS byte-for-byte round-trip, count, and SHA-256
    formula = reconstruct_eager_formula_from_dag(g0, extra_clauses=circ["extraClauses"])
    cnf_text = serialize_dimacs_stream(formula["stream"])
    cnf_bytes = cnf_text.encode("utf-8")
    cnf_sha = sha256_bytes(cnf_bytes)
    roundtrip_clauses = parse_dimacs_stream(cnf_text)
    require(roundtrip_clauses == formula["stream"], "DIMACS parse -> serialize clause mismatch")
    require(serialize_dimacs_stream(roundtrip_clauses) == cnf_text, "DIMACS byte-for-byte round-trip mismatch")
    require(
        len(formula["gateClauses"]) == EXPECTED_Q117_GATE_CLAUSE_COUNT
        and len(formula["stream"]) == EXPECTED_Q117_CLAUSE_COUNT
        and int(circ["clauseCount"]) == EXPECTED_Q117_CLAUSE_COUNT
        and cnf_sha == EXPECTED_Q117_CNF_SHA256
        and circ["emittedCnfSha256"] == EXPECTED_Q117_CNF_SHA256,
        f"reconstructed CNF count/digest mismatch: count={len(formula['stream'])}, sha={cnf_sha}",
    )

    # 4. Verify `ExpectedQ117Clauses.lean` byte-for-byte round-trip and direct DIMACS SHA-256
    #    `0c49d5b9...` match (matching Q117's `verify_certificate.py` `clause_lines` checked in step 1)
    require(EXPECTED_CLAUSES_LEAN_PATH.is_file(), f"missing {EXPECTED_CLAUSES_LEAN_PATH}")
    expected_lean_text = EXPECTED_CLAUSES_LEAN_PATH.read_text(encoding="utf-8")
    expected_lean_clauses = parse_expected_q117_clauses_lean(expected_lean_text)
    expected_lean_dimacs = serialize_dimacs_stream(expected_lean_clauses).encode("utf-8")
    expected_lean_dimacs_sha = sha256_bytes(expected_lean_dimacs)
    require(
        expected_lean_clauses == formula["stream"]
        and expected_lean_dimacs == cnf_bytes
        and expected_lean_dimacs_sha == EXPECTED_Q117_CNF_SHA256,
        "ExpectedQ117Clauses.lean integer table differed from Q117 2,515-clause stream",
    )
    # Negative control: swapping two clauses in the ordered table breaks ordered equality and digest
    swapped_table = list(expected_lean_clauses)
    swapped_table[1], swapped_table[2] = swapped_table[2], swapped_table[1]
    require(
        swapped_table != expected_lean_clauses
        and sha256_bytes(serialize_dimacs_stream(swapped_table).encode("utf-8")) != EXPECTED_Q117_CNF_SHA256,
        "ordered-clause swap negative control unexpectedly preserved equality or digest",
    )

    return {
        "q117ConsumerAccepted": {
            "offsetZero": ver_zero["status"] == "accepted",
            "offsetI64Max": ver_max["status"] == "accepted",
            "offsetI64MaxReusedMath": ver_reused["status"] == "accepted",
        },
        "sharedMathCoreSha256": mc_sha,
        "completeCircuitSha256": comp_circ_sha,
        "canonicalDagSha256": parsed_bridge["offset0"]["canonicalSha256"],
        "q114AndQ117GraphsIdentical1To1": True,
        "inputLayout": {
            "cycleVarsRange": [cycle_vars[0], cycle_vars[-1]],
            "cycleBitCount": len(cycle_vars),
            "posVars": pos_vars,
            "unitVars": unit_vars,
            "totalFreeInputs": len(ordered_inputs),
            "maxVar": max_var,
            "trueLit": 1,
        },
        "branchAttribution": {
            "offsetZero": {
                "requestId": cert_zero["requestId"],
                "entryBranch": cert_zero["branchTrace"]["entryBranch"],
                "frameCount": len(cert_zero["branchTrace"]["frames"]),
            },
            "offsetI64Max": {
                "requestId": cert_max["requestId"],
                "entryBranch": cert_max["branchTrace"]["entryBranch"],
                "frameCount": len(cert_max["branchTrace"]["frames"]),
                "depth0ScaledOrigin": cert_max["branchTrace"]["frames"][0]["origin"],
            },
        },
        "reconstructedEagerFormula": {
            "trueClause": formula["trueClause"],
            "gateClauseCount": len(formula["gateClauses"]),
            "extraClauseCount": len(formula["extraClauses"]),
            "totalEagerClauseCount": len(formula["stream"]),
            "admittedClauseCount": len(formula["stream"]) + len(c0),
            "dimacsUtf8Bytes": len(cnf_bytes),
            "emittedCnfSha256": cnf_sha,
            "dimacsByteForByteRoundTripVerified": True,
            "expectedQ117ClausesLeanSha256": sha256_file(EXPECTED_CLAUSES_LEAN_PATH),
            "expectedQ117ClausesLeanByteForByteRoundTripVerified": True,
            "expectedQ117ClausesMatchesQ117ClauseLines1To1": True,
        },
    }


# ---------------------------------------------------------------------------
# 3. Independent 2^65 Topological ROBDD Clause Evaluator & Witness Extractor
# ---------------------------------------------------------------------------


class ROBDD:
    """Reduced ordered binary decision diagram supporting dynamic slack choice variables."""

    def __init__(self, num_vars: int = 65) -> None:
        self.num_vars = num_vars
        self.nodes: list[tuple[int, int, int]] = [(-1, 0, 0), (-1, 1, 1)]
        self.unique: dict[tuple[int, int, int], int] = {}
        self.and_memo: dict[tuple[int, int], int] = {}
        self.xor_memo: dict[tuple[int, int], int] = {}
        self.not_memo: dict[int, int] = {0: 1, 1: 0}
        self.ite_memo: dict[tuple[int, int, int], int] = {}

    def alloc_var(self) -> int:
        v = self.num_vars
        self.num_vars += 1
        return v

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
        self.not_memo[res] = u
        return res

    def band(self, u: int, v: int) -> int:
        if u == 0 or v == 0:
            return 0
        if u == 1:
            return v
        if v == 1 or u == v:
            return u
        if u == self.not_memo.get(v):
            return 0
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
        if u == self.not_memo.get(v):
            return 1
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
        if c == 1 or t == e:
            return t
        if c == 0:
            return e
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

    def project_exists(self, root: int, eliminate_vars: set[int]) -> int:
        if not eliminate_vars or root in (0, 1):
            return root
        memo: dict[int, int] = {0: 0, 1: 1}

        def rec(u: int) -> int:
            res = memo.get(u)
            if res is not None:
                return res
            v, lo, hi = self.nodes[u]
            plo = rec(lo)
            phi = rec(hi)
            res = self.bor(plo, phi) if v in eliminate_vars else self.mk(v, plo, phi)
            memo[u] = res
            return res

        return rec(root)

    def sat_count_over_prefix(self, root: int, prefix_vars: int = 65) -> int:
        """Exact satisfying count over `{0, 1}^prefix_vars` assuming `root` only mentions `< prefix_vars`."""
        memo: dict[int, int] = {0: 0, 1: 1 << prefix_vars}

        def go(u: int) -> int:
            if u in memo:
                return memo[u]
            v, lo, hi = self.nodes[u]
            require(0 <= v < prefix_vars, f"unexpected unprojected variable {v} >= {prefix_vars}")
            cnt = (go(lo) + go(hi)) >> 1
            memo[u] = cnt
            return cnt

        return go(root)

    def eval_concrete(self, root: int, assign: dict[int, bool]) -> bool:
        u = root
        while u not in (0, 1):
            v, lo, hi = self.nodes[u]
            u = hi if assign[v] else lo
        return u == 1

    def extract_witness(self, root: int) -> dict[int, bool] | None:
        if root == 0:
            return None
        assign: dict[int, bool] = {}
        u = root
        while u not in (0, 1):
            v, lo, hi = self.nodes[u]
            if lo != 0:
                assign[v] = False
                u = lo
            else:
                assign[v] = True
                u = hi
        for v in range(self.num_vars):
            assign.setdefault(v, False)
        return assign


def msb_first_input_var_map() -> tuple[dict[int, int], dict[int, int]]:
    """65-input MSB-first ordering (`r[0], c[61], ..., c[2], c[1], p[1], c[0], p[0]`)."""
    order_inputs: list[int] = [65]
    for k in range(61, 1, -1):
        order_inputs.append(k + 1)
    order_inputs.extend([2, 64, 1, 63])
    bp_to_var = {bp: level for level, bp in enumerate(order_inputs)}
    var_to_bp = {level: bp for level, bp in enumerate(order_inputs)}
    return bp_to_var, var_to_bp


def decode_bdd_assign_to_cpr(assign: dict[int, bool], var_to_bp: dict[int, int]) -> dict[str, int]:
    bp_val = {var_to_bp[lvl]: assign[lvl] for lvl in range(65)}
    c_u62 = sum((1 << i) for i in range(62) if bp_val[i + 1])
    c_signed = c_u62 - (1 << 62) if (c_u62 & (1 << 61)) else c_u62
    p_val = (1 if bp_val[63] else 0) | (2 if bp_val[64] else 0)
    r_val = 1 if bp_val[65] else 0
    return {"c": c_signed, "p": p_val, "r": r_val}


def eval_dag_full_valuation(gates: list[tuple[Any, ...]], c_val: int, p_val: int, r_val: int) -> dict[int, bool]:
    """Compute canonical `σ_dag[1..maxVar]` on `(c, p, r)` for the saved AND/XOR layout."""
    validate_saved_and_xor_layout(gates)
    c_u62 = c_val & ((1 << 62) - 1)
    env: dict[int, bool] = {i + 1: bool((c_u62 >> i) & 1) for i in range(62)}
    env[63] = bool(p_val & 1)
    env[64] = bool((p_val >> 1) & 1)
    env[65] = bool(r_val & 1)
    vals: dict[int, bool] = {}

    def lv(lit: int) -> bool:
        b = vals[abs(lit)]
        return (not b) if lit < 0 else b

    for idx in range(1, len(gates)):
        g = gates[idx]
        op = g[0]
        if op == "constTrue":
            vals[idx] = True
        elif op == "input":
            vals[idx] = env[g[1]]
        elif op == "and":
            vals[idx] = lv(g[1]) and lv(g[2])
        elif op == "xor":
            vals[idx] = lv(g[1]) ^ lv(g[2])
        else:
            raise ValueError(f"unsupported gate op {op!r}")
    return vals


def decode_signed_word(val_map: dict[int, bool], lits: list[int]) -> int:
    u = 0
    for i, lit in enumerate(lits):
        b = val_map[abs(lit)]
        if (not b) if lit < 0 else b:
            u |= 1 << i
    w = len(lits)
    return u - (1 << w) if (u & (1 << (w - 1))) else u


def eval_lit_map(val_map: dict[int, bool], lit: int) -> bool:
    b = val_map[abs(lit)]
    return (not b) if lit < 0 else b


def first_violated_clause(val_map: dict[int, bool], clauses: list[list[int]]) -> tuple[int, list[int]] | None:
    for idx, cl in enumerate(clauses):
        if not any(eval_lit_map(val_map, lit) for lit in cl):
            return idx, cl
    return None


def analyze_clause_stream_robdd(
    clauses: list[list[int]],
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    *,
    expected_cond_arity: int | None = 4,
    raw_bytes: bytes | None = None,
    expected_raw_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Exhaustively compare an arbitrary clause stream against gate-graph evaluation over all `2^65` inputs.

    Explicitly separates:
      1. Raw file/stream byte identity (`rawSha256`, `exactByteIdentityMatchesQ117`,
         `rawBytesMatchCanonicalSerialization` — sensitive to terminal LF, CRLF, comments, and spacing),
      2. Canonical DIMACS re-serialization of the parsed clause list (`canonicalReserializedSha256`,
         `canonicalSerializationMatchesQ117`), and
      3. Universal `2^65` semantic equivalence (`semanticEquivalenceHolds`), extracting a verified
         802-variable semantic witness for any excluded 65-bit input or inconsistent observable.
    """
    t0 = time.monotonic()
    validate_saved_and_xor_layout(gates)
    max_var = len(gates) - 1
    canonical_bytes = serialize_dimacs_stream(clauses).encode("utf-8")
    canonical_sha = sha256_bytes(canonical_bytes)
    actual_raw_bytes = canonical_bytes if raw_bytes is None else raw_bytes
    actual_raw_sha = sha256_bytes(actual_raw_bytes)
    if expected_raw_bytes is not None:
        exact_byte_identity = (
            actual_raw_bytes == expected_raw_bytes and actual_raw_sha == EXPECTED_Q117_CNF_SHA256
        )
    else:
        exact_byte_identity = actual_raw_sha == EXPECTED_Q117_CNF_SHA256

    # Out-of-range variable check (1..max_var)
    for idx, cl in enumerate(clauses):
        for lit in cl:
            if lit == 0 or abs(lit) > max_var:
                return {
                    "wellFormedVariableRange": False,
                    "firstOutOfRangeClauseIndex": idx,
                    "firstOutOfRangeLiteral": lit,
                    "clauseCount": len(clauses),
                    "rawByteCount": len(actual_raw_bytes),
                    "rawSha256": actual_raw_sha,
                    "emittedCnfSha256": actual_raw_sha,
                    "exactByteIdentityMatchesQ117": exact_byte_identity,
                    "rawBytesMatchCanonicalSerialization": (actual_raw_bytes == canonical_bytes),
                    "canonicalReserializedByteCount": len(canonical_bytes),
                    "canonicalReserializedSha256": canonical_sha,
                    "canonicalSerializationMatchesQ117": (canonical_sha == EXPECTED_Q117_CNF_SHA256),
                    "semanticEquivalenceHolds": False,
                }

    cond_arity_ok = (expected_cond_arity is None) or (len(cond_lits) == expected_cond_arity)

    bdd = ROBDD(65)
    bp_to_var, var_to_bp = msb_first_input_var_map()

    # 1. Build reference gate-graph BDDs
    input_var_to_bp: dict[int, int] = {}
    graph_var_bdds: dict[int, int] = {}

    def g_lit(lit: int) -> int:
        u = graph_var_bdds[abs(lit)]
        return bdd.bnot(u) if lit < 0 else u

    for v in range(1, max_var + 1):
        g = gates[v]
        op = g[0]
        if op == "constTrue":
            graph_var_bdds[v] = 1
        elif op == "input":
            input_var_to_bp[v] = int(g[1])
            graph_var_bdds[v] = bdd.var_node(bp_to_var[int(g[1])])
        elif op == "and":
            graph_var_bdds[v] = bdd.band(g_lit(g[1]), g_lit(g[2]))
        elif op == "xor":
            graph_var_bdds[v] = bdd.bxor(g_lit(g[1]), g_lit(g[2]))
        else:
            raise ValueError(f"unsupported gate op {op!r}")

    # 2. Group clauses by maximum variable ID `max(|l| : l in cl)`
    by_top_var: dict[int, list[list[int]]] = {v: [] for v in range(0, max_var + 1)}
    for cl in clauses:
        top = max((abs(l) for l in cl), default=0)
        by_top_var[top].append(cl)

    global_sat = 0 if by_top_var[0] else 1
    clause_var_bdds: dict[int, int] = {}
    choice_vars: list[tuple[int, int]] = []  # (circuit_var_v, bdd_level)

    def c_lit(lit: int) -> int:
        u = clause_var_bdds[abs(lit)]
        return bdd.bnot(u) if lit < 0 else u

    for v in range(1, max_var + 1):
        active = by_top_var[v]
        if v in input_var_to_bp:
            clause_var_bdds[v] = bdd.var_node(bp_to_var[input_var_to_bp[v]])
            for cl in active:
                disj = 0
                for lit in cl:
                    disj = bdd.bor(disj, c_lit(lit))
                global_sat = bdd.band(global_sat, disj)
        else:
            lb_v = 0  # must be True
            ub_v = 1  # allowed to be True
            for cl in active:
                has_pos = v in cl
                has_neg = (-v) in cl
                if has_pos and has_neg:
                    continue  # tautological clause
                rest_disj = 0
                for lit in cl:
                    if abs(lit) != v:
                        rest_disj = bdd.bor(rest_disj, c_lit(lit))
                if has_pos:
                    # v \/ R  <=>  ~R -> v
                    lb_v = bdd.bor(lb_v, bdd.bnot(rest_disj))
                elif has_neg:
                    # ~v \/ R  <=>  v -> R
                    ub_v = bdd.band(ub_v, rest_disj)
            # Consistency requirement lb_v -> ub_v:
            global_sat = bdd.band(global_sat, bdd.bor(bdd.bnot(lb_v), ub_v))
            if lb_v == ub_v:
                clause_var_bdds[v] = lb_v
            else:
                ch_lvl = bdd.alloc_var()
                choice_vars.append((v, ch_lvl))
                clause_var_bdds[v] = bdd.bor(lb_v, bdd.band(ub_v, bdd.var_node(ch_lvl)))

    choice_level_set = {lvl for _, lvl in choice_vars}
    exists_ext_bdd = bdd.project_exists(global_sat, choice_level_set)
    inputs_with_ext_count = bdd.sat_count_over_prefix(exists_ext_bdd, 65)
    missing_ext_count = (1 << 65) - inputs_with_ext_count

    excluded_witness = None
    if exists_ext_bdd != 1:
        raw_miss = bdd.extract_witness(bdd.bnot(exists_ext_bdd))
        assert raw_miss is not None
        cpr = decode_bdd_assign_to_cpr(raw_miss, var_to_bp)
        dag_val = eval_dag_full_valuation(gates, cpr["c"], cpr["p"], cpr["r"])
        viol = first_violated_clause(dag_val, clauses)
        require(viol is not None, "expected σ_dag to violate at least one clause when no extension exists")
        excluded_witness = {
            **cpr,
            "intendedGraphWord64": decode_signed_word(dag_val, word_lits),
            "intendedGraphConditions": [eval_lit_map(dag_val, l) for l in cond_lits],
            "firstViolatedClauseIndex": viol[0],
            "firstViolatedClause": viol[1],
            "noSatisfyingExtensionExists": True,
        }

    # Check observable agreement across all satisfying extensions:
    # 1. Signed conditions (individual literals and conjunction)
    graph_conds = [g_lit(l) for l in cond_lits]
    clause_conds = [c_lit(l) for l in cond_lits]
    graph_cond_all = 1
    clause_cond_all = 1
    cond_any_diff = 0
    for gc, cc in zip(graph_conds, clause_conds):
        graph_cond_all = bdd.band(graph_cond_all, gc)
        clause_cond_all = bdd.band(clause_cond_all, cc)
        cond_any_diff = bdd.bor(cond_any_diff, bdd.bxor(gc, cc))
    cond_disagree_bdd = bdd.band(global_sat, cond_any_diff)
    cond_conj_disagree_bdd = bdd.band(global_sat, bdd.bxor(graph_cond_all, clause_cond_all))

    # 2. All 64 output literals
    graph_words = [g_lit(l) for l in word_lits]
    clause_words = [c_lit(l) for l in word_lits]
    word_any_diff = 0
    for gw, cw in zip(graph_words, clause_words):
        word_any_diff = bdd.bor(word_any_diff, bdd.bxor(gw, cw))
    word_disagree_bdd = bdd.band(global_sat, word_any_diff)

    # 3. Fixed true literal (`+1`) & Q117 `partsBits64` zero-extension literals (`-1`)
    parts64_lits = list(range(2, 64)) + [63, 63] + [365, 366] + [-1] * 62 + [801] + [-1] * 63
    parts64_any_diff = bdd.bxor(clause_var_bdds[1], 1)
    for pl in parts64_lits:
        parts64_any_diff = bdd.bor(parts64_any_diff, bdd.bxor(c_lit(pl), g_lit(pl)))
    parts64_disagree_bdd = bdd.band(global_sat, parts64_any_diff)

    def build_verified_valuation_witness(disagree_root: int) -> dict[str, Any] | None:
        raw = bdd.extract_witness(disagree_root)
        if raw is None:
            return None
        cpr = decode_bdd_assign_to_cpr(raw, var_to_bp)
        sigma: dict[int, bool] = {
            v: bdd.eval_concrete(clause_var_bdds[v], raw) for v in range(1, max_var + 1)
        }
        viol = first_violated_clause(sigma, clauses)
        require(viol is None, f"extracted witness valuation unexpectedly violated clause {viol}")
        dag_val = eval_dag_full_valuation(gates, cpr["c"], cpr["p"], cpr["r"])
        differing_vars = [v for v in range(1, max_var + 1) if sigma[v] != dag_val[v]]
        w_conds = [eval_lit_map(sigma, l) for l in cond_lits]
        g_conds = [eval_lit_map(dag_val, l) for l in cond_lits]
        w_word = decode_signed_word(sigma, word_lits)
        g_word = decode_signed_word(dag_val, word_lits)
        pos_parts_lits = [365, 366] + [-1] * 62
        unit_parts_lits = [801] + [-1] * 63
        return {
            **cpr,
            "verifiedSatisfiesAllClauses": True,
            "trueLitValue": sigma[1],
            "differingVariableCount": len(differing_vars),
            "firstDifferingVariables": [
                {"var": v, "witnessVal": sigma[v], "graphVal": dag_val[v]} for v in differing_vars[:8]
            ],
            "witnessConditions": w_conds,
            "graphConditions": g_conds,
            "witnessAdmitted": all(w_conds),
            "graphAdmitted": all(g_conds),
            "witnessWord64": w_word,
            "graphWord64": g_word,
            "witnessPosParts64": decode_signed_word(sigma, pos_parts_lits),
            "witnessUnitParts64": decode_signed_word(sigma, unit_parts_lits),
        }

    cond_witness = build_verified_valuation_witness(cond_disagree_bdd)
    word_witness = build_verified_valuation_witness(word_disagree_bdd)
    parts64_witness = build_verified_valuation_witness(parts64_disagree_bdd)

    admitted_clause_bdd = bdd.project_exists(bdd.band(global_sat, clause_cond_all), choice_level_set)
    admitted_input_count = bdd.sat_count_over_prefix(admitted_clause_bdd, 65)

    all_exist = exists_ext_bdd == 1
    all_obs_agree = (cond_disagree_bdd == 0) and (word_disagree_bdd == 0) and (parts64_disagree_bdd == 0)
    wall = round(time.monotonic() - t0, 4)

    return {
        "wellFormedVariableRange": True,
        "condArityMatchesExpected": cond_arity_ok,
        "condArity": len(cond_lits),
        "clauseCount": len(clauses),
        "rawByteCount": len(actual_raw_bytes),
        "rawSha256": actual_raw_sha,
        "emittedCnfSha256": actual_raw_sha,
        "exactByteIdentityMatchesQ117": exact_byte_identity,
        "rawBytesMatchCanonicalSerialization": (actual_raw_bytes == canonical_bytes),
        "canonicalReserializedByteCount": len(canonical_bytes),
        "canonicalReserializedSha256": canonical_sha,
        "canonicalSerializationMatchesQ117": (canonical_sha == EXPECTED_Q117_CNF_SHA256),
        "slackGateVariablesAllocated": [v for v, _ in choice_vars],
        "bddNodeCount": len(bdd.nodes),
        "wallSeconds": wall,
        "all2Pow65InputsHaveExtension": all_exist,
        "inputsWithSatisfyingExtensionCount": str(inputs_with_ext_count),
        "inputsMissingExtensionCount": str(missing_ext_count),
        "admittedInputTupleCount": str(admitted_input_count),
        "allExtensionsAgreeOnSignedConditions": cond_disagree_bdd == 0,
        "allExtensionsAgreeOnConditionConjunction": cond_conj_disagree_bdd == 0,
        "allExtensionsAgreeOnAll64OutputLiterals": word_disagree_bdd == 0,
        "allExtensionsAgreeOnTrueLitAndParts64": parts64_disagree_bdd == 0,
        "semanticEquivalenceHolds": (all_exist and all_obs_agree and cond_arity_ok),
        "excludedInputSemanticWitness": excluded_witness,
        "inconsistentConditionSemanticWitness": cond_witness,
        "inconsistentOutputSemanticWitness": word_witness,
        "inconsistentTrueLitOrParts64Witness": parts64_witness,
    }


def check_five_anchors_on_clauses(
    clauses: list[list[int]], gates: list[tuple[Any, ...]], word_lits: list[int], cond_lits: list[int]
) -> bool:
    for exp in EXPECTED_FIVE_POINTS.values():
        dag_val = eval_dag_full_valuation(gates, exp["c"], exp["p"], exp["r"])
        if first_violated_clause(dag_val, clauses) is not None:
            return False
        if not all(eval_lit_map(dag_val, l) for l in cond_lits):
            return False
        if decode_signed_word(dag_val, word_lits) != exp["word"]:
            return False
    return True


def run_clause_and_attribution_controls(parsed_bridge: dict[str, Any]) -> dict[str, Any]:
    """Run all semantic-witness clause mutations, byte-vs-semantic separations, and attribution controls."""
    g0 = parsed_bridge["offset0"]["gates"]
    w0 = parsed_bridge["offset0"]["wordLits"]
    c0 = parsed_bridge["offset0"]["condLits"]
    base_formula = reconstruct_eager_formula_from_dag(g0)
    base_stream = base_formula["stream"]

    # 0. Positive baseline check on the saved 2,515-clause stream
    baseline = analyze_clause_stream_robdd(base_stream, g0, w0, c0)
    require(
        baseline["exactByteIdentityMatchesQ117"] is True
        and baseline["semanticEquivalenceHolds"] is True
        and baseline["slackGateVariablesAllocated"] == []
        and baseline["inputsWithSatisfyingExtensionCount"] == str(1 << 65)
        and baseline["admittedInputTupleCount"] == str(1 << 64),
        f"saved 2,515-clause stream failed ROBDD verification: {baseline}",
    )

    # 1a. Excluded intended valuation (sink gate 670, `word[1] = xor(2, 365)`):
    #     Change `[670, 2, -365]` -> `[670, -2, -365]`. All 5 anchors survive; `(1, 1, 0)` (`x = 8`) excluded!
    excl_670 = [[670, -2, -365] if cl == [670, 2, -365] else list(cl) for cl in base_stream]
    res_excl_670 = analyze_clause_stream_robdd(excl_670, g0, w0, c0)
    anchors_excl_670 = check_five_anchors_on_clauses(excl_670, g0, w0, c0)
    require(
        anchors_excl_670 is True
        and res_excl_670["clauseCount"] == 2515
        and res_excl_670["exactByteIdentityMatchesQ117"] is False
        and res_excl_670["all2Pow65InputsHaveExtension"] is False
        and res_excl_670["excludedInputSemanticWitness"] is not None
        and res_excl_670["excludedInputSemanticWitness"]["firstViolatedClause"] == [670, -2, -365],
        f"unexpected excluded gate 670 result: {res_excl_670}",
    )

    # 1b. Excluded intended valuation on a DEEP internal ripple-carry gate (`376 = xor(374, 375)`):
    #     Change `[-376, 374, 375]` -> `[-376, -374, 375]` (clashes with `[376, -374, 375]`).
    excl_376 = [[-376, -374, 375] if cl == [-376, 374, 375] else list(cl) for cl in base_stream]
    res_excl_376 = analyze_clause_stream_robdd(excl_376, g0, w0, c0)
    require(
        res_excl_376["all2Pow65InputsHaveExtension"] is False
        and res_excl_376["excludedInputSemanticWitness"] is not None
        and res_excl_376["excludedInputSemanticWitness"]["firstViolatedClause"] == [-376, -374, 375],
        f"unexpected excluded internal gate 376 result: {res_excl_376}",
    )

    # 2a. Weakened definition allowing inconsistent observable output (sink gate 670):
    #     Weaken `[-670, -2, -365]` -> `[-670, -2, -365, 801]` (2,515 clauses, all 2^65 intended
    #     valuations survive, all 5 anchors survive, witness produces inconsistent output!).
    weak_670 = [[-670, -2, -365, 801] if cl == [-670, -2, -365] else list(cl) for cl in base_stream]
    res_weak_670 = analyze_clause_stream_robdd(weak_670, g0, w0, c0)
    require(
        res_weak_670["clauseCount"] == 2515
        and res_weak_670["all2Pow65InputsHaveExtension"] is True
        and res_weak_670["allExtensionsAgreeOnAll64OutputLiterals"] is False
        and res_weak_670["inconsistentOutputSemanticWitness"] is not None
        and res_weak_670["inconsistentOutputSemanticWitness"]["verifiedSatisfiesAllClauses"] is True
        and (
            res_weak_670["inconsistentOutputSemanticWitness"]["witnessWord64"]
            != res_weak_670["inconsistentOutputSemanticWitness"]["graphWord64"]
        ),
        f"unexpected weakened gate 670 result: {res_weak_670}",
    )

    # 2b. Weakened definition on DEEP internal carry-chain gate `376 = xor(374, 375)` (drop `[-376, 374, 375]`):
    #     `choice_376` propagates through 60 downstream gates `679..802`, extracting a verified
    #     802-variable valuation with inconsistent observable high bits of `word`!
    weak_376 = [list(cl) for cl in base_stream if cl != [-376, 374, 375]]
    res_weak_376 = analyze_clause_stream_robdd(weak_376, g0, w0, c0)
    require(
        res_weak_376["all2Pow65InputsHaveExtension"] is True
        and res_weak_376["slackGateVariablesAllocated"] == [376]
        and res_weak_376["allExtensionsAgreeOnAll64OutputLiterals"] is False
        and res_weak_376["inconsistentOutputSemanticWitness"] is not None
        and res_weak_376["inconsistentOutputSemanticWitness"]["differingVariableCount"] > 1,
        f"unexpected weakened internal gate 376 result: {res_weak_376}",
    )

    # 2c. Weakened condition gate `368 = and(366, 365)` (`[368, -366, -365]` -> `[368, -366, -365, -801]`):
    #     All 2^65 intended valuations survive, yet rejected `p = 3, r = 0` tuples are wrongly admitted!
    weak_368 = [[368, -366, -365, -801] if cl == [368, -366, -365] else list(cl) for cl in base_stream]
    res_weak_368 = analyze_clause_stream_robdd(weak_368, g0, w0, c0)
    require(
        res_weak_368["all2Pow65InputsHaveExtension"] is True
        and res_weak_368["allExtensionsAgreeOnSignedConditions"] is False
        and res_weak_368["inconsistentConditionSemanticWitness"] is not None
        and res_weak_368["inconsistentConditionSemanticWitness"]["p"] == 3,
        f"unexpected weakened condition gate 368 result: {res_weak_368}",
    )

    # 3. Reordered equivalent clauses & raw-byte formatting controls (separating raw bytes,
    #    canonical serialization, and universal 2^65 semantic equality!):
    expected_q117_bytes = serialize_dimacs_stream(base_stream).encode("utf-8")
    reordered_stream = [base_formula["trueClause"], *[list(reversed(cl)) for cl in reversed(base_formula["gateClauses"])]]
    res_reordered = analyze_clause_stream_robdd(
        reordered_stream, g0, w0, c0, expected_raw_bytes=expected_q117_bytes
    )
    require(
        res_reordered["exactByteIdentityMatchesQ117"] is False
        and res_reordered["canonicalSerializationMatchesQ117"] is False
        and res_reordered["semanticEquivalenceHolds"] is True
        and res_reordered["slackGateVariablesAllocated"] == [],
        f"unexpected reordered equivalent clauses result: {res_reordered}",
    )

    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="raw-byte-ctrls-") as td_raw:
        # 3b. Omitted terminal LF (`19,356` raw bytes vs `19,357`): raw byte identity FALSE,
        #     canonical re-serialization TRUE, universal 2^65 semantic equivalence TRUE!
        no_lf_path = Path(td_raw) / "omitted-terminal-lf.cnf"
        no_lf_path.write_bytes(expected_q117_bytes[:-1])
        no_lf_raw = no_lf_path.read_bytes()
        no_lf_clauses = parse_dimacs_stream(no_lf_raw.decode("utf-8"))
        res_omitted_lf = analyze_clause_stream_robdd(
            no_lf_clauses,
            g0,
            w0,
            c0,
            raw_bytes=no_lf_raw,
            expected_raw_bytes=expected_q117_bytes,
        )
        require(
            res_omitted_lf["rawByteCount"] == len(expected_q117_bytes) - 1
            and res_omitted_lf["exactByteIdentityMatchesQ117"] is False
            and res_omitted_lf["rawBytesMatchCanonicalSerialization"] is False
            and res_omitted_lf["canonicalSerializationMatchesQ117"] is True
            and res_omitted_lf["semanticEquivalenceHolds"] is True,
            f"omitted terminal LF control failed: {res_omitted_lf}",
        )

        # 3c. CRLF + comment + extra whitespace formatting variant: raw byte identity FALSE,
        #     canonical re-serialization TRUE, universal 2^65 semantic equivalence TRUE!
        crlf_path = Path(td_raw) / "crlf-comment-spaced.cnf"
        crlf_path.write_bytes(b"c disposable formatting check\r\n" + expected_q117_bytes.replace(b" 0\n", b"  0\r\n"))
        crlf_raw = crlf_path.read_bytes()
        crlf_clauses = parse_dimacs_stream(crlf_raw.decode("utf-8"))
        res_crlf_comment = analyze_clause_stream_robdd(
            crlf_clauses,
            g0,
            w0,
            c0,
            raw_bytes=crlf_raw,
            expected_raw_bytes=expected_q117_bytes,
        )
        require(
            res_crlf_comment["exactByteIdentityMatchesQ117"] is False
            and res_crlf_comment["rawBytesMatchCanonicalSerialization"] is False
            and res_crlf_comment["canonicalSerializationMatchesQ117"] is True
            and res_crlf_comment["semanticEquivalenceHolds"] is True,
            f"CRLF/comment/spacing control failed: {res_crlf_comment}",
        )

    # 3d. Narrow-scope gate-kind & numbered-layout rejection controls (rejecting `ite` and wrong input slots):
    ite_gates = list(g0)
    ite_gates[802] = ("ite", 1, 2, 3)
    swapped_pos_gates = list(g0)
    swapped_pos_gates[365], swapped_pos_gates[366] = g0[366], g0[365]
    scope_rejections: dict[str, str] = {}
    for s_label, bad_gates in (("unsupportedIteGateRejected", ite_gates), ("wrongNumberedInputLayoutRejected", swapped_pos_gates)):
        for fn_label, fn in (
            ("reconstruct", lambda bg: reconstruct_eager_formula_from_dag(bg)),
            ("robdd", lambda bg: analyze_clause_stream_robdd(base_stream, bg, w0, c0)),
        ):
            try:
                fn(bad_gates)
            except ValueError as exc:
                scope_rejections[f"{s_label}_{fn_label}"] = str(exc)
            else:
                raise RuntimeError(f"{s_label} ({fn_label}) unexpectedly accepted out-of-scope DAG")

    # 4. Wrong request & branch attribution controls (via Q117 consumer on saved/rewrapped certs):
    req_zero_path = Q117_DIR / "requests/offset-zero.json"
    req_max_path = Q117_DIR / "requests/offset-i64-max.json"
    cert_zero_path = Q117_DIR / "certificates/offset-zero.cert.json"
    cert_max_path = Q117_DIR / "certificates/offset-i64-max.cert.json"
    swap_a_for_b = q117_consumer.verify(req_max_path, cert_zero_path)
    swap_b_for_a = q117_consumer.verify(req_zero_path, cert_max_path)
    require(
        swap_a_for_b["status"] == "rejected"
        and swap_a_for_b["firstFailedCheck"] == "request-binding"
        and swap_b_for_a["status"] == "rejected"
        and swap_b_for_a["firstFailedCheck"] == "request-binding",
        f"request exchange control failed: {(swap_a_for_b, swap_b_for_a)}",
    )
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="attr-ctrl-") as td:
        forged_branch_cert = json.loads(cert_max_path.read_text())
        cert_zero_obj = json.loads(cert_zero_path.read_text())
        forged_branch_cert["branchTrace"] = copy.deepcopy(cert_zero_obj["branchTrace"])
        forged_path = Path(td) / "misattributed-branch.cert.json"
        forged_path.write_text(json.dumps(forged_branch_cert))
        misattr_branch = q117_consumer.verify(req_max_path, forged_path)
        require(
            misattr_branch["status"] == "rejected" and misattr_branch["firstFailedCheck"] == "branch-trace",
            f"misattributed branch control failed: {misattr_branch}",
        )

    # 5. Omitted constraints controls:
    # 5a. Omit fixed true literal `1 0` (leaving only 2,514 `gateClauses`):
    omitted_true = list(base_formula["gateClauses"])
    res_omit_true = analyze_clause_stream_robdd(omitted_true, g0, w0, c0)
    require(
        res_omit_true["clauseCount"] == 2514
        and res_omit_true["slackGateVariablesAllocated"] == [1]
        and res_omit_true["allExtensionsAgreeOnTrueLitAndParts64"] is False
        and res_omit_true["inconsistentTrueLitOrParts64Witness"] is not None
        and res_omit_true["inconsistentTrueLitOrParts64Witness"]["trueLitValue"] is False
        and res_omit_true["inconsistentTrueLitOrParts64Witness"]["witnessPosParts64"] == -4
        and res_omit_true["inconsistentTrueLitOrParts64Witness"]["witnessUnitParts64"] == -2,
        f"unexpected omitted true literal result: {res_omit_true}",
    )
    # 5b. Omit admission condition `-368` (`p < 3`, leaving 3 conditions) vs `-214` (`firstBound <= c`):
    res_omit_p3_cond = analyze_clause_stream_robdd(
        base_stream, g0, w0, [l for l in c0 if l != -368], expected_cond_arity=4
    )
    res_omit_first_cond = analyze_clause_stream_robdd(
        base_stream, g0, w0, c0[1:], expected_cond_arity=4
    )
    require(
        res_omit_p3_cond["condArityMatchesExpected"] is False
        and int(res_omit_p3_cond["admittedInputTupleCount"]) > (1 << 64)
        and res_omit_first_cond["condArityMatchesExpected"] is False
        and res_omit_first_cond["admittedInputTupleCount"] == str(1 << 64),
        f"unexpected omitted condition results: {(res_omit_p3_cond, res_omit_first_cond)}",
    )
    # 5c. Extra assertion `[-2]` (excludes odd `c`, leaving `2^64` of `2^65` input assignments satisfiable):
    extra_no_odd = reconstruct_eager_formula_from_dag(g0, extra_clauses=[[-2]])["stream"]
    res_extra_no_odd = analyze_clause_stream_robdd(extra_no_odd, g0, w0, c0)
    require(
        res_extra_no_odd["inputsWithSatisfyingExtensionCount"] == str(1 << 64)
        and res_extra_no_odd["excludedInputSemanticWitness"] is not None,
        f"unexpected extra assertion result: {res_extra_no_odd}",
    )

    # 6. Restoration controls:
    # 6a. Exact byte restoration of `excl_670` back to `[670, 2, -365]` restores BOTH byte digest and semantics:
    byte_restored = [[670, 2, -365] if cl == [670, -2, -365] else list(cl) for cl in excl_670]
    res_byte_restored = analyze_clause_stream_robdd(byte_restored, g0, w0, c0)
    require(
        res_byte_restored["exactByteIdentityMatchesQ117"] is True
        and res_byte_restored["semanticEquivalenceHolds"] is True,
        f"exact byte restoration failed: {res_byte_restored}",
    )
    # 6b. Syntactically transformed restored graph (commuted `and`/`xor` operands + reversed `condLits`):
    #     Produces a DISTINCT CNF SHA-256 (`!= 0c49d5b9...`) while satisfying universal 2^65 semantic equivalence!
    commuted_gates = [
        (g[0], g[2], g[1]) if g[0] in ("and", "xor") else g for g in g0
    ]
    commuted_stream = reconstruct_eager_formula_from_dag(commuted_gates)["stream"]
    res_commuted_restored = analyze_clause_stream_robdd(commuted_stream, commuted_gates, w0, list(reversed(c0)))
    require(
        res_commuted_restored["exactByteIdentityMatchesQ117"] is False
        and res_commuted_restored["semanticEquivalenceHolds"] is True,
        f"commuted graph restoration failed: {res_commuted_restored}",
    )

    return {
        "savedEagerStreamBaseline": baseline,
        "excludedValuationGate670AnchorsSurvive": {
            "allFiveAnchorsSurvive": anchors_excl_670,
            "analysis": res_excl_670,
        },
        "excludedValuationInternalCarryGate376": res_excl_376,
        "weakenedOutputDefinitionGate670": res_weak_670,
        "weakenedInternalCarryGate376": res_weak_376,
        "weakenedConditionDefinitionGate368": res_weak_368,
        "reorderedEquivalentClausesByteVsSemantic": res_reordered,
        "omittedTerminalLfRawVsSemantic": res_omitted_lf,
        "crlfCommentAndSpacingRawVsSemantic": res_crlf_comment,
        "narrowSavedScopeRejections": scope_rejections,
        "wrongRequestAndBranchAttribution": {
            "offsetZeroCertForI64MaxRequest": {
                "status": swap_a_for_b["status"],
                "rejectionKind": swap_a_for_b["rejectionKind"],
                "firstFailedCheck": swap_a_for_b["firstFailedCheck"],
            },
            "offsetI64MaxCertForOffsetZeroRequest": {
                "status": swap_b_for_a["status"],
                "rejectionKind": swap_b_for_a["rejectionKind"],
                "firstFailedCheck": swap_b_for_a["firstFailedCheck"],
            },
            "reusedValidClausesWithMisattributedDirectBranchTrace": {
                "status": misattr_branch["status"],
                "rejectionKind": misattr_branch["rejectionKind"],
                "firstFailedCheck": misattr_branch["firstFailedCheck"],
            },
        },
        "omittedFixedTrueLiteral": res_omit_true,
        "omittedPositionConditionAdmitsP3": res_omit_p3_cond,
        "omittedRedundantLowerConditionArityRejected": res_omit_first_cond,
        "extraAssertionRestrictsInputs": res_extra_no_odd,
        "exactByteRestoration": res_byte_restored,
        "commutedGraphSemanticRestorationDistinctBytes": res_commuted_restored,
    }


# ---------------------------------------------------------------------------
# 4. Registered Lean 4.36.0 Recipe & Disposable Fresh-Identity Lean Controls
# ---------------------------------------------------------------------------


EXPECTED_DECLARATIONS: list[dict[str, str]] = [
    {
        "name": "GateClauseEquiv.gate_clause_templates_sound_and_complete",
        "module": "GateClauseEquiv",
        "type": (
            "∀ (σ : Valuation) (v : PosIdx) (a b : DagLit), "
            "(evalClause σ [.pos .xH] = true ↔ σ .xH = true) ∧ "
            "(evalCnf σ (gateDefClauses v (.andGate a b)) = true ↔ σ v = (evalLit σ a && evalLit σ b)) ∧ "
            "(evalCnf σ (gateDefClauses v (.xorGate a b)) = true ↔ σ v = xor (evalLit σ a) (evalLit σ b))"
        ),
    },
    {
        "name": "GateClauseEquiv.eager_formula_components_and_admission_split",
        "module": "GateClauseEquiv",
        "type": (
            "∀ (σ : Valuation) (F : EagerFormula) (condLits : List DagLit), "
            "evalCnf σ F.stream = (evalTrueClause σ F && evalGateDefs σ F && evalExtraAssertions σ F) ∧ "
            "evalCnf σ (admittedStream F condLits) = (evalEagerFormula σ F && condLits.all (evalLit σ))"
        ),
    },
    {
        "name": "GateClauseEquiv.eager_clauses_characterize_graph",
        "module": "GateClauseEquiv",
        "type": (
            "∀ (L : InputLayout) (defs : List GateOp) (wordLits condLits : List DagLit) "
            "(extraClauses : List Clause), "
            "validEagerGraphLayout L defs wordLits condLits extraClauses = true → "
            "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            "let F := reconstructEagerFormula defs extraClauses; "
            "let dagVals := evalDag defs (packInputBits c p r); "
            "let σ_dag : Valuation := PosTrie.get dagVals; "
            "(ValuationBindsInputs L σ_dag c p r ∧ "
            "evalTrueClause σ_dag F = true ∧ "
            "evalGateDefs σ_dag F = true ∧ "
            "(extraClauses = [] → evalEagerFormula σ_dag F = true)) ∧ "
            "(∀ (σ : Valuation), "
            "ValuationBindsInputs L σ c p r → "
            "evalTrueClause σ F = true → "
            "evalGateDefs σ F = true → "
            "condLits.map (evalLit σ) = condLits.map (readLit dagVals) ∧ "
            "condLits.all (evalLit σ) = condLits.all (readLit dagVals) ∧ "
            "wordLits.map (evalLit σ) = wordLits.map (readLit dagVals) ∧ "
            "evalWord64Val σ wordLits = evalWord64 dagVals wordLits ∧ "
            "evalExtraAssertions σ F = evalExtraAssertions σ_dag F ∧ "
            "evalWord64Val σ L.cyclesParts64 = c.signExtend 64 ∧ "
            "evalWord64Val σ L.posParts64 = p.zeroExtend 64 ∧ "
            "evalWord64Val σ L.unitParts64 = r.zeroExtend 64)"
        ),
    },
    {
        "name": "GateClauseEquiv.saved_requests_layout_identity_and_clause_counts",
        "module": "GateClauseEquiv",
        "type": (
            "validCycleEagerLayout savedInputLayout rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits [] = true ∧ "
            "validCycleEagerLayout savedInputLayout rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits [] = true ∧ "
            "offsetMaxEagerFormula = offset0EagerFormula ∧ "
            "offset0EagerFormula.trueClause = [.pos .xH] ∧ "
            "offset0EagerFormula.gateClauses.length = 2514 ∧ "
            "offset0EagerFormula.extraClauses = [] ∧ "
            "offset0EagerFormula.stream.length = 2515 ∧ "
            "(admittedStream offset0EagerFormula rustDagOffset0CondLits).length = 2519 ∧ "
            "specOffset0.branch = .ordinary ∧ "
            "specOffset0.circuit = rustExportedOffset0 ∧ "
            "specOffsetMax.branch = .fallbackZeroOrigin false true false ∧ "
            "specOffsetMax.circuit = rustExportedOffsetMax ∧ "
            "specOffsetMax.circuit ≠ unguardedMaxCircuit"
        ),
    },
    {
        "name": "GateClauseEquiv.offset0_clauses_exist_and_agree_on_all_65bit_inputs",
        "module": "GateClauseEquiv",
        "type": (
            "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r ∧ evalCnf σ offset0EagerFormula.stream = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r → evalCnf σ offset0EagerFormula.stream = true → "
            "let dagVals := evalDag rustDagOffset0Defs (packInputBits c p r); "
            "rustDagOffset0CondLits.map (evalLit σ) = rustDagOffset0CondLits.map (readLit dagVals) ∧ "
            "rustDagOffset0CondLits.all (evalLit σ) = CircuitConditionsHold rustExportedOffset0 c p r ∧ "
            "rustDagOffset0WordLits.map (evalLit σ) = rustDagOffset0WordLits.map (readLit dagVals) ∧ "
            "evalWord64Val σ rustDagOffset0WordLits = CircuitReconstruct64 rustExportedOffset0 c p r ∧ "
            "evalWord64Val σ savedInputLayout.cyclesParts64 = c.signExtend 64 ∧ "
            "evalWord64Val σ savedInputLayout.posParts64 = p.zeroExtend 64 ∧ "
            "evalWord64Val σ savedInputLayout.unitParts64 = r.zeroExtend 64)"
        ),
    },
    {
        "name": "GateClauseEquiv.offsetMax_clauses_exist_and_agree_on_all_65bit_inputs",
        "module": "GateClauseEquiv",
        "type": (
            "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r ∧ evalCnf σ offsetMaxEagerFormula.stream = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r → evalCnf σ offsetMaxEagerFormula.stream = true → "
            "let dagVals := evalDag rustDagOffsetMaxDefs (packInputBits c p r); "
            "rustDagOffsetMaxCondLits.map (evalLit σ) = rustDagOffsetMaxCondLits.map (readLit dagVals) ∧ "
            "rustDagOffsetMaxCondLits.all (evalLit σ) = CircuitConditionsHold rustExportedOffsetMax c p r ∧ "
            "rustDagOffsetMaxWordLits.map (evalLit σ) = rustDagOffsetMaxWordLits.map (readLit dagVals) ∧ "
            "evalWord64Val σ rustDagOffsetMaxWordLits = CircuitReconstruct64 rustExportedOffsetMax c p r ∧ "
            "evalWord64Val σ savedInputLayout.cyclesParts64 = c.signExtend 64 ∧ "
            "evalWord64Val σ savedInputLayout.posParts64 = p.zeroExtend 64 ∧ "
            "evalWord64Val σ savedInputLayout.unitParts64 = r.zeroExtend 64)"
        ),
    },
    {
        "name": "GateClauseEquiv.rejected_tuples_satisfy_eager_clauses_but_fail_admission",
        "module": "GateClauseEquiv",
        "type": (
            "(∀ (c : BitVec 62) (r : BitVec 1), "
            "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c (3 : BitVec 2) r ∧ evalCnf σ offset0EagerFormula.stream = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c (3 : BitVec 2) r → evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = false)) ∧ "
            "(let cFirst : BitVec 62 := BitVec.ofInt 62 (-1537228672809129302); "
            "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ cFirst 0 0 ∧ evalCnf σ offset0EagerFormula.stream = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ cFirst 0 0 → evalCnf σ offset0EagerFormula.stream = true → "
            "evalWord64Val σ rustDagOffset0WordLits = BitVec.ofInt 64 (I64_MAX - 3) ∧ rustDagOffset0CondLits.all (evalLit σ) = false) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ cFirst 0 0 → evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = false))"
        ),
    },
    {
        "name": "GateClauseEquiv.offset0_admitted_clauses_unique_witness",
        "module": "GateClauseEquiv",
        "type": (
            "∀ (x : BitVec 64), "
            "(let (cw, pw, rw) := witness62 x; "
            "∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ cw pw rw ∧ "
            "evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = true ∧ "
            "evalWord64Val σ rustDagOffset0WordLits = x) ∧ "
            "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r ∧ "
            "evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = true ∧ "
            "evalWord64Val σ rustDagOffset0WordLits = x) ↔ (c, p, r) = witness62 x) ∧ "
            "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) (σ : Valuation), "
            "ValuationBindsInputs savedInputLayout σ c p r → "
            "evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = true → "
            "evalWord64Val σ rustDagOffset0WordLits = x → (c, p, r) = witness62 x)"
        ),
    },
    {
        "name": "GateClauseEquiv.offsetMax_admitted_clauses_unique_witness",
        "module": "GateClauseEquiv",
        "type": (
            "∀ (x : BitVec 64), "
            "(let (cw, pw, rw) := witness62 x; "
            "∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ cw pw rw ∧ "
            "evalCnf σ (admittedStream offsetMaxEagerFormula rustDagOffsetMaxCondLits) = true ∧ "
            "evalWord64Val σ rustDagOffsetMaxWordLits = x) ∧ "
            "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r ∧ "
            "evalCnf σ (admittedStream offsetMaxEagerFormula rustDagOffsetMaxCondLits) = true ∧ "
            "evalWord64Val σ rustDagOffsetMaxWordLits = x) ↔ (c, p, r) = witness62 x) ∧ "
            "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) (σ : Valuation), "
            "ValuationBindsInputs savedInputLayout σ c p r → "
            "evalCnf σ (admittedStream offsetMaxEagerFormula rustDagOffsetMaxCondLits) = true → "
            "evalWord64Val σ rustDagOffsetMaxWordLits = x → (c, p, r) = witness62 x)"
        ),
    },
    {
        "name": "GateClauseEquiv.control_excluded_intended_valuation",
        "module": "GateClauseEquiv",
        "type": (
            "excludedGate670Formula.stream.length = 2515 ∧ "
            "(∀ x ∈ [BitVec.ofInt 64 I64_MIN, BitVec.ofInt 64 (-1), BitVec.ofInt 64 0, "
            "BitVec.ofInt 64 1, BitVec.ofInt 64 I64_MAX], "
            "let (cw, pw, rw) := witness62 x; "
            "∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ cw pw rw ∧ "
            "evalCnf σ (admittedStream excludedGate670Formula rustDagOffset0CondLits) = true ∧ "
            "evalWord64Val σ rustDagOffset0WordLits = x) ∧ "
            "evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 1 1 0))) excludedGate670Formula.stream = false ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ 1 1 0 → evalCnf σ excludedGate670Formula.stream = false)"
        ),
    },
    {
        "name": "GateClauseEquiv.control_weakened_definitions_allow_inconsistent_observables",
        "module": "GateClauseEquiv",
        "type": (
            "weakenedGate670Formula.stream.length = 2515 ∧ "
            "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            "evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r))) weakenedGate670Formula.stream = true) ∧ "
            "ValuationBindsInputs savedInputLayout semanticWitnessBad670 1 1 1 ∧ "
            "evalCnf semanticWitnessBad670 (admittedStream weakenedGate670Formula rustDagOffset0CondLits) = true ∧ "
            "evalWord64Val semanticWitnessBad670 rustDagOffset0WordLits = (11 : BitVec 64) ∧ "
            "evalWord64 (evalDag rustDagOffset0Defs (packInputBits 1 1 1)) rustDagOffset0WordLits = (9 : BitVec 64) ∧ "
            "weakenedGate368Formula.stream.length = 2515 ∧ "
            "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            "evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r))) weakenedGate368Formula.stream = true) ∧ "
            "ValuationBindsInputs savedInputLayout semanticWitnessBad368 0 3 0 ∧ "
            "evalCnf semanticWitnessBad368 (admittedStream weakenedGate368Formula rustDagOffset0CondLits) = true ∧ "
            "rustDagOffset0CondLits.all (readLit (evalDag rustDagOffset0Defs (packInputBits 0 3 0))) = false"
        ),
    },
    {
        "name": "GateClauseEquiv.control_omitted_constraints_and_extra_assertions",
        "module": "GateClauseEquiv",
        "type": (
            "ValuationBindsInputs savedInputLayout semanticWitnessFalse1 0 0 0 ∧ "
            "evalCnf semanticWitnessFalse1 offset0EagerFormula.gateClauses = true ∧ "
            "evalLit semanticWitnessFalse1 (.pos .xH) = false ∧ "
            "evalWord64Val semanticWitnessFalse1 savedInputLayout.posParts64 = BitVec.ofInt 64 (-4) ∧ "
            "evalWord64Val semanticWitnessFalse1 savedInputLayout.unitParts64 = BitVec.ofInt 64 (-2) ∧ "
            "validCycleEagerLayout savedInputLayout rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits [] = false ∧ "
            "validEagerGraphLayout savedInputLayout unsupportedIteDefs rustDagOffset0WordLits rustDagOffset0CondLits [] = false ∧ "
            "validCycleEagerLayout swappedPosLayout rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits [] = false ∧ "
            "evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 0 3 0))) "
            "(admittedStream offset0EagerFormula wrongAdmissionCondLits) = true ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ 1 0 0 → evalCnf σ extraNoOddCFormula.stream = false) ∧ "
            "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ 1 0 0 ∧ evalCnf σ offset0EagerFormula.stream = true)"
        ),
    },
    {
        "name": "GateClauseEquiv.control_reordered_and_restored_clauses",
        "module": "GateClauseEquiv",
        "type": (
            "reorderedOffset0Stream ≠ offset0EagerFormula.stream ∧ "
            "(∀ (σ : Valuation), evalCnf σ reorderedOffset0Stream = evalCnf σ offset0EagerFormula.stream) ∧ "
            "restoredEagerFormula.stream ≠ offset0EagerFormula.stream ∧ "
            "validCycleEagerLayout savedInputLayout restoredOffset0Defs rustDagOffset0WordLits restoredOffset0CondLits [] = true ∧ "
            "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
            "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r ∧ evalCnf σ restoredEagerFormula.stream = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r → evalCnf σ restoredEagerFormula.stream = true → "
            "rustDagOffset0CondLits.all (evalLit σ) = CircuitConditionsHold rustExportedOffset0 c p r ∧ "
            "evalWord64Val σ rustDagOffset0WordLits = CircuitReconstruct64 rustExportedOffset0 c p r))"
        ),
    },
    {
        "name": "ExpectedQ117Clauses.saved_streams_match_q117_ordered_clauses",
        "module": "ExpectedQ117Clauses",
        "type": (
            "offset0EagerFormula.stream.map (fun cl => cl.map dagLitToInt) = expectedQ117ClauseStream ∧ "
            "offsetMaxEagerFormula.stream.map (fun cl => cl.map dagLitToInt) = expectedQ117ClauseStream"
        ),
    },
]


def build_recipe() -> dict[str, Any]:
    return {
        "schema": "lean-kernel-recipe/v1",
        "tool": "tool:lean-4.36.0",
        "policy": "foundational-v1",
        "id": RECIPE_ID,
        "algorithm": ALGORITHM_ID,
        "property": (
            "Universal 2^65 eager-clause existence and observable 4-condition + 64-output-literal + "
            "partsBits64 agreement, rejected-tuple clause satisfiability vs admission refusal, "
            "admitted unique witness62 bijection, and semantic-witness controls (excluded intended "
            "valuation, weakened output/condition definitions, omitted fixed true literal / "
            "conditions, extra assertions, reordered equivalent clauses, and restored graph) for "
            "Q117's 2,515-clause eager CNF stream of Q114/Q140's saved Blaster::cycled circuits"
        ),
        "parameters": {
            "width": 64,
            "cycleSize": 3,
            "unitSize": 2,
            "unitConstant": 0,
            "partBitWidths": {"cycleBits": 62, "posBits": 2, "unitBits": 1, "totalInputBits": 65},
            "maxVar": 802,
            "trueLit": 1,
            "eagerClauseCount": EXPECTED_Q117_CLAUSE_COUNT,
            "gateClauseCount": EXPECTED_Q117_GATE_CLAUSE_COUNT,
            "admittedClauseCount": EXPECTED_Q117_ADMITTED_CLAUSE_COUNT,
            "emittedCnfSha256": EXPECTED_Q117_CNF_SHA256,
            "offsets": [0, "9223372036854775807"],
            "q114LandedCommit": Q114_LANDED_COMMIT,
            "q117LandedCommit": Q117_LANDED_COMMIT,
            "q140LandedCommit": Q140_LANDED_COMMIT,
            "trialRevision": TRIAL_REVISION,
        },
        "modules": [
            {
                "name": "CycleEncoding",
                "source": "verification/experiments/lean-trial-lean/CycleEncoding.lean",
                "sha256": PINNED_INPUT_ARTIFACTS[
                    "verification/experiments/lean-trial-lean/CycleEncoding.lean"
                ][0],
                "imports": [],
                "open": ["CycleEncoding"],
            },
            {
                "name": "ExportedBridge",
                "source": "verification/experiments/lean-trial-lean/ExportedBridge.lean",
                "sha256": PINNED_INPUT_ARTIFACTS[
                    "verification/experiments/lean-trial-lean/ExportedBridge.lean"
                ][0],
                "imports": ["CycleEncoding"],
                "open": ["CycleEncoding", "ExportedBridge"],
            },
            {
                "name": "CycleGraphEquiv",
                "source": "verification/experiments/cycle-graph/CycleGraphEquiv.lean",
                "sha256": PINNED_INPUT_ARTIFACTS[
                    "verification/experiments/cycle-graph/CycleGraphEquiv.lean"
                ][0],
                "imports": ["CycleEncoding", "ExportedBridge"],
                "open": ["CycleEncoding", "ExportedBridge", "CycleGraphEquiv"],
            },
            {
                "name": "GateClauseEquiv",
                "source": "verification/experiments/gate-clauses/GateClauseEquiv.lean",
                "sha256": sha256_file(CLAUSE_EQUIV_LEAN_PATH),
                "imports": ["CycleEncoding", "ExportedBridge", "CycleGraphEquiv"],
                "open": ["CycleEncoding", "ExportedBridge", "CycleGraphEquiv", "GateClauseEquiv"],
            },
            {
                "name": "ExpectedQ117Clauses",
                "source": "verification/experiments/gate-clauses/ExpectedQ117Clauses.lean",
                "sha256": sha256_file(EXPECTED_CLAUSES_LEAN_PATH),
                "imports": ["CycleEncoding", "ExportedBridge", "CycleGraphEquiv", "GateClauseEquiv"],
                "open": [
                    "CycleEncoding",
                    "ExportedBridge",
                    "CycleGraphEquiv",
                    "GateClauseEquiv",
                    "ExpectedQ117Clauses",
                ],
            },
        ],
        "declarations": EXPECTED_DECLARATIONS,
        "control": {
            "module": "GateClauseEquiv",
            "proposition": (
                "GateClauseEquiv.evalCnf (fun v => v == CycleEncoding.PosIdx.xH) "
                "(GateClauseEquiv.gateDefClauses (CycleGraphEquiv.posOfNat 4) "
                "(CycleEncoding.GateOp.xorGate (CycleEncoding.DagLit.pos CycleEncoding.PosIdx.xH) "
                "(CycleEncoding.DagLit.pos (CycleGraphEquiv.posOfNat 2)))) = true"
            ),
        },
    }


def validate_recipe_matches_expected(recipe: dict[str, Any]) -> None:
    expected = build_recipe()
    require(
        recipe == expected,
        "gate-clauses.lean-recipe.json differs from build_recipe(); run --generate to refresh",
    )


def check_omitted_recipe_declaration_rejected() -> dict[str, Any]:
    tampered = build_recipe()
    tampered["declarations"] = tampered["declarations"][:-1]
    try:
        validate_recipe_matches_expected(tampered)
    except RuntimeError as exc:
        return {"status": "omitted registered declaration rejected", "error": str(exc)}
    raise RuntimeError("validate_recipe_matches_expected unexpectedly accepted omitted declaration")


def run_disposable_fresh_identity_controls(
    parsed_bridge: dict[str, Any], *, installation: tuple[Path, dict[str, Any]]
) -> dict[str, Any]:
    """Run fresh-SHA-256 disposable Lean 4.36.0 controls outside the checkout, checked via Inspect.lean."""
    lean_exe, _ = installation
    policy = kernel.load(ROOT / "lib/lean/foundational-v1.json")

    # Build a lightweight standalone core slice (`CycleGraphPrelim` + Sections 1-3 of `GateClauseEquiv`)
    # that compiles in ~4s without depending on `ExportedBridge` or the 2,380-line `CycleGraphEquiv`.
    cg_src = GRAPH_EQUIV_LEAN_PATH.read_text()
    cg_cut = cg_src.split("def checkDagDomStep", 1)[0]
    cg_prelim = (
        cg_cut.replace("import ExportedBridge\n", "", 1)
        .replace("open CycleEncoding ExportedBridge", "open CycleEncoding", 1)
        + "\ndef packBoolList (bs : List Bool) : Nat :=\n"
        + "  bs.foldr (init := 0) fun b hi => hi * 2 + (if b then 1 else 0)\n"
        + "end CycleGraphEquiv\n"
    )

    gc_src = CLAUSE_EQUIV_LEAN_PATH.read_text()
    gc_sec1_to_3 = gc_src.split("/-! ## 4. Concrete applications", 1)[0]
    gc_core = (
        gc_sec1_to_3.replace("import ExportedBridge\n", "", 1)
        .replace("import CycleGraphEquiv\n", "import CycleGraphPrelim\n", 1)
        .replace(
            "open CycleEncoding ExportedBridge CycleGraphEquiv",
            "open CycleEncoding CycleGraphEquiv",
            1,
        )
        + "\nend GateClauseEquiv\n"
    )

    g0 = parsed_bridge["offset0"]["gates"]
    w0 = parsed_bridge["offset0"]["wordLits"]
    c0 = parsed_bridge["offset0"]["condLits"]

    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="fresh-clause-controls-") as td:
        work = Path(td)
        lean_env = {
            "HOME": str(work),
            "PATH": f"{lean_exe.parent}:/usr/bin:/bin",
            "LEAN_PATH": str(work),
            "LEAN_SYSROOT": str(lean_exe.parents[1]),
            "LC_ALL": "C.UTF-8",
        }
        shutil.copy2(ROOT / "lib/lean/Inspect.lean", work / "Inspect.lean")
        shutil.copy2(CYCLE_LEAN_PATH, work / "CycleEncoding.lean")
        (work / "CycleGraphPrelim.lean").write_text(cg_prelim)
        (work / "GateClauseCore.lean").write_text(gc_core)

        for mod in ("Inspect", "CycleEncoding", "CycleGraphPrelim", "GateClauseCore"):
            log_step(f"disposable core compile: {mod}.lean")
            rc = run_measured([str(lean_exe), "-j1", "-o", f"{mod}.olean", f"{mod}.lean"], cwd=work, env=lean_env)
            require(rc["exit"] == 0, f"failed compiling {mod}:\n{rc['stdout']}\n{rc['stderr']}")

        # Fresh disposable module 1: Mutated clause stream excluding intended valuation + weakened definition + reordered stream
        # on a fresh ExportedBridge copy (`FreshBridge_Original` vs `FreshBridge_CommutedRestored`)
        commuted_gates = [(g[0], g[2], g[1]) if g[0] in ("and", "xor") else g for g in g0]
        rev_conds = list(reversed(c0))

        fresh_disp_src = (
            "import CycleEncoding\n"
            "import CycleGraphPrelim\n"
            "import GateClauseCore\n"
            "namespace FreshClauseControls\n"
            "open CycleEncoding CycleGraphEquiv GateClauseEquiv\n"
            "set_option maxRecDepth 32768\n"
            "set_option maxHeartbeats 800000\n\n"
            + render_gate_list_lean("dispDefs", g0) + "\n"
            + render_lit_list_lean("dispWordLits", w0) + "\n"
            + render_lit_list_lean("dispCondLits", c0) + "\n"
            + render_gate_list_lean("dispRestoredDefs", commuted_gates) + "\n"
            + render_lit_list_lean("dispRestoredCondLits", rev_conds) + "\n\n"
            "def dispFormula : EagerFormula := reconstructEagerFormula dispDefs []\n"
            "def dispRestoredFormula : EagerFormula := reconstructEagerFormula dispRestoredDefs []\n\n"
            "-- 1. Fresh disposable clause mutation excluding intended valuation at (c=1, p=1, r=0):\n"
            "def dispExcludedStream : List Clause :=\n"
            "  dispFormula.stream.map (fun cl =>\n"
            "    if cl == [.pos (posOfNat 670), .pos (posOfNat 2), .neg (posOfNat 365)] then\n"
            "      [.pos (posOfNat 670), .neg (posOfNat 2), .neg (posOfNat 365)]\n"
            "    else cl)\n\n"
            "theorem disp_excluded_refutes_universal_existence :\n"
            "    ¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),\n"
            "        ∃ (σ : Valuation),\n"
            "          ValuationBindsInputs savedInputLayout σ c p r ∧\n"
            "          evalCnf σ dispExcludedStream = true) := by\n"
            "  intro hall\n"
            "  rcases hall 1 1 0 with ⟨σ, hb, hsat⟩\n"
            "  have hm2 : decide ([.neg (posOfNat 670), .neg (posOfNat 2), .neg (posOfNat 365)] ∈ dispExcludedStream) = true := by decide\n"
            "  have hm4 : decide ([.pos (posOfNat 670), .neg (posOfNat 2), .neg (posOfNat 365)] ∈ dispExcludedStream) = true := by decide\n"
            "  have hv2 : σ (posOfNat 2) = true := by\n"
            "    have h := congrArg (fun xs => xs[0]?) hb.1; simpa [savedInputLayout] using h\n"
            "  have hv365 : σ (posOfNat 365) = true := by\n"
            "    have h := congrArg (fun xs => xs[0]?) hb.2.1; simpa [savedInputLayout] using h\n"
            "  have hc2 := List.all_eq_true.mp hsat _ (of_decide_eq_true hm2)\n"
            "  have hc4 := List.all_eq_true.mp hsat _ (of_decide_eq_true hm4)\n"
            "  simp only [evalClause, List.any_cons, List.any_nil, evalLit_pos, evalLit_neg, hv2, hv365] at hc2 hc4\n"
            "  cases h670 : σ (posOfNat 670) <;> simp [h670] at hc2 hc4\n\n"
            "-- 2. Fresh disposable weakened definition allowing inconsistent observable output at (1, 1, 1):\n"
            "def dispWeakenedStream : List Clause :=\n"
            "  dispFormula.stream.map (fun cl =>\n"
            "    if cl == [.neg (posOfNat 670), .neg (posOfNat 2), .neg (posOfNat 365)] then\n"
            "      cl ++ [.pos (posOfNat 801)]\n"
            "    else cl)\n\n"
            "def dispBadVal : Valuation :=\n"
            "  fun v => if v == posOfNat 670 then true\n"
            "           else PosTrie.get (evalDag dispDefs (packInputBits 1 1 1)) v\n\n"
            "theorem disp_weakened_refutes_observable_agreement :\n"
            "    ¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) (σ : Valuation),\n"
            "        ValuationBindsInputs savedInputLayout σ c p r →\n"
            "        evalCnf σ dispWeakenedStream = true →\n"
            "        evalWord64Val σ dispWordLits =\n"
            "          evalWord64 (evalDag dispDefs (packInputBits c p r)) dispWordLits) := by\n"
            "  intro hall\n"
            "  have hv : validEagerGraphLayout savedInputLayout dispDefs dispWordLits dispCondLits [] = true := by decide\n"
            "  rcases (eager_clauses_characterize_graph _ _ _ _ _ hv 1 1 1).1 with ⟨hbBase, hT, hG, hE⟩\n"
            "  have hbBad : ValuationBindsInputs savedInputLayout dispBadVal 1 1 1 := by\n"
            "    have hno : ∀ v ∈ savedInputLayout.allVars, (v == posOfNat 670) = false := by decide\n"
            "    have map_eq : ∀ (vs : List PosIdx), (∀ u ∈ vs, (u == posOfNat 670) = false) → vs.map dispBadVal = vs.map (PosTrie.get (evalDag dispDefs (packInputBits 1 1 1))) := by\n"
            "      intro vs hvs; induction vs with\n"
            "      | nil => rfl\n"
            "      | cons u rest ih =>\n"
            "        simp [dispBadVal, hvs u (List.Mem.head _), ih (fun w hw => hvs w (List.Mem.tail _ hw))]\n"
            "    exact ⟨by rw [map_eq _ (fun u hu => hno u (List.mem_append_left _ (List.mem_append_left _ hu)))]; exact hbBase.1,\n"
            "           by rw [map_eq _ (fun u hu => hno u (List.mem_append_left _ (List.mem_append_right _ hu)))]; exact hbBase.2.1,\n"
            "           by rw [map_eq _ (fun u hu => hno u (List.mem_append_right _ hu))]; exact hbBase.2.2⟩\n"
            "  have hBaseStream : evalCnf (PosTrie.get (evalDag dispDefs (packInputBits 1 1 1))) dispFormula.stream = true := by\n"
            "    rw [(eager_formula_components_and_admission_split _ dispFormula []).1]; exact hE rfl\n"
            "  have hBaseWeak : evalCnf (PosTrie.get (evalDag dispDefs (packInputBits 1 1 1))) dispWeakenedStream = true := by\n"
            "    unfold dispWeakenedStream\n"
            "    have haux : ∀ cls : List Clause,\n"
            "        evalCnf (PosTrie.get (evalDag dispDefs (packInputBits 1 1 1))) cls = true →\n"
            "        evalCnf (PosTrie.get (evalDag dispDefs (packInputBits 1 1 1)))\n"
            "          (cls.map (fun cl => if cl == [.neg (posOfNat 670), .neg (posOfNat 2), .neg (posOfNat 365)] then cl ++ [.pos (posOfNat 801)] else cl)) = true := by\n"
            "      intro cls hcls; unfold evalCnf at hcls ⊢; induction cls with\n"
            "      | nil => rfl\n"
            "      | cons cl rest ih =>\n"
            "        simp only [List.all_cons, Bool.and_eq_true] at hcls\n"
            "        simp only [List.map_cons, List.all_cons, Bool.and_eq_true]\n"
            "        refine ⟨?_, ih hcls.2⟩\n"
            "        cases cl == [.neg (posOfNat 670), .neg (posOfNat 2), .neg (posOfNat 365)] with\n"
            "        | false => exact hcls.1\n"
            "        | true => simp only [↓reduceIte, evalClause_append, Bool.or_eq_true]; exact Or.inl hcls.1\n"
            "    exact haux dispFormula.stream hBaseStream\n"
            "  have hFilt : evalCnf dispBadVal (dispWeakenedStream.filter (fun cl => cl.any (fun l => litVar l == posOfNat 670))) = true := by decide\n"
            "  have hSatBad : evalCnf dispBadVal dispWeakenedStream = true := by\n"
            "    apply List.all_eq_true.mpr\n"
            "    intro cl hmem\n"
            "    by_cases hm : (cl.any (fun l => litVar l == posOfNat 670)) = true\n"
            "    · exact List.all_eq_true.mp hFilt cl (List.mem_filter.mpr ⟨hmem, hm⟩)\n"
            "    · have hmF : (cl.any (fun l => litVar l == posOfNat 670)) = false := Bool.eq_false_iff.mpr hm\n"
            "      have heqCl : evalClause dispBadVal cl = evalClause (PosTrie.get (evalDag dispDefs (packInputBits 1 1 1))) cl := by\n"
            "        unfold evalClause\n"
            "        clear hmem hm\n"
            "        induction cl with\n"
            "        | nil => rfl\n"
            "        | cons l lr ih =>\n"
            "          simp only [List.any_cons, Bool.or_eq_false_iff] at hmF\n"
            "          have h1 : evalLit dispBadVal l = evalLit (PosTrie.get (evalDag dispDefs (packInputBits 1 1 1))) l := by\n"
            "            cases l <;> simp only [litVar] at hmF <;> simp [dispBadVal, hmF.1]\n"
            "          simp only [List.any_cons, h1, ih hmF.2]\n"
            "      rw [heqCl]\n"
            "      exact List.all_eq_true.mp hBaseWeak cl hmem\n"
            "  have hEqWord := hall 1 1 1 dispBadVal hbBad hSatBad\n"
            "  have hMapEq : dispWordLits.map (evalLit dispBadVal) =\n"
            "      dispWordLits.map (evalLit (PosTrie.get (PosTrie.set (evalDag dispDefs (packInputBits 1 1 1)) (posOfNat 670) true))) := by\n"
            "    apply List.map_congr_left; intro l _\n"
            "    cases l with\n"
            "    | pos v =>\n"
            "      by_cases hv670 : v = posOfNat 670\n"
            "      · subst hv670; simp [dispBadVal, PosTrie.get_set_same]\n"
            "      · simp [dispBadVal, beq_eq_false_iff_ne.mpr hv670, PosTrie.get_set_ne _ _ _ _ (fun h => hv670 h.symm)]\n"
            "    | neg v =>\n"
            "      by_cases hv670 : v = posOfNat 670\n"
            "      · subst hv670; simp [dispBadVal, PosTrie.get_set_same]\n"
            "      · simp [dispBadVal, beq_eq_false_iff_ne.mpr hv670, PosTrie.get_set_ne _ _ _ _ (fun h => hv670 h.symm)]\n"
            "  have hwBad : evalWord64 (PosTrie.set (evalDag dispDefs (packInputBits 1 1 1)) (posOfNat 670) true) dispWordLits = (11 : BitVec 64) := by decide\n"
            "  have hwGood : evalWord64 (evalDag dispDefs (packInputBits 1 1 1)) dispWordLits = (9 : BitVec 64) := by decide\n"
            "  rw [evalWord64Val_congr hMapEq, evalWord64Val_trie, hwBad, hwGood] at hEqWord\n"
            "  revert hEqWord; decide\n\n"
            "-- 3. Fresh disposable restored/commuted graph universal 2^65 clause theorem:\n"
            "theorem disp_restored_universal (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :\n"
            "    dispRestoredFormula.stream ≠ dispFormula.stream ∧\n"
            "    (∃ (σ : Valuation),\n"
            "      ValuationBindsInputs savedInputLayout σ c p r ∧\n"
            "      evalCnf σ dispRestoredFormula.stream = true) ∧\n"
            "    (∀ (σ : Valuation),\n"
            "      ValuationBindsInputs savedInputLayout σ c p r →\n"
            "      evalCnf σ dispRestoredFormula.stream = true →\n"
            "      let dagVals := evalDag dispRestoredDefs (packInputBits c p r)\n"
            "      dispRestoredCondLits.map (evalLit σ) = dispRestoredCondLits.map (readLit dagVals) ∧\n"
            "      dispWordLits.map (evalLit σ) = dispWordLits.map (readLit dagVals) ∧\n"
            "      evalWord64Val σ dispWordLits = evalWord64 dagVals dispWordLits) := by\n"
            "  have hne : decide (dispRestoredFormula.stream ≠ dispFormula.stream) = true := by decide\n"
            "  have hv : validEagerGraphLayout savedInputLayout dispRestoredDefs dispWordLits dispRestoredCondLits [] = true := by decide\n"
            "  rcases eager_clauses_characterize_graph _ _ _ _ _ hv c p r with ⟨⟨hb, _, _, hE⟩, hU⟩\n"
            "  refine ⟨of_decide_eq_true hne, ⟨PosTrie.get (evalDag dispRestoredDefs (packInputBits c p r)), hb, ?_⟩, ?_⟩\n"
            "  · rw [(eager_formula_components_and_admission_split _ dispRestoredFormula []).1]; exact hE rfl\n"
            "  · intro σ hbσ hCnf\n"
            "    rw [(eager_formula_components_and_admission_split σ dispRestoredFormula []).1] at hCnf\n"
            "    simp only [Bool.and_eq_true] at hCnf\n"
            "    rcases hU σ hbσ hCnf.1.1 hCnf.1.2 with ⟨hcM, _, hwM, hwV, _, _, _, _⟩\n"
            "    exact ⟨hcM, hwM, hwV⟩\n\n"
            "end FreshClauseControls\n"
        )
        disp_file = work / "FreshClauseControls.lean"
        disp_file.write_text(fresh_disp_src)
        fresh_sha = sha256_file(disp_file)
        log_step("disposable fresh-identity module compile: FreshClauseControls.lean")
        rc_disp = run_measured(
            [str(lean_exe), "-j1", "-o", "FreshClauseControls.olean", "FreshClauseControls.lean"],
            cwd=work,
            env=lean_env,
        )
        require(
            rc_disp["exit"] == 0,
            f"failed compiling FreshClauseControls.lean:\n{rc_disp['stdout']}\n{rc_disp['stderr']}",
        )

        # Verify all 3 fresh disposable theorems via Inspect.lean (`#registered_theorem`)!
        queries = [
            (
                "FreshClauseControls.disp_excluded_refutes_universal_existence",
                "¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                "∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r ∧ "
                "evalCnf σ FreshClauseControls.dispExcludedStream = true)",
            ),
            (
                "FreshClauseControls.disp_weakened_refutes_observable_agreement",
                "¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) (σ : Valuation), "
                "ValuationBindsInputs savedInputLayout σ c p r → "
                "evalCnf σ FreshClauseControls.dispWeakenedStream = true → "
                "evalWord64Val σ FreshClauseControls.dispWordLits = "
                "evalWord64 (evalDag FreshClauseControls.dispDefs (packInputBits c p r)) "
                "FreshClauseControls.dispWordLits)",
            ),
            (
                "FreshClauseControls.disp_restored_universal",
                "∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), "
                "FreshClauseControls.dispRestoredFormula.stream ≠ FreshClauseControls.dispFormula.stream ∧ "
                "(∃ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r ∧ "
                "evalCnf σ FreshClauseControls.dispRestoredFormula.stream = true) ∧ "
                "(∀ (σ : Valuation), ValuationBindsInputs savedInputLayout σ c p r → "
                "evalCnf σ FreshClauseControls.dispRestoredFormula.stream = true → "
                "let dagVals := evalDag FreshClauseControls.dispRestoredDefs (packInputBits c p r); "
                "FreshClauseControls.dispRestoredCondLits.map (evalLit σ) = "
                "FreshClauseControls.dispRestoredCondLits.map (readLit dagVals) ∧ "
                "FreshClauseControls.dispWordLits.map (evalLit σ) = "
                "FreshClauseControls.dispWordLits.map (readLit dagVals) ∧ "
                "evalWord64Val σ FreshClauseControls.dispWordLits = "
                "evalWord64 dagVals FreshClauseControls.dispWordLits)",
            ),
        ]
        q_file = work / "QueryFreshClauseControls.lean"
        q_file.write_text(
            "import Inspect\nimport FreshClauseControls\n"
            "open CycleEncoding CycleGraphEquiv GateClauseEquiv FreshClauseControls\n"
            + "\n".join(f"#registered_theorem {qn} : ({qt})" for qn, qt in queries)
            + "\n"
        )
        rc_q = run_measured([str(lean_exe), "-j1", q_file.name], cwd=work, env=lean_env)
        require(rc_q["exit"] == 0, f"Inspect.lean query failed:\n{rc_q['stdout']}\n{rc_q['stderr']}")
        facts = [
            json.loads(ln.removeprefix("ITL_THEOREM "))
            for ln in (rc_q["stdout"] + rc_q["stderr"]).splitlines()
            if ln.startswith("ITL_THEOREM ")
        ]
        require(
            [f["name"] for f in facts] == [qn for qn, _ in queries]
            and all(f["statement"] == "matched" for f in facts),
            f"Inspect.lean facts mismatch: {facts}",
        )
        inspected: dict[str, Any] = {}
        for (qn, qt), fact in zip(queries, facts):
            deps = {ax: kernel.dependency(ax, policy) for ax in sorted(set(fact["axioms"]))}
            require(set(deps.values()) <= {"foundational"}, f"non-foundational axioms in {qn}: {deps}")
            inspected[qn] = {"type": qt, "statement": fact["statement"], "dependencies": deps}

        # Also run a full standalone `lean_kernel.check` recipe on the fresh disposable module!
        log_step("standalone fresh-identity lean_kernel.check recipe on FreshClauseControls")
        rec_root = work / "standalone-recipe"
        (rec_root / "src").mkdir(parents=True)
        for fn in ("CycleEncoding.lean", "CycleGraphPrelim.lean", "GateClauseCore.lean", "FreshClauseControls.lean"):
            shutil.copy2(work / fn, rec_root / "src" / fn)
        standalone_recipe = {
            "schema": "lean-kernel-recipe/v1",
            "tool": "tool:lean-4.36.0",
            "policy": "foundational-v1",
            "id": "q178-disposable-fresh-clause-controls/v1",
            "algorithm": ALGORITHM_ID,
            "property": "Disposable fresh-SHA-256 excluded-valuation, weakened-definition, and restored-graph clause checks",
            "parameters": {"freshModuleSha256": fresh_sha},
            "modules": [
                {
                    "name": "CycleEncoding",
                    "source": "src/CycleEncoding.lean",
                    "sha256": sha256_file(rec_root / "src/CycleEncoding.lean"),
                    "imports": [],
                    "open": ["CycleEncoding"],
                },
                {
                    "name": "CycleGraphPrelim",
                    "source": "src/CycleGraphPrelim.lean",
                    "sha256": sha256_file(rec_root / "src/CycleGraphPrelim.lean"),
                    "imports": ["CycleEncoding"],
                    "open": ["CycleEncoding", "CycleGraphEquiv"],
                },
                {
                    "name": "GateClauseCore",
                    "source": "src/GateClauseCore.lean",
                    "sha256": sha256_file(rec_root / "src/GateClauseCore.lean"),
                    "imports": ["CycleEncoding", "CycleGraphPrelim"],
                    "open": ["CycleEncoding", "CycleGraphEquiv", "GateClauseEquiv"],
                },
                {
                    "name": "FreshClauseControls",
                    "source": "src/FreshClauseControls.lean",
                    "sha256": fresh_sha,
                    "imports": ["CycleEncoding", "CycleGraphPrelim", "GateClauseCore"],
                    "open": [
                        "CycleEncoding",
                        "CycleGraphEquiv",
                        "GateClauseEquiv",
                        "FreshClauseControls",
                    ],
                },
            ],
            "declarations": [
                {"name": qn, "module": "FreshClauseControls", "type": qt} for qn, qt in queries
            ],
            "control": {
                "module": "GateClauseCore",
                "proposition": (
                    "GateClauseEquiv.evalCnf (fun _ => true) "
                    "(GateClauseEquiv.gateDefClauses CycleEncoding.PosIdx.xH "
                    "(CycleEncoding.GateOp.andGate (CycleEncoding.DagLit.pos CycleEncoding.PosIdx.xH) "
                    "(CycleEncoding.DagLit.neg CycleEncoding.PosIdx.xH))) = true"
                ),
            },
        }
        standalone_res = kernel.check(
            standalone_recipe, rec_root / "out", root=rec_root, installation=installation
        )
        require(
            standalone_res["run"] == "completed"
            and standalone_res["firstBlocker"] is None
            and all(d["status"] == "checked" for d in standalone_res["declarations"])
            and standalone_res["control"]["status"] == "false proposition rejected",
            f"standalone fresh-identity recipe failed: {standalone_res}",
        )

    return {
        "freshModule": "FreshClauseControls",
        "freshModuleSha256": fresh_sha,
        "compileWallSeconds": rc_disp["wallSeconds"],
        "inspectWallSeconds": rc_q["wallSeconds"],
        "inspectedTheorems": inspected,
        "standaloneFreshKernelRecipe": {
            "recipeId": standalone_recipe["id"],
            "modelId": standalone_res["modelId"],
            "registrationSha256": standalone_res["registrationSha256"],
            "passed": True,
            "checkedDeclarations": len(standalone_res["declarations"]),
            "controlStatus": standalone_res["control"]["status"],
        },
    }


# ---------------------------------------------------------------------------
# 5. Main Lean Kernel Runner & Trust Policy Negative Controls
# ---------------------------------------------------------------------------


def run_lean_kernel_and_trust_controls(
    recipe: dict[str, Any],
    *,
    dirty_upstream_controls: dict[str, Any],
    omitted_decl_control: dict[str, Any],
    measure_repeats: bool = False,
    measure_warm: bool = False,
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
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="lean-q178-check-") as td:
        rec_tmp = Path(td) / "recipe.json"
        rec_tmp.write_text(json.dumps(recipe))
        dest1 = Path(td) / "attempt1"
        sub_env = {**os.environ, "TMPDIR": str(scratch_base())}

        if measure_warm and not measure_repeats:
            log_step("phase 2 (measure-warm): precompiling warm .olean cache and timing QueryClauses.lean")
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
                (GRAPH_EQUIV_LEAN_PATH, "CycleGraphEquiv.lean"),
                (CLAUSE_EQUIV_LEAN_PATH, "GateClauseEquiv.lean"),
                (EXPECTED_CLAUSES_LEAN_PATH, "ExpectedQ117Clauses.lean"),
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
            exp_mod = next(m for m in recipe["modules"] if m["name"] == "ExpectedQ117Clauses")
            prefix = "import Inspect\nimport ExpectedQ117Clauses\n" + "".join(
                f"open {n}\n" for n in exp_mod.get("open", [])
            )
            query_src = (
                prefix
                + "\n".join(
                    f'#registered_theorem {r["name"]} : ({r["type"]})' for r in recipe["declarations"]
                )
                + "\n"
            )
            (warm_dir / "QueryClauses.lean").write_text(query_src)
            warm_inspect = run_measured(
                [str(lean_exe), "-j1", "QueryClauses.lean"], cwd=warm_dir, env=lean_env
            )
            require(
                warm_inspect["exit"] == 0,
                f"QueryClauses.lean failed:\n{warm_inspect['stdout']}\n{warm_inspect['stderr']}",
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

        log_step("phase 2: running main lean_kernel.check on gate-clauses.lean-recipe.json")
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
            "not all registered Q178 declarations checked",
        )
        require(
            model1["control"]["status"] == "false proposition rejected",
            f"unexpected negative control status: {model1['control']}",
        )
        log_step(f"phase 2 done in {cold_sub['wallSeconds']}s (peak {cold_sub['peakKiB']} KiB)")

        if measure_repeats:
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
                    "initialFullKernelCheckSeconds": None,
                    "initialFullKernelCheckPeakKiB": None,
                    "repeatFullKernelCheckSeconds": cold_sub["wallSeconds"],
                    "repeatFullKernelCheckPeakKiB": cold_sub["peakKiB"],
                    "warmPrecompiledInspectSeconds": None,
                    "warmPrecompiledInspectPeakKiB": None,
                },
            }

        # Trust Control A: Malformed negative-control import rejected as `"missing import"`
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
            "id": "q178-hole-control/v1",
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
            **hole_recipe,
            "id": "q178-native-control/v1",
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

        # Trust Control D: Stale Q140 `CycleGraphEquiv.lean` digest rejected as `"missing inputs"`
        stale_recipe = {
            **recipe,
            "modules": [
                {**m, "sha256": "0" * 64} if m["name"] == "CycleGraphEquiv" else m
                for m in recipe["modules"]
            ],
        }
        stale_model = kernel.check(stale_recipe, Path(td) / "stale-out", installation=installation)
        require(
            stale_model["run"] == "missing inputs"
            and "CycleGraphEquiv.lean" in (stale_model["firstBlocker"] or ""),
            f"stale digest control unexpected result: {stale_model}",
        )

        # Trust Control E: Missing theorem declaration flagged as `"missing statement"`
        missing_decl_recipe = {
            **hole_recipe,
            "id": "q178-missing-decl-control/v1",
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

        # Trust Control F: Uninstantiated conditional lemma (`False → ...`) rejected if registered against unconditional statement
        uninst_lean = hole_root / "hole/UninstControl.lean"
        uninst_lean.write_text(
            "namespace UninstControl\ntheorem uninst : False → (1 : Int) = 1 := fun h => False.elim h\nend UninstControl\n"
        )
        uninst_recipe = {
            **hole_recipe,
            "id": "q178-uninstantiated-lemma-control/v1",
            "modules": [
                {
                    "name": "UninstControl",
                    "source": "hole/UninstControl.lean",
                    "sha256": sha256_file(uninst_lean),
                    "imports": [],
                    "open": [],
                }
            ],
            "declarations": [{"name": "UninstControl.uninst", "module": "UninstControl", "type": "(1 : Int) = 1"}],
            "control": {"module": "UninstControl", "proposition": "(1 : Int) = 2"},
        }
        uninst_model = kernel.check(
            uninst_recipe, Path(td) / "uninst-out", root=hole_root, installation=installation
        )
        require(
            uninst_model["declarations"][0]["status"] == "mismatched statement"
            and uninst_model["firstBlocker"] == "UninstControl.uninst: mismatched statement",
            f"uninstantiated lemma control unexpected result: {uninst_model}",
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
            "staleQ140DigestRejected": {
                "run": stale_model["run"],
                "firstBlocker": stale_model["firstBlocker"],
            },
            "missingLeanDeclarationDetected": {
                "status": missing_decl_model["declarations"][0]["status"],
                "firstBlocker": missing_decl_model["firstBlocker"],
            },
            "uninstantiatedPremiseMismatchedStatementRejected": {
                "status": uninst_model["declarations"][0]["status"],
                "firstBlocker": uninst_model["firstBlocker"],
            },
            "omittedRecipeDeclarationRejected": omitted_decl_control,
            "dirtyUpstreamInputsRejected": dirty_upstream_controls,
        },
        "disposableFreshIdentityControls": None,
        "costs": {
            "initialFullKernelCheckSeconds": cold_sub["wallSeconds"],
            "initialFullKernelCheckPeakKiB": cold_sub["peakKiB"],
            "repeatFullKernelCheckSeconds": None,
            "repeatFullKernelCheckPeakKiB": None,
            "warmPrecompiledInspectSeconds": None,
            "warmPrecompiledInspectPeakKiB": None,
        },
    }


def verify_stored_results_identity(
    stored: dict[str, Any], *, model_id: str, registration_sha256: str
) -> None:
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
    if lean_results.get("negativeControls"):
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
    return {"status": "mismatched modelId and registrationSha256 updates rejected"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--generate", action="store_true", help="Generate gate-clauses.lean-recipe.json and results.json")
    ap.add_argument("--verify", action="store_true", help="Verify pins, Q117 CNF digest, ROBDD + controls, and Lean recipe")
    ap.add_argument(
        "--disposable-fresh-identities",
        action="store_true",
        help="Run fresh-SHA-256 disposable Lean module & standalone recipe checks outside the checkout",
    )
    ap.add_argument(
        "--check-disposable-cnf",
        type=Path,
        default=None,
        help="Check a custom disposable DIMACS CNF file against the saved 803-slot gate graph over all 2^65 inputs",
    )
    ap.add_argument("--measure-repeats", action="store_true", help="Measure repeat full-kernel lean_kernel.check")
    ap.add_argument("--measure-warm", action="store_true", help="Measure warm precompiled .olean inspection")
    ap.add_argument("--update-results", action="store_true", help="Merge measured timings/disposable checks into results.json")
    args = ap.parse_args()

    pins_report = verify_all_input_pins()
    parsed_bridge = parse_exported_bridge(BRIDGE_LEAN_PATH)

    if args.check_disposable_cnf is not None:
        raw_cnf_bytes = args.check_disposable_cnf.read_bytes()
        expected_q117_bytes = serialize_dimacs_stream(
            reconstruct_eager_formula_from_dag(parsed_bridge["offset0"]["gates"])["stream"]
        ).encode("utf-8")
        custom_clauses = parse_dimacs_stream(raw_cnf_bytes.decode("utf-8"))
        analysis = analyze_clause_stream_robdd(
            custom_clauses,
            parsed_bridge["offset0"]["gates"],
            parsed_bridge["offset0"]["wordLits"],
            parsed_bridge["offset0"]["condLits"],
            raw_bytes=raw_cnf_bytes,
            expected_raw_bytes=expected_q117_bytes,
        )
        print(json.dumps(analysis, indent=2))
        sys.exit(0 if analysis.get("semanticEquivalenceHolds") else 1)

    if not args.generate and not args.verify and not args.disposable_fresh_identities:
        args.verify = True

    dirty_upstream_controls = check_dirty_upstream_inputs_rejected()
    q117_reconciliation = verify_q117_correspondence(parsed_bridge)
    clause_controls = run_clause_and_attribution_controls(parsed_bridge)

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
        t0 = time.monotonic()
        disp_controls = run_disposable_fresh_identity_controls(parsed_bridge, installation=(lean_exe, tool_info))
        disp_wall = round(time.monotonic() - t0, 4)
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
                    "freshModuleSha256": disp_controls["freshModuleSha256"],
                    "inspectedTheoremCount": len(disp_controls["inspectedTheorems"]),
                    "standaloneRecipePassed": disp_controls["standaloneFreshKernelRecipe"]["passed"],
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

    lean_results = run_lean_kernel_and_trust_controls(
        recipe,
        dirty_upstream_controls=dirty_upstream_controls,
        omitted_decl_control=omitted_decl_control,
        measure_repeats=args.measure_repeats,
        measure_warm=args.measure_warm,
    )
    mismatched_ctrl = check_mismatched_results_update_rejected(lean_results)
    if lean_results.get("negativeControls") is not None:
        lean_results["negativeControls"]["mismatchedResultsUpdateRejected"] = mismatched_ctrl

    summary = {
        "schema": "q178-gate-clauses-equiv-results/v1",
        "handoff": "Q178 · java/gate-clauses · Edition 1",
        "pinnedInputs": pins_report,
        "q117Reconciliation": q117_reconciliation,
        "clauseRobddAndControls": clause_controls,
        "lean": lean_results,
    }

    if args.update_results and RESULTS_PATH.is_file():
        stored = json.loads(RESULTS_PATH.read_text())
        merged = merge_updated_results(stored, lean_results)
        RESULTS_PATH.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n")
    elif args.generate:
        RESULTS_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(
        json.dumps(
            {
                "status": "ok",
                "mode": "generate" if args.generate else "verify",
                "allPinnedInputsMatched": pins_report["allPinnedInputsUnchangedAndMatched"],
                "q114AndQ117GraphsIdentical1To1": q117_reconciliation["q114AndQ117GraphsIdentical1To1"],
                "reconstructedClauseCount": q117_reconciliation["reconstructedEagerFormula"][
                    "totalEagerClauseCount"
                ],
                "emittedCnfSha256": q117_reconciliation["reconstructedEagerFormula"]["emittedCnfSha256"],
                "robddClauseSemanticEquivalence": clause_controls["savedEagerStreamBaseline"][
                    "semanticEquivalenceHolds"
                ],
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
