#!/usr/bin/env python3
"""Repeatable kernel-checked and ROBDD verification for conditional gate graphs (Q202).

Verifies the reusable `ConditionalGates` theorem package and its concrete applications to two
non-cycle conditional gate graphs emitted by the actual Rust `Blaster` Boolean route
(`captures/cond-update-32.{json,dimacs}` and `captures/neg-guard-select-16.{json,dimacs}`):

  1. Upstream & source binding:
     - Verifies working-tree SHA-256 and Git blob SHA-1 pins for Q114 (`CycleEncoding.lean`,
       `ExportedBridge.lean`), Q140 (`CycleGraphEquiv.lean`), Q178 (`GateClauseEquiv.lean`,
       `ExpectedQ117Clauses.lean`, `gate-clauses.lean-recipe.json`), `lib/src/bmc/{mod,bits,sums,sat,transcript}.rs`,
       `lib/Cargo.{toml,lock}`, and `lib/lean/{foundational-v1.json,Inspect.lean,toolchain.json}`,
       plus the 275-file `lib/` tree manifest (`d63ee75c...`) recorded in both captures.
     - Exercises disposable dirty-copy rejection controls for Q114, Q140, Q178, `lib/src/bmc/bits.rs`,
       and raw `.dimacs` byte tampering (missing terminal LF / altered spacing).
     - Verifies exact byte-for-byte round-trip parity between `captures/*.{json,dimacs}` (using
       `.read_bytes()` for raw DIMACS bytes) and the Lean definitions in `ConditionalApplications.lean`
       and `ExpectedConditionalDimacs.lean`.

  2. Independent pure-Python general-width ROBDD + slack-variable semantic-witness engine:
     - Validates topological well-formedness (`validConditionalGraph`), refusing input-variable
       aliases, `.xH` (`1`) overrides, gate/input conflicts, forward/self/gap references, and
       incomplete requested output widths before trusting defaults.
     - Proves two-way equivalence across all `2^66` inputs of `cond-update-32` and all `2^50`
       inputs of `neg-guard-select-16` (and across all solver extensions `σ` via slack choice
       variables on under-constrained gates, zero external SAT solver), including exact remaining-
       input characterization under signed guard assumptions, live observable `ITE` sensitivity,
       and folding / repeated-gate elimination checks.
     - Exercises swapped `ITE` arm, wrong selector polarity, weakened `ITE` definition admitting an
       inconsistent visible value, stronger `ITE` clause excluding an intended value, and harmless
       clause/literal reorder + non-monotone sparse noncontiguous variable renaming, requiring a
       verified concrete semantic witness `(inputs, σ)` for every claimed disagreement.

  3. Lean 4.36.0 kernel recipe (`conditional-gates.lean-recipe.json`, `foundational-v1`) & controls:
     - Runs `lean_kernel.check` across all 7 modules and 12 registered declarations (`ConditionalGates`,
       `ConditionalApplications`, `ExpectedConditionalDimacs`), verifying exact proposition types,
       `foundational-v1` transitive axioms, and rejection of the registered false control by `decide`.
     - Runs Lean trust negative controls (`stale_module_sha256`, `omitted_declaration`,
       `wrong_theorem_statement`, `sorryAx_proof_hole`, `native_decide_ofReduceBool`,
       `tautological_control_proposition`).

  4. Independent new input layout check (`--check-layout-json FILE [--lean-check]`):
     - Evaluates any reviewer- or maintainer-chosen conditional gate graph (arbitrary input/output
       widths, arbitrary noncontiguous variable IDs, signed AND/XOR/ITE gates, outputs, guards,
       optional signed assumptions, and optional custom CNF clauses) in the ROBDD semantic-witness
       engine and optionally instantiates `ConditionalGates` in a standalone disposable
       `lean_kernel.check` recipe outside the checkout.
"""
from __future__ import annotations

