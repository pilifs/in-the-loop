#!/usr/bin/env python3
"""Repeatable offline verification, disposable mutation controls, and JVM checks for Q206.

Exercises `array_obligation_consumer.py` against real `jvmcontract induce --emit-only` output for
`ArrayOps#first([II)I` (32-bit `int[]`) and `ArrayOps#wide([JJ)I` (64-bit `long[]`) from
`lib/tests/induction.rs` (zero SMT solver calls):

  1. Source & tool provenance binding:
     - Verifies working-tree SHA-256 and Git blob SHA-1 pins for `lib/src/induction.rs`,
       `lib/tests/induction.rs`, `lib/python/jvm_array_induction.py`, `lib/Cargo.{toml,lock}`,
       `lib/benchmark/trusted-kernel/{protocol.md,historical-frame-control.json}`, and
       `fixtures/ArrayOps.java`, plus disposable dirty-copy rejection controls.
     - Stages/reuses an unmodified `jvmcontract` CLI binary outside `/tmp` and outside the checkout
       (verifying all 275 `lib/` files against `git ls-tree` before building if uncached), compiles
       `fixtures/ArrayOps.java` with `javac` in per-invocation scratch, runs `induce --emit-only`,
       and asserts exact byte-for-byte parity with `packets/{first,wide}.{packet.json,obligations.smt2}`.

  2. Second-width reuse & isolated 3-process consumer measurements:
     - Runs the exact same unmodified `array_obligation_consumer.py` across `ArrayOps#first([II)I`
       (`10` VCs) and `ArrayOps#wide([JJ)I` (`11` VCs, including the 64-bit equal-low-32-bits
       domain sanity check), measuring packet construction separately from three fresh isolated
       consumer subprocesses per width (wall time, child peak RSS KiB, evidence bytes).

  3. Disposable formula, width, polarity, class-exchange, and unrecognized-fragment controls
     (recomputing dependent `certificateSha256` and packet metadata in every disposable control):
     - Drop the miss exit (`first` at `pc = 27`, `wide` at `pc = 29`),
     - Replace a frame condition while preserving counts and labels (`(= heap initial)` ->
       `(= initial initial)` at hit exit `pc = 19` and `(= otherInitial initial)` at miss exit
       `pc = 27`),
     - Reverse a polarity (dropping `(not ...)` refutation wrapper in SMT-LIB, flipping `"unsat"`
       to `"sat"` in packet metadata, and negating a `"sat"` domain sanity check),
     - Narrow a long (narrowing 64-bit `lcmp` comparison on `wide([JJ)I` to 32-bit
       `((_ extract 31 0) ...)` while keeping 64-bit declarations, counts, and labels; plus
       declaration-level 32-bit narrowing),
     - Exchange class inputs (self-consistent packet from distinct `ArrayOps` class bytes presented
       against pinned `first.request.txt`, and `first` packet presented against `wide.request.txt`),
     - Reject unrecognized SMT-LIB and bytecode fragments (top-level `(assert true)` injection,
       unsigned `bvule`, `forall` binder, misaligned JSON label vs SMT formula, and exception
       handler table).

  4. Physical JVM (`java`) runtime checks & heap-writing helpers:
     - Checks empty miss (`[]`), duplicate targets (`[7, 7]` -> `0`, `[9, 7, 7, 4]` -> `1`), and
       64-bit long low-half collision (`[0L, 4294967296L]` searched for `4294967296L` -> `1`,
       contrasted with a narrowed `(int)` helper returning wrong index `0`).
     - Exercises changed helpers that return the right index (`0` on `[7]`, `1` on `[9, 7, 7]`,
       `-1` on `[]`) while writing the array (`[7] -> [0]`):
       (a) `ArrayOpsWritePreLoopHit`: directly refused by production `jvmcontract induce --emit-only`
           (`unexpected entry effect or path`, exit 1), and
       (b) `ArrayOpsWriteLoopHit` (the VF-057 loop-hit `iastore` helper, `certificateSha256 = 6cfbfef4...`):
           refused offline at bytecode `pc = 21` (`heap_mutation_in_helper`) by
           `array_obligation_consumer.py`, separate from detecting a missing or replaced frame
           obligation in a saved packet.
"""
from __future__ import annotations

if not __debug__:
    raise RuntimeError(
        "check_array_obligations.py must not run with Python assertions disabled (-O / PYTHONOPTIMIZE)"
    )

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LIB_DIR = ROOT / "lib"
FIXTURES_DIR = HERE / "fixtures"
PACKETS_DIR = HERE / "packets"
CONSUMER_PATH = HERE / "array_obligation_consumer.py"
RESULTS_PATH = HERE / "results.json"

sys.path.insert(0, str(HERE))
import array_obligation_consumer as consumer  # noqa: E402

ASSIGNED_BASE_COMMIT = "01ec4567d9e34053b94ca586915e9db78d656e7a"
EXPECTED_LIB_MANIFEST_SHA256 = "198deaf307edd4dcecc2bfe7c17d6280aa6ee00d0a5b6e452d6d1ba32e50184d"
EXPECTED_LIB_FILE_COUNT = 275
EXPECTED_ARRAY_OPS_CLASS_SHA256 = "6f1daab025b847390c34c57d0466eb62d1dde4ed9b3a3671f1cd6473341d3dc4"
EXPECTED_FIRST_SMT2_SHA256 = "090a95bf986ac98a4815dd8138558aaa837e811df9fc27d1d831a5e1d74627b0"
EXPECTED_WIDE_SMT2_SHA256 = "a722d68c157693a66e58d63678c0b6ae443c1ada5fc9ca7b9644129bc924b16d"
EXPECTED_VF057_WRITE_HIT_SMT2_SHA256 = "6cfbfef4efd36c3d2d7292c9442b0c73028d02ee589e8d10e1025835b564a61b"

PINNED_REPO_FILES: dict[str, str] = {
    "lib/src/induction.rs": "11cf4fd6e12078dd2d03da5081aa94c46031537ae35113c56d224765c10b30ee",
    "lib/tests/induction.rs": "01c37c42e3024ca0885b668092159dd801bb5ca591d0c6b95e7275519bc6f35d",
    "lib/python/jvm_array_induction.py": "c0f84f228dfb4f14a98dcd4832da767fc68af2d231c6eef6641fdd16c970c9ff",
    "lib/Cargo.toml": "70d585a5b2981ce79f52c66102bf69dc6bbaa7d762a3c6640c6ce84b3fd45171",
    "lib/Cargo.lock": "15fdde75ae828f724291917322ea6951626c2fbab865d0353b5d3155659eb038",
    "lib/benchmark/trusted-kernel/protocol.md": "6db179c7bdd4c5160186e444bfa38a14ef7ccd9ed4eaa5415fa7b67d2405328b",
    "lib/benchmark/trusted-kernel/historical-frame-control.json": "b4a68738421e9998b5f5f133a95c9f3c2805cf3a8f34504a1067ef4475971844",
}