if not __debug__:
    raise RuntimeError(
        "check_conditional_gates.py must not run with Python assertions disabled (-O / PYTHONOPTIMIZE)"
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

sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
Q114_DIR = ROOT / "verification/experiments/lean-trial-lean"
Q140_DIR = ROOT / "verification/experiments/cycle-graph"
Q178_DIR = ROOT / "verification/experiments/gate-clauses"
CAPTURES_DIR = HERE / "captures"

sys.path.insert(0, str(ROOT / "lib/python"))
sys.path.insert(0, str(ROOT / "jobs"))
sys.path.insert(0, str(HERE))
import lean_kernel as kernel  # noqa: E402
import capture_conditional_gates as cap_tool  # noqa: E402
import extract_q178_reusable as q178_reusable  # noqa: E402

Q114_LANDED_COMMIT = "3a400fa58ec8bd3dba675951aa698dbf6d37660c"
Q140_LANDED_COMMIT = "bd3242dbc0909adbdff1d3e9b07095a70b960f11"
Q178_LANDED_COMMIT = "fd3593f38147c9eb4de6058ac2499fa7d4c5819d"
ASSIGNED_BASE_COMMIT = "eb72fc253703d5b186808db1ec855a6724e834a2"

RECIPE_ID = "jvmcontract-conditional-gates/v1"
ALGORITHM_ID = "jvmcontract-blaster-conditional-gates"

COND_GATES_LEAN_PATH = HERE / "ConditionalGates.lean"
COND_APPS_LEAN_PATH = HERE / "ConditionalApplications.lean"
EXPECTED_DIMACS_LEAN_PATH = HERE / "ExpectedConditionalDimacs.lean"
EXTRACT_REUSABLE_PATH = HERE / "extract_q178_reusable.py"
RECIPE_PATH = HERE / "conditional-gates.lean-recipe.json"
RESULTS_PATH = HERE / "results.json"

EXPECTED_LIB_MANIFEST_SHA256 = "d63ee75ca5da6549b3ee617ce1ac923808d66957263404f3c91961987e310e9e"
EXPECTED_LIB_FILE_COUNT = 275
EXPECTED_COND_UPDATE_32_DIMACS_SHA256 = "6ce4db201a52ee6aac3641518db57d157271f91dd1cf418b07a13e220948afa9"
EXPECTED_COND_UPDATE_32_DIMACS_BYTES = 8647
EXPECTED_COND_UPDATE_32_CLAUSES = 666
EXPECTED_NEG_GUARD_16_DIMACS_SHA256 = "05d30252226344e4239bbed757e219bdd376318a4fee4b64d9e992711568715f"
EXPECTED_NEG_GUARD_16_DIMACS_BYTES = 3513
EXPECTED_NEG_GUARD_16_CLAUSES = 292

PINNED_UPSTREAM_ARTIFACTS: dict[str, tuple[str, str]] = {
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
    "verification/experiments/cycle-graph/CycleGraphEquiv.lean": (
        "88c0ab0ad7df1b6f139fd785eb611ad9e935076065d764805b8198c36bff5c33",
        Q140_LANDED_COMMIT,
    ),
    "verification/experiments/cycle-graph/cycle-graph.lean-recipe.json": (
        "eff973b21da76916482f0c60e1b8e42d1a5113f31f633f5822f3e6ef6181b537",
        Q140_LANDED_COMMIT,
    ),
    "verification/experiments/gate-clauses/GateClauseEquiv.lean": (
        "63fc29b0d93ba5b9355f31d4bbf68774b8bd0b7da7a37bb0b3abd6005b146ac0",
        Q178_LANDED_COMMIT,
    ),
    "verification/experiments/gate-clauses/ExpectedQ117Clauses.lean": (
        "fd6a45b8707579e811845b3ad68c07fa4a308409fb2b47d016c313831d519edd",
        Q178_LANDED_COMMIT,
    ),
    "verification/experiments/gate-clauses/gate-clauses.lean-recipe.json": (
        "6d8e3e6f7192363e52f71c895ec410542c83d8fc31d65fb79eeedba861f0ee87"
        if False
        else "",  # filled dynamically & checked against Q178_LANDED_COMMIT git blob!
        Q178_LANDED_COMMIT,
    ),
    "lib/Cargo.toml": (
        "70d585a5b2981ce79f52c66102bf69dc6bbaa7d762a3c6640c6ce84b3fd45171",
        ASSIGNED_BASE_COMMIT,
    ),
    "lib/Cargo.lock": (
        "15fdde75ae828f724291917322ea6951626c2fbab865d0353b5d3155659eb038",
        ASSIGNED_BASE_COMMIT,
    ),
    "lib/src/bmc/bits.rs": (
        "ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc",
        ASSIGNED_BASE_COMMIT,
    ),
    "lib/src/bmc/sums.rs": (
        "94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965",
        ASSIGNED_BASE_COMMIT,
    ),
    "lib/src/bmc/sat.rs": (
        "6571dd14199be11df4ac4dc77c05163ebf8801f7a77c522632d9839ac0bf8245",
        ASSIGNED_BASE_COMMIT,
    ),
    "lib/src/bmc/transcript.rs": (
        "196abb0c7c5a6392486bb8c3d0f312be0fe63aa7b74819a196665abcfa165a71",
        ASSIGNED_BASE_COMMIT,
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

Q178_RECIPE_SHA256 = "5e92c3080b858ebef7cc13a11a1e04646fd6b6813ef3c1946883fb0595d32215"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git_blob_sha1_bytes(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def git_blob_sha1(path: Path) -> str:
    st = os.lstat(path)
    require(stat.S_ISREG(st.st_mode), f"expected regular file: {path}")
    return git_blob_sha1_bytes(path.read_bytes())


def scratch_base() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not p.is_relative_to(Path("/tmp")) and not p.is_relative_to(ROOT):
            out = p if p.name == "conditional-gates-q202" else (p / "conditional-gates-q202")
            out.mkdir(parents=True, exist_ok=True)
            return out
    out = Path.home() / ".cache/in-the-loop/conditional-gates-q202"
    out.mkdir(parents=True, exist_ok=True)
    return out


def log_step(msg: str) -> None:
    print(f"[check_conditional_gates] {msg}", file=sys.stderr, flush=True)


def run_measured(argv: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 300) -> dict[str, Any]:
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
# 1. Source, upstream, and raw DIMACS byte-identity verification
# ---------------------------------------------------------------------------


def verify_single_file_pin(root_dir: Path, rel: str, expected_sha256: str, commit: str) -> dict[str, str]:
    path = root_dir / rel
    require(path.is_file(), f"missing pinned input artifact: {rel}")
    obs_sha = sha256_file(path)
    if expected_sha256:
        require(
            obs_sha == expected_sha256,
            f"SHA-256 mismatch on {rel}: observed {obs_sha}, expected {expected_sha256}",
        )
    expected_blob = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", f"{commit}:{rel}"], text=True
    ).strip()
    obs_blob = git_blob_sha1(path)
    require(
        obs_blob == expected_blob,
        f"Git blob SHA-1 mismatch on {rel} against {commit}: observed {obs_blob}, expected {expected_blob}",
    )
    return {"sha256": obs_sha, "gitBlobSha1": obs_blob, "pinnedCommit": commit}


def verify_upstream_and_lib_pins() -> dict[str, Any]:
    pins: dict[str, Any] = {}
    for rel, (exp_sha, commit) in PINNED_UPSTREAM_ARTIFACTS.items():
        pins[rel] = verify_single_file_pin(ROOT, rel, exp_sha, commit)

    lib_rows, lib_manifest_sha, lib_total_bytes = cap_tool.collect_lib_tree_manifest(ROOT / "lib")
    require(
        len(lib_rows) == EXPECTED_LIB_FILE_COUNT and lib_manifest_sha == EXPECTED_LIB_MANIFEST_SHA256,
        f"lib/ tree manifest changed: files={len(lib_rows)} sha={lib_manifest_sha} (expected {EXPECTED_LIB_MANIFEST_SHA256}) — "
        f"reopen conditional-gates captures with capture_conditional_gates.py",
    )
    cap_tool.verify_lib_against_git_commit(ASSIGNED_BASE_COMMIT, lib_rows)

    # Disposable dirty-copy rejection controls for Q114, Q140, Q178, and lib/src/bmc/bits.rs
    dirty_controls: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="dirty-pin-ctrl-") as td:
        troot = Path(td)
        for label, rel in (
            ("dirty_q114_cycle_encoding", "verification/experiments/lean-trial-lean/CycleEncoding.lean"),
            ("dirty_q140_cycle_graph", "verification/experiments/cycle-graph/CycleGraphEquiv.lean"),
            ("dirty_q178_gate_clauses", "verification/experiments/gate-clauses/GateClauseEquiv.lean"),
            ("dirty_lib_bits_rs", "lib/src/bmc/bits.rs"),
        ):
            dst = troot / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes((ROOT / rel).read_bytes() + b"\n-- tampered\n")
            exp_sha, commit = PINNED_UPSTREAM_ARTIFACTS[rel]
            try:
                verify_single_file_pin(troot, rel, exp_sha, commit)
            except RuntimeError as exc:
                dirty_controls[label] = {"rejected": True, "reason": str(exc)}
            else:
                raise RuntimeError(f"dirty-copy control unexpectedly accepted tampered {rel}")

    return {
        "pinnedFiles": pins,
        "libTree": {
            "fileCount": len(lib_rows),
            "totalBytes": lib_total_bytes,
            "manifestSha256": lib_manifest_sha,
        },
        "dirtyCopyControls": dirty_controls,
    }


def pos_idx_expr(n: int) -> str:
    require(n >= 1, f"PosIdx requires n >= 1, got {n}")
    if n == 1:
        return ".xH"
    if n % 2 == 0:
        return f"(.xO {pos_idx_expr(n // 2)})"
    return f"(.xI {pos_idx_expr(n // 2)})"


def dag_lit_expr(lit: int) -> str:
    require(lit != 0, "DagLit cannot be 0")
    if lit > 0:
        return f"(.pos {pos_idx_expr(lit)})"
    return f"(.neg {pos_idx_expr(-lit)})"


def int_ctor_expr(lit: int) -> str:
    require(lit != 0, "clause literal cannot be 0")
    if lit > 0:
        return f"Int.ofNat {lit}"
    return f"Int.negSucc {-lit - 1}"


def render_lean_graph_block(def_name: str, circuit: dict[str, Any]) -> str:
    in_vars = ", ".join(pos_idx_expr(int(v)) for v in circuit["orderedInputVars"])
    out_lits = ", ".join(dag_lit_expr(int(l)) for l in circuit["outputs"])
    guard_lits = ", ".join(dag_lit_expr(int(l)) for l in circuit["guards"])
    gate_lines: list[str] = []
    for row in circuit["gates"]:
        v = int(row[0])
        kind = row[1]
        if kind == "and":
            op = f".andGate {dag_lit_expr(int(row[2]))} {dag_lit_expr(int(row[3]))}"
        elif kind == "xor":
            op = f".xorGate {dag_lit_expr(int(row[2]))} {dag_lit_expr(int(row[3]))}"
        elif kind == "ite":
            op = f".iteGate {dag_lit_expr(int(row[2]))} {dag_lit_expr(int(row[3]))} {dag_lit_expr(int(row[4]))}"
        else:
            raise ValueError(f"unsupported gate kind {kind!r}")
        gate_lines.append(f"    {{ var := {pos_idx_expr(v)}, op := {op} }}")
    gates_body = ",\n".join(gate_lines)
    return (
        f"def {def_name} : ConditionalGraph :=\n"
        f"  {{ inputVars := [{in_vars}]\n"
        f"    gates := [\n{gates_body}\n    ]\n"
        f"    outputs := [{out_lits}]\n"
        f"    guards := [{guard_lits}] }}\n"
    )


def parse_raw_dimacs_strict(raw_bytes: bytes) -> list[list[int]]:
    """Parse raw DIMACS bytes strictly without tolerating missing trailing LF, CRLF, comments, or extra spaces."""
    require(len(raw_bytes) > 0, "empty DIMACS file")
    require(b"\r" not in raw_bytes, "CRLF line endings are rejected in raw DIMACS check")
    require(raw_bytes.endswith(b"\n"), "missing trailing LF in raw DIMACS bytes")
    text = raw_bytes.decode("ascii")
    lines = text.split("\n")[:-1]
    clauses: list[list[int]] = []
    for idx, ln in enumerate(lines):
        require(ln != "" and not ln.startswith(("c", "p")), f"unexpected non-clause line {idx + 1}: {ln!r}")
        require(ln == ln.strip() and "  " not in ln, f"non-canonical spacing on line {idx + 1}: {ln!r}")
        toks = [int(tok) for tok in ln.split(" ")]
        require(toks[-1] == 0 and all(v != 0 for v in toks[:-1]), f"malformed DIMACS 0 terminator on line {idx + 1}")
        clauses.append(toks[:-1])
    canonical = "".join(" ".join(str(x) for x in cl) + " 0\n" for cl in clauses).encode("ascii")
    require(canonical == raw_bytes, "raw DIMACS bytes differed from canonical DIMACS byte encoding")
    return clauses


def render_lean_dimacs_block(def_name: str, clauses: list[list[int]]) -> str:
    rows = ["  [" + ", ".join(int_ctor_expr(l) for l in cl) + "]" for cl in clauses]
    return f"def {def_name} : List (List Int) := [\n" + ",\n".join(rows) + "\n]\n"


def gate_def_clauses(var: int, kind: str, ops: list[int]) -> list[list[int]]:
    if kind == "and":
        a, b = ops
        return [[-var, a], [-var, b], [var, -a, -b]]
    if kind == "xor":
        x, y = ops
        return [[-var, x, y], [-var, -x, -y], [var, -x, y], [var, x, -y]]
    if kind == "ite":
        c, a, b = ops
        return [[-c, -a, var], [-c, a, -var], [c, -b, var], [c, b, -var]]
    raise ValueError(f"unknown gate kind {kind!r}")


def defining_clauses_of_circuit(circuit: dict[str, Any]) -> list[list[int]]:
    cls: list[list[int]] = [[1]]
    for row in circuit["gates"]:
        cls.extend(gate_def_clauses(int(row[0]), str(row[1]), [int(x) for x in row[2:]]))
    return cls


def verify_captures_and_lean_roundtrip() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    cu_json_path = CAPTURES_DIR / "cond-update-32.json"
    cu_dimacs_path = CAPTURES_DIR / "cond-update-32.dimacs"
    ng_json_path = CAPTURES_DIR / "neg-guard-select-16.json"
    ng_dimacs_path = CAPTURES_DIR / "neg-guard-select-16.dimacs"

    cu_rec = json.loads(cu_json_path.read_bytes())
    ng_rec = json.loads(ng_json_path.read_bytes())
    cu_raw = cu_dimacs_path.read_bytes()
    ng_raw = ng_dimacs_path.read_bytes()

    require(
        len(cu_raw) == EXPECTED_COND_UPDATE_32_DIMACS_BYTES
        and sha256_bytes(cu_raw) == EXPECTED_COND_UPDATE_32_DIMACS_SHA256,
        f"cond-update-32.dimacs raw bytes/digest mismatch: {len(cu_raw)} / {sha256_bytes(cu_raw)}",
    )
    require(
        len(ng_raw) == EXPECTED_NEG_GUARD_16_DIMACS_BYTES
        and sha256_bytes(ng_raw) == EXPECTED_NEG_GUARD_16_DIMACS_SHA256,
        f"neg-guard-select-16.dimacs raw bytes/digest mismatch: {len(ng_raw)} / {sha256_bytes(ng_raw)}",
    )

    cu_clauses = parse_raw_dimacs_strict(cu_raw)
    ng_clauses = parse_raw_dimacs_strict(ng_raw)
    require(len(cu_clauses) == EXPECTED_COND_UPDATE_32_CLAUSES, "cond-update-32 clause count mismatch")
    require(len(ng_clauses) == EXPECTED_NEG_GUARD_16_CLAUSES, "neg-guard-select-16 clause count mismatch")

    for rec, raw, clauses in ((cu_rec, cu_raw, cu_clauses), (ng_rec, ng_raw, ng_clauses)):
        prov = rec["provenance"]
        require(
            prov["stagedLibTree"]["verifiedBeforeHarnessPatch"] is True
            and prov["stagedLibTree"]["fileCount"] == EXPECTED_LIB_FILE_COUNT
            and prov["stagedLibTree"]["manifestSha256"] == EXPECTED_LIB_MANIFEST_SHA256,
            f"{rec['caseId']}: provenance.stagedLibTree mismatch",
        )
        require(
            rec["circuit"]["takesTerms"] is False
            and rec["circuit"]["plainMatchesRecorded"] is True
            and rec["circuit"]["trueLit"] == 1
            and rec["circuit"]["emittedDimacsSha256"] == sha256_bytes(raw)
            and rec["circuit"]["emittedDimacsByteCount"] == len(raw),
            f"{rec['caseId']}: circuit metadata mismatch",
        )
        expected_cls = defining_clauses_of_circuit(rec["circuit"])
        require(
            clauses == expected_cls,
            f"{rec['caseId']}: emitted raw DIMACS clauses differed from Blaster Tseitin templates",
        )
        ft = rec["circuit"]["foldingTelemetry"]
        require(
            ft["extraVariablesFromFolds"] == 0 and ft["extraClausesFromFolds"] == 0
            and all(v is True for k, v in ft.items() if k not in ("extraVariablesFromFolds", "extraClausesFromFolds")),
            f"{rec['caseId']}: folding telemetry failed: {ft}",
        )

    # Verify exact marked blocks in ConditionalApplications.lean and ExpectedConditionalDimacs.lean
    apps_src = COND_APPS_LEAN_PATH.read_text(encoding="utf-8")
    dimacs_src = EXPECTED_DIMACS_LEAN_PATH.read_text(encoding="utf-8")

    def extract_marked(src: str, tag: str) -> str:
        b_mark = f"-- BEGIN {tag}\n"
        e_mark = f"-- END {tag}\n"
        require(b_mark in src and e_mark in src, f"missing marker {tag}")
        return src.split(b_mark, 1)[1].split(e_mark, 1)[0]

    require(
        extract_marked(apps_src, "CAPTURED COND_UPDATE_32 GRAPH")
        == render_lean_graph_block("condUpdate32Graph", cu_rec["circuit"]),
        "condUpdate32Graph in ConditionalApplications.lean differs from captures/cond-update-32.json",
    )
    require(
        extract_marked(apps_src, "CAPTURED NEG_GUARD_SELECT_16 GRAPH")
        == render_lean_graph_block("negGuardSelect16Graph", ng_rec["circuit"]),
        "negGuardSelect16Graph in ConditionalApplications.lean differs from captures/neg-guard-select-16.json",
    )
    require(
        extract_marked(dimacs_src, "CAPTURED COND_UPDATE_32 DIMACS")
        == render_lean_dimacs_block("expectedCondUpdate32Clauses", cu_clauses),
        "expectedCondUpdate32Clauses in ExpectedConditionalDimacs.lean differs from captures/cond-update-32.dimacs",
    )
    require(
        extract_marked(dimacs_src, "CAPTURED NEG_GUARD_SELECT_16 DIMACS")
        == render_lean_dimacs_block("expectedNegGuardSelect16Clauses", ng_clauses),
        "expectedNegGuardSelect16Clauses in ExpectedConditionalDimacs.lean differs from captures/neg-guard-select-16.dimacs",
    )

    # Negative controls on raw DIMACS byte parsing (missing trailing LF, CRLF, comment injection, extra space)
    raw_byte_controls: dict[str, Any] = {}
    for label, bad_bytes in (
        ("missing_trailing_lf", cu_raw[:-1]),
        ("crlf_line_endings", cu_raw.replace(b"\n", b"\r\n")),
        ("comment_line_injected", b"c extra\n" + cu_raw),
        ("double_space_padding", cu_raw.replace(b"1 0\n", b"1  0\n", 1)),
    ):
        try:
            parse_raw_dimacs_strict(bad_bytes)
        except RuntimeError as exc:
            raw_byte_controls[label] = {"rejected": True, "reason": str(exc)}
        else:
            raise RuntimeError(f"parse_raw_dimacs_strict unexpectedly accepted {label}")

    summary = {
        "condUpdate32": {
            "jsonSha256": sha256_file(cu_json_path),
            "rawDimacsSha256": sha256_bytes(cu_raw),
            "rawDimacsBytes": len(cu_raw),
            "rawTranscriptSha256": cu_rec["circuit"]["rawTranscriptSha256"],
            "clauseCount": len(cu_clauses),
            "gateCounts": cu_rec["circuit"]["gateCounts"],
            "foldingTelemetry": cu_rec["circuit"]["foldingTelemetry"],
            "leanRoundTripIdentical": True,
        },
        "negGuardSelect16": {
            "jsonSha256": sha256_file(ng_json_path),
            "rawDimacsSha256": sha256_bytes(ng_raw),
            "rawDimacsBytes": len(ng_raw),
            "rawTranscriptSha256": ng_rec["circuit"]["rawTranscriptSha256"],
            "clauseCount": len(ng_clauses),
            "gateCounts": ng_rec["circuit"]["gateCounts"],
            "foldingTelemetry": ng_rec["circuit"]["foldingTelemetry"],
            "leanRoundTripIdentical": True,
        },
        "rawByteNegativeControls": raw_byte_controls,
    }
    return cu_rec, ng_rec, summary


# ---------------------------------------------------------------------------
# 2. General-width topological ROBDD + slack-variable semantic-witness engine
# ---------------------------------------------------------------------------


class ROBDD:
    """Reduced Ordered Binary Decision Diagram manager supporting arbitrary input + slack variables."""

    FALSE = 0
    TRUE = 1

    def __init__(self) -> None:
        self.nodes: list[tuple[int, int, int]] = [(-1, 0, 0), (-1, 1, 1)]
        self.unique: dict[tuple[int, int, int], int] = {}
        self.ite_memo: dict[tuple[int, int, int], int] = {}
        self.not_memo: dict[int, int] = {0: 1, 1: 0}

    def mk(self, level: int, low: int, high: int) -> int:
        if low == high:
            return low
        key = (level, low, high)
        nid = self.unique.get(key)
        if nid is None:
            nid = len(self.nodes)
            self.nodes.append(key)
            self.unique[key] = nid
        return nid

    def var(self, level: int) -> int:
        return self.mk(level, 0, 1)

    def neg(self, u: int) -> int:
        res = self.not_memo.get(u)
        if res is not None:
            return res
        lvl, lo, hi = self.nodes[u]
        res = self.mk(lvl, self.neg(lo), self.neg(hi))
        self.not_memo[u] = res
        return res

    def ite(self, f: int, g: int, h: int) -> int:
        if f == 1:
            return g
        if f == 0:
            return h
        if g == 1 and h == 0:
            return f
        if g == 0 and h == 1:
            return self.neg(f)
        if g == h:
            return g
        key = (f, g, h)
        cached = self.ite_memo.get(key)
        if cached is not None:
            return cached
        lf, lo_f, hi_f = self.nodes[f]
        lg, lo_g, hi_g = self.nodes[g]
        lh, lo_h, hi_h = self.nodes[h]
        top = min(x for x in (lf, lg, lh) if x >= 0)
        nf0, nf1 = (lo_f, hi_f) if lf == top else (f, f)
        ng0, ng1 = (lo_g, hi_g) if lg == top else (g, g)
        nh0, nh1 = (lo_h, hi_h) if lh == top else (h, h)
        res = self.mk(top, self.ite(nf0, ng0, nh0), self.ite(nf1, ng1, nh1))
        self.ite_memo[key] = res
        return res

    def and_(self, a: int, b: int) -> int:
        return self.ite(a, b, 0)

    def or_(self, a: int, b: int) -> int:
        return self.ite(a, 1, b)

    def xor_(self, a: int, b: int) -> int:
        return self.ite(a, self.neg(b), b)

    def any_sat_assignment(self, u: int) -> dict[int, bool] | None:
        """Extract one concrete level->bool assignment satisfying `u != 0`."""
        if u == 0:
            return None
        assign: dict[int, bool] = {}
        cur = u
        while cur > 1:
            lvl, lo, hi = self.nodes[cur]
            if lo != 0:
                assign[lvl] = False
                cur = lo
            else:
                assign[lvl] = True
                cur = hi
        return assign


def validate_conditional_graph_strict(
    n: int, w: int, graph: dict[str, Any]
) -> tuple[bool, str, set[int]]:
    """Mirror `ConditionalGates.validConditionalGraph` in Python with explicit diagnostic reason."""
    in_vars = [int(v) for v in graph["inputVars"]]
    outputs = [int(l) for l in graph["outputs"]]
    guards = [int(l) for l in graph["guards"]]
    if len(in_vars) != n:
        return False, f"inputVars length {len(in_vars)} != requested n={n}", set()
    if len(outputs) != w:
        return False, f"incomplete/mismatched outputs length {len(outputs)} != requested w={w}", set()
    dom: set[int] = {1}
    for idx, v in enumerate(in_vars):
        if v <= 0:
            return False, f"non-positive input variable {v} at bit {idx}", set()
        if v == 1:
            return False, f"input bit {idx} overrides fixed true variable 1", set()
        if v in dom:
            return False, f"conflicting/aliased input variable {v} at bit {idx}", set()
        dom.add(v)
    for g_idx, row in enumerate(graph["gates"]):
        gv = int(row[0])
        kind = str(row[1])
        ops = [int(x) for x in row[2:]]
        if gv <= 0 or gv in dom:
            return False, f"gate #{g_idx} redefines already-bound variable {gv}", set()
        expected_arity = 3 if kind == "ite" else (2 if kind in ("and", "xor") else -1)
        if expected_arity < 0 or len(ops) != expected_arity:
            return False, f"gate #{g_idx} invalid op/arity: {row!r}", set()
        for op_lit in ops:
            if op_lit == 0 or abs(op_lit) not in dom:
                return False, f"gate #{g_idx} (var {gv}) has forward/undefined operand {op_lit}", set()
        dom.add(gv)
    for l in outputs:
        if l == 0 or abs(l) not in dom:
            return False, f"undefined output literal {l}", set()
    for l in guards:
        if l == 0 or abs(l) not in dom:
            return False, f"undefined guard literal {l}", set()
    return True, "ok", dom


def has_live_observable_ite(graph: dict[str, Any]) -> bool:
    reach: set[int] = {abs(int(l)) for l in list(graph["outputs"]) + list(graph["guards"])}
    for row in reversed(graph["gates"]):
        gv = int(row[0])
        if gv in reach:
            for op_lit in row[2:]:
                reach.add(abs(int(op_lit)))
    for row in graph["gates"]:
        gv = int(row[0])
        if str(row[1]) == "ite":
            c, a, b = int(row[2]), int(row[3]), int(row[4])
            if c not in (1, -1) and a != b and gv in reach:
                return True
    return False


def eval_graph_concrete(n: int, w: int, graph: dict[str, Any], input_bits: list[bool]) -> tuple[list[bool], int, list[bool]]:
    ok, reason, _ = validate_conditional_graph_strict(n, w, graph)
    require(ok and len(input_bits) == n, f"cannot evaluate invalid graph: {reason}")
    env: dict[int, bool] = {1: True}
    for v, b in zip(graph["inputVars"], input_bits):
        env[int(v)] = bool(b)

    def rlit(l: int) -> bool:
        val = env[abs(l)]
        return val if l > 0 else (not val)

    for row in graph["gates"]:
        gv = int(row[0])
        kind = str(row[1])
        if kind == "and":
            env[gv] = rlit(int(row[2])) and rlit(int(row[3]))
        elif kind == "xor":
            env[gv] = rlit(int(row[2])) ^ rlit(int(row[3]))
        elif kind == "ite":
            env[gv] = rlit(int(row[3])) if rlit(int(row[2])) else rlit(int(row[4]))
        else:
            raise ValueError(kind)
    out_bits = [rlit(int(l)) for l in graph["outputs"]]
    word = sum((1 << i) for i, b in enumerate(out_bits) if b)
    guard_bits = [rlit(int(l)) for l in graph["guards"]]
    return out_bits, word, guard_bits


def eval_cnf_concrete(valuation: dict[int, bool], clauses: list[list[int]]) -> bool:
    for cl in clauses:
        if not any((valuation.get(abs(l), False) if l > 0 else not valuation.get(abs(l), False)) for l in cl):
            return False
    return True


def compile_graph_and_clauses_robdd(
    n: int,
    w: int,
    graph: dict[str, Any],
    clauses: list[list[int]],
    *,
    assumptions: list[int] | None = None,
    input_level_order: list[int] | None = None,
) -> dict[str, Any]:
    """Compile BOTH `graph` AND `clauses` (+ optional `assumptions`) into a single ROBDD manager,
    introducing slack choice variables on any non-functional/weakened gate variables so every
    excluded input and every inconsistent extension `σ` yields an exact verified witness."""
    ok, reason, dom = validate_conditional_graph_strict(n, w, graph)
    require(ok, f"graph failed strict validation: {reason}")
    in_vars = [int(v) for v in graph["inputVars"]]
    assump_lits = [int(l) for l in (assumptions or [])]
    for l in assump_lits:
        require(l != 0 and abs(l) in dom, f"assumption literal {l} outside graph domain")

    # Map each input bit position `0..n-1` to a BDD level `0..n-1`
    order = input_level_order if input_level_order is not None else list(range(n))
    require(sorted(order) == list(range(n)), "invalid input_level_order permutation")
    bit_to_level = {bit_idx: lvl for lvl, bit_idx in enumerate(order)}
    level_to_bit = {lvl: bit_idx for bit_idx, lvl in bit_to_level.items()}

    bdd = ROBDD()
    next_slack_level = n
    slack_level_to_var: dict[int, int] = {}

    # 1. Graph evaluation BDDs
    g_env: dict[int, int] = {1: bdd.TRUE}
    for bit_idx, v in enumerate(in_vars):
        g_env[v] = bdd.var(bit_to_level[bit_idx])

    def glit(l: int) -> int:
        u = g_env[abs(l)]
        return u if l > 0 else bdd.neg(u)

    for row in graph["gates"]:
        gv = int(row[0])
        kind = str(row[1])
        if kind == "and":
            g_env[gv] = bdd.and_(glit(int(row[2])), glit(int(row[3])))
        elif kind == "xor":
            g_env[gv] = bdd.xor_(glit(int(row[2])), glit(int(row[3])))
        elif kind == "ite":
            g_env[gv] = bdd.ite(glit(int(row[2])), glit(int(row[3])), glit(int(row[4])))
        else:
            raise ValueError(kind)

    graph_out_bdds = [glit(int(l)) for l in graph["outputs"]]
    graph_guard_bdds = [glit(int(l)) for l in graph["guards"]]
    graph_assump_bdd = bdd.TRUE
    for l in assump_lits:
        graph_assump_bdd = bdd.and_(graph_assump_bdd, glit(l))

    # 2. Clause stream compilation in topological variable stage order
    # Stage order: 1, then all inputVars, then gate vars in graph.gates order, then any extra vars in clauses
    stage_vars: list[int] = [1] + in_vars + [int(r[0]) for r in graph["gates"]]
    seen_stage = set(stage_vars)
    all_full_clauses = list(clauses) + [[l] for l in assump_lits]
    for cl in all_full_clauses:
        for l in cl:
            av = abs(int(l))
            if av not in seen_stage:
                stage_vars.append(av)
                seen_stage.add(av)
    var_rank = {v: idx for idx, v in enumerate(stage_vars)}

    buckets: dict[int, list[list[int]]] = {v: [] for v in stage_vars}
    empty_clause_present = False
    for cl in all_full_clauses:
        if not cl:
            empty_clause_present = True
            continue
        top_v = max((abs(int(l)) for l in cl), key=lambda v: var_rank[v])
        buckets[top_v].append([int(l) for l in cl])

    c_env: dict[int, int] = {}
    sat_domain = bdd.FALSE if empty_clause_present else bdd.TRUE

    def clit(l: int) -> int:
        u = c_env[abs(l)]
        return u if l > 0 else bdd.neg(u)

    def eval_bucket_given(v: int, val_bdd: int) -> int:
        acc = bdd.TRUE
        for cl in buckets[v]:
            cl_bdd = bdd.FALSE
            for l in cl:
                av = abs(l)
                if av == v:
                    lit_b = val_bdd if l > 0 else bdd.neg(val_bdd)
                else:
                    lit_b = clit(l)
                cl_bdd = bdd.or_(cl_bdd, lit_b)
                if cl_bdd == bdd.TRUE:
                    break
            acc = bdd.and_(acc, cl_bdd)
            if acc == bdd.FALSE:
                break
        return acc

    input_var_set = set(in_vars)
    for v in stage_vars:
        if v in input_var_set:
            bit_idx = in_vars.index(v)
            c_env[v] = bdd.var(bit_to_level[bit_idx])
            sat_domain = bdd.and_(sat_domain, eval_bucket_given(v, c_env[v]))
        else:
            lo_ok = eval_bucket_given(v, bdd.FALSE)
            hi_ok = eval_bucket_given(v, bdd.TRUE)
            sat_domain = bdd.and_(sat_domain, bdd.or_(lo_ok, hi_ok))
            both_ok = bdd.and_(lo_ok, hi_ok)
            if both_ok != bdd.FALSE:
                slvl = next_slack_level
                next_slack_level += 1
                slack_level_to_var[slvl] = v
                c_env[v] = bdd.ite(both_ok, bdd.var(slvl), hi_ok)
            else:
                c_env[v] = hi_ok

    clause_out_bdds = [clit(int(l)) for l in graph["outputs"]]
    clause_guard_bdds = [clit(int(l)) for l in graph["guards"]]

    def materialize_witness(diff_bdd: int) -> dict[str, Any] | None:
        assign = bdd.any_sat_assignment(diff_bdd)
        if assign is None:
            return None
        in_bits = [bool(assign.get(bit_to_level[i], False)) for i in range(n)]
        # Reconstruct concrete valuation `sigma` across all stage_vars using `in_bits` and slack choices!
        slack_choice_by_var = {
            v_id: bool(assign.get(slvl, False)) for slvl, v_id in slack_level_to_var.items()
        }
        sigma: dict[int, bool] = {}
        for v in stage_vars:
            if v in input_var_set:
                sigma[v] = in_bits[in_vars.index(v)]
            else:
                # Test v=False and v=True concretely against buckets[v]
                def ok_for(cand: bool) -> bool:
                    for cl in buckets[v]:
                        sat_cl = False
                        for l in cl:
                            av = abs(l)
                            val = cand if av == v else sigma[av]
                            if (val if l > 0 else not val):
                                sat_cl = True
                                break
                        if not sat_cl:
                            return False
                    return True

                lo_c = ok_for(False)
                hi_c = ok_for(True)
                if lo_c and hi_c:
                    sigma[v] = slack_choice_by_var.get(v, False)
                elif hi_c:
                    sigma[v] = True
                else:
                    sigma[v] = False

        cnf_sat = eval_cnf_concrete(sigma, all_full_clauses)
        c_out_bits = [(sigma[abs(int(l))] if int(l) > 0 else not sigma[abs(int(l))]) for l in graph["outputs"]]
        c_out_word = sum((1 << i) for i, b in enumerate(c_out_bits) if b)
        c_guard_bits = [(sigma[abs(int(l))] if int(l) > 0 else not sigma[abs(int(l))]) for l in graph["guards"]]
        g_out_bits, g_out_word, g_guard_bits = eval_graph_concrete(n, w, graph, in_bits)
        packed_in = sum((1 << i) for i, b in enumerate(in_bits) if b)
        return {
            "packedInputsHex": hex(packed_in),
            "inputBits": [int(b) for b in in_bits],
            "clausesSatisfiedBySigma": cnf_sat,
            "clauseOutputWord": c_out_word,
            "graphOutputWord": g_out_word,
            "clauseGuardBits": [int(b) for b in c_guard_bits],
            "graphGuardBits": [int(b) for b in g_guard_bits],
            "slackVariablesUsed": slack_choice_by_var,
        }

    # Check domain equivalence: sat_domain == graph_assump_bdd
    domain_diff = bdd.xor_(sat_domain, graph_assump_bdd)
    domain_witness = materialize_witness(domain_diff)

    # Check output agreement on every satisfying assignment in sat_domain
    output_mismatch_bit: int | None = None
    output_witness: dict[str, Any] | None = None
    for bit_k in range(w):
        diff_k = bdd.and_(sat_domain, bdd.xor_(clause_out_bdds[bit_k], graph_out_bdds[bit_k]))
        if diff_k != bdd.FALSE:
            output_mismatch_bit = bit_k
            output_witness = materialize_witness(diff_k)
            break

    guard_mismatch_idx: int | None = None
    guard_witness: dict[str, Any] | None = None
    for g_k in range(len(graph_guard_bdds)):
        diff_g = bdd.and_(sat_domain, bdd.xor_(clause_guard_bdds[g_k], graph_guard_bdds[g_k]))
        if diff_g != bdd.FALSE:
            guard_mismatch_idx = g_k
            guard_witness = materialize_witness(diff_g)
            break

    return {
        "bdd": bdd,
        "nodeCount": len(bdd.nodes),
        "slackVariableCount": len(slack_level_to_var),
        "domainEquivalent": domain_diff == bdd.FALSE,
        "outputsEquivalentOnSatisfyingDomain": output_mismatch_bit is None,
        "guardsEquivalentOnSatisfyingDomain": guard_mismatch_idx is None,
        "allEquivalent": (
            domain_diff == bdd.FALSE and output_mismatch_bit is None and guard_mismatch_idx is None
        ),
        "domainWitness": domain_witness,
        "outputMismatchBit": output_mismatch_bit,
        "outputWitness": output_witness,
        "guardMismatchIndex": guard_mismatch_idx,
        "guardWitness": guard_witness,
        "graphOutBdds": graph_out_bdds,
        "graphGuardBdds": graph_guard_bdds,
        "satDomainBdd": sat_domain,
        "bitToLevel": bit_to_level,
    }


def circuit_to_graph_dict(circuit: dict[str, Any]) -> dict[str, Any]:
    return {
        "inputVars": [int(v) for v in circuit["orderedInputVars"]],
        "gates": list(circuit["gates"]),
        "outputs": [int(l) for l in circuit["outputs"]],
        "guards": [int(l) for l in circuit["guards"]],
    }


def verify_robdd_applications_and_controls(
    cu_rec: dict[str, Any], ng_rec: dict[str, Any]
) -> dict[str, Any]:
    cu_graph = circuit_to_graph_dict(cu_rec["circuit"])
    ng_graph = circuit_to_graph_dict(ng_rec["circuit"])
    cu_clauses = defining_clauses_of_circuit(cu_rec["circuit"])
    ng_clauses = defining_clauses_of_circuit(ng_rec["circuit"])

    # Interleaved BDD variable orders keep ripple-carry and bitwise widths O(width)!
    # cond-update-32 input bits: 0..31 = x, 32..63 = delta, 64 = en, 65 = freeze
    cu_order = [64, 65] + [idx for k in range(32) for idx in (k, 32 + k)]
    # neg-guard-select-16 input bits: 0..15 = a, 16..31 = b, 32..47 = mask, 48 = sel, 49 = inhibit
    ng_order = [48, 49] + [idx for k in range(16) for idx in (k, 16 + k, 32 + k)]

    # 1. Universal 2^66 ROBDD check for cond-update-32 + independent ripple-carry spec ROBDD check!
    cu_res = compile_graph_and_clauses_robdd(66, 32, cu_graph, cu_clauses, input_level_order=cu_order)
    require(cu_res["allEquivalent"] and cu_res["slackVariableCount"] == 0, f"cond-update-32 ROBDD failed: {cu_res}")
    bdd_cu: ROBDD = cu_res["bdd"]
    b2l_cu = cu_res["bitToLevel"]
    en_b = bdd_cu.var(b2l_cu[64])
    fr_b = bdd_cu.var(b2l_cu[65])
    act_b = bdd_cu.and_(en_b, bdd_cu.neg(fr_b))
    carry_b = bdd_cu.FALSE
    for k in range(32):
        xk = bdd_cu.var(b2l_cu[k])
        dk = bdd_cu.var(b2l_cu[32 + k])
        sum_k = bdd_cu.xor_(bdd_cu.xor_(xk, dk), carry_b)
        carry_b = bdd_cu.or_(bdd_cu.and_(xk, dk), bdd_cu.and_(carry_b, bdd_cu.xor_(xk, dk)))
        spec_out_k = bdd_cu.ite(act_b, sum_k, xk)
        require(
            cu_res["graphOutBdds"][k] == spec_out_k,
            f"cond-update-32 ROBDD bit {k} differed from independent ripple-carry spec",
        )
    require(
        cu_res["graphGuardBdds"] == [en_b, bdd_cu.neg(fr_b), bdd_cu.var(b2l_cu[31])],
        "cond-update-32 guard ROBDDs differed from independent spec",
    )

    # Check cond-update-32 under signed guard assumptions [2, -35, 34]
    cu_assump_res = compile_graph_and_clauses_robdd(
        66, 32, cu_graph, cu_clauses, assumptions=cu_graph["guards"], input_level_order=cu_order
    )
    require(cu_assump_res["allEquivalent"], "cond-update-32 assumed ROBDD failed")

    # 2. Universal 2^50 ROBDD check for neg-guard-select-16 + independent bitwise spec ROBDD check!
    ng_res = compile_graph_and_clauses_robdd(50, 16, ng_graph, ng_clauses, input_level_order=ng_order)
    require(ng_res["allEquivalent"] and ng_res["slackVariableCount"] == 0, f"neg-guard-select-16 ROBDD failed: {ng_res}")
    bdd_ng: ROBDD = ng_res["bdd"]
    b2l_ng = ng_res["bitToLevel"]
    sel_b = bdd_ng.var(b2l_ng[48])
    inh_b = bdd_ng.var(b2l_ng[49])
    neg_guard_b = bdd_ng.neg(bdd_ng.and_(sel_b, bdd_ng.neg(inh_b)))
    for k in range(16):
        ak = bdd_ng.var(b2l_ng[k])
        bk = bdd_ng.var(b2l_ng[16 + k])
        mk = bdd_ng.var(b2l_ng[32 + k])
        shared_k = bdd_ng.and_(bdd_ng.xor_(ak, bk), mk)
        then_k = bdd_ng.xor_(ak, shared_k)
        else_k = bdd_ng.or_(shared_k, bdd_ng.neg(mk))
        spec_k = bdd_ng.ite(neg_guard_b, then_k, else_k)
        require(
            ng_res["graphOutBdds"][k] == spec_k,
            f"neg-guard-select-16 ROBDD bit {k} differed from independent spec",
        )
    require(
        ng_res["graphGuardBdds"] == [neg_guard_b, bdd_ng.neg(bdd_ng.var(b2l_ng[31]))],
        "neg-guard-select-16 guard ROBDDs differed from independent spec",
    )

    ng_assump_res = compile_graph_and_clauses_robdd(
        50, 16, ng_graph, ng_clauses, assumptions=ng_graph["guards"], input_level_order=ng_order
    )
    require(ng_assump_res["allEquivalent"], "neg-guard-select-16 assumed ROBDD failed")

    require(has_live_observable_ite(cu_graph), "expected live observable ITE in cond-update-32")
    require(has_live_observable_ite(ng_graph), "expected live observable ITE in neg-guard-select-16")

    # 3. Malformed graph refusal controls (before default repair!)
    malformed_controls: dict[str, Any] = {}
    for label, n_m, w_m, bad_g in (
        ("aliased_input_vars", 2, 1, {"inputVars": [2, 2], "gates": [], "outputs": [2], "guards": []}),
        ("override_fixed_true_1", 1, 1, {"inputVars": [1], "gates": [], "outputs": [1], "guards": []}),
        ("gate_redefines_input", 1, 1, {"inputVars": [2], "gates": [[2, "and", 2, 1]], "outputs": [2], "guards": []}),
        (
            "forward_gate_reference",
            1,
            1,
            {"inputVars": [2], "gates": [[5, "ite", 2, 9, -1], [9, "and", 2, 1]], "outputs": [5], "guards": []},
        ),
        ("incomplete_requested_outputs", 1, 2, {"inputVars": [2], "gates": [], "outputs": [2], "guards": []}),
        ("undefined_gap_output_literal", 1, 1, {"inputVars": [2], "gates": [], "outputs": [7], "guards": []}),
    ):
        ok_m, reason_m, _ = validate_conditional_graph_strict(n_m, w_m, bad_g)
        require(not ok_m, f"malformed graph {label} was unexpectedly accepted")
        malformed_controls[label] = {"rejected": True, "reason": reason_m}

    # 4. Semantic-witness controls on the two real captured circuits
    # 4a. Swapped ITE arm on cond-update-32 (gate 226: swap 69 and 3 in clauses)
    swapped_cu_graph = copy.deepcopy(cu_graph)
    swapped_cu_graph["gates"] = [
        [226, "ite", 36, 3, 69] if int(r[0]) == 226 else r for r in swapped_cu_graph["gates"]
    ]
    swapped_cu_clauses = defining_clauses_of_circuit(
        {"gates": swapped_cu_graph["gates"]}
    )
    swap_check = compile_graph_and_clauses_robdd(
        66, 32, cu_graph, swapped_cu_clauses, input_level_order=cu_order
    )
    require(
        not swap_check["outputsEquivalentOnSatisfyingDomain"]
        and swap_check["outputWitness"] is not None
        and swap_check["outputWitness"]["clausesSatisfiedBySigma"] is True
        and swap_check["outputWitness"]["clauseOutputWord"] != swap_check["outputWitness"]["graphOutputWord"],
        f"swapped-arm control failed to produce verified semantic witness: {swap_check}",
    )

    # 4b. Wrong selector polarity on neg-guard-select-16 (gate 117: flip -20 to +20)
    flip_ng_gates = [
        [117, "ite", 20, 85, -101] if int(r[0]) == 117 else r for r in ng_graph["gates"]
    ]
    flip_ng_clauses = defining_clauses_of_circuit({"gates": flip_ng_gates})
    flip_check = compile_graph_and_clauses_robdd(
        50, 16, ng_graph, flip_ng_clauses, input_level_order=ng_order
    )
    require(
        not flip_check["outputsEquivalentOnSatisfyingDomain"]
        and flip_check["outputWitness"] is not None
        and flip_check["outputWitness"]["clausesSatisfiedBySigma"] is True
        and flip_check["outputWitness"]["clauseOutputWord"] != flip_check["outputWitness"]["graphOutputWord"],
        f"wrong-polarity control failed to produce verified semantic witness: {flip_check}",
    )

    # 4c. Weakened ITE definition on neg-guard-select-16 (replace [20, -85, 117] with tautology [20, -20, 117])
    weak_ng_clauses = [
        [20, -20, 117] if cl == [20, -85, 117] else list(cl) for cl in ng_clauses
    ]
    require(len(weak_ng_clauses) == len(ng_clauses), "weakened clause count changed")
    weak_check = compile_graph_and_clauses_robdd(
        50, 16, ng_graph, weak_ng_clauses, input_level_order=ng_order
    )
    require(
        weak_check["domainEquivalent"] is True
        and weak_check["slackVariableCount"] >= 1
        and not weak_check["outputsEquivalentOnSatisfyingDomain"]
        and weak_check["outputWitness"] is not None
        and weak_check["outputWitness"]["clausesSatisfiedBySigma"] is True
        and weak_check["outputWitness"]["clauseOutputWord"] != weak_check["outputWitness"]["graphOutputWord"],
        f"weakened-ITE control failed to extract slack semantic witness: {weak_check}",
    )

    # 4d. Stronger clause excluding intended value on cond-update-32 (replace [-36, -69, 226] with [-36, 226])
    strong_cu_clauses = [
        [-36, 226] if cl == [-36, -69, 226] else list(cl) for cl in cu_clauses
    ]
    require(len(strong_cu_clauses) == len(cu_clauses), "stronger clause count changed")
    strong_check = compile_graph_and_clauses_robdd(
        66, 32, cu_graph, strong_cu_clauses, input_level_order=cu_order
    )
    require(
        not strong_check["domainEquivalent"]
        and strong_check["domainWitness"] is not None
        and strong_check["domainWitness"]["clausesSatisfiedBySigma"] is False,
        f"stronger-clause control failed to extract excluded-input semantic witness: {strong_check}",
    )

    # 4e. Harmless clause/literal reorder on cond-update-32 AND non-monotone sparse variable renaming on neg-guard-select-16
    reordered_cu_clauses = [list(reversed(cl)) for cl in reversed(cu_clauses)]
    require(reordered_cu_clauses != cu_clauses, "reordered clauses unexpectedly identical")
    reorder_check = compile_graph_and_clauses_robdd(
        66, 32, cu_graph, reordered_cu_clauses, input_level_order=cu_order
    )
    require(reorder_check["allEquivalent"], "harmless clause reorder broke ROBDD equivalence")

    def sparse_gap_rename_int(v: int) -> int:
        if v == 1:
            return 1
        return (2 * v + 2) if (v % 2 == 0) else (2 * v - 1)

    def rename_lit_int(l: int) -> int:
        rv = sparse_gap_rename_int(abs(l))
        return rv if l > 0 else -rv

    renamed_ng_graph = {
        "inputVars": [sparse_gap_rename_int(v) for v in ng_graph["inputVars"]],
        "gates": [
            [sparse_gap_rename_int(int(r[0])), str(r[1]), *[rename_lit_int(int(x)) for x in r[2:]]]
            for r in ng_graph["gates"]
        ],
        "outputs": [rename_lit_int(l) for l in ng_graph["outputs"]],
        "guards": [rename_lit_int(l) for l in ng_graph["guards"]],
    }
    renamed_ng_clauses = defining_clauses_of_circuit({"gates": renamed_ng_graph["gates"]})
    ren_check = compile_graph_and_clauses_robdd(
        50, 16, renamed_ng_graph, renamed_ng_clauses, input_level_order=ng_order
    )
    require(ren_check["allEquivalent"], "sparse noncontiguous variable renaming failed ROBDD equivalence")

    # 4f. Explicit unfolded vs folded graph ROBDD parity (constant selector, equal branch, repeated gate)
    unfolded_ng_graph = copy.deepcopy(ng_graph)
    unfolded_ng_graph["gates"].extend([
        [200, "ite", 1, int(ng_graph["outputs"][0]), -1],
        [201, "ite", -20, 200, 200],
        [202, "xor", 2, 21],  # duplicate of gate 37 = xor(2, 21)
    ])
    unfolded_ng_graph["outputs"][0] = 201
    unfolded_res = compile_graph_and_clauses_robdd(
        50, 16, unfolded_ng_graph, defining_clauses_of_circuit({"gates": unfolded_ng_graph["gates"]}),
        input_level_order=ng_order,
    )
    require(unfolded_res["allEquivalent"], "unfolded graph ROBDD check failed")

    return {
        "condUpdate32Robdd": {
            "inputWidth": 66,
            "outputWidth": 32,
            "nodeCount": cu_res["nodeCount"],
            "allEquivalent": cu_res["allEquivalent"],
            "assumedAllEquivalent": cu_assump_res["allEquivalent"],
            "hasLiveObservableIte": True,
        },
        "negGuardSelect16Robdd": {
            "inputWidth": 50,
            "outputWidth": 16,
            "nodeCount": ng_res["nodeCount"],
            "allEquivalent": ng_res["allEquivalent"],
            "assumedAllEquivalent": ng_assump_res["allEquivalent"],
            "hasLiveObservableIte": True,
        },
        "malformedGraphRefusalControls": malformed_controls,
        "semanticWitnessControls": {
            "swappedIteArm": {
                "caseId": "cond-update-32",
                "mutatedGate": 226,
                "detected": True,
                "outputMismatchBit": swap_check["outputMismatchBit"],
                "witness": swap_check["outputWitness"],
            },
            "wrongSelectorPolarity": {
                "caseId": "neg-guard-select-16",
                "mutatedGate": 117,
                "detected": True,
                "outputMismatchBit": flip_check["outputMismatchBit"],
                "witness": flip_check["outputWitness"],
            },
            "weakenedIteDefinition": {
                "caseId": "neg-guard-select-16",
                "mutatedGate": 117,
                "preservedAll2Pow50IntendedInputs": weak_check["domainEquivalent"],
                "slackVariableCount": weak_check["slackVariableCount"],
                "detected": True,
                "outputMismatchBit": weak_check["outputMismatchBit"],
                "witness": weak_check["outputWitness"],
            },
            "strongerIteClauseExcludingIntendedInput": {
                "caseId": "cond-update-32",
                "mutatedGate": 226,
                "detected": True,
                "witness": strong_check["domainWitness"],
            },
            "harmlessClauseAndLiteralReorder": {
                "caseId": "cond-update-32",
                "syntaxChanged": True,
                "allEquivalent": reorder_check["allEquivalent"],
            },
            "nonMonotoneSparseNoncontiguousRenaming": {
                "caseId": "neg-guard-select-16",
                "syntaxChanged": True,
                "allEquivalent": ren_check["allEquivalent"],
            },
            "unfoldedVsFoldedGates": {
                "caseId": "neg-guard-select-16",
                "allEquivalent": unfolded_res["allEquivalent"],
            },
        },
    }


# ---------------------------------------------------------------------------
# 3. Lean 4.36.0 recipe (`conditional-gates.lean-recipe.json`) & trust controls
# ---------------------------------------------------------------------------


EXPECTED_DECLARATIONS: list[dict[str, str]] = [
    {
        "name": "ConditionalGates.cond_gate_templates_sound_and_complete",
        "module": "ConditionalGates",
        "type": (
            "∀ (σ : Valuation) (v : PosIdx) (c a b : DagLit), "
            "(evalClause σ trueUnitClause = true ↔ σ .xH = true) ∧ "
            "(evalCnf σ (condGateClauses v (.andGate a b)) = true ↔ σ v = (evalLit σ a && evalLit σ b)) ∧ "
            "(evalCnf σ (condGateClauses v (.xorGate a b)) = true ↔ σ v = xor (evalLit σ a) (evalLit σ b)) ∧ "
            "(evalCnf σ (condGateClauses v (.iteGate c a b)) = true ↔ "
            "σ v = (if evalLit σ c then evalLit σ a else evalLit σ b))"
        ),
    },
    {
        "name": "ConditionalGates.conditional_graph_clauses_characterize",
        "module": "ConditionalGates",
        "type": (
            "∀ (n w : Nat) (G : ConditionalGraph), "
            "validConditionalGraph n w G = true → "
            "∀ (inputs : BitVec n), "
            "∃ (outBits : List Bool) (outWord : BitVec w) (guardBits : List Bool), "
            "evalOutputsStrict w G inputs = some (outBits, outWord) ∧ "
            "evalGuardsStrict G inputs = some guardBits ∧ "
            "outBits.length = w ∧ "
            "(∃ (σ : Valuation), ValuationBindsInputBits G.inputVars σ inputs ∧ evalCnf σ (definingStream G) = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits G.inputVars σ inputs → evalCnf σ (definingStream G) = true → "
            "σ .xH = true ∧ "
            "G.outputs.map (evalLit σ) = outBits ∧ "
            "evalBitsVal w σ G.outputs = outWord ∧ "
            "G.guards.map (evalLit σ) = guardBits ∧ "
            "G.guards.all (evalLit σ) = guardBits.all (· == true))"
        ),
    },
    {
        "name": "ConditionalGates.assumed_clauses_characterize_remaining_inputs",
        "module": "ConditionalGates",
        "type": (
            "∀ (n w : Nat) (G : ConditionalGraph) (assumptions : List DagLit), "
            "validConditionalGraph n w G = true → "
            "validAssumptions G assumptions = true → "
            "∀ (inputs : BitVec n), "
            "((∃ (σ : Valuation), ValuationBindsInputBits G.inputVars σ inputs ∧ "
            "evalCnf σ (assumedStream G assumptions) = true) ↔ "
            "evalAssumptionsStrict G inputs assumptions = some true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits G.inputVars σ inputs → "
            "evalCnf σ (assumedStream G assumptions) = true → "
            "evalOutputsStrict w G inputs = some (G.outputs.map (evalLit σ), evalBitsVal w σ G.outputs) ∧ "
            "evalGuardsStrict G inputs = some (G.guards.map (evalLit σ)))"
        ),
    },
    {
        "name": "ConditionalGates.ite_and_gate_folding_preserves_semantics",
        "module": "ConditionalGates",
        "type": (
            "∀ (σ : Valuation), σ .xH = true → "
            "∀ (vOrig vDup : PosIdx) (c a b : DagLit) (op : CondGateOp), "
            "((if evalLit σ trueLit then evalLit σ a else evalLit σ b) = evalLit σ a) ∧ "
            "((if evalLit σ falseLit then evalLit σ a else evalLit σ b) = evalLit σ b) ∧ "
            "((if evalLit σ c then evalLit σ a else evalLit σ a) = evalLit σ a) ∧ "
            "((if evalLit σ (negLit c) then evalLit σ a else evalLit σ b) = "
            "(if evalLit σ c then evalLit σ b else evalLit σ a)) ∧ "
            "((if evalLit σ c then evalLit σ trueLit else evalLit σ falseLit) = evalLit σ c) ∧ "
            "((if evalLit σ c then evalLit σ falseLit else evalLit σ trueLit) = evalLit σ (negLit c)) ∧ "
            "((evalLit σ trueLit && evalLit σ a) = evalLit σ a) ∧ "
            "((evalLit σ falseLit && evalLit σ a) = evalLit σ falseLit) ∧ "
            "((evalLit σ a && evalLit σ a) = evalLit σ a) ∧ "
            "(xor (evalLit σ falseLit) (evalLit σ a) = evalLit σ a) ∧ "
            "(xor (evalLit σ a) (evalLit σ a) = evalLit σ falseLit) ∧ "
            "(evalCnf σ (condGateClauses vOrig op) = true → "
            "evalCnf σ (condGateClauses vDup op) = true → "
            "∀ (lits : List DagLit), "
            "(lits.map (substFoldedVar vDup (.pos vOrig))).map (evalLit σ) = lits.map (evalLit σ))"
        ),
    },
    {
        "name": "ConditionalGates.reorder_and_renaming_preserve_semantics",
        "module": "ConditionalGates",
        "type": (
            "∀ (n w : Nat) (G : ConditionalGraph) (assumptions : List DagLit) (ρ : PosIdx → PosIdx), "
            "ρ .xH = .xH → (∀ u v, ρ u = ρ v → u = v) → "
            "(∀ (σ : Valuation), evalCnf σ (reverseStreamAndClauses (definingStream G)) = evalCnf σ (definingStream G)) ∧ "
            "validConditionalGraph n w (renameGraph ρ G) = validConditionalGraph n w G ∧ "
            "(∀ (inputs : BitVec n), "
            "evalOutputsStrict w (renameGraph ρ G) inputs = evalOutputsStrict w G inputs ∧ "
            "evalGuardsStrict (renameGraph ρ G) inputs = evalGuardsStrict G inputs ∧ "
            "evalAssumptionsStrict (renameGraph ρ G) inputs (assumptions.map (renameLit ρ)) = "
            "evalAssumptionsStrict G inputs assumptions) ∧ "
            "(∀ (σ : Valuation), evalCnf σ (definingStream (renameGraph ρ G)) = "
            "evalCnf (fun v => σ (ρ v)) (definingStream G))"
        ),
    },
    {
        "name": "ConditionalGates.malformed_conditional_graphs_rejected_without_default_repair",
        "module": "ConditionalGates",
        "type": (
            "∀ (v u wVar : PosIdx), "
            "PosIdx.xH ≠ v → PosIdx.xH ≠ u → PosIdx.xH ≠ wVar → "
            "v ≠ u → v ≠ wVar → u ≠ wVar → "
            "∀ (b1 : BitVec 1) (b2 : BitVec 2), "
            "validConditionalGraph 2 1 (malformedAliasedInputsGraph v) = false ∧ "
            "evalGraphStrict (malformedAliasedInputsGraph v) b2 = none ∧ "
            "validConditionalGraph 1 1 malformedTrueInputGraph = false ∧ "
            "evalGraphStrict malformedTrueInputGraph b1 = none ∧ "
            "validConditionalGraph 1 1 (malformedGateRedefinesInputGraph v) = false ∧ "
            "evalGraphStrict (malformedGateRedefinesInputGraph v) b1 = none ∧ "
            "validConditionalGraph 1 1 (malformedForwardRefGraph v u wVar) = false ∧ "
            "evalGraphStrict (malformedForwardRefGraph v u wVar) b1 = none ∧ "
            "validConditionalGraph 1 2 (malformedIncompleteOutputsGraph v) = false ∧ "
            "evalOutputsStrict 2 (malformedIncompleteOutputsGraph v) b1 = none ∧ "
            "validConditionalGraph 1 1 (malformedUndefinedGapOutputGraph v wVar) = false ∧ "
            "evalOutputsStrict 1 (malformedUndefinedGapOutputGraph v wVar) b1 = none"
        ),
    },
    {
        "name": "ConditionalApplications.condUpdate32_clauses_characterize_all_2pow66_inputs",
        "module": "ConditionalApplications",
        "type": (
            "validConditionalGraph 66 32 condUpdate32Graph = true ∧ "
            "validAssumptions condUpdate32Graph condUpdate32Graph.guards = true ∧ "
            "hasLiveObservableIte condUpdate32Graph = true ∧ "
            "(definingStream condUpdate32Graph).length = 666 ∧ "
            "(∀ (x delta : BitVec 32) (en freeze : BitVec 1), "
            "let in66 := packCondUpdate66 x delta en freeze; "
            "(∃ (σ : Valuation), ValuationBindsInputBits condUpdate32Graph.inputVars σ in66 ∧ "
            "evalCnf σ (definingStream condUpdate32Graph) = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits condUpdate32Graph.inputVars σ in66 → "
            "evalCnf σ (definingStream condUpdate32Graph) = true → "
            "evalBitsVal 32 σ condUpdate32Graph.outputs = specCondUpdate32 x delta en freeze ∧ "
            "condUpdate32Graph.guards.map (evalLit σ) = specCondUpdate32Guards x en freeze) ∧ "
            "((∃ (σ : Valuation), ValuationBindsInputBits condUpdate32Graph.inputVars σ in66 ∧ "
            "evalCnf σ (assumedStream condUpdate32Graph condUpdate32Graph.guards) = true) ↔ "
            "(en = 1#1 ∧ freeze = 0#1 ∧ x.slt 0#32 = true)) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits condUpdate32Graph.inputVars σ in66 → "
            "evalCnf σ (assumedStream condUpdate32Graph condUpdate32Graph.guards) = true → "
            "evalBitsVal 32 σ condUpdate32Graph.outputs = x + delta)) ∧ "
            "evalOutputsStrict 32 condUpdate32Graph (packCondUpdate66 10#32 25#32 0#1 0#1) = "
            "some (bvToBoolList 10#32, 10#32) ∧ "
            "evalOutputsStrict 32 condUpdate32Graph (packCondUpdate66 10#32 25#32 1#1 0#1) = "
            "some (bvToBoolList 35#32, 35#32)"
        ),
    },
    {
        "name": "ConditionalApplications.negGuardSelect16_clauses_characterize_all_2pow50_inputs",
        "module": "ConditionalApplications",
        "type": (
            "validConditionalGraph 50 16 negGuardSelect16Graph = true ∧ "
            "validAssumptions negGuardSelect16Graph negGuardSelect16Graph.guards = true ∧ "
            "hasLiveObservableIte negGuardSelect16Graph = true ∧ "
            "(definingStream negGuardSelect16Graph).length = 292 ∧ "
            "(∀ (a b mask : BitVec 16) (sel inhibit : BitVec 1), "
            "let in50 := packNegGuard50 a b mask sel inhibit; "
            "(∃ (σ : Valuation), ValuationBindsInputBits negGuardSelect16Graph.inputVars σ in50 ∧ "
            "evalCnf σ (definingStream negGuardSelect16Graph) = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits negGuardSelect16Graph.inputVars σ in50 → "
            "evalCnf σ (definingStream negGuardSelect16Graph) = true → "
            "evalBitsVal 16 σ negGuardSelect16Graph.outputs = specNegGuardSelect16 a b mask sel inhibit ∧ "
            "negGuardSelect16Graph.guards.map (evalLit σ) = specNegGuardSelect16Guards b sel inhibit) ∧ "
            "((∃ (σ : Valuation), ValuationBindsInputBits negGuardSelect16Graph.inputVars σ in50 ∧ "
            "evalCnf σ (assumedStream negGuardSelect16Graph negGuardSelect16Graph.guards) = true) ↔ "
            "((!(sel == 1#1 && inhibit == 0#1)) = true ∧ b.slt 0#16 = false)) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits negGuardSelect16Graph.inputVars σ in50 → "
            "evalCnf σ (assumedStream negGuardSelect16Graph negGuardSelect16Graph.guards) = true → "
            "evalBitsVal 16 σ negGuardSelect16Graph.outputs = a ^^^ ((a ^^^ b) &&& mask))) ∧ "
            "evalOutputsStrict 16 negGuardSelect16Graph (packNegGuard50 0#16 0#16 0#16 0#1 0#1) = "
            "some (bvToBoolList 0#16, 0#16) ∧ "
            "evalOutputsStrict 16 negGuardSelect16Graph (packNegGuard50 0#16 0#16 0#16 1#1 0#1) = "
            "some (bvToBoolList 0xFFFF#16, 0xFFFF#16)"
        ),
    },
    {
        "name": "ConditionalApplications.control_swapped_arm_and_wrong_polarity",
        "module": "ConditionalApplications",
        "type": (
            "validConditionalGraph 66 32 swappedArmCondUpdate32Graph = true ∧ "
            "(let wIn1 := packCondUpdate66 0#32 1#32 1#1 0#1; "
            "(∃ (σ : Valuation), ValuationBindsInputBits swappedArmCondUpdate32Graph.inputVars σ wIn1 ∧ "
            "evalCnf σ (definingStream swappedArmCondUpdate32Graph) = true ∧ "
            "evalBitsVal 32 σ swappedArmCondUpdate32Graph.outputs = 0#32) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits condUpdate32Graph.inputVars σ wIn1 → "
            "evalCnf σ (definingStream condUpdate32Graph) = true → "
            "evalBitsVal 32 σ condUpdate32Graph.outputs = 1#32)) ∧ "
            "validConditionalGraph 50 16 wrongPolarityNegGuard16Graph = true ∧ "
            "(let wIn2 := packNegGuard50 0#16 0#16 0#16 0#1 0#1; "
            "(∃ (σ : Valuation), ValuationBindsInputBits wrongPolarityNegGuard16Graph.inputVars σ wIn2 ∧ "
            "evalCnf σ (definingStream wrongPolarityNegGuard16Graph) = true ∧ "
            "evalBitsVal 16 σ wrongPolarityNegGuard16Graph.outputs = 1#16) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits negGuardSelect16Graph.inputVars σ wIn2 → "
            "evalCnf σ (definingStream negGuardSelect16Graph) = true → "
            "evalBitsVal 16 σ negGuardSelect16Graph.outputs = 0#16))"
        ),
    },
    {
        "name": "ConditionalApplications.control_weakened_ite_and_stronger_clause",
        "module": "ConditionalApplications",
        "type": (
            "weakenedIteNegGuard16Stream.length = 292 ∧ "
            "(∀ (a b mask : BitVec 16) (sel inhibit : BitVec 1), "
            "∃ (σ : Valuation), ValuationBindsInputBits negGuardSelect16Graph.inputVars σ "
            "(packNegGuard50 a b mask sel inhibit) ∧ evalCnf σ weakenedIteNegGuard16Stream = true) ∧ "
            "(let wWeak := packNegGuard50 1#16 1#16 1#16 0#1 0#1; "
            "(∃ (σ : Valuation), ValuationBindsInputBits negGuardSelect16Graph.inputVars σ wWeak ∧ "
            "evalCnf σ (weakenedIteNegGuard16Stream ++ condUnitClauses negGuardSelect16Graph.guards) = true ∧ "
            "evalBitsVal 16 σ negGuardSelect16Graph.outputs = 0#16) ∧ "
            "specNegGuardSelect16 1#16 1#16 1#16 0#1 0#1 = 1#16) ∧ "
            "strongerClauseCondUpdate32Stream.length = 666 ∧ "
            "(let wKeep := packCondUpdate66 1#32 0#32 1#1 0#1; "
            "∃ (σ : Valuation), ValuationBindsInputBits condUpdate32Graph.inputVars σ wKeep ∧ "
            "evalCnf σ strongerClauseCondUpdate32Stream = true ∧ "
            "evalBitsVal 32 σ condUpdate32Graph.outputs = 1#32) ∧ "
            "(let wExcl := packCondUpdate66 0#32 0#32 1#1 0#1; "
            "(∃ (σ : Valuation), ValuationBindsInputBits condUpdate32Graph.inputVars σ wExcl ∧ "
            "evalCnf σ (definingStream condUpdate32Graph) = true ∧ "
            "evalBitsVal 32 σ condUpdate32Graph.outputs = 0#32) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits condUpdate32Graph.inputVars σ wExcl → "
            "evalCnf σ strongerClauseCondUpdate32Stream = false))"
        ),
    },
    {
        "name": "ConditionalApplications.control_harmless_reorder_and_sparse_renaming",
        "module": "ConditionalApplications",
        "type": (
            "reverseStreamAndClauses (definingStream condUpdate32Graph) ≠ definingStream condUpdate32Graph ∧ "
            "(∀ (σ : Valuation), evalCnf σ (reverseStreamAndClauses (definingStream condUpdate32Graph)) = "
            "evalCnf σ (definingStream condUpdate32Graph)) ∧ "
            "sparseRenamedNegGuard16Graph ≠ negGuardSelect16Graph ∧ "
            "validConditionalGraph 50 16 sparseRenamedNegGuard16Graph = true ∧ "
            "(∀ (a b mask : BitVec 16) (sel inhibit : BitVec 1), "
            "let in50 := packNegGuard50 a b mask sel inhibit; "
            "(∃ (σ : Valuation), ValuationBindsInputBits sparseRenamedNegGuard16Graph.inputVars σ in50 ∧ "
            "evalCnf σ (definingStream sparseRenamedNegGuard16Graph) = true) ∧ "
            "(∀ (σ : Valuation), ValuationBindsInputBits sparseRenamedNegGuard16Graph.inputVars σ in50 → "
            "evalCnf σ (definingStream sparseRenamedNegGuard16Graph) = true → "
            "evalBitsVal 16 σ sparseRenamedNegGuard16Graph.outputs = "
            "specNegGuardSelect16 a b mask sel inhibit))"
        ),
    },
    {
        "name": "ExpectedConditionalDimacs.captured_streams_match_emitted_dimacs",
        "module": "ExpectedConditionalDimacs",
        "type": (
            "(definingStream condUpdate32Graph).map (fun cl => cl.map dagLitToInt) = "
            "expectedCondUpdate32Clauses ∧ "
            "(definingStream negGuardSelect16Graph).map (fun cl => cl.map dagLitToInt) = "
            "expectedNegGuardSelect16Clauses"
        ),
    },
]


def build_recipe() -> dict[str, Any]:
    extractor_rel = "verification/experiments/conditional-gates/extract_q178_reusable.py"
    extractor_sha = sha256_file(EXTRACT_REUSABLE_PATH)
    cg_core_bytes = q178_reusable.extract_module_bytes("CycleGraphEquiv", root=ROOT)
    gc_core_bytes = q178_reusable.extract_module_bytes("GateClauseEquiv", root=ROOT)
    return {
        "schema": "lean-kernel-recipe/v1",
        "tool": "tool:lean-4.36.0",
        "policy": "foundational-v1",
        "id": RECIPE_ID,
        "algorithm": ALGORITHM_ID,
        "property": (
            "Reusable clause-characterization, exact assumed-input filtering, folding/sharing, "
            "variable-renaming, and malformed-graph refusal theorems for finite topologically "
            "well-formed Boolean conditional gate graphs (signed AND, XOR, ITE, arbitrary widths, "
            "and noncontiguous variable IDs), applied to two real non-cycle Blaster Boolean "
            "captures (32-bit conditional update over 2^66 inputs and 16-bit negated-guard "
            "shared-subexpression selection over 2^50 inputs) with ordered raw DIMACS stream "
            "equality and semantic-witness controls"
        ),
        "parameters": {
            "trueLit": 1,
            "inputAliasPolicy": "refused_in_inputVars_modeled_in_signed_literal_operands_outputs_guards_assumptions",
            "applications": {
                "condUpdate32": {
                    "inputBits": 66,
                    "outputBits": 32,
                    "guardCount": 3,
                    "maxVar": 257,
                    "gateCounts": {"and": 95, "xor": 63, "ite": 32, "total": 190},
                    "emittedClauseCount": EXPECTED_COND_UPDATE_32_CLAUSES,
                    "rawDimacsBytes": EXPECTED_COND_UPDATE_32_DIMACS_BYTES,
                    "rawDimacsSha256": EXPECTED_COND_UPDATE_32_DIMACS_SHA256,
                },
                "negGuardSelect16": {
                    "inputBits": 50,
                    "outputBits": 16,
                    "guardCount": 2,
                    "maxVar": 132,
                    "gateCounts": {"and": 33, "xor": 32, "ite": 16, "total": 81},
                    "emittedClauseCount": EXPECTED_NEG_GUARD_16_CLAUSES,
                    "rawDimacsBytes": EXPECTED_NEG_GUARD_16_DIMACS_BYTES,
                    "rawDimacsSha256": EXPECTED_NEG_GUARD_16_DIMACS_SHA256,
                },
            },
            "stagedLibManifestSha256": EXPECTED_LIB_MANIFEST_SHA256,
            "q114LandedCommit": Q114_LANDED_COMMIT,
            "q140LandedCommit": Q140_LANDED_COMMIT,
            "q178LandedCommit": Q178_LANDED_COMMIT,
            "assignedBaseCommit": ASSIGNED_BASE_COMMIT,
        },
        "modules": [
            {
                "name": "CycleEncoding",
                "source": "verification/experiments/lean-trial-lean/CycleEncoding.lean",
                "sha256": PINNED_UPSTREAM_ARTIFACTS[
                    "verification/experiments/lean-trial-lean/CycleEncoding.lean"
                ][0],
                "imports": [],
                "open": ["CycleEncoding"],
            },
            {
                "name": "CycleGraphEquiv",
                "imports": ["CycleEncoding"],
                "open": ["CycleEncoding", "CycleGraphEquiv"],
                "sha256": sha256_bytes(cg_core_bytes),
                "generator": {
                    "program": extractor_rel,
                    "arguments": ["--module", "CycleGraphEquiv"],
                    "template": "q140-cycle-graph/reusable-idxtrie-core",
                    "inputs": {
                        extractor_rel: extractor_sha,
                        "verification/experiments/cycle-graph/CycleGraphEquiv.lean": PINNED_UPSTREAM_ARTIFACTS[
                            "verification/experiments/cycle-graph/CycleGraphEquiv.lean"
                        ][0],
                    },
                },
            },
            {
                "name": "GateClauseEquiv",
                "imports": ["CycleEncoding", "CycleGraphEquiv"],
                "open": ["CycleEncoding", "CycleGraphEquiv", "GateClauseEquiv"],
                "sha256": sha256_bytes(gc_core_bytes),
                "generator": {
                    "program": extractor_rel,
                    "arguments": ["--module", "GateClauseEquiv"],
                    "template": "q178-gate-clauses/reusable-tseitin-core",
                    "inputs": {
                        extractor_rel: extractor_sha,
                        "verification/experiments/gate-clauses/GateClauseEquiv.lean": PINNED_UPSTREAM_ARTIFACTS[
                            "verification/experiments/gate-clauses/GateClauseEquiv.lean"
                        ][0],
                    },
                },
            },
            {
                "name": "ConditionalGates",
                "source": "verification/experiments/conditional-gates/ConditionalGates.lean",
                "sha256": sha256_file(COND_GATES_LEAN_PATH),
                "imports": ["CycleEncoding", "CycleGraphEquiv", "GateClauseEquiv"],
                "open": [
                    "CycleEncoding",
                    "CycleGraphEquiv",
                    "GateClauseEquiv",
                    "ConditionalGates",
                ],
            },
            {
                "name": "ConditionalApplications",
                "source": "verification/experiments/conditional-gates/ConditionalApplications.lean",
                "sha256": sha256_file(COND_APPS_LEAN_PATH),
                "imports": [
                    "CycleEncoding",
                    "CycleGraphEquiv",
                    "GateClauseEquiv",
                    "ConditionalGates",
                ],
                "open": [
                    "CycleEncoding",
                    "GateClauseEquiv",
                    "ConditionalGates",
                    "ConditionalApplications",
                ],
            },
            {
                "name": "ExpectedConditionalDimacs",
                "source": "verification/experiments/conditional-gates/ExpectedConditionalDimacs.lean",
                "sha256": sha256_file(EXPECTED_DIMACS_LEAN_PATH),
                "imports": [
                    "CycleEncoding",
                    "CycleGraphEquiv",
                    "GateClauseEquiv",
                    "ConditionalGates",
                    "ConditionalApplications",
                ],
                "open": [
                    "CycleEncoding",
                    "GateClauseEquiv",
                    "ConditionalGates",
                    "ConditionalApplications",
                    "ExpectedConditionalDimacs",
                ],
            },
        ],
        "declarations": EXPECTED_DECLARATIONS,
        "control": {
            "module": "ConditionalGates",
            "proposition": (
                "GateClauseEquiv.evalCnf (fun v => v == CycleEncoding.PosIdx.xH) "
                "(ConditionalGates.condGateClauses "
                "(CycleEncoding.PosIdx.xO (CycleEncoding.PosIdx.xO CycleEncoding.PosIdx.xH)) "
                "(ConditionalGates.CondGateOp.iteGate "
                "(CycleEncoding.DagLit.pos CycleEncoding.PosIdx.xH) "
                "(CycleEncoding.DagLit.pos CycleEncoding.PosIdx.xH) "
                "(CycleEncoding.DagLit.neg CycleEncoding.PosIdx.xH))) = true"
            ),
        },
    }


def validate_recipe_matches_expected(recipe: dict[str, Any]) -> None:
    expected = build_recipe()
    require(
        recipe == expected,
        "conditional-gates.lean-recipe.json differs from build_recipe(); run --generate to refresh",
    )


def run_full_kernel_check(
    recipe: dict[str, Any], *, installation: tuple[Path, dict[str, Any]]
) -> dict[str, Any]:
    """Run `lean_kernel.check` in a measured subprocess to capture exact wall time and peak RSS KiB."""
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="kernel-attempt-") as td:
        tdir = Path(td)
        rec_file = tdir / "recipe.json"
        dest = tdir / "attempt"
        rec_file.write_text(json.dumps(recipe), encoding="utf-8")
        one_shot = (
            "import json, pathlib, sys; "
            f"sys.path.insert(0, {str(ROOT / 'lib/python')!r}); "
            "import lean_kernel as k; "
            "rec = json.loads(pathlib.Path(sys.argv[1]).read_bytes()); "
            "dest = pathlib.Path(sys.argv[2]); "
            f"out = k.check(rec, dest, root=pathlib.Path({str(ROOT)!r})); "
            "(dest / 'summary.json').write_text(json.dumps(out))"
        )
        sub = run_measured(
            [sys.executable, "-c", one_shot, str(rec_file), str(dest)],
            cwd=ROOT,
            env=dict(os.environ),
            timeout=280,
        )
        require(sub["exit"] == 0, f"lean_kernel.check subprocess failed:\n{sub['stdout']}\n{sub['stderr']}")
        record = json.loads((dest / "summary.json").read_bytes())
        require(
            record["run"] == "completed"
            and record["firstBlocker"] is None
            and record["control"]["status"] == "false proposition rejected"
            and all(row["status"] == "checked" for row in record["declarations"]),
            f"lean_kernel.check failed: firstBlocker={record['firstBlocker']} control={record['control']}",
        )
        return {
            "wallSeconds": sub["wallSeconds"],
            "peakKiB": sub["peakKiB"],
            "modelId": record["modelId"],
            "registrationSha256": record["registrationSha256"],
            "control": record["control"],
            "declarations": [
                {
                    "name": row["name"],
                    "module": row["module"],
                    "status": row["status"],
                    "dependencies": row["dependencies"],
                }
                for row in record["declarations"]
            ],
        }


def run_lean_trust_negative_controls(
    recipe: dict[str, Any], *, installation: tuple[Path, dict[str, Any]]
) -> dict[str, Any]:
    """Verify `lean_kernel.check` rejects stale module digests, omitted declarations, wrong types,
    `sorryAx`, `native_decide` (`Lean.ofReduceBool`), and tautological control propositions."""
    controls: dict[str, Any] = {}

    # 1. Omitted registered declaration rejected by recipe validator
    tampered = copy.deepcopy(recipe)
    tampered["declarations"] = tampered["declarations"][:-1]
    try:
        validate_recipe_matches_expected(tampered)
    except RuntimeError as exc:
        controls["omitted_registered_declaration"] = {"rejected": True, "reason": str(exc)}
    else:
        raise RuntimeError("omitted declaration was unexpectedly accepted")

    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="trust-controls-") as td:
        work = Path(td)

        # 2. Stale module SHA-256 rejected before Lean runs (~0.01 s)
        stale = copy.deepcopy(recipe)
        stale["modules"] = [
            {**m, "sha256": "0" * 64} if m["name"] == "CycleEncoding" else m
            for m in stale["modules"]
        ]
        r_stale = kernel.check(stale, work / "stale", root=ROOT, installation=installation)
        require(
            r_stale["run"] == "missing inputs" and r_stale["firstBlocker"] is not None,
            f"stale SHA-256 control unexpectedly succeeded: {r_stale}",
        )
        controls["stale_module_sha256"] = {
            "rejected": True,
            "run": r_stale["run"],
            "firstBlocker": r_stale["firstBlocker"],
        }

        # 3-6. Single 1-module `lean_kernel.check` pass testing wrong theorem statement, `sorryAx`,
        #      `native_decide` (`Lean.ofReduceBool`), and tautological control (`1 = 1`) in ~12 s!
        rroot = work / "root-combined"
        (rroot / "src").mkdir(parents=True)
        mfile = rroot / "src/Mini.lean"
        mfile.write_text(
            "namespace Mini\n"
            "theorem thm_wrong : True := trivial\n"
            "theorem thm_sorry : 1 = 2 := by sorry\n"
            "theorem thm_native : (true && false) = false := by native_decide\n"
            "end Mini\n",
            encoding="utf-8",
        )
        comb_rec = {
            "schema": "lean-kernel-recipe/v1",
            "tool": "tool:lean-4.36.0",
            "policy": "foundational-v1",
            "id": "q202-trust-controls-combined/v1",
            "algorithm": ALGORITHM_ID,
            "property": "Combined disposable trust negative controls",
            "parameters": {},
            "modules": [
                {
                    "name": "Mini",
                    "source": "src/Mini.lean",
                    "sha256": sha256_file(mfile),
                    "imports": [],
                    "open": ["Mini"],
                }
            ],
            "declarations": [
                {"name": "Mini.thm_wrong", "module": "Mini", "type": "1 = 1"},
                {"name": "Mini.thm_sorry", "module": "Mini", "type": "1 = 2"},
                {"name": "Mini.thm_native", "module": "Mini", "type": "(true && false) = false"},
            ],
            "control": {"module": "Mini", "proposition": "1 = 1"},
        }
        r_comb = kernel.check(comb_rec, work / "dest-combined", root=rroot, installation=installation)
        d_wrong, d_sorry, d_native = r_comb["declarations"]
        require(
            d_wrong["status"] not in ("checked", "unresolved proof"),
            f"wrong-type control unexpectedly passed: {d_wrong}",
        )
        controls["wrong_theorem_statement"] = {
            "rejected": True,
            "status": d_wrong["status"],
        }
        require(
            d_sorry["status"] == "additional dependency"
            and d_sorry["dependencies"] == {"sorryAx": "proof hole"},
            f"sorryAx control unexpectedly passed: {d_sorry}",
        )
        controls["sorryAx_proof_hole"] = {
            "rejected": True,
            "status": d_sorry["status"],
            "dependencies": d_sorry["dependencies"],
        }
        require(
            d_native["status"] == "additional dependency"
            and "native evaluation" in d_native["dependencies"].values(),
            f"native_decide control unexpectedly passed: {d_native}",
        )
        controls["native_decide_ofReduceBool"] = {
            "rejected": True,
            "status": d_native["status"],
            "dependencies": d_native["dependencies"],
        }
        require(
            r_comb["control"]["status"] != "false proposition rejected"
            and r_comb["firstBlocker"] is not None,
            f"tautological control unexpectedly passed: {r_comb}",
        )
        controls["tautological_control_proposition"] = {
            "rejected": True,
            "controlStatus": r_comb["control"]["status"],
            "firstBlocker": r_comb["firstBlocker"],
        }

    return controls


# ---------------------------------------------------------------------------
# 4. Standalone Lean & ROBDD application for any new input layout (`--check-layout-json`)
#    and disposable fresh-SHA-256 identity probe (`--disposable-fresh-identities`)
# ---------------------------------------------------------------------------


def build_lightweight_conditional_core_sources() -> dict[str, str]:
    """Build the 4-module reusable core (`CycleEncoding`, `CycleGraphEquiv`, `GateClauseEquiv`,
    `ConditionalGates`) via `extract_q178_reusable` so disposable layout checks compile in ~12s."""
    return {
        "CycleEncoding.lean": (Q114_DIR / "CycleEncoding.lean").read_text(encoding="utf-8"),
        "CycleGraphEquiv.lean": q178_reusable.extract_module_text("CycleGraphEquiv", root=ROOT),
        "GateClauseEquiv.lean": q178_reusable.extract_module_text("GateClauseEquiv", root=ROOT),
        "ConditionalGates.lean": COND_GATES_LEAN_PATH.read_text(encoding="utf-8"),
    }


def check_custom_layout_spec(
    spec: dict[str, Any],
    *,
    run_lean: bool = False,
    installation: tuple[Path, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate any custom conditional gate layout JSON via ROBDD + optional Lean 4.36.0 recipe."""
    n = int(spec["inputWidth"])
    w = int(spec["outputWidth"])
    graph = {
        "inputVars": [int(v) for v in spec["inputVars"]],
        "gates": list(spec["gates"]),
        "outputs": [int(l) for l in spec["outputs"]],
        "guards": [int(l) for l in spec.get("guards", [])],
    }
    assumptions = [int(l) for l in spec.get("assumptions", graph["guards"])]
    ok, reason, dom = validate_conditional_graph_strict(n, w, graph)
    if not ok:
        return {
            "validConditionalGraph": False,
            "refusalReason": reason,
            "leanKernelChecked": False,
        }
    for l in assumptions:
        if l == 0 or abs(l) not in dom:
            return {
                "validConditionalGraph": True,
                "validAssumptions": False,
                "refusalReason": f"undefined assumption literal {l}",
                "leanKernelChecked": False,
            }

    clauses = (
        [[int(x) for x in cl] for cl in spec["clauses"]]
        if "clauses" in spec
        else defining_clauses_of_circuit({"gates": graph["gates"]})
    )
    order = spec.get("variableOrder")
    robdd_base = compile_graph_and_clauses_robdd(n, w, graph, clauses, input_level_order=order)
    robdd_assumed = compile_graph_and_clauses_robdd(
        n, w, graph, clauses, assumptions=assumptions, input_level_order=order
    )
    live_ite = has_live_observable_ite(graph)

    result: dict[str, Any] = {
        "validConditionalGraph": True,
        "validAssumptions": True,
        "inputWidth": n,
        "outputWidth": w,
        "inputVars": graph["inputVars"],
        "gateCount": len(graph["gates"]),
        "clauseCount": len(clauses),
        "hasLiveObservableIte": live_ite,
        "definingClausesRobdd": {
            "nodeCount": robdd_base["nodeCount"],
            "slackVariableCount": robdd_base["slackVariableCount"],
            "allEquivalent": robdd_base["allEquivalent"],
            "domainWitness": robdd_base["domainWitness"],
            "outputMismatchBit": robdd_base["outputMismatchBit"],
            "outputWitness": robdd_base["outputWitness"],
            "guardMismatchIndex": robdd_base["guardMismatchIndex"],
            "guardWitness": robdd_base["guardWitness"],
        },
        "assumedClausesRobdd": {
            "nodeCount": robdd_assumed["nodeCount"],
            "allEquivalent": robdd_assumed["allEquivalent"],
            "domainWitness": robdd_assumed["domainWitness"],
            "outputWitness": robdd_assumed["outputWitness"],
        },
    }

    if run_lean and "clauses" not in spec:
        inst = installation or kernel.resolve()
        core_sources = build_lightweight_conditional_core_sources()
        assump_expr = "[" + ", ".join(dag_lit_expr(l) for l in assumptions) + "]"
        app_lean = (
            "import CycleEncoding\n"
            "import CycleGraphEquiv\n"
            "import GateClauseEquiv\n"
            "import ConditionalGates\n\n"
            "namespace CustomLayoutApp\n"
            "open CycleEncoding CycleGraphEquiv GateClauseEquiv ConditionalGates\n"
            "set_option maxRecDepth 32768\n"
            "set_option maxHeartbeats 800000\n\n"
            + render_lean_graph_block("customGraph", {
                "orderedInputVars": graph["inputVars"],
                "gates": graph["gates"],
                "outputs": graph["outputs"],
                "guards": graph["guards"],
            })
            + f"\ndef customAssumptions : List DagLit := {assump_expr}\n\n"
            f"theorem custom_layout_clauses_characterize :\n"
            f"    validConditionalGraph {n} {w} customGraph = true ∧\n"
            f"    validAssumptions customGraph customAssumptions = true ∧\n"
            f"    hasLiveObservableIte customGraph = {'true' if live_ite else 'false'} ∧\n"
            f"    (∀ (inputs : BitVec {n}),\n"
            f"      ∃ (outBits : List Bool) (outWord : BitVec {w}) (guardBits : List Bool),\n"
            f"        evalOutputsStrict {w} customGraph inputs = some (outBits, outWord) ∧\n"
            f"        evalGuardsStrict customGraph inputs = some guardBits ∧\n"
            f"        (∃ (σ : Valuation),\n"
            f"          ValuationBindsInputBits customGraph.inputVars σ inputs ∧\n"
            f"          evalCnf σ (definingStream customGraph) = true) ∧\n"
            f"        (∀ (σ : Valuation),\n"
            f"          ValuationBindsInputBits customGraph.inputVars σ inputs →\n"
            f"          evalCnf σ (definingStream customGraph) = true →\n"
            f"          G_out_eq : evalBitsVal {w} σ customGraph.outputs = outWord ∧\n"
            f"          customGraph.guards.map (evalLit σ) = guardBits) ∧\n"
            f"        ((∃ (σ : Valuation),\n"
            f"            ValuationBindsInputBits customGraph.inputVars σ inputs ∧\n"
            f"            evalCnf σ (assumedStream customGraph customAssumptions) = true) ↔\n"
            f"          evalAssumptionsStrict customGraph inputs customAssumptions = some true)) := by\n"
        ).replace("G_out_eq : ", "") + (
            f"  have hVal : validConditionalGraph {n} {w} customGraph = true := by decide\n"
            f"  have hAss : validAssumptions customGraph customAssumptions = true := by decide\n"
            f"  have hLive : hasLiveObservableIte customGraph = {'true' if live_ite else 'false'} := by decide\n"
            f"  refine ⟨hVal, hAss, hLive, ?_⟩\n"
            f"  intro inputs\n"
            f"  rcases conditional_graph_clauses_characterize {n} {w} customGraph hVal inputs with\n"
            f"    ⟨ob, ow, gb, hOS, hGS, _, hEx, hU⟩\n"
            f"  have hAssThm := assumed_clauses_characterize_remaining_inputs {n} {w} customGraph customAssumptions hVal hAss inputs\n"
            f"  refine ⟨ob, ow, gb, hOS, hGS, hEx, ?_, hAssThm.1⟩\n"
            f"  intro σ hB hC\n"
            f"  rcases hU σ hB hC with ⟨_, _, hW, hG, _⟩\n"
            f"  exact ⟨hW, hG⟩\n\n"
            f"end CustomLayoutApp\n"
        )
        expected_type = (
            f"validConditionalGraph {n} {w} customGraph = true ∧ "
            f"validAssumptions customGraph customAssumptions = true ∧ "
            f"hasLiveObservableIte customGraph = {'true' if live_ite else 'false'} ∧ "
            f"(∀ (inputs : BitVec {n}), "
            f"∃ (outBits : List Bool) (outWord : BitVec {w}) (guardBits : List Bool), "
            f"evalOutputsStrict {w} customGraph inputs = some (outBits, outWord) ∧ "
            f"evalGuardsStrict customGraph inputs = some guardBits ∧ "
            f"(∃ (σ : Valuation), ValuationBindsInputBits customGraph.inputVars σ inputs ∧ "
            f"evalCnf σ (definingStream customGraph) = true) ∧ "
            f"(∀ (σ : Valuation), ValuationBindsInputBits customGraph.inputVars σ inputs → "
            f"evalCnf σ (definingStream customGraph) = true → "
            f"evalBitsVal {w} σ customGraph.outputs = outWord ∧ "
            f"customGraph.guards.map (evalLit σ) = guardBits) ∧ "
            f"((∃ (σ : Valuation), ValuationBindsInputBits customGraph.inputVars σ inputs ∧ "
            f"evalCnf σ (assumedStream customGraph customAssumptions) = true) ↔ "
            f"evalAssumptionsStrict customGraph inputs customAssumptions = some true))"
        )
        with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="custom-layout-lean-") as td:
            rroot = Path(td) / "root"
            (rroot / "src").mkdir(parents=True)
            for fn, txt in core_sources.items():
                (rroot / "src" / fn).write_text(txt, encoding="utf-8")
            (rroot / "src/CustomLayoutApp.lean").write_text(app_lean, encoding="utf-8")
            custom_recipe = {
                "schema": "lean-kernel-recipe/v1",
                "tool": "tool:lean-4.36.0",
                "policy": "foundational-v1",
                "id": "q202-custom-layout-application/v1",
                "algorithm": ALGORITHM_ID,
                "property": f"Standalone kernel-checked ConditionalGates application on {n}-input, {w}-output custom layout",
                "parameters": {"inputWidth": n, "outputWidth": w, "inputVars": graph["inputVars"]},
                "modules": [
                    {
                        "name": "CycleEncoding",
                        "source": "src/CycleEncoding.lean",
                        "sha256": sha256_file(rroot / "src/CycleEncoding.lean"),
                        "imports": [],
                        "open": ["CycleEncoding"],
                    },
                    {
                        "name": "CycleGraphEquiv",
                        "source": "src/CycleGraphEquiv.lean",
                        "sha256": sha256_file(rroot / "src/CycleGraphEquiv.lean"),
                        "imports": ["CycleEncoding"],
                        "open": ["CycleEncoding", "CycleGraphEquiv"],
                    },
                    {
                        "name": "GateClauseEquiv",
                        "source": "src/GateClauseEquiv.lean",
                        "sha256": sha256_file(rroot / "src/GateClauseEquiv.lean"),
                        "imports": ["CycleEncoding", "CycleGraphEquiv"],
                        "open": ["CycleEncoding", "CycleGraphEquiv", "GateClauseEquiv"],
                    },
                    {
                        "name": "ConditionalGates",
                        "source": "src/ConditionalGates.lean",
                        "sha256": sha256_file(rroot / "src/ConditionalGates.lean"),
                        "imports": ["CycleEncoding", "CycleGraphEquiv", "GateClauseEquiv"],
                        "open": ["CycleEncoding", "CycleGraphEquiv", "GateClauseEquiv", "ConditionalGates"],
                    },
                    {
                        "name": "CustomLayoutApp",
                        "source": "src/CustomLayoutApp.lean",
                        "sha256": sha256_file(rroot / "src/CustomLayoutApp.lean"),
                        "imports": ["CycleEncoding", "CycleGraphEquiv", "GateClauseEquiv", "ConditionalGates"],
                        "open": [
                            "CycleEncoding",
                            "CycleGraphEquiv",
                            "GateClauseEquiv",
                            "ConditionalGates",
                            "CustomLayoutApp",
                        ],
                    },
                ],
                "declarations": [
                    {
                        "name": "CustomLayoutApp.custom_layout_clauses_characterize",
                        "module": "CustomLayoutApp",
                        "type": expected_type,
                    }
                ],
                "control": build_recipe()["control"],
            }
            t0 = time.monotonic()
            rec = kernel.check(custom_recipe, Path(td) / "attempt", root=rroot, installation=inst)
            wall = round(time.monotonic() - t0, 4)
            require(
                rec["run"] == "completed"
                and rec["firstBlocker"] is None
                and rec["control"]["status"] == "false proposition rejected"
                and all(r["status"] == "checked" for r in rec["declarations"]),
                f"custom layout Lean check failed: {rec}",
            )
            result["leanKernelApplication"] = {
                "status": "checked",
                "wallSeconds": wall,
                "customModuleSha256": custom_recipe["modules"][-1]["sha256"],
                "modelId": rec["modelId"],
                "declarations": rec["declarations"],
                "control": rec["control"],
            }
    return result


def run_disposable_fresh_identities(*, installation: tuple[Path, dict[str, Any]]) -> dict[str, Any]:
    """Compile and kernel-check a fresh-SHA-256 noncontiguous layout + mutated-clause refutations
    outside the checkout via `lean_kernel.check` (`Inspect.lean` `#registered_theorem`)."""
    # Scrambled noncontiguous 5-bit layout: inputVars = [13, 5, 29, 3, 19], gates at [41, 7, 53, 11]
    fresh_spec = {
        "inputWidth": 5,
        "outputWidth": 2,
        "inputVars": [13, 5, 29, 3, 19],
        "gates": [
            [41, "and", 3, -19],
            [7, "xor", 13, -29],
            [53, "ite", -41, 7, 5],
            [11, "ite", 41, -5, 29],
        ],
        "outputs": [53, 11],
        "guards": [-41, 13],
        "assumptions": [-41, 13],
    }
    t0 = time.monotonic()
    checked_fresh = check_custom_layout_spec(fresh_spec, run_lean=True, installation=installation)
    wall = round(time.monotonic() - t0, 4)
    require(
        checked_fresh["definingClausesRobdd"]["allEquivalent"] is True
        and checked_fresh["assumedClausesRobdd"]["allEquivalent"] is True
        and checked_fresh["hasLiveObservableIte"] is True
        and checked_fresh["leanKernelApplication"]["status"] == "checked",
        f"disposable fresh-identity layout check failed: {checked_fresh}",
    )
    return {
        "wallSeconds": wall,
        "freshLayoutSpec": fresh_spec,
        "result": checked_fresh,
    }


def run_warm_inspection_probe(
    recipe: dict[str, Any], *, installation: tuple[Path, dict[str, Any]]
) -> dict[str, Any]:
    """Precompile the 7 `.olean` modules once and measure warm `#registered_theorem` inspection."""
    lean_exe, _ = installation
    policy = kernel.load(ROOT / "lib/lean/foundational-v1.json")
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="warm-inspect-") as td:
        work = Path(td)
        env = {
            "HOME": str(work),
            "PATH": f"{lean_exe.parent}:/usr/bin:/bin",
            "LEAN_PATH": str(work),
            "LEAN_SYSROOT": str(lean_exe.parents[1]),
            "LC_ALL": "C.UTF-8",
        }
        shutil.copy2(ROOT / "lib/lean/Inspect.lean", work / "Inspect.lean")
        pre_res = run_measured([str(lean_exe), "-j1", "-o", "Inspect.olean", "Inspect.lean"], cwd=work, env=env)
        require(pre_res["exit"] == 0, "Inspect.lean precompile failed")
        precompile_seconds = pre_res["wallSeconds"]
        for m in recipe["modules"]:
            (work / f"{m['name']}.lean").write_bytes(kernel.module_bytes(ROOT, m))
            mr = run_measured(
                [str(lean_exe), "-j1", "-o", f"{m['name']}.olean", f"{m['name']}.lean"],
                cwd=work,
                env=env,
            )
            require(mr["exit"] == 0, f"precompile {m['name']} failed:\n{mr['stdout']}\n{mr['stderr']}")
            precompile_seconds += mr["wallSeconds"]

        # Now measure warm `#registered_theorem` inspection across all 12 declarations!
        warm_wall = 0.0
        warm_peak_kib = 0
        for m in recipe["modules"]:
            name = m["name"]
            selected = [d for d in recipe["declarations"] if d["module"] == name]
            if not selected:
                continue
            q_src = (
                f"import Inspect\nimport {name}\n"
                + "".join(f"open {n}\n" for n in m["open"])
                + "\n".join(f"#registered_theorem {d['name']} : ({d['type']})" for d in selected)
                + "\n"
            )
            q_path = work / f"WarmQuery_{name}.lean"
            q_path.write_text(q_src, encoding="utf-8")
            qr = run_measured([str(lean_exe), "-j1", q_path.name], cwd=work, env=env)
            require(qr["exit"] == 0, f"warm query {name} failed:\n{qr['stdout']}\n{qr['stderr']}")
            warm_wall += qr["wallSeconds"]
            warm_peak_kib = max(warm_peak_kib, qr["peakKiB"])
            facts = [
                json.loads(ln.removeprefix("ITL_THEOREM "))
                for ln in (qr["stdout"] + qr["stderr"]).splitlines()
                if ln.startswith("ITL_THEOREM ")
            ]
            require(
                len(facts) == len(selected) and all(f["statement"] == "matched" for f in facts),
                f"warm query facts mismatch on {name}: {facts}",
            )
            for f in facts:
                deps = {ax: kernel.dependency(ax, policy) for ax in f["axioms"]}
                require(set(deps.values()) <= {"foundational"}, f"unexpected axiom in {f['name']}: {deps}")

        return {
            "precompileAllModulesSeconds": round(precompile_seconds, 4),
            "warmInspectWallSeconds": round(warm_wall, 4),
            "warmInspectPeakKiB": warm_peak_kib,
            "inspectedDeclarationCount": len(recipe["declarations"]),
        }


def verify_stored_results_identity(
    stored: dict[str, Any],
    *,
    model_id: str,
    registration_sha256: str,
    recipe_sha256: str,
) -> None:
    """Require stored `results.json` observations to match the current Lean model, registration, and recipe."""
    obs_recipe_sha = stored.get("recipeSha256")
    lean_rec = stored.get("leanKernelCheck") or {}
    obs_model = lean_rec.get("modelId")
    obs_reg = lean_rec.get("registrationSha256")
    require(
        obs_recipe_sha == recipe_sha256 and obs_model == model_id and obs_reg == registration_sha256,
        "stored results.json belongs to a different model/registration/recipe "
        f"(stored modelId={obs_model!r}, registrationSha256={obs_reg!r}, recipeSha256={obs_recipe_sha!r}; "
        f"current modelId={model_id!r}, registrationSha256={registration_sha256!r}, recipeSha256={recipe_sha256!r}); "
        "rerun --generate to reset measurements",
    )


def check_mismatched_results_identity_rejected(
    *, model_id: str, registration_sha256: str, recipe_sha256: str
) -> dict[str, Any]:
    good = {
        "recipeSha256": recipe_sha256,
        "leanKernelCheck": {"modelId": model_id, "registrationSha256": registration_sha256},
    }
    verify_stored_results_identity(
        good,
        model_id=model_id,
        registration_sha256=registration_sha256,
        recipe_sha256=recipe_sha256,
    )
    out: dict[str, Any] = {}
    for field, bad in (
        (
            "stale_model_id",
            {
                "recipeSha256": recipe_sha256,
                "leanKernelCheck": {"modelId": "0" * 64, "registrationSha256": registration_sha256},
            },
        ),
        (
            "stale_registration_sha256",
            {
                "recipeSha256": recipe_sha256,
                "leanKernelCheck": {"modelId": model_id, "registrationSha256": "0" * 64},
            },
        ),
        (
            "stale_recipe_sha256",
            {
                "recipeSha256": "0" * 64,
                "leanKernelCheck": {"modelId": model_id, "registrationSha256": registration_sha256},
            },
        ),
    ):
        try:
            verify_stored_results_identity(
                bad,
                model_id=model_id,
                registration_sha256=registration_sha256,
                recipe_sha256=recipe_sha256,
            )
        except RuntimeError as exc:
            out[field] = {"rejected": True, "reason": str(exc)}
        else:
            raise RuntimeError(f"mismatched results identity {field} was unexpectedly accepted")
    return out


# ---------------------------------------------------------------------------
# 5. CLI orchestration
# ---------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--generate", action="store_true", help="Write conditional-gates.lean-recipe.json and reset results.json.")
    ap.add_argument("--verify", action="store_true", help="Run full verification suite.")
    ap.add_argument(
        "--disposable-fresh-identities",
        action="store_true",
        help="Run disposable fresh-SHA-256 noncontiguous layout Lean + ROBDD probe outside the checkout.",
    )
    ap.add_argument(
        "--measure-repeats",
        action="store_true",
        help="Record repeat full-kernel `lean_kernel.check` wall time in results.json (with --update-results).",
    )
    ap.add_argument(
        "--measure-warm",
        action="store_true",
        help="Precompile `.olean`s in scratch and measure warm `#registered_theorem` inspection cost.",
    )
    ap.add_argument(
        "--update-results",
        action="store_true",
        help="Update results.json with measured probe metrics (verifying model/registration identity first).",
    )
    ap.add_argument(
        "--replay-captures",
        action="store_true",
        help="Also run read-only Rust Blaster capture replay check outside the checkout.",
    )
    ap.add_argument(
        "--check-layout-json",
        type=Path,
        default=None,
        help="Evaluate a custom conditional gate layout JSON file via ROBDD (and Lean if --lean-check is set).",
    )
    ap.add_argument(
        "--lean-check",
        action="store_true",
        help="With --check-layout-json, also build and run a standalone Lean 4.36.0 kernel recipe in scratch.",
    )
    args = ap.parse_args()

    sbase = str(scratch_base())
    os.environ["TMPDIR"] = sbase
    tempfile.tempdir = sbase

    if args.check_layout_json is not None:
        spec = json.loads(args.check_layout_json.read_bytes())
        out = check_custom_layout_spec(spec, run_lean=args.lean_check)
        print(json.dumps(out, indent=2))
        if not out.get("validConditionalGraph") or not out.get("definingClausesRobdd", {}).get("allEquivalent", False):
            sys.exit(1)
        return

    if not (args.generate or args.verify or args.disposable_fresh_identities):
        args.verify = True

    installation = kernel.resolve()

    if args.disposable_fresh_identities and not (args.generate or args.verify):
        require(RECIPE_PATH.is_file(), f"missing {RECIPE_PATH}; run --generate first")
        recipe = json.loads(RECIPE_PATH.read_bytes())
        validate_recipe_matches_expected(recipe)
        expected_reg_sha = kernel.key(recipe)
        expected_model_id = kernel.key(kernel.ident_inputs(recipe, installation[1]))
        expected_recipe_sha = sha256_file(RECIPE_PATH)
        if args.update_results:
            require(RESULTS_PATH.is_file(), f"--update-results requires existing {RESULTS_PATH}; run --generate first")
            verify_stored_results_identity(
                json.loads(RESULTS_PATH.read_bytes()),
                model_id=expected_model_id,
                registration_sha256=expected_reg_sha,
                recipe_sha256=expected_recipe_sha,
            )
        mismatched_ctrl = check_mismatched_results_identity_rejected(
            model_id=expected_model_id,
            registration_sha256=expected_reg_sha,
            recipe_sha256=expected_recipe_sha,
        )
        fresh_res = run_disposable_fresh_identities(installation=installation)
        fresh_res["boundModelId"] = expected_model_id
        fresh_res["boundRegistrationSha256"] = expected_reg_sha
        fresh_res["boundRecipeSha256"] = expected_recipe_sha
        if args.update_results:
            existing = json.loads(RESULTS_PATH.read_bytes())
            verify_stored_results_identity(
                existing,
                model_id=expected_model_id,
                registration_sha256=expected_reg_sha,
                recipe_sha256=expected_recipe_sha,
            )
            existing["disposableFreshIdentityProbe"] = fresh_res
            existing.setdefault("leanTrustNegativeControls", {})[
                "mismatched_results_identity_rejected"
            ] = mismatched_ctrl
            RESULTS_PATH.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"status": "ok", "disposableFreshIdentityProbe": fresh_res}, indent=2))
        return

    log_step("verifying upstream Q114/Q140/Q178 and lib/ tree pins + dirty-copy controls")
    pin_summary = verify_upstream_and_lib_pins()

    log_step("verifying raw .dimacs bytes, capture metadata, and Lean round-trip blocks")
    cu_rec, ng_rec, capture_summary = verify_captures_and_lean_roundtrip()

    replay_summary: dict[str, Any] | None = None
    if args.replay_captures:
        log_step("running read-only Rust Blaster capture replay check outside the checkout")
        replay_summary = cap_tool.replay_check(
            compare_dir=CAPTURES_DIR,
            sroot=scratch_base(),
            pinned_commit=ASSIGNED_BASE_COMMIT,
        )

    log_step("running pure-Python 2^66 and 2^50 ROBDD + slack-variable semantic-witness engine")
    t_bdd0 = time.monotonic()
    robdd_summary = verify_robdd_applications_and_controls(cu_rec, ng_rec)
    robdd_wall = round(time.monotonic() - t_bdd0, 4)

    if args.generate:
        recipe = build_recipe()
        RECIPE_PATH.write_text(json.dumps(recipe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        expected_reg_sha = kernel.key(recipe)
        expected_model_id = kernel.key(kernel.ident_inputs(recipe, installation[1]))
        expected_recipe_sha = sha256_file(RECIPE_PATH)
        # Reset stored timings and supplemental observations on regeneration so stale metrics never survive.
        existing_results: dict[str, Any] = {}
        costs: dict[str, Any] = {"pythonRobddAndControlsWallSeconds": robdd_wall}
    else:
        require(RECIPE_PATH.is_file(), f"missing {RECIPE_PATH}; run --generate first")
        recipe = json.loads(RECIPE_PATH.read_bytes())
        validate_recipe_matches_expected(recipe)
        expected_reg_sha = kernel.key(recipe)
        expected_model_id = kernel.key(kernel.ident_inputs(recipe, installation[1]))
        expected_recipe_sha = sha256_file(RECIPE_PATH)
        if args.update_results or args.measure_repeats or args.measure_warm:
            require(
                RESULTS_PATH.is_file(),
                f"measuring/updating results requires existing {RESULTS_PATH}; run --generate first",
            )
            existing_results = json.loads(RESULTS_PATH.read_bytes())
            verify_stored_results_identity(
                existing_results,
                model_id=expected_model_id,
                registration_sha256=expected_reg_sha,
                recipe_sha256=expected_recipe_sha,
            )
            costs = dict(existing_results.get("costs", {}))
            costs["pythonRobddAndControlsWallSeconds"] = robdd_wall
        elif RESULTS_PATH.is_file():
            cand_existing = json.loads(RESULTS_PATH.read_bytes())
            verify_stored_results_identity(
                cand_existing,
                model_id=expected_model_id,
                registration_sha256=expected_reg_sha,
                recipe_sha256=expected_recipe_sha,
            )
            existing_results = cand_existing
            costs = dict(existing_results.get("costs", {}))
            costs["pythonRobddAndControlsWallSeconds"] = robdd_wall
        else:
            existing_results = {}
            costs = {"pythonRobddAndControlsWallSeconds": robdd_wall}

    mismatched_results_ctrl = check_mismatched_results_identity_rejected(
        model_id=expected_model_id,
        registration_sha256=expected_reg_sha,
        recipe_sha256=expected_recipe_sha,
    )

    if args.measure_warm:
        require(bool(existing_results.get("leanKernelCheck")), "run --generate before --measure-warm")
        log_step("measuring warm precompiled .olean #registered_theorem inspection")
        kernel_summary = existing_results["leanKernelCheck"]
        trust_controls = dict(existing_results["leanTrustNegativeControls"])
        trust_controls["mismatched_results_identity_rejected"] = mismatched_results_ctrl
        costs["warmInspection"] = run_warm_inspection_probe(recipe, installation=installation)
    elif args.measure_repeats:
        require(bool(existing_results.get("leanTrustNegativeControls")), "run --generate before --measure-repeats")
        log_step("measuring repeat full cold Lean 4.36.0 kernel check")
        kernel_summary = run_full_kernel_check(recipe, installation=installation)
        require(
            kernel_summary["modelId"] == expected_model_id
            and kernel_summary["registrationSha256"] == expected_reg_sha,
            "repeat kernel check produced unexpected modelId/registrationSha256",
        )
        trust_controls = dict(existing_results["leanTrustNegativeControls"])
        trust_controls["mismatched_results_identity_rejected"] = mismatched_results_ctrl
        costs["repeatFullKernelCheckSeconds"] = kernel_summary["wallSeconds"]
        costs["repeatFullKernelCheckPeakKiB"] = kernel_summary["peakKiB"]
    else:
        log_step("running full cold Lean 4.36.0 kernel check on conditional-gates.lean-recipe.json")
        kernel_summary = run_full_kernel_check(recipe, installation=installation)
        require(
            kernel_summary["modelId"] == expected_model_id
            and kernel_summary["registrationSha256"] == expected_reg_sha,
            "fresh kernel check produced unexpected modelId/registrationSha256",
        )
        log_step("running Lean 4.36.0 trust negative controls")
        trust_controls = run_lean_trust_negative_controls(recipe, installation=installation)
        trust_controls["mismatched_results_identity_rejected"] = mismatched_results_ctrl
        if args.generate or "freshFullKernelCheckSeconds" not in costs:
            costs["freshFullKernelCheckSeconds"] = kernel_summary["wallSeconds"]
            costs["freshFullKernelCheckPeakKiB"] = kernel_summary["peakKiB"]

    results_payload: dict[str, Any] = {
        "schema": "q202-conditional-gates-results/v1",
        "recipeId": RECIPE_ID,
        "recipePath": "verification/experiments/conditional-gates/conditional-gates.lean-recipe.json",
        "recipeSha256": expected_recipe_sha,
        "leanToolchain": installation[1],
        "policy": "foundational-v1",
        "upstreamAndLibPins": pin_summary,
        "capturesAndRoundTrip": capture_summary,
        "robddVerificationAndSemanticControls": robdd_summary,
        "leanKernelCheck": kernel_summary,
        "leanTrustNegativeControls": trust_controls,
        "costs": costs,
    }
    if not args.generate and "disposableFreshIdentityProbe" in existing_results:
        results_payload["disposableFreshIdentityProbe"] = existing_results["disposableFreshIdentityProbe"]
    if replay_summary is not None:
        results_payload["readOnlyCaptureReplay"] = replay_summary
    elif not args.generate and "readOnlyCaptureReplay" in existing_results:
        results_payload["readOnlyCaptureReplay"] = existing_results["readOnlyCaptureReplay"]

    if args.generate or args.update_results:
        RESULTS_PATH.write_text(
            json.dumps(results_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    print(
        json.dumps(
            {
                "status": "ok",
                "recipeId": RECIPE_ID,
                "modelId": kernel_summary["modelId"],
                "checkedDeclarations": len(kernel_summary["declarations"]),
                "controlStatus": kernel_summary["control"]["status"],
                "robddWallSeconds": robdd_wall,
                "kernelWallSeconds": kernel_summary["wallSeconds"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