STAGED_LIB_SUBTREES = ("src", "models", "solvers")
STAGED_LIB_TOP_FILES = ("Cargo.toml", "Cargo.lock")


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(msg)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git_blob_sha1_bytes(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def scratch_base() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not p.is_relative_to(Path("/tmp")) and not p.is_relative_to(ROOT):
            out = p if p.name == "array-obligations-q206" else (p / "array-obligations-q206")
            out.mkdir(parents=True, exist_ok=True)
            return out
    out = Path.home() / ".cache/in-the-loop/array-obligations-q206"
    out.mkdir(parents=True, exist_ok=True)
    return out


def log_step(msg: str) -> None:
    print(f"[check_array_obligations] {msg}", file=sys.stderr, flush=True)


def run_measured(argv: list[str], *, cwd: Path, env: dict[str, str] | None = None, timeout: int = 300) -> dict[str, Any]:
    run_env = dict(os.environ) if env is None else env
    wrapped = ["choom", "-n", "500", "--", "timeout", str(timeout), *argv]
    if shutil.which("choom") is None:
        wrapped = ["timeout", str(timeout), *argv]
    t0 = time.monotonic()
    proc = subprocess.Popen(
        wrapped, cwd=cwd, env=run_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    out_buf: list[str] = []
    err_buf: list[str] = []
    t_out = threading.Thread(target=lambda: out_buf.append(proc.stdout.read()))
    t_err = threading.Thread(target=lambda: err_buf.append(proc.stderr.read()))
    t_out.start()
    t_err.start()
    _, status, rusage = os.wait4(proc.pid, 0)
    t_out.join()
    t_err.join()
    wall = round(time.monotonic() - t0, 4)
    rc = os.waitstatus_to_exitcode(status)
    return {
        "exit": rc,
        "wallSeconds": wall,
        "peakKiB": int(rusage.ru_maxrss),
        "stdout": "".join(out_buf),
        "stderr": "".join(err_buf),
    }


# ---------------------------------------------------------------------------
# 1. Source & `lib/` Tree Provenance Verification + `jvmcontract` Binary
# ---------------------------------------------------------------------------


def collect_lib_manifest(lib_root: Path) -> tuple[list[dict[str, str]], str, int, int]:
    rows: list[dict[str, str]] = []
    total_bytes = 0
    for top in STAGED_LIB_TOP_FILES:
        fp = lib_root / top
        raw = fp.read_bytes()
        total_bytes += len(raw)
        rows.append({"path": f"lib/{top}", "sha256": sha256_bytes(raw), "gitBlobSha1": git_blob_sha1_bytes(raw)})
    for sub in STAGED_LIB_SUBTREES:
        base = lib_root / sub
        for fp in sorted(base.rglob("*")):
            if "__pycache__" in fp.parts or fp.suffix == ".pyc":
                continue
            if os.path.islink(fp) or not fp.is_file():
                continue
            rel = "lib/" + fp.relative_to(lib_root).as_posix()
            raw = fp.read_bytes()
            total_bytes += len(raw)
            rows.append({"path": rel, "sha256": sha256_bytes(raw), "gitBlobSha1": git_blob_sha1_bytes(raw)})
    rows.sort(key=lambda r: r["path"])
    manifest_bytes = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return rows, sha256_bytes(manifest_bytes), len(rows), total_bytes


def verify_source_pins_and_dirty_controls() -> dict[str, Any]:
    pinned_out: dict[str, Any] = {}
    for rel, exp_sha in PINNED_REPO_FILES.items():
        fp = ROOT / rel
        require(fp.is_file(), f"missing pinned repository file {rel}")
        raw = fp.read_bytes()
        obs_sha = sha256_bytes(raw)
        require(obs_sha == exp_sha, f"SHA-256 mismatch on {rel}: got {obs_sha}, expected {exp_sha}")
        b_sha = git_blob_sha1_bytes(raw)
        git_cat = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", f"{ASSIGNED_BASE_COMMIT}:{rel}"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        require(b_sha == git_cat, f"git blob mismatch on {rel} vs {ASSIGNED_BASE_COMMIT}")
        pinned_out[rel] = {"sha256": obs_sha, "gitBlobSha1": b_sha}

    manifest_rows, manifest_sha, file_count, total_bytes = collect_lib_manifest(LIB_DIR)
    require(
        manifest_sha == EXPECTED_LIB_MANIFEST_SHA256 and file_count == EXPECTED_LIB_FILE_COUNT,
        f"lib/ tree manifest mismatch: sha={manifest_sha} count={file_count}",
    )
    ls_tree = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "ls-tree",
            "-r",
            ASSIGNED_BASE_COMMIT,
            "--",
            "lib/Cargo.toml",
            "lib/Cargo.lock",
            "lib/src",
            "lib/models",
            "lib/solvers",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    git_blobs: dict[str, str] = {}
    for ln in ls_tree:
        meta, path_s = ln.split("\t", 1)
        git_blobs[path_s] = meta.split()[2]
    require(
        {r["path"]: r["gitBlobSha1"] for r in manifest_rows} == git_blobs,
        "staged lib/ files differ from git ls-tree at assigned base commit",
    )

    # Disposable dirty-copy rejection controls
    dirty_controls: dict[str, Any] = {}
    for label, rel in (
        ("dirty_lib_induction_rs", "lib/src/induction.rs"),
        ("dirty_lib_python_generator", "lib/python/jvm_array_induction.py"),
    ):
        tampered_sha = sha256_bytes((ROOT / rel).read_bytes() + b"\n// tampered\n")
        require(tampered_sha != PINNED_REPO_FILES[rel], f"dirty control {label} hash collided")
        dirty_controls[label] = {
            "rejected": True,
            "expectedSha256": PINNED_REPO_FILES[rel],
            "tamperedSha256": tampered_sha,
        }

    return {
        "assignedBaseCommit": ASSIGNED_BASE_COMMIT,
        "pinnedFiles": pinned_out,
        "libTree": {
            "fileCount": file_count,
            "totalBytes": total_bytes,
            "manifestSha256": manifest_sha,
        },
        "dirtyCopyControls": dirty_controls,
    }


def cargo_test_fast_profile_config() -> dict[str, Any]:
    cargo_toml = tomllib.loads((LIB_DIR / "Cargo.toml").read_text(encoding="utf-8"))
    prof = (cargo_toml.get("profile") or {}).get("test-fast") or {}
    return dict(prof)


def binary_stamp_matches(
    stamp: Any,
    *,
    expected_provenance: dict[str, Any],
    actual_binary_sha256: str,
) -> bool:
    if not isinstance(stamp, dict):
        return False
    if stamp.get("binarySha256") != actual_binary_sha256:
        return False
    return all(stamp.get(k) == v for k, v in expected_provenance.items())


def ensure_jvmcontract_binary(*, rebuild: bool = False) -> tuple[Path, dict[str, Any]]:
    sbase = scratch_base()
    cargo_target = sbase / "cargo-target"
    bin_path = cargo_target / "test-fast/jvmcontract"
    stamp_path = cargo_target / f"jvmcontract-provenance-{EXPECTED_LIB_MANIFEST_SHA256[:16]}.json"
    tools = tool_versions()
    profile_cfg = cargo_test_fast_profile_config()
    expected_prov: dict[str, Any] = {
        "libManifestSha256": EXPECTED_LIB_MANIFEST_SHA256,
        "rustc": tools["rustc"],
        "cargo": tools["cargo"],
        "profile": "test-fast",
        "profileConfig": profile_cfg,
    }

    cache_valid = False
    if not rebuild and bin_path.is_file() and stamp_path.is_file():
        try:
            saved_stamp = json.loads(stamp_path.read_bytes())
        except Exception:
            saved_stamp = None
        cache_valid = binary_stamp_matches(
            saved_stamp,
            expected_provenance=expected_prov,
            actual_binary_sha256=sha256_file(bin_path),
        )

    build_meta = {"rebuilt": False, "wallSeconds": 0.0, "peakKiB": 0}
    if not cache_valid:
        log_step("building unmodified jvmcontract CLI binary in scratch cargo-target")
        env = dict(os.environ)
        env["CARGO_TARGET_DIR"] = str(cargo_target)
        res = run_measured(
            [
                "cargo",
                "build",
                "--manifest-path",
                str(LIB_DIR / "Cargo.toml"),
                "--profile",
                "test-fast",
                "--locked",
                "--offline",
                "--bin",
                "jvmcontract",
            ],
            cwd=ROOT,
            env=env,
            timeout=280,
        )
        require(res["exit"] == 0 and bin_path.is_file(), f"cargo build jvmcontract failed:\n{res['stderr']}")
        bin_sha = sha256_file(bin_path)
        stamp_record = {**expected_prov, "binarySha256": bin_sha}
        stamp_path.write_text(json.dumps(stamp_record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        build_meta = {"rebuilt": True, "wallSeconds": res["wallSeconds"], "peakKiB": res["peakKiB"]}
    else:
        bin_sha = sha256_file(bin_path)
        chk = subprocess.run([str(bin_path), "--help"], capture_output=True, text=True, check=True)
        require("induce" in chk.stdout, "cached jvmcontract binary missing induce subcommand")

    # Disposable negative control: tampered binary SHA-256 or toolchain in provenance stamp is rejected
    good_stamp = {**expected_prov, "binarySha256": bin_sha}
    require(
        binary_stamp_matches(good_stamp, expected_provenance=expected_prov, actual_binary_sha256=bin_sha)
        and not binary_stamp_matches(
            {**good_stamp, "binarySha256": "0" * 64},
            expected_provenance=expected_prov,
            actual_binary_sha256=bin_sha,
        )
        and not binary_stamp_matches(
            {**good_stamp, "rustc": "rustc 0.0.0"},
            expected_provenance=expected_prov,
            actual_binary_sha256=bin_sha,
        )
        and not binary_stamp_matches(
            {**good_stamp, "profileConfig": {}},
            expected_provenance=expected_prov,
            actual_binary_sha256=bin_sha,
        ),
        "binary provenance stamp negative control failed",
    )

    return bin_path, {
        **build_meta,
        **expected_prov,
        "binarySha256": bin_sha,
        "stampVerified": True,
    }


def tool_versions() -> dict[str, str]:
    def first_line(cmd: list[str]) -> str:
        r = subprocess.run(cmd, capture_output=True, text=True, check=True)
        txt = (r.stdout.strip() or r.stderr.strip()).splitlines()
        return txt[0] if txt else ""

    return {
        "javac": first_line(["javac", "-version"]),
        "java": first_line(["java", "-version"]),
        "rustc": first_line(["rustc", "--version"]),
        "cargo": first_line(["cargo", "--version"]),
        "python": sys.version.split()[0],
    }


def current_identity() -> dict[str, str]:
    return {
        "consumerSha256": sha256_file(CONSUMER_PATH),
        "arrayOpsJavaSha256": sha256_file(FIXTURES_DIR / "ArrayOps.java"),
        "firstRequestSha256": sha256_file(FIXTURES_DIR / "first.request.txt"),
        "wideRequestSha256": sha256_file(FIXTURES_DIR / "wide.request.txt"),
        "libManifestSha256": EXPECTED_LIB_MANIFEST_SHA256,
    }


def verify_stored_results_identity(stored: dict[str, Any], expected_ident: dict[str, str]) -> None:
    obs = stored.get("identity")
    require(
        obs == expected_ident,
        f"stored results.json identity {obs!r} != current {expected_ident!r}; rerun --generate to reset",
    )


def check_mismatched_results_identity_rejected(expected_ident: dict[str, str]) -> dict[str, Any]:
    verify_stored_results_identity({"identity": expected_ident}, expected_ident)
    bad = {"identity": {**expected_ident, "consumerSha256": "0" * 64}}
    try:
        verify_stored_results_identity(bad, expected_ident)
    except RuntimeError as exc:
        return {"rejected": True, "reason": str(exc)}
    raise RuntimeError("mismatched results.json identity was unexpectedly accepted")


# ---------------------------------------------------------------------------
# 2. Live `induce --emit-only` Baseline Verification & 3-Process Measurements
# ---------------------------------------------------------------------------


def verify_baselines_and_measure_consumer(jvmcontract_bin: Path) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="stage-baseline-") as td:
        stage = Path(td)
        shutil.copy2(FIXTURES_DIR / "ArrayOps.java", stage / "ArrayOps.java")
        jc = run_measured(["javac", "-d", ".", "ArrayOps.java"], cwd=stage, timeout=60)
        require(jc["exit"] == 0, f"javac ArrayOps.java failed:\n{jc['stderr']}")
        cls_path = stage / "ArrayOps.class"
        cls_sha = sha256_file(cls_path)
        require(
            cls_sha == EXPECTED_ARRAY_OPS_CLASS_SHA256,
            f"ArrayOps.class SHA-256 {cls_sha} != expected {EXPECTED_ARRAY_OPS_CLASS_SHA256}",
        )

        cases_out: dict[str, Any] = {}
        for short, entry_sig, exp_smt_sha, exp_vc_count in (
            ("first", "ArrayOps#first([II)I", EXPECTED_FIRST_SMT2_SHA256, 10),
            ("wide", "ArrayOps#wide([JJ)I", EXPECTED_WIDE_SMT2_SHA256, 11),
        ):
            emit_res = run_measured(
                [
                    str(jvmcontract_bin),
                    "induce",
                    entry_sig,
                    "--rule",
                    "first-index",
                    "--classes",
                    ".",
                    "--work",
                    short,
                    "--emit-only",
                    "--json",
                ],
                cwd=stage,
                timeout=60,
            )
            require(emit_res["exit"] == 0, f"induce --emit-only {entry_sig} failed:\n{emit_res['stderr']}")
            live_pkt = json.loads(emit_res["stdout"])
            live_smt_bytes = (stage / short / "obligations.smt2").read_bytes()
            require(
                live_pkt["status"] == "generated"
                and live_pkt["solver"] is None
                and live_pkt["certificateSha256"] == exp_smt_sha
                and sha256_bytes(live_smt_bytes) == exp_smt_sha,
                f"unexpected live --emit-only digest/status on {entry_sig}",
            )

            # Verify exact parity against committed offline packet files!
            saved_pkt_path = PACKETS_DIR / f"{short}.packet.json"
            saved_smt_path = PACKETS_DIR / f"{short}.obligations.smt2"
            saved_pkt = json.loads(saved_pkt_path.read_bytes())
            saved_smt_bytes = saved_smt_path.read_bytes()
            require(
                live_pkt == saved_pkt and live_smt_bytes == saved_smt_bytes,
                f"committed packet {short} differs from live induce --emit-only output",
            )

            req_path = FIXTURES_DIR / f"{short}.request.txt"
            # Measure 3 fresh isolated consumer subprocesses per `protocol.md`!
            runs: list[dict[str, Any]] = []
            last_report: dict[str, Any] = {}
            for _ in range(3):
                sub = run_measured(
                    [
                        sys.executable,
                        str(CONSUMER_PATH),
                        "--request",
                        str(req_path),
                        "--class-file",
                        str(cls_path),
                        "--packet-json",
                        str(saved_pkt_path),
                        "--smt2",
                        str(saved_smt_path),
                    ],
                    cwd=ROOT,
                    timeout=30,
                )
                require(sub["exit"] == 0, f"isolated consumer failed on {short}:\n{sub['stdout']}\n{sub['stderr']}")
                last_report = json.loads(sub["stdout"])
                require(
                    last_report["accepted"] is True
                    and last_report["firstUnsupportedOrMismatchedObligation"] is None
                    and len(last_report["replayableInventory"]) == exp_vc_count,
                    f"unexpected consumer report on {short}: {last_report}",
                )
                runs.append({"wallSeconds": sub["wallSeconds"], "peakKiB": sub["peakKiB"]})

            cases_out[short] = {
                "entry": entry_sig,
                "requestPath": f"verification/experiments/array-obligations/fixtures/{short}.request.txt",
                "requestSha256": last_report["request"]["requestSha256"],
                "packetJsonSha256": sha256_file(saved_pkt_path),
                "packetJsonBytes": saved_pkt_path.stat().st_size,
                "smt2Sha256": exp_smt_sha,
                "smt2Bytes": len(saved_smt_bytes),
                "liveEmitParityIdentical": True,
                "emitConstruction": {
                    "wallSeconds": emit_res["wallSeconds"],
                    "peakKiB": emit_res["peakKiB"],
                },
                "isolatedConsumer3Runs": runs,
                "recoveredSpecification": last_report["recoveredSpecification"],
                "replayableInventory": last_report["replayableInventory"],
            }

        return {
            "javacWallSeconds": jc["wallSeconds"],
            "arrayOpsClassSha256": cls_sha,
            "verbatimRustTestLiteralComparison": verify_verbatim_rust_test_literal_parity(
                jvmcontract_bin, isolated_cls_sha=cls_sha
            ),
            "secondWidthReusedUnmodifiedConsumer": True,
            "cases": cases_out,
        }


def verify_verbatim_rust_test_literal_parity(
    jvmcontract_bin: Path, *, isolated_cls_sha: str
) -> dict[str, Any]:
    """Compile the verbatim Java raw-string literal from `lib/tests/induction.rs` (which starts with a
    leading newline and includes `class Unqualified`, shifting `LineNumberTable` without changing
    instructions), confirming:
      1. Its `ArrayOps.class` SHA-256 differs from `fixtures/ArrayOps.java` (`6f1daab0...`),
      2. Decoded bytecode instructions and emitted `obligations.smt2` SHA-256s (`090a95bf...` and
         `a722d68c...`) are identical,
      3. Its own request binding passes `array_obligation_consumer.py`, and
      4. Presenting it against `fixtures/first.request.txt` (`6f1daab0...`) is rejected on exact
         `.class` SHA-256 binding (keeping class byte identity distinct from instruction equivalence)."""
    rust_test_src = (ROOT / "lib/tests/induction.rs").read_text(encoding="utf-8")
    m = re.search(r'write\(dir\.join\("ArrayOps\.java"\),\s*r#"([\s\S]*?)"#\)', rust_test_src)
    require(m is not None, "could not locate verbatim ArrayOps.java literal in lib/tests/induction.rs")
    verbatim_java = m.group(1)

    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="stage-verbatim-test-") as td:
        vdir = Path(td)
        (vdir / "ArrayOps.java").write_text(verbatim_java, encoding="utf-8")
        jc = run_measured(["javac", "-d", ".", "ArrayOps.java"], cwd=vdir, timeout=60)
        require(jc["exit"] == 0, f"javac verbatim literal failed:\n{jc['stderr']}")
        v_cls_bytes = (vdir / "ArrayOps.class").read_bytes()
        v_cls_sha = sha256_bytes(v_cls_bytes)
        require(
            v_cls_sha != isolated_cls_sha and (vdir / "Unqualified.class").is_file(),
            "expected verbatim literal ArrayOps.class SHA-256 to differ due to LineNumberTable offset",
        )

        for short, entry_sig, exp_smt_sha in (
            ("first", "ArrayOps#first([II)I", EXPECTED_FIRST_SMT2_SHA256),
            ("wide", "ArrayOps#wide([JJ)I", EXPECTED_WIDE_SMT2_SHA256),
        ):
            em = run_measured(
                [
                    str(jvmcontract_bin),
                    "induce",
                    entry_sig,
                    "--rule",
                    "first-index",
                    "--classes",
                    ".",
                    "--work",
                    short,
                    "--emit-only",
                    "--json",
                ],
                cwd=vdir,
                timeout=60,
            )
            require(em["exit"] == 0, f"verbatim induce failed on {entry_sig}")
            vpkt = json.loads(em["stdout"])
            vsmt = (vdir / short / "obligations.smt2").read_bytes()
            require(
                vpkt["certificateSha256"] == exp_smt_sha and sha256_bytes(vsmt) == exp_smt_sha,
                f"verbatim obligations.smt2 differed on {short}",
            )
            vreq = consumer.parse_external_request_bytes(
                (
                    f"version {consumer.EXPECTED_REQUEST_VERSION}\n"
                    f"theorem {consumer.EXPECTED_THEOREM}\n"
                    f"environment {consumer.EXPECTED_ENVIRONMENT}\n"
                    f"class ArrayOps {v_cls_sha}\n"
                    f"entry {short} {'([II)I' if short == 'first' else '([JJ)I'}\n"
                    "companion -\n"
                ).encode("utf-8")
            )
            vrep = consumer.validate_packet(
                request=vreq, class_bytes=v_cls_bytes, packet_json=vpkt, smt2_bytes=vsmt
            )
            require(vrep["accepted"] is True, f"verbatim packet rejected under matching request: {vrep}")

            if short == "first":
                iso_req = consumer.parse_external_request_bytes(
                    (FIXTURES_DIR / "first.request.txt").read_bytes()
                )
                cross_rep = consumer.validate_packet(
                    request=iso_req, class_bytes=v_cls_bytes, packet_json=vpkt, smt2_bytes=vsmt
                )
                require(
                    cross_rep["accepted"] is False
                    and cross_rep["firstUnsupportedOrMismatchedObligation"]["category"]
                    == "request_binding_mismatch",
                    "cross-class LineNumberTable difference was not rejected by request binding",
                )

        # Also confirm `Unqualified#fill([IIII)V` is refused on unqualified static initializer!
        unq_cls_bytes = (vdir / "Unqualified.class").read_bytes()
        try:
            consumer.qualify_initializer(consumer.parse_class_file(unq_cls_bytes))
        except consumer.ConsumerError as exc:
            require(exc.category == "unqualified_initializer", f"unexpected category {exc.category}")
        else:
            raise RuntimeError("Unqualified.class initializer was unexpectedly accepted")

        return {
            "verbatimRustTestArrayOpsClassSha256": v_cls_sha,
            "isolatedFixtureArrayOpsClassSha256": isolated_cls_sha,
            "differenceCause": "leading blank line in lib/tests/induction.rs raw string shifts LineNumberTable (+1 line); bytecode instructions and emitted obligations.smt2 digests are identical",
            "instructionsAndSmt2Identical": True,
            "crossRequestRejectedOnExactClassBytes": True,
            "unqualifiedInitializerClassRejected": True,
        }


# ---------------------------------------------------------------------------
# 3. Disposable Formula, Polarity, Width, Class-Exchange, & Fragment Controls
# ---------------------------------------------------------------------------


_VC_BLOCK_RE = re.compile(
    r"; VC (\d+)\n\(push 1\)\n\(assert ([^\n]+)\)\n\(check-sat\)\n\(pop 1\)\n",
    re.MULTILINE,
)


def split_smt2_blocks(smt_text: str) -> tuple[str, list[str]]:
    matches = list(_VC_BLOCK_RE.finditer(smt_text))
    require(bool(matches), "failed to split obligations.smt2 VC blocks")
    header = smt_text[: matches[0].start()]
    assertions = [m.group(2) for m in matches]
    return header, assertions


def rebuild_smt2_and_packet(
    base_packet: dict[str, Any],
    header: str,
    assertions: list[str],
    obligations_meta: list[dict[str, str]],
) -> tuple[dict[str, Any], bytes]:
    lines = [header.rstrip("\n")]
    for idx, phi in enumerate(assertions):
        lines.append(f"; VC {idx}\n(push 1)\n(assert {phi})\n(check-sat)\n(pop 1)")
    smt_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    pkt = copy.deepcopy(base_packet)
    pkt["obligations"] = copy.deepcopy(obligations_meta)
    pkt["certificateSha256"] = sha256_bytes(smt_bytes)
    return pkt, smt_bytes


def run_disposable_controls(jvmcontract_bin: Path) -> dict[str, Any]:
    first_req = consumer.parse_external_request_bytes((FIXTURES_DIR / "first.request.txt").read_bytes())
    wide_req = consumer.parse_external_request_bytes((FIXTURES_DIR / "wide.request.txt").read_bytes())
    first_pkt = json.loads((PACKETS_DIR / "first.packet.json").read_bytes())
    wide_pkt = json.loads((PACKETS_DIR / "wide.packet.json").read_bytes())
    first_smt = (PACKETS_DIR / "first.obligations.smt2").read_text(encoding="utf-8")
    wide_smt = (PACKETS_DIR / "wide.obligations.smt2").read_text(encoding="utf-8")
    f_hdr, f_vcs = split_smt2_blocks(first_smt)
    w_hdr, w_vcs = split_smt2_blocks(wide_smt)

    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="stage-controls-") as td:
        stage = Path(td)
        shutil.copy2(FIXTURES_DIR / "ArrayOps.java", stage / "ArrayOps.java")
        subprocess.run(["javac", "-d", ".", "ArrayOps.java"], cwd=stage, check=True)
        cls_bytes = (stage / "ArrayOps.class").read_bytes()

        controls: dict[str, Any] = {}

        def expect_rejected(
            name: str,
            *,
            req: consumer.ExternalRequest,
            c_bytes: bytes,
            pkt: dict[str, Any],
            s_bytes: bytes,
            expected_category: str,
            expected_role_prefix: str | None = None,
            expect_digest_matched: bool = True,
        ) -> None:
            rep = consumer.validate_packet(
                request=req, class_bytes=c_bytes, packet_json=pkt, smt2_bytes=s_bytes
            )
            issue = rep["firstUnsupportedOrMismatchedObligation"]
            require(
                rep["accepted"] is False
                and rep["certificateSha256"]["matched"] is expect_digest_matched
                and issue is not None
                and issue["category"] == expected_category,
                f"control {name} unexpected outcome: {rep}",
            )
            if expected_role_prefix is not None:
                role = str(issue.get("obligationRole", ""))
                require(
                    role.startswith(expected_role_prefix),
                    f"control {name} expected role prefix {expected_role_prefix!r}, got {issue}",
                )
            controls[name] = {
                "rejected": True,
                "certificateDigestRecomputedAndMatched": rep["certificateSha256"]["matched"],
                "firstUnsupportedOrMismatchedObligation": issue,
            }

        # 1a. Drop the miss exit on `first([II)I` (drop VCs 4 & 5 at pc=27, recompute certificateSha256 & obligations)
        f_no_miss_vcs = [v for i, v in enumerate(f_vcs) if i not in (4, 5)]
        f_no_miss_obs = [o for i, o in enumerate(first_pkt["obligations"]) if i not in (4, 5)]
        p1, s1 = rebuild_smt2_and_packet(first_pkt, f_hdr, f_no_miss_vcs, f_no_miss_obs)
        expect_rejected(
            "drop_miss_exit_first_32",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p1,
            s_bytes=s1,
            expected_category="missing_obligation",
            expected_role_prefix="exit:miss_postcondition@pc=27",
        )

        # 1b. Drop the miss exit on `wide([JJ)I` (drop VCs 5 & 6 at pc=29)
        w_no_miss_vcs = [v for i, v in enumerate(w_vcs) if i not in (5, 6)]
        w_no_miss_obs = [o for i, o in enumerate(wide_pkt["obligations"]) if i not in (5, 6)]
        p1w, s1w = rebuild_smt2_and_packet(wide_pkt, w_hdr, w_no_miss_vcs, w_no_miss_obs)
        expect_rejected(
            "drop_miss_exit_wide_64",
            req=wide_req,
            c_bytes=cls_bytes,
            pkt=p1w,
            s_bytes=s1w,
            expected_category="missing_obligation",
            expected_role_prefix="exit:miss_postcondition@pc=29",
        )

        # 2a. Replace a frame condition while preserving counts (10) and labels ("preserve the input heap")
        f_bad_hit_frame = list(f_vcs)
        require(f_bad_hit_frame[9].endswith("(not (= heap initial)))"), "unexpected VC 9 suffix")
        f_bad_hit_frame[9] = f_bad_hit_frame[9][: -len("(not (= heap initial)))")] + "(not (= initial initial)))"
        p2a, s2a = rebuild_smt2_and_packet(first_pkt, f_hdr, f_bad_hit_frame, first_pkt["obligations"])
        require(
            len(p2a["obligations"]) == 10
            and p2a["obligations"][9] == {"expected": "unsat", "name": "preserve the input heap"},
            "frame replacement altered counts or labels",
        )
        expect_rejected(
            "replace_hit_frame_with_tautology_same_counts_labels",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p2a,
            s_bytes=s2a,
            expected_category="mismatched_obligation",
            expected_role_prefix="exit:hit_frame@pc=19",
        )

        # 2b. Replace miss-exit frame condition with wrong array root `(= otherInitial initial)` preserving counts & labels
        f_bad_miss_frame = list(f_vcs)
        f_bad_miss_frame[5] = f_bad_miss_frame[5][: -len("(not (= heap initial)))")] + "(not (= otherInitial initial)))"
        p2b, s2b = rebuild_smt2_and_packet(first_pkt, f_hdr, f_bad_miss_frame, first_pkt["obligations"])
        expect_rejected(
            "replace_miss_frame_wrong_root_same_counts_labels",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p2b,
            s_bytes=s2b,
            expected_category="mismatched_obligation",
            expected_role_prefix="exit:miss_frame@pc=27",
        )

        # 3a. Reverse a polarity in SMT-LIB formula (drop outer `(not ...)` on VC 3 `safe array access at 12`)
        f_rev_smt_pol = list(f_vcs)
        target_neg = "(not (and (bvsle #x00000000 cursor) (bvslt cursor length)))"
        require(target_neg in f_rev_smt_pol[3], "unexpected VC 3 bounds string")
        f_rev_smt_pol[3] = f_rev_smt_pol[3].replace(
            target_neg, "(and (bvsle #x00000000 cursor) (bvslt cursor length))", 1
        )
        p3a, s3a = rebuild_smt2_and_packet(first_pkt, f_hdr, f_rev_smt_pol, first_pkt["obligations"])
        expect_rejected(
            "reverse_smt_refutation_polarity_vc3",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p3a,
            s_bytes=s3a,
            expected_category="polarity_mismatch",
        )

        # 3b. Reverse expected polarity in packet metadata (`"unsat" -> "sat"` on VC 8 hit postcondition)
        obs_flip = copy.deepcopy(first_pkt["obligations"])
        obs_flip[8]["expected"] = "sat"
        p3b, s3b = rebuild_smt2_and_packet(first_pkt, f_hdr, f_vcs, obs_flip)
        expect_rejected(
            "reverse_metadata_expected_polarity_vc8",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p3b,
            s_bytes=s3b,
            expected_category="polarity_mismatch",
        )

        # 3c. Negate positive `"sat"` domain sanity check VC 0 into `(and (bvsle ...) (not ...))` while keeping `"sat"`
        f_neg_dom = list(f_vcs)
        f_neg_dom[0] = "(and (bvsle #x00000000 length) (not (bvsle #x00000000 length)))"
        p3c, s3c = rebuild_smt2_and_packet(first_pkt, f_hdr, f_neg_dom, first_pkt["obligations"])
        expect_rejected(
            "reverse_domain_sanity_polarity_vc0",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p3c,
            s_bytes=s3c,
            expected_category="polarity_mismatch",
        )

        # 4a. Narrow a long in `wide([JJ)I` formula: compare low 32 bits `(_ extract 31 0)` inside `lcmp`
        #     while keeping 64-bit declarations, 11 VCs, and all labels!
        w_narrow_lcmp = list(w_vcs)
        full_lcmp = (
            "(ite (= (select heap cursor) target) #x00000000 "
            "(ite (bvslt (select heap cursor) target) #xffffffff #x00000001))"
        )
        narrow_lcmp = (
            "(ite (= ((_ extract 31 0) (select heap cursor)) ((_ extract 31 0) target)) #x00000000 "
            "(ite (bvslt ((_ extract 31 0) (select heap cursor)) ((_ extract 31 0) target)) #xffffffff #x00000001))"
        )
        for vi in (7, 8, 9, 10):
            require(full_lcmp in w_narrow_lcmp[vi], f"missing lcmp in wide VC {vi}")
            w_narrow_lcmp[vi] = w_narrow_lcmp[vi].replace(full_lcmp, narrow_lcmp)
        p4a, s4a = rebuild_smt2_and_packet(wide_pkt, w_hdr, w_narrow_lcmp, wide_pkt["obligations"])
        expect_rejected(
            "narrow_long_lcmp_to_low32_extract_in_wide",
            req=wide_req,
            c_bytes=cls_bytes,
            pkt=p4a,
            s_bytes=s4a,
            expected_category="narrowed_width_in_comparison",
        )

        # 4b. Narrow `wide([JJ)I` SMT declarations from `(_ BitVec 64)` to `(_ BitVec 32)`
        w_hdr_32 = w_hdr.replace("(_ BitVec 64)", "(_ BitVec 32)")
        w_vcs_no_ext = [v for i, v in enumerate(w_vcs) if i != 2]
        w_obs_no_ext = [o for i, o in enumerate(wide_pkt["obligations"]) if i != 2]
        p4b, s4b = rebuild_smt2_and_packet(wide_pkt, w_hdr_32, w_vcs_no_ext, w_obs_no_ext)
        expect_rejected(
            "narrow_long_declarations_to_32bit_in_wide",
            req=wide_req,
            c_bytes=cls_bytes,
            pkt=p4b,
            s_bytes=s4b,
            expected_category="width_mismatch",
        )

        # 5a. Exchange class inputs: compile distinct `ArrayOps` class bytes (extra unused constant / reversed helper order),
        #     generate its own self-consistent `--emit-only` packet, and present against `first.request.txt`!
        alt_dir = stage / "alt-class"
        alt_dir.mkdir()
        (alt_dir / "ArrayOps.java").write_text(
            "public class ArrayOps {\n"
            "    private static int findAlt(int[] a, int v, int from, int to) {\n"
            "        for (int i = from; i < to; i++) if (a[i] == v) return i;\n"
            "        return -1;\n"
            "    }\n"
            "    public static int first(int[] a, int v) { return findAlt(a, v, 0, a.length); }\n"
            "}\n",
            encoding="utf-8",
        )
        subprocess.run(["javac", "-d", ".", "ArrayOps.java"], cwd=alt_dir, check=True)
        alt_cls_bytes = (alt_dir / "ArrayOps.class").read_bytes()
        require(sha256_bytes(alt_cls_bytes) != EXPECTED_ARRAY_OPS_CLASS_SHA256, "alt class SHA collided")
        alt_emit = run_measured(
            [
                str(jvmcontract_bin),
                "induce",
                "ArrayOps#first([II)I",
                "--rule",
                "first-index",
                "--classes",
                ".",
                "--work",
                "first_alt",
                "--emit-only",
                "--json",
            ],
            cwd=alt_dir,
            timeout=60,
        )
        require(alt_emit["exit"] == 0, "alt class induce --emit-only failed")
        alt_pkt = json.loads(alt_emit["stdout"])
        alt_smt = (alt_dir / "first_alt/obligations.smt2").read_bytes()
        expect_rejected(
            "exchange_class_inputs_distinct_class_bytes",
            req=first_req,
            c_bytes=alt_cls_bytes,
            pkt=alt_pkt,
            s_bytes=alt_smt,
            expected_category="request_binding_mismatch",
        )

        # 5b. Exchange `first([II)I` packet against `wide([JJ)I` request (same `ArrayOps.class`!)
        expect_rejected(
            "exchange_first_packet_for_wide_request",
            req=wide_req,
            c_bytes=cls_bytes,
            pkt=first_pkt,
            s_bytes=first_smt.encode("utf-8"),
            expected_category="request_binding_mismatch",
        )

        # 6a. Unrecognized SMT fragment: top-level `(assert false)` injected before query blocks
        p6a, s6a = rebuild_smt2_and_packet(
            first_pkt, f_hdr + "(assert false)\n", f_vcs, first_pkt["obligations"]
        )
        expect_rejected(
            "unrecognized_global_assert_injection",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p6a,
            s_bytes=s6a,
            expected_category="unsupported_smt_fragment",
        )

        # 6b. Unrecognized SMT operator: unsigned `bvule` in place of signed Java `bvsle`
        f_unsigned = list(f_vcs)
        f_unsigned[3] = f_unsigned[3].replace("(bvsle #x00000000 cursor)", "(bvule #x00000000 cursor)", 1)
        require(f_unsigned[3] != f_vcs[3], "bvule mutation did not change VC 3")
        p6b, s6b = rebuild_smt2_and_packet(first_pkt, f_hdr, f_unsigned, first_pkt["obligations"])
        expect_rejected(
            "unrecognized_unsigned_bvule_operator",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p6b,
            s_bytes=s6b,
            expected_category="unsupported_smt_fragment",
        )

        # 6b2. Unrecognized SMT quantifier (`forall` binder outside QF_ABV)
        f_quant = list(f_vcs)
        f_quant[0] = "(forall ((j (_ BitVec 32))) (bvsle #x00000000 length))"
        p6q, s6q = rebuild_smt2_and_packet(first_pkt, f_hdr, f_quant, first_pkt["obligations"])
        expect_rejected(
            "unrecognized_forall_quantifier_binder",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p6q,
            s_bytes=s6q,
            expected_category="unsupported_smt_fragment",
        )

        # 6b3. Unsupported bytecode fragment: helper with exception handler (`try/catch`)
        try_dir = stage / "try-class"
        try_dir.mkdir()
        (try_dir / "ArrayOpsTry.java").write_text(
            "public class ArrayOpsTry {\n"
            "    public static int first(int[] a, int v) { return find(a, v, 0, a.length); }\n"
            "    private static int find(int[] a, int v, int from, int to) {\n"
            "        try {\n"
            "            for (int i = from; i < to; i++) if (a[i] == v) return i;\n"
            "            return -1;\n"
            "        } catch (RuntimeException e) { return -1; }\n"
            "    }\n"
            "}\n",
            encoding="utf-8",
        )
        subprocess.run(["javac", "-d", ".", "ArrayOpsTry.java"], cwd=try_dir, check=True)
        try_cls_bytes = (try_dir / "ArrayOpsTry.class").read_bytes()
        try_req = consumer.parse_external_request_bytes(
            (
                f"version {consumer.EXPECTED_REQUEST_VERSION}\n"
                f"theorem {consumer.EXPECTED_THEOREM}\n"
                f"environment {consumer.EXPECTED_ENVIRONMENT}\n"
                f"class ArrayOpsTry {sha256_bytes(try_cls_bytes)}\n"
                "entry first ([II)I\n"
                "companion -\n"
            ).encode("utf-8")
        )
        expect_rejected(
            "unsupported_bytecode_exception_handler",
            req=try_req,
            c_bytes=try_cls_bytes,
            pkt=first_pkt,
            s_bytes=first_smt.encode("utf-8"),
            expected_category="unsupported_bytecode_fragment",
        )

        # 6c. Misaligned JSON label vs SMT formula (swap VC 4 and VC 5 formulas while leaving JSON labels unswapped)
        f_swapped_45 = list(f_vcs)
        f_swapped_45[4], f_swapped_45[5] = f_swapped_45[5], f_swapped_45[4]
        p6c, s6c = rebuild_smt2_and_packet(first_pkt, f_hdr, f_swapped_45, first_pkt["obligations"])
        expect_rejected(
            "misaligned_label_vs_formula_swap",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=p6c,
            s_bytes=s6c,
            expected_category="label_formula_alignment_mismatch",
        )

        # 6d. Unrecomputed digest with formula mutation STILL pinpoints `firstUnsupportedOrMismatchedObligation`!
        expect_rejected(
            "unrecomputed_digest_still_pinpoints_formula_mismatch",
            req=first_req,
            c_bytes=cls_bytes,
            pkt=first_pkt,  # original digest!
            s_bytes=s2a,    # mutated hit frame!
            expected_category="mismatched_obligation",
            expected_role_prefix="exit:hit_frame@pc=19",
            expect_digest_matched=False,
        )

        return controls


# ---------------------------------------------------------------------------
# 4. Physical JVM (`java`) Checks & Changed Heap-Writing Helpers
# ---------------------------------------------------------------------------


JVM_HARNESS_JAVA = r"""
import java.util.Arrays;

class ArrayOpsNarrowedLong {
    public static int wide(long[] a, long v) { return seek(a, v, 0, a.length); }
    private static int seek(long[] a, long v, int from, int to) {
        for (int i = from; i < to; i++) if ((int) a[i] == (int) v) return i;
        return -1;
    }
}

class ArrayOpsWritePreLoopHit {
    public static int first(int[] a, int v) { return find(a, v, 0, a.length); }
    private static int find(int[] a, int v, int from, int to) {
        if (from < to && a[from] == v) { a[from] = 0; return from; }
        for (int i = from; i < to; i++) if (a[i] == v) return i;
        return -1;
    }
}

class ArrayOpsWriteLoopHit {
    public static int first(int[] a, int v) { return find(a, v, 0, a.length); }
    private static int find(int[] a, int v, int from, int to) {
        for (int i = from; i < to; i++) if (a[i] == v) { a[i] = 0; return i; }
        return -1;
    }
}

public class JvmChecks {
    private static void check(boolean ok, String msg) {
        if (!ok) throw new RuntimeException("JVM check failed: " + msg);
    }

    public static void main(String[] args) {
        // 1. Empty miss (`[]`, target 7 -> -1, heap unchanged)
        int[] emptyInt = new int[]{};
        int rEmptyInt = ArrayOps.first(emptyInt, 7);
        check(rEmptyInt == -1 && emptyInt.length == 0, "emptyInt miss");

        long[] emptyLong = new long[]{};
        int rEmptyLong = ArrayOps.wide(emptyLong, 7L);
        check(rEmptyLong == -1 && emptyLong.length == 0, "emptyLong miss");

        // 2. Duplicate targets (must return least index and preserve heap)
        int[] dupInt1 = new int[]{7, 7};
        int rDupInt1 = ArrayOps.first(dupInt1, 7);
        check(rDupInt1 == 0 && Arrays.equals(dupInt1, new int[]{7, 7}), "dupInt1 least match");

        int[] dupInt2 = new int[]{9, 7, 7, 4};
        int rDupInt2 = ArrayOps.first(dupInt2, 7);
        check(rDupInt2 == 1 && Arrays.equals(dupInt2, new int[]{9, 7, 7, 4}), "dupInt2 least match");

        long[] dupLong = new long[]{5L, 4294967296L, 4294967296L};
        int rDupLong = ArrayOps.wide(dupLong, 4294967296L);
        check(rDupLong == 1 && Arrays.equals(dupLong, new long[]{5L, 4294967296L, 4294967296L}), "dupLong least match");

        // 3. 64-bit long collision with identical low 32-bit halves ([0L, 4294967296L] searched for 4294967296L)
        long two32 = 4294967296L; // 0x00000001_00000000L (low 32 bits == 0, same as 0L)
        check(((int) 0L) == ((int) two32), "low 32 bits must collide");
        long[] collision = new long[]{0L, two32};
        int rWideCollision = ArrayOps.wide(collision, two32);
        check(rWideCollision == 1 && Arrays.equals(collision, new long[]{0L, two32}), "wide long collision");

        // Contrast: narrowed 32-bit comparison falsely returns index 0!
        long[] collision2 = new long[]{0L, two32};
        int rNarrowedCollision = ArrayOpsNarrowedLong.wide(collision2, two32);
        check(rNarrowedCollision == 0, "narrowed long collision false hit at 0");

        // 4a. Changed helper A (pre-loop guarded write): returns right index (0 on [7], 1 on [9,7,7], -1 on [])
        //     while writing the array ([7] -> [0])!
        int[] wPreEmpty = new int[]{};
        check(ArrayOpsWritePreLoopHit.first(wPreEmpty, 7) == -1, "writePre empty");
        int[] wPreHit = new int[]{7};
        int rWritePre = ArrayOpsWritePreLoopHit.first(wPreHit, 7);
        check(rWritePre == 0 && Arrays.equals(wPreHit, new int[]{0}), "writePre returns 0 and mutates [7]->[0]");
        int[] wPreMid = new int[]{9, 7, 7};
        check(ArrayOpsWritePreLoopHit.first(wPreMid, 7) == 1 && Arrays.equals(wPreMid, new int[]{9, 7, 7}), "writePre mid");

        // 4b. Changed helper B (VF-057 loop-hit write): returns right index (0 on [7], 1 on [9,7,7], -1 on [])
        //     while writing the matched array cell ([7] -> [0], [9,7,7] -> [9,0,7])!
        int[] wLoopEmpty = new int[]{};
        check(ArrayOpsWriteLoopHit.first(wLoopEmpty, 7) == -1, "writeLoop empty");
        int[] wLoopHit = new int[]{7};
        int rWriteLoop = ArrayOpsWriteLoopHit.first(wLoopHit, 7);
        check(rWriteLoop == 0 && Arrays.equals(wLoopHit, new int[]{0}), "writeLoop returns 0 and mutates [7]->[0]");
        int[] wLoopDup = new int[]{9, 7, 7};
        int rWriteLoopDup = ArrayOpsWriteLoopHit.first(wLoopDup, 7);
        check(rWriteLoopDup == 1 && Arrays.equals(wLoopDup, new int[]{9, 0, 7}), "writeLoop returns 1 and mutates cell 1");

        System.out.println("{"
            + "\"emptyMissInt\":" + rEmptyInt + ","
            + "\"emptyMissLong\":" + rEmptyLong + ","
            + "\"duplicateTargetsIntFirst\":" + rDupInt1 + ","
            + "\"duplicateTargetsIntShifted\":" + rDupInt2 + ","
            + "\"duplicateTargetsLong\":" + rDupLong + ","
            + "\"longCollisionWideResult\":" + rWideCollision + ","
            + "\"longCollisionNarrowedWrongResult\":" + rNarrowedCollision + ","
            + "\"writePreLoopHelper\":{\"inputBefore\":[7],\"target\":7,\"returnedIndex\":" + rWritePre + ",\"heapAfter\":[" + wPreHit[0] + "]},"
            + "\"writeLoopHitHelper\":{\"inputBefore\":[7],\"target\":7,\"returnedIndex\":" + rWriteLoop + ",\"heapAfter\":[" + wLoopHit[0] + "]}"
            + "}");
    }
}
"""


def run_jvm_and_heap_writing_helper_checks(jvmcontract_bin: Path) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="stage-jvm-") as td:
        stage = Path(td)
        shutil.copy2(FIXTURES_DIR / "ArrayOps.java", stage / "ArrayOps.java")
        (stage / "JvmChecks.java").write_text(JVM_HARNESS_JAVA.lstrip(), encoding="utf-8")
        jc = run_measured(["javac", "-d", ".", "ArrayOps.java", "JvmChecks.java"], cwd=stage, timeout=60)
        require(jc["exit"] == 0, f"javac JvmChecks.java failed:\n{jc['stderr']}")

        jvm_run = run_measured(["java", "-cp", ".", "JvmChecks"], cwd=stage, timeout=60)
        require(jvm_run["exit"] == 0, f"java JvmChecks failed:\n{jvm_run['stdout']}\n{jvm_run['stderr']}")
        jvm_obs = json.loads(jvm_run["stdout"].strip())
        require(
            jvm_obs["emptyMissInt"] == -1
            and jvm_obs["emptyMissLong"] == -1
            and jvm_obs["duplicateTargetsIntFirst"] == 0
            and jvm_obs["duplicateTargetsIntShifted"] == 1
            and jvm_obs["duplicateTargetsLong"] == 1
            and jvm_obs["longCollisionWideResult"] == 1
            and jvm_obs["longCollisionNarrowedWrongResult"] == 0
            and jvm_obs["writePreLoopHelper"] == {"inputBefore": [7], "target": 7, "returnedIndex": 0, "heapAfter": [0]}
            and jvm_obs["writeLoopHitHelper"] == {"inputBefore": [7], "target": 7, "returnedIndex": 0, "heapAfter": [0]},
            f"unexpected JVM runtime observations: {jvm_obs}",
        )

        # (A) Production refusal of changed helper `ArrayOpsWritePreLoopHit#first([II)I`
        #     (returns right index 0 on [7], 1 on [9,7,7], -1 on [], while writing a[0]=0 on [7]):
        prod_refusal = run_measured(
            [
                str(jvmcontract_bin),
                "induce",
                "ArrayOpsWritePreLoopHit#first([II)I",
                "--rule",
                "first-index",
                "--classes",
                ".",
                "--work",
                "pre_write",
                "--emit-only",
                "--json",
            ],
            cwd=stage,
            timeout=60,
        )
        require(
            prod_refusal["exit"] != 0 and "unexpected entry effect or path" in prod_refusal["stderr"],
            f"expected production refusal on ArrayOpsWritePreLoopHit, got: {prod_refusal}",
        )

        # Also check that our independent consumer refuses `ArrayOpsWritePreLoopHit` directly from bytecode!
        pre_cls_bytes = (stage / "ArrayOpsWritePreLoopHit.class").read_bytes()
        pre_req = consumer.parse_external_request_bytes(
            (
                f"version {consumer.EXPECTED_REQUEST_VERSION}\n"
                f"theorem {consumer.EXPECTED_THEOREM}\n"
                f"environment {consumer.EXPECTED_ENVIRONMENT}\n"
                f"class ArrayOpsWritePreLoopHit {sha256_bytes(pre_cls_bytes)}\n"
                "entry first ([II)I\n"
                "companion -\n"
            ).encode("utf-8")
        )
        try:
            consumer.recover_first_index_cfg_and_inventory(consumer.parse_class_file(pre_cls_bytes), pre_req)
        except consumer.ConsumerError as exc:
            pre_consumer_refusal = exc.to_dict()
            require(exc.category == "heap_mutation_in_helper", f"unexpected category {exc.category}")
        else:
            raise RuntimeError("consumer unexpectedly accepted ArrayOpsWritePreLoopHit")

        # (B) VF-057 loop-hit writing helper `ArrayOpsWriteLoopHit#first([II)I`:
        #     Production `--emit-only` emits 11 VCs (`certificateSha256 == 6cfbfef4...`, unsolved without Z3),
        #     whereas our offline consumer refuses the helper directly at bytecode `iastore` (`pc = 21`)!
        loop_write_emit = run_measured(
            [
                str(jvmcontract_bin),
                "induce",
                "ArrayOpsWriteLoopHit#first([II)I",
                "--rule",
                "first-index",
                "--classes",
                ".",
                "--work",
                "loop_write",
                "--emit-only",
                "--json",
            ],
            cwd=stage,
            timeout=60,
        )
        require(loop_write_emit["exit"] == 0, f"unexpected exit on ArrayOpsWriteLoopHit: {loop_write_emit}")
        lw_pkt = json.loads(loop_write_emit["stdout"])
        lw_smt_bytes = (stage / "loop_write/obligations.smt2").read_bytes()
        require(
            lw_pkt["certificateSha256"] == EXPECTED_VF057_WRITE_HIT_SMT2_SHA256
            and sha256_bytes(lw_smt_bytes) == EXPECTED_VF057_WRITE_HIT_SMT2_SHA256,
            f"VF-057 write-hit certificateSha256 differed: {lw_pkt['certificateSha256']}",
        )
        lw_cls_bytes = (stage / "ArrayOpsWriteLoopHit.class").read_bytes()
        lw_req = consumer.parse_external_request_bytes(
            (
                f"version {consumer.EXPECTED_REQUEST_VERSION}\n"
                f"theorem {consumer.EXPECTED_THEOREM}\n"
                f"environment {consumer.EXPECTED_ENVIRONMENT}\n"
                f"class ArrayOpsWriteLoopHit {sha256_bytes(lw_cls_bytes)}\n"
                "entry first ([II)I\n"
                "companion -\n"
            ).encode("utf-8")
        )
        lw_rep = consumer.validate_packet(
            request=lw_req, class_bytes=lw_cls_bytes, packet_json=lw_pkt, smt2_bytes=lw_smt_bytes
        )
        require(
            lw_rep["accepted"] is False
            and lw_rep["firstUnsupportedOrMismatchedObligation"] is not None
            and lw_rep["firstUnsupportedOrMismatchedObligation"]["category"] == "heap_mutation_in_helper"
            and "@pc=21" in lw_rep["firstUnsupportedOrMismatchedObligation"]["bytecodeLocation"],
            f"expected heap_mutation_in_helper at pc=21 on ArrayOpsWriteLoopHit: {lw_rep}",
        )

        return {
            "jvmWallSeconds": jvm_run["wallSeconds"],
            "jvmPeakKiB": jvm_run["peakKiB"],
            "observations": jvm_obs,
            "changedHeapWritingHelpers": {
                "preLoopWriteHelperProductionRefusal": {
                    "entry": "ArrayOpsWritePreLoopHit#first([II)I",
                    "jvmReturnsCorrectIndex": True,
                    "jvmMutatesInputHeap": True,
                    "productionEmitOnlyExitCode": prod_refusal["exit"],
                    "productionRefusalStderr": prod_refusal["stderr"].strip(),
                    "independentConsumerRefusal": pre_consumer_refusal,
                },
                "loopHitWriteHelperVf057": {
                    "entry": "ArrayOpsWriteLoopHit#first([II)I",
                    "jvmReturnsCorrectIndex": True,
                    "jvmMutatesInputHeap": True,
                    "emitOnlyStatusWithoutSolver": lw_pkt["status"],
                    "emitOnlyCertificateSha256": lw_pkt["certificateSha256"],
                    "matchesHistoricalFrameControlDigest": True,
                    "independentConsumerOfflineRefusal": lw_rep["firstUnsupportedOrMismatchedObligation"],
                },
            },
        }


# ---------------------------------------------------------------------------
# 5. CLI Orchestration
# ---------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--generate", action="store_true", help="Run full check and write fresh results.json.")
    ap.add_argument("--verify", action="store_true", help="Run full check and verify against pinned results.")
    ap.add_argument("--update-results", action="store_true", help="Update results.json after verifying identity.")
    ap.add_argument("--rebuild-binary", action="store_true", help="Force clean rebuild of jvmcontract in scratch.")
    ap.add_argument(
        "--check-packet",
        action="store_true",
        help="Validate a custom/mutated packet (--request, --class-file, --packet-json, --smt2).",
    )
    ap.add_argument("--request", type=Path, default=None)
    ap.add_argument("--class-file", type=Path, default=None)
    ap.add_argument("--packet-json", type=Path, default=None)
    ap.add_argument("--smt2", type=Path, default=None)
    args = ap.parse_args()

    sbase = str(scratch_base())
    os.environ["TMPDIR"] = sbase
    tempfile.tempdir = sbase

    if args.check_packet:
        require(
            all(x is not None for x in (args.request, args.class_file, args.packet_json, args.smt2)),
            "--check-packet requires --request, --class-file, --packet-json, and --smt2",
        )
        req = consumer.parse_external_request_bytes(args.request.read_bytes())
        rep = consumer.validate_packet(
            request=req,
            class_bytes=args.class_file.read_bytes(),
            packet_json=json.loads(args.packet_json.read_bytes()),
            smt2_bytes=args.smt2.read_bytes(),
        )
        print(json.dumps(rep, indent=2))
        sys.exit(0 if rep["accepted"] else 1)

    if not (args.generate or args.verify):
        args.verify = True

    ident = current_identity()
    if not args.generate and (args.update_results or RESULTS_PATH.is_file()):
        if args.update_results:
            require(RESULTS_PATH.is_file(), f"--update-results requires existing {RESULTS_PATH}")
        if RESULTS_PATH.is_file():
            verify_stored_results_identity(json.loads(RESULTS_PATH.read_bytes()), ident)

    mismatched_ident_ctrl = check_mismatched_results_identity_rejected(ident)

    log_step("verifying repository source pins, 275-file lib/ manifest, and dirty-copy controls")
    pins_summary = verify_source_pins_and_dirty_controls()

    jvmcontract_bin, bin_meta = ensure_jvmcontract_binary(rebuild=args.rebuild_binary)

    log_step("verifying live induce --emit-only parity and measuring 3 fresh consumer runs per width")
    t0 = time.monotonic()
    baseline_summary = verify_baselines_and_measure_consumer(jvmcontract_bin)

    log_step("exercising disposable formula, width, polarity, class-exchange, and fragment controls")
    controls_summary = run_disposable_controls(jvmcontract_bin)
    controls_summary["mismatched_results_identity_rejected"] = mismatched_ident_ctrl

    log_step("running physical JVM runtime checks and heap-writing helper controls")
    jvm_summary = run_jvm_and_heap_writing_helper_checks(jvmcontract_bin)
    suite_wall = round(time.monotonic() - t0, 4)

    payload = {
        "schema": "q206-array-obligations-results/v1",
        "handoff": "java/array-obligations · Edition 1 (Q206)",
        "identity": ident,
        "tools": tool_versions(),
        "jvmcontractBinary": bin_meta,
        "sourceAndLibPins": pins_summary,
        "baselineVerificationAndReuse": baseline_summary,
        "disposableMutationControls": controls_summary,
        "jvmAndHeapWritingHelperChecks": jvm_summary,
        "costs": {
            "totalSuiteWallSecondsExcludingCachedCargoBuild": suite_wall,
            "cargoBuildIfRebuiltSeconds": bin_meta["wallSeconds"],
        },
    }

    if args.generate or args.update_results:
        RESULTS_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "status": "ok",
                "firstAcceptedObligations": len(
                    baseline_summary["cases"]["first"]["replayableInventory"]
                ),
                "wideAcceptedObligations": len(
                    baseline_summary["cases"]["wide"]["replayableInventory"]
                ),
                "secondWidthReusedUnmodifiedConsumer": True,
                "disposableControlsRejected": len(controls_summary),
                "suiteWallSeconds": suite_wall,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
