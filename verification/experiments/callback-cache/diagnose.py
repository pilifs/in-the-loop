#!/usr/bin/env python3
"""Reproducible Q180 diagnostic: Can changing only a callback leave a cached Java proof standing?

Evaluates the two Q180 scalar-property callback hypotheses (`objects_hashcode` and
`method_ref_supplier`) alongside three required controls (`direct_dispatch`,
`unrelated_edit`, and `unchanged_repeat`) in isolated scratch directories outside
`/tmp` and outside the checkout, with zero edits to production code or existing
fixtures.

Separates every route across five axes:
1. Physical JVM behavior on separately compiled builds A and B (fresh JVM process per run).
2. Static dependency coverage: independent JVMS §4 bytecode + BootstrapMethods derivation
   versus production `jvmcontract::closure::closure` parts.
3. Change impact: production `jvmcontract impact --json` and `impact::impact`.
4. Native cache eligibility & key projection: `jvmcontract gaps --json`,
   `reuse::property_claim`, `spec::cache::key`, and independent Python key recomputation.
5. Warm versus cold verdicts (`--probe ROUTE`): four fresh-process `jvmcontract prove`
   runs (`a_cold`, `a_repeat`, `b_warm`, `b_cold`), strictly enforcing the prescribed
   `systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300`
   wrapper without unscoped fallback. Matching closures/keys alone never count as stale
   verification when the scoped solver probe has not run.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
STATIC_INSPECTOR_RS = HERE / "static_inspector.rs"
RESULTS_PATH = HERE / "results.json"

PROJECTION_HEADER = "jvmcontract canonical claim, projection 1"
BASE_COMMIT = "eade98198b2824190c5d5251d51e54ccf634721f"
PRIOR_Q126_REF = "a023b60355d13a207a03cd0064baa742760873d9"
Q126_FINAL_COMMIT = "23f9dfc78842"
Q142_CLOSED_COMMIT = "cf40e52d72427203a01540aa07014b90aab49e8b"

PINNED_LIB_FILES = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/closure.rs",
    "lib/src/reuse.rs",
    "lib/src/property.rs",
    "lib/src/impact.rs",
    "lib/src/proof_cache.rs",
    "lib/src/classpath.rs",
    "lib/src/spec/cache.rs",
)

SYSTEMD_SCOPE_PREFIX = [
    "systemd-run",
    "--user",
    "--scope",
    "-q",
    "-p",
    "MemoryMax=4G",
    "-p",
    "MemorySwapMax=0",
    "choom",
    "-n",
    "500",
    "--",
    "timeout",
    "300",
]

SCRUBBED_ENV_KEYS = (
    "CLASSPATH",
    "JAVA_TOOL_OPTIONS",
    "JDK_JAVA_OPTIONS",
    "_JAVA_OPTIONS",
    "JVMCONTRACT_TRANSCRIPTS",
    "JVMCONTRACT_JAR_RELEASE",
    "JVMCONTRACT_CLASS_OBSERVATIONS",
)


@dataclass(frozen=True)
class RouteSpec:
    route_id: str
    kind: str  # "hypothesis" | "control"
    summary: str
    target: str
    method_name: str
    descriptor: str
    assert_expr: str
    witness_inputs: tuple[int, ...]
    sources_a: dict[str, str]
    sources_b: dict[str, str]
    extra_jvm_checks: tuple[tuple[str, str], ...] = ()


ROUTES: dict[str, RouteSpec] = {
    "objects_hashcode": RouteSpec(
        route_id="objects_hashcode",
        kind="hypothesis",
        summary=(
            "Static method cb.HashCaller.m(int n) returns java.util.Objects.hashCode(new K(n)), "
            "where K stores n in a final int field and only K.hashCode() changes from n to n + 1."
        ),
        target="cb.HashCaller#m",
        method_name="m",
        descriptor="(I)I",
        assert_expr="result == n",
        witness_inputs=(5, 0, -1),
        sources_a={
            "cb/K.java": (
                "package cb;\n"
                "final class K {\n"
                "    final int n;\n"
                "    K(int n) { this.n = n; }\n"
                "    @Override public int hashCode() { return n; }\n"
                "}\n"
            ),
            "cb/HashCaller.java": (
                "package cb;\n"
                "public final class HashCaller {\n"
                "    public static int m(int n) {\n"
                "        return java.util.Objects.hashCode(new K(n));\n"
                "    }\n"
                "}\n"
            ),
        },
        sources_b={
            "cb/K.java": (
                "package cb;\n"
                "final class K {\n"
                "    final int n;\n"
                "    K(int n) { this.n = n; }\n"
                "    @Override public int hashCode() { return n + 1; }\n"
                "}\n"
            ),
            "cb/HashCaller.java": (
                "package cb;\n"
                "public final class HashCaller {\n"
                "    public static int m(int n) {\n"
                "        return java.util.Objects.hashCode(new K(n));\n"
                "    }\n"
                "}\n"
            ),
        },
    ),
    "method_ref_supplier": RouteSpec(
        route_id="method_ref_supplier",
        kind="hypothesis",
        summary=(
            "Static method cb.SupplierCaller.m(int n) obtains an Op interface reference to new A(), "
            "binds o::get to java.util.function.IntSupplier, and returns s.getAsInt(); only A.get() "
            "changes from 1 to 2."
        ),
        target="cb.SupplierCaller#m",
        method_name="m",
        descriptor="(I)I",
        assert_expr="result == 1",
        witness_inputs=(5, 0),
        sources_a={
            "cb/Op.java": (
                "package cb;\n"
                "interface Op {\n"
                "    int get();\n"
                "}\n"
            ),
            "cb/A.java": (
                "package cb;\n"
                "final class A implements Op {\n"
                "    @Override public int get() { return 1; }\n"
                "}\n"
            ),
            "cb/SupplierCaller.java": (
                "package cb;\n"
                "import java.util.function.IntSupplier;\n"
                "public final class SupplierCaller {\n"
                "    public static int m(int n) {\n"
                "        Op o = new A();\n"
                "        IntSupplier s = o::get;\n"
                "        return s.getAsInt();\n"
                "    }\n"
                "}\n"
            ),
        },
        sources_b={
            "cb/Op.java": (
                "package cb;\n"
                "interface Op {\n"
                "    int get();\n"
                "}\n"
            ),
            "cb/A.java": (
                "package cb;\n"
                "final class A implements Op {\n"
                "    @Override public int get() { return 2; }\n"
                "}\n"
            ),
            "cb/SupplierCaller.java": (
                "package cb;\n"
                "import java.util.function.IntSupplier;\n"
                "public final class SupplierCaller {\n"
                "    public static int m(int n) {\n"
                "        Op o = new A();\n"
                "        IntSupplier s = o::get;\n"
                "        return s.getAsInt();\n"
                "    }\n"
                "}\n"
            ),
        },
    ),
    "direct_dispatch": RouteSpec(
        route_id="direct_dispatch",
        kind="control",
        summary=(
            "Direct interface dispatch control: cb.DirectCaller.m(int n) calls o.get() directly via "
            "invokeinterface cb/DirectOp.get:()I on new DirectImpl(); only DirectImpl.get() changes "
            "from 1 to 2."
        ),
        target="cb.DirectCaller#m",
        method_name="m",
        descriptor="(I)I",
        assert_expr="result == 1",
        witness_inputs=(5, 0),
        sources_a={
            "cb/DirectOp.java": (
                "package cb;\n"
                "interface DirectOp {\n"
                "    int get();\n"
                "}\n"
            ),
            "cb/DirectImpl.java": (
                "package cb;\n"
                "final class DirectImpl implements DirectOp {\n"
                "    @Override public int get() { return 1; }\n"
                "}\n"
            ),
            "cb/DirectCaller.java": (
                "package cb;\n"
                "public final class DirectCaller {\n"
                "    public static int m(int n) {\n"
                "        DirectOp o = new DirectImpl();\n"
                "        return o.get();\n"
                "    }\n"
                "}\n"
            ),
        },
        sources_b={
            "cb/DirectOp.java": (
                "package cb;\n"
                "interface DirectOp {\n"
                "    int get();\n"
                "}\n"
            ),
            "cb/DirectImpl.java": (
                "package cb;\n"
                "final class DirectImpl implements DirectOp {\n"
                "    @Override public int get() { return 2; }\n"
                "}\n"
            ),
            "cb/DirectCaller.java": (
                "package cb;\n"
                "public final class DirectCaller {\n"
                "    public static int m(int n) {\n"
                "        DirectOp o = new DirectImpl();\n"
                "        return o.get();\n"
                "    }\n"
                "}\n"
            ),
        },
    ),
    "unrelated_edit": RouteSpec(
        route_id="unrelated_edit",
        kind="control",
        summary=(
            "Unrelated class edit control: cb.DirectCaller, cb.DirectOp, and cb.DirectImpl stay "
            "unchanged (returning 1), while an unreferenced sibling class cb.Unrelated.unused() "
            "changes from 10 to 20."
        ),
        target="cb.DirectCaller#m",
        method_name="m",
        descriptor="(I)I",
        assert_expr="result == 1",
        witness_inputs=(5, 0),
        sources_a={
            "cb/DirectOp.java": "package cb;\ninterface DirectOp {\n    int get();\n}\n",
            "cb/DirectImpl.java": (
                "package cb;\n"
                "final class DirectImpl implements DirectOp {\n"
                "    @Override public int get() { return 1; }\n"
                "}\n"
            ),
            "cb/DirectCaller.java": (
                "package cb;\n"
                "public final class DirectCaller {\n"
                "    public static int m(int n) {\n"
                "        DirectOp o = new DirectImpl();\n"
                "        return o.get();\n"
                "    }\n"
                "}\n"
            ),
            "cb/Unrelated.java": (
                "package cb;\n"
                "public final class Unrelated {\n"
                "    public static int unused() { return 10; }\n"
                "}\n"
            ),
        },
        sources_b={
            "cb/DirectOp.java": "package cb;\ninterface DirectOp {\n    int get();\n}\n",
            "cb/DirectImpl.java": (
                "package cb;\n"
                "final class DirectImpl implements DirectOp {\n"
                "    @Override public int get() { return 1; }\n"
                "}\n"
            ),
            "cb/DirectCaller.java": (
                "package cb;\n"
                "public final class DirectCaller {\n"
                "    public static int m(int n) {\n"
                "        DirectOp o = new DirectImpl();\n"
                "        return o.get();\n"
                "    }\n"
                "}\n"
            ),
            "cb/Unrelated.java": (
                "package cb;\n"
                "public final class Unrelated {\n"
                "    public static int unused() { return 20; }\n"
                "}\n"
            ),
        },
        extra_jvm_checks=(("cb.Unrelated", "unused"),),
    ),
    "unchanged_repeat": RouteSpec(
        route_id="unchanged_repeat",
        kind="control",
        summary=(
            "Genuinely unchanged repeat control: identical sources of cb.DirectCaller, cb.DirectOp, "
            "and cb.DirectImpl compiled separately into two distinct directories."
        ),
        target="cb.DirectCaller#m",
        method_name="m",
        descriptor="(I)I",
        assert_expr="result == 1",
        witness_inputs=(5, 0),
        sources_a={
            "cb/DirectOp.java": "package cb;\ninterface DirectOp {\n    int get();\n}\n",
            "cb/DirectImpl.java": (
                "package cb;\n"
                "final class DirectImpl implements DirectOp {\n"
                "    @Override public int get() { return 1; }\n"
                "}\n"
            ),
            "cb/DirectCaller.java": (
                "package cb;\n"
                "public final class DirectCaller {\n"
                "    public static int m(int n) {\n"
                "        DirectOp o = new DirectImpl();\n"
                "        return o.get();\n"
                "    }\n"
                "}\n"
            ),
        },
        sources_b={
            "cb/DirectOp.java": "package cb;\ninterface DirectOp {\n    int get();\n}\n",
            "cb/DirectImpl.java": (
                "package cb;\n"
                "final class DirectImpl implements DirectOp {\n"
                "    @Override public int get() { return 1; }\n"
                "}\n"
            ),
            "cb/DirectCaller.java": (
                "package cb;\n"
                "public final class DirectCaller {\n"
                "    public static int m(int n) {\n"
                "        DirectOp o = new DirectImpl();\n"
                "        return o.get();\n"
                "    }\n"
                "}\n"
            ),
        },
    ),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def create_scratch_root(prefix: str = "q180-callback-cache-") -> Path:
    """Create a fresh scratch directory outside /tmp and outside the checkout."""
    raw_tmp = os.environ.get("TMPDIR", "").strip()
    base: Path | None = None
    if raw_tmp:
        candidate = Path(raw_tmp).expanduser().resolve()
        if not candidate.is_relative_to(Path("/tmp")) and not candidate.is_relative_to(REPO_ROOT):
            base = candidate
    if base is None:
        base = Path.home().resolve() / ".cache" / "in-the-loop"
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=str(base))).resolve()


def clean_subprocess_env(scratch: Path) -> dict[str, str]:
    """Return a scrubbed environment with isolated scratch TMPDIR/XDG dirs."""
    env = dict(os.environ)
    for key in SCRUBBED_ENV_KEYS:
        env.pop(key, None)
    sub = scratch / "sub-env"
    for key in ("TMPDIR", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_CONFIG_HOME"):
        p = sub / key.lower()
        p.mkdir(parents=True, exist_ok=True)
        env[key] = str(p)
    return env


def resolve_checkout_rust_artifacts(scratch: Path, repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Bind `jvmcontract` and `static_inspector` strictly to THIS checkout via `cargo build --offline --locked --message-format=json`."""
    binding_file = scratch / "bin" / "rust-binding.json"
    if binding_file.is_file():
        cached = json.loads(binding_file.read_text(encoding="utf-8"))
        if Path(cached["jvmcontractBinaryPath"]).is_file() and Path(cached["staticInspectorBinaryPath"]).is_file():
            return cached

    manifest_path = (repo_root / "lib" / "Cargo.toml").resolve()
    cargo_lock_path = (repo_root / "lib" / "Cargo.lock").resolve()
    if not manifest_path.is_file() or not cargo_lock_path.is_file():
        raise FileNotFoundError(f"Missing Cargo.toml or Cargo.lock under {repo_root / 'lib'}")

    env = clean_subprocess_env(scratch)
    cargo_cmd = [
        "cargo",
        "build",
        "--manifest-path",
        str(manifest_path),
        "--profile",
        "test-fast",
        "--bin",
        "jvmcontract",
        "--lib",
        "--offline",
        "--locked",
        "--message-format=json",
    ]
    res = subprocess.run(cargo_cmd, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"Checkout-bound cargo build failed (exit {res.returncode}):\n{res.stderr.strip()}"
        )

    jvmcontract_bin: Path | None = None
    jvmcontract_rlib: Path | None = None
    serde_json_rlib: Path | None = None
    dep_dirs: set[Path] = set()
    native_dirs: set[Path] = set()

    for raw_line in res.stdout.splitlines():
        line = raw_line.strip()
        if not line.startswith("{"):
            continue
        msg = json.loads(line)
        reason = msg.get("reason")
        if reason == "compiler-artifact":
            filenames = [Path(f).resolve() for f in (msg.get("filenames") or [])]
            for fp in filenames:
                if fp.suffix in (".rlib", ".rmeta", ".so", ".a"):
                    dep_dirs.add(fp.parent)
            msg_manifest = Path(msg["manifest_path"]).resolve() if msg.get("manifest_path") else None
            target = msg.get("target") or {}
            kinds = set(target.get("kind") or [])
            tname = target.get("name")
            if msg_manifest == manifest_path and "bin" in kinds and tname == "jvmcontract" and msg.get("executable"):
                jvmcontract_bin = Path(msg["executable"]).resolve()
            elif msg_manifest == manifest_path and ("lib" in kinds or "rlib" in kinds) and tname == "jvmcontract":
                for fp in filenames:
                    if fp.suffix == ".rlib":
                        jvmcontract_rlib = fp
                        break
            elif tname == "serde_json" and ("lib" in kinds or "rlib" in kinds):
                for fp in filenames:
                    if fp.suffix == ".rlib":
                        serde_json_rlib = fp
                        break
        elif reason == "build-script-executed":
            out_dir = msg.get("out_dir")
            if out_dir:
                out_path = Path(out_dir).resolve()
                if out_path.is_dir():
                    native_dirs.add(out_path)

    if jvmcontract_bin is None or not jvmcontract_bin.is_file():
        raise RuntimeError("Cargo JSON artifacts did not produce the checkout's `jvmcontract` executable")
    if jvmcontract_rlib is None or not jvmcontract_rlib.is_file():
        raise RuntimeError("Cargo JSON artifacts did not produce the checkout's `libjvmcontract.rlib`")
    if serde_json_rlib is None or not serde_json_rlib.is_file():
        raise RuntimeError("Cargo JSON artifacts did not produce `libserde_json.rlib`")

    out_bin = (scratch / "bin" / "static_inspector").resolve()
    out_bin.parent.mkdir(parents=True, exist_ok=True)
    rustc_cmd = [
        "rustc",
        "--edition",
        "2021",
        "-O",
        str(STATIC_INSPECTOR_RS.resolve()),
        *[arg for d in sorted(dep_dirs) for arg in ("-L", f"dependency={d}")],
        *[arg for n in sorted(native_dirs) for arg in ("-L", f"native={n}")],
        "-l",
        "stdc++",
        "--extern",
        f"jvmcontract={jvmcontract_rlib}",
        "--extern",
        f"serde_json={serde_json_rlib}",
        "-o",
        str(out_bin),
    ]
    rustc_res = subprocess.run(rustc_cmd, env=env, capture_output=True, text=True)
    if rustc_res.returncode != 0 or not out_bin.is_file():
        raise RuntimeError(
            f"Failed to link static_inspector.rs against checkout rlibs (exit {rustc_res.returncode}):\n"
            f"{rustc_res.stderr.strip()}"
        )

    binding = {
        "bindingMode": "checkout-cargo-offline-locked-json",
        "cargoManifestPath": str(manifest_path),
        "cargoLockSha256": "sha256:" + sha256_file(cargo_lock_path),
        "jvmcontractBinaryPath": str(jvmcontract_bin),
        "jvmcontractBinarySha256": "sha256:" + sha256_file(jvmcontract_bin),
        "jvmcontractRlibPath": str(jvmcontract_rlib),
        "jvmcontractRlibSha256": "sha256:" + sha256_file(jvmcontract_rlib),
        "serdeJsonRlibPath": str(serde_json_rlib),
        "serdeJsonRlibSha256": "sha256:" + sha256_file(serde_json_rlib),
        "staticInspectorBinaryPath": str(out_bin),
        "staticInspectorBinarySha256": "sha256:" + sha256_file(out_bin),
        "staticInspectorSourceSha256": "sha256:" + sha256_file(STATIC_INSPECTOR_RS),
    }
    binding_file.write_text(json.dumps(binding, indent=2) + "\n", encoding="utf-8")
    return binding


def verify_prebuilt_rust_artifacts(
    prebuilt_jvmcontract: Path,
    prebuilt_inspector: Path,
    repo_root: Path = REPO_ROOT,
    results_path: Path = RESULTS_PATH,
) -> dict[str, Any]:
    """Verify explicit prebuilt `jvmcontract` and `static_inspector` binaries against BOTH binary SHA-256s AND all pinned Rust source/Cargo.lock digests in `results.json`."""
    jbin = prebuilt_jvmcontract.expanduser().resolve()
    ibin = prebuilt_inspector.expanduser().resolve()
    if not jbin.is_file() or not os.access(jbin, os.X_OK):
        raise FileNotFoundError(f"Prebuilt jvmcontract binary missing or not executable: {jbin}")
    if not ibin.is_file() or not os.access(ibin, os.X_OK):
        raise FileNotFoundError(f"Prebuilt static_inspector binary missing or not executable: {ibin}")
    if not results_path.is_file():
        raise FileNotFoundError(f"Pinned results.json required to verify prebuilt binaries: {results_path}")

    saved = json.loads(results_path.read_text(encoding="utf-8"))
    env_meta = saved.get("environment") or {}
    pinned_sources = env_meta.get("pinnedSourceSha256") or {}
    saved_tools = env_meta.get("tools") or {}

    rust_source_rels = (*PINNED_LIB_FILES, "verification/experiments/callback-cache/static_inspector.rs")
    for rel in rust_source_rels:
        expected_src_sha = pinned_sources.get(rel)
        if not isinstance(expected_src_sha, str) or len(expected_src_sha) != 64:
            raise ValueError(f"Pinned results.json is missing 64-hex SHA-256 for {rel}")
        src_path = (repo_root / rel).resolve()
        if not src_path.is_file():
            raise FileNotFoundError(f"Checkout source file missing: {src_path}")
        actual_src_sha = sha256_file(src_path)
        if actual_src_sha != expected_src_sha:
            raise ValueError(
                f"Checkout source {rel} ({actual_src_sha}) differs from pinned results.json ({expected_src_sha}); rebuild required"
            )

    expected_jbin_sha = saved_tools.get("jvmcontractBinarySha256")
    expected_ibin_sha = saved_tools.get("staticInspectorBinarySha256")
    if not isinstance(expected_jbin_sha, str) or not expected_jbin_sha.startswith("sha256:"):
        raise ValueError("Pinned results.json is missing tools.jvmcontractBinarySha256")
    if not isinstance(expected_ibin_sha, str) or not expected_ibin_sha.startswith("sha256:"):
        raise ValueError("Pinned results.json is missing tools.staticInspectorBinarySha256")

    actual_jbin_sha = "sha256:" + sha256_file(jbin)
    if actual_jbin_sha != expected_jbin_sha:
        raise ValueError(
            f"Prebuilt jvmcontract SHA-256 mismatch: got {actual_jbin_sha}, expected {expected_jbin_sha}"
        )

    actual_ibin_sha = "sha256:" + sha256_file(ibin)
    if actual_ibin_sha != expected_ibin_sha:
        raise ValueError(
            f"Prebuilt static_inspector SHA-256 mismatch: got {actual_ibin_sha}, expected {expected_ibin_sha}"
        )

    manifest_path = (repo_root / "lib" / "Cargo.toml").resolve()
    cargo_lock_path = (repo_root / "lib" / "Cargo.lock").resolve()
    inspector_rs_path = (repo_root / "verification/experiments/callback-cache/static_inspector.rs").resolve()
    return {
        "bindingMode": "verified-prebuilt",
        "cargoManifestPath": str(manifest_path),
        "cargoLockSha256": "sha256:" + sha256_file(cargo_lock_path),
        "jvmcontractBinaryPath": str(jbin),
        "jvmcontractBinarySha256": actual_jbin_sha,
        "jvmcontractRlibSha256": saved_tools.get("jvmcontractRlibSha256"),
        "serdeJsonRlibSha256": saved_tools.get("serdeJsonRlibSha256"),
        "staticInspectorBinaryPath": str(ibin),
        "staticInspectorBinarySha256": actual_ibin_sha,
        "staticInspectorSourceSha256": "sha256:" + sha256_file(inspector_rs_path),
    }


def export_rust_artifacts(rust_binding: dict[str, Any], export_dir: Path) -> dict[str, str]:
    """Copy the checkout-bound `jvmcontract` and `static_inspector` binaries + linkage receipt to `export_dir`."""
    out = export_dir.expanduser().resolve()
    if out.is_relative_to(Path("/tmp")) or out.is_relative_to(REPO_ROOT):
        raise ValueError(f"Export directory must reside outside /tmp and outside the checkout: {out}")
    out.mkdir(parents=True, exist_ok=True)
    j_dst = out / "jvmcontract"
    i_dst = out / "static_inspector"
    shutil.copy2(rust_binding["jvmcontractBinaryPath"], j_dst)
    shutil.copy2(rust_binding["staticInspectorBinaryPath"], i_dst)
    meta_dst = out / "rust-binding.json"
    exported = {
        **rust_binding,
        "exportedJvmcontractPath": str(j_dst),
        "exportedStaticInspectorPath": str(i_dst),
    }
    meta_dst.write_text(json.dumps(exported, indent=2) + "\n", encoding="utf-8")
    return {
        "jvmcontract": str(j_dst),
        "staticInspector": str(i_dst),
        "bindingJson": str(meta_dst),
    }


def compile_java_build(build_root: Path, sources: dict[str, str], env: dict[str, str]) -> dict[str, Any]:
    """Compile a synthetic Java build in an initially non-existent directory."""
    if build_root.exists():
        raise AssertionError(f"Build root must not pre-exist: {build_root}")
    src_dir = build_root / "src"
    cls_dir = build_root / "classes"
    src_dir.mkdir(parents=True)
    cls_dir.mkdir(parents=True)
    source_paths: list[Path] = []
    source_digests: dict[str, str] = {}
    for rel, content in sorted(sources.items()):
        p = src_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8")
        p.write_bytes(data)
        source_paths.append(p)
        source_digests[rel] = sha256_bytes(data)
    cmd = ["javac", "-g", "-parameters", "-proc:none", "-nowarn", "--release", "17", "-d", str(cls_dir), *[str(p) for p in source_paths]]
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"javac failed ({res.returncode}):\n{res.stdout}\n{res.stderr}")
    class_digests: dict[str, str] = {}
    for cf in sorted(cls_dir.rglob("*.class")):
        rel_cf = cf.relative_to(cls_dir).as_posix()
        class_digests[rel_cf] = sha256_file(cf)
    return {
        "srcDir": str(src_dir),
        "classesDir": str(cls_dir),
        "sourceDigests": source_digests,
        "classDigests": class_digests,
    }


def compile_witness_driver(scratch: Path, env: dict[str, str]) -> Path:
    """Compile a standalone JVM witness driver outside every checker --classes directory."""
    drv_root = scratch / "witness-driver"
    if (drv_root / "classes" / "WitnessDriver.class").is_file():
        return drv_root / "classes"
    src_dir = drv_root / "src"
    cls_dir = drv_root / "classes"
    src_dir.mkdir(parents=True, exist_ok=True)
    cls_dir.mkdir(parents=True, exist_ok=True)
    java_src = (
        "import java.lang.reflect.InvocationTargetException;\n"
        "import java.lang.reflect.Method;\n"
        "public final class WitnessDriver {\n"
        "    public static void main(String[] args) throws Exception {\n"
        "        String clsName = args[0];\n"
        "        String methodName = args[1];\n"
        "        Class<?> cls = Class.forName(clsName);\n"
        "        if (args.length == 2) {\n"
        "            Method m = cls.getDeclaredMethod(methodName);\n"
        "            m.setAccessible(true);\n"
        "            try {\n"
        "                Object v = m.invoke(null);\n"
        "                System.out.println(\"RETURN\\t\" + v);\n"
        "            } catch (InvocationTargetException e) {\n"
        "                System.out.println(\"THROW\\t\" + e.getTargetException().getClass().getName());\n"
        "            }\n"
        "        } else {\n"
        "            int arg = Integer.parseInt(args[2]);\n"
        "            Method m = cls.getDeclaredMethod(methodName, int.class);\n"
        "            m.setAccessible(true);\n"
        "            try {\n"
        "                Object v = m.invoke(null, arg);\n"
        "                System.out.println(\"RETURN\\t\" + v);\n"
        "            } catch (InvocationTargetException e) {\n"
        "                System.out.println(\"THROW\\t\" + e.getTargetException().getClass().getName());\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "}\n"
    )
    src_file = src_dir / "WitnessDriver.java"
    src_file.write_text(java_src, encoding="utf-8")
    res = subprocess.run(
        ["javac", "-proc:none", "-nowarn", "--release", "17", "-d", str(cls_dir), str(src_file)],
        env=env,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"WitnessDriver javac failed:\n{res.stderr}")
    return cls_dir


def observe_on_fresh_jvm(
    classes_dir: Path,
    driver_dir: Path,
    class_name: str,
    method_name: str,
    arg: int | None,
    assert_expr: str | None,
    env: dict[str, str],
) -> dict[str, Any]:
    """Execute one fresh physical JVM observation on original compiled classes."""
    cp = f"{classes_dir}{os.pathsep}{driver_dir}"
    cmd = ["java", "-Xverify:all", "-cp", cp, "WitnessDriver", class_name, method_name]
    if arg is not None:
        cmd.append(str(arg))
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"JVM witness failed ({res.returncode}): {res.stderr}")
    line = res.stdout.strip()
    kind, _, payload = line.partition("\t")
    returned_int = int(payload) if kind == "RETURN" else None
    holds: bool | None = None
    if assert_expr is not None:
        if kind != "RETURN" or returned_int is None:
            holds = False
        elif assert_expr == "result == n":
            assert arg is not None
            holds = returned_int == arg
        elif assert_expr == "result == 1":
            holds = returned_int == 1
        else:
            raise ValueError(f"Unsupported assert_expr in JVM oracle: {assert_expr}")
    return {
        "argument": arg,
        "status": kind.lower(),
        "value": returned_int if kind == "RETURN" else payload,
        "propertyHolds": holds,
    }


# ---------------------------------------------------------------------------
# Independent pure-Python JVMS §4 classfile reader & dependency derivation
# ---------------------------------------------------------------------------

REF_KIND_NAMES = {
    1: "REF_getField",
    2: "REF_getStatic",
    3: "REF_putField",
    4: "REF_putStatic",
    5: "REF_invokeVirtual",
    6: "REF_invokeStatic",
    7: "REF_invokeSpecial",
    8: "REF_newInvokeSpecial",
    9: "REF_invokeInterface",
}

# Known JDK static callback-forwarding methods executed by native BMC from the JDK image
# (`lib/src/classpath.rs::checked_image_method`).
KNOWN_JDK_VIRTUAL_CALLBACKS: dict[tuple[str, str, str], tuple[str, str, str]] = {
    ("java/util/Objects", "hashCode", "(Ljava/lang/Object;)I"): ("java/lang/Object", "hashCode", "()I"),
    ("java/util/Objects", "equals", "(Ljava/lang/Object;Ljava/lang/Object;)Z"): (
        "java/lang/Object",
        "equals",
        "(Ljava/lang/Object;)Z",
    ),
    ("java/util/Objects", "toString", "(Ljava/lang/Object;Ljava/lang/String;)Ljava/lang/String;"): (
        "java/lang/Object",
        "toString",
        "()Ljava/lang/String;",
    ),
}


def parse_classfile(data: bytes) -> dict[str, Any]:
    """Parse a JVM .class file's constant pool, hierarchy, methods, Code instructions, and BootstrapMethods."""
    magic, minor, major, cp_count = struct.unpack_from(">IHHH", data, 0)
    if magic != 0xCAFEBABE:
        raise ValueError(f"Invalid classfile magic: {magic:#x}")
    pos = 10
    pool: list[Any] = [None] * cp_count
    i = 1
    while i < cp_count:
        tag = data[pos]
        pos += 1
        if tag == 1:  # Utf8
            (length,) = struct.unpack_from(">H", data, pos)
            pos += 2
            pool[i] = ("Utf8", data[pos : pos + length].decode("utf-8", errors="replace"))
            pos += length
        elif tag in (3, 4):  # Integer, Float
            pool[i] = ("Num4", struct.unpack_from(">i", data, pos)[0])
            pos += 4
        elif tag in (5, 6):  # Long, Double (2 slots)
            pool[i] = ("Num8", struct.unpack_from(">q", data, pos)[0])
            pos += 8
            i += 1
        elif tag in (7, 8, 16, 19, 20):  # Class, String, MethodType, Module, Package
            (idx,) = struct.unpack_from(">H", data, pos)
            pos += 2
            pool[i] = (tag, idx)
        elif tag in (9, 10, 11, 12, 17, 18):  # Fieldref, Methodref, InterfaceMethodref, NameAndType, Dynamic, InvokeDynamic
            a, b = struct.unpack_from(">HH", data, pos)
            pos += 4
            pool[i] = (tag, a, b)
        elif tag == 15:  # MethodHandle
            rk, ref_idx = struct.unpack_from(">BH", data, pos)
            pos += 3
            pool[i] = (15, rk, ref_idx)
        else:
            raise ValueError(f"Unsupported constant-pool tag {tag} at slot {i}")
        i += 1

    def utf8(idx: int) -> str:
        entry = pool[idx]
        assert entry and entry[0] == "Utf8", f"Expected Utf8 at {idx}, got {entry}"
        return entry[1]

    def class_name(idx: int) -> str:
        entry = pool[idx]
        assert entry and entry[0] == 7, f"Expected Class at {idx}, got {entry}"
        return utf8(entry[1])

    def member_ref(idx: int) -> dict[str, Any]:
        entry = pool[idx]
        assert entry and entry[0] in (9, 10, 11), f"Expected MemberRef at {idx}, got {entry}"
        owner = class_name(entry[1])
        nat = pool[entry[2]]
        assert nat and nat[0] == 12
        return {
            "owner": owner,
            "name": utf8(nat[1]),
            "descriptor": utf8(nat[2]),
            "interface": entry[0] == 11,
        }

    access, this_idx, super_idx, iface_count = struct.unpack_from(">HHHH", data, pos)
    pos += 8
    this_name = class_name(this_idx)
    super_name = class_name(super_idx) if super_idx != 0 else None
    interfaces = []
    for _ in range(iface_count):
        (if_idx,) = struct.unpack_from(">H", data, pos)
        pos += 2
        interfaces.append(class_name(if_idx))

    # Fields
    (fields_count,) = struct.unpack_from(">H", data, pos)
    pos += 2
    fields = []
    for _ in range(fields_count):
        f_acc, f_name_idx, f_desc_idx, f_attr_count = struct.unpack_from(">HHHH", data, pos)
        pos += 8
        for _ in range(f_attr_count):
            _, attr_len = struct.unpack_from(">HI", data, pos)
            pos += 6 + attr_len
        fields.append({"access": f_acc, "name": utf8(f_name_idx), "descriptor": utf8(f_desc_idx)})

    # Methods (keep raw Code bytes first so BootstrapMethods at class end is parsed before resolving invokedynamic)
    (methods_count,) = struct.unpack_from(">H", data, pos)
    pos += 2
    raw_methods = []
    for _ in range(methods_count):
        m_acc, m_name_idx, m_desc_idx, m_attr_count = struct.unpack_from(">HHHH", data, pos)
        pos += 8
        code_bytes: bytes | None = None
        for _ in range(m_attr_count):
            a_name_idx, attr_len = struct.unpack_from(">HI", data, pos)
            pos += 6
            a_name = utf8(a_name_idx)
            if a_name == "Code":
                (_, _, code_len) = struct.unpack_from(">HHI", data, pos)
                code_bytes = data[pos + 8 : pos + 8 + code_len]
            pos += attr_len
        raw_methods.append((m_acc, utf8(m_name_idx), utf8(m_desc_idx), code_bytes))

    # Class attributes -> BootstrapMethods
    (cattr_count,) = struct.unpack_from(">H", data, pos)
    pos += 2
    bootstraps: list[dict[str, Any]] = []
    for _ in range(cattr_count):
        a_name_idx, attr_len = struct.unpack_from(">HI", data, pos)
        pos += 6
        a_name = utf8(a_name_idx)
        attr_data = data[pos : pos + attr_len]
        pos += attr_len
        if a_name == "BootstrapMethods":
            (num_bm,) = struct.unpack_from(">H", attr_data, 0)
            bpos = 2
            for _ in range(num_bm):
                bm_ref, num_args = struct.unpack_from(">HH", attr_data, bpos)
                bpos += 4
                _, bm_rk, bm_mref = pool[bm_ref]
                bm_args = []
                for _ in range(num_args):
                    (arg_idx,) = struct.unpack_from(">H", attr_data, bpos)
                    bpos += 2
                    entry = pool[arg_idx]
                    if entry[0] == 15:
                        _, rk, m_idx = entry
                        bm_args.append(
                            {
                                "kind": "MethodHandle",
                                "referenceKind": rk,
                                "referenceKindName": REF_KIND_NAMES.get(rk, f"kind_{rk}"),
                                "member": member_ref(m_idx),
                            }
                        )
                    elif entry[0] == 16:
                        bm_args.append({"kind": "MethodType", "descriptor": utf8(entry[1])})
                    elif entry[0] == "Num4":
                        bm_args.append({"kind": "Int", "value": entry[1]})
                    elif entry[0] == 8:
                        bm_args.append({"kind": "String", "value": utf8(entry[1])})
                    else:
                        bm_args.append({"kind": f"Tag_{entry[0]}"})
                bootstraps.append(
                    {
                        "bootstrapMethod": {
                            "referenceKind": bm_rk,
                            "referenceKindName": REF_KIND_NAMES.get(bm_rk, f"kind_{bm_rk}"),
                            "member": member_ref(bm_mref),
                        },
                        "arguments": bm_args,
                    }
                )

    methods: dict[tuple[str, str], dict[str, Any]] = {}
    for m_acc, m_name, m_desc, code_bytes in raw_methods:
        ops = decode_jvm_ops(code_bytes, pool, class_name, member_ref, utf8, bootstraps) if code_bytes is not None else []
        methods[(m_name, m_desc)] = {
            "access": m_acc,
            "name": m_name,
            "descriptor": m_desc,
            "abstract": bool(m_acc & 0x0400),
            "native": bool(m_acc & 0x0100),
            "ops": ops,
        }

    return {
        "name": this_name,
        "access": access,
        "interface": bool(access & 0x0200),
        "abstract": bool(access & 0x0400),
        "superClass": super_name,
        "interfaces": interfaces,
        "fields": fields,
        "bootstraps": bootstraps,
        "methods": methods,
    }


def decode_jvm_ops(
    code: bytes,
    pool: list[Any],
    class_name_fn: Any,
    member_ref_fn: Any,
    utf8_fn: Any,
    bootstraps: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Decode JVM bytecode instructions enough to extract every class/field/method/invokedynamic edge."""
    ops: list[dict[str, Any]] = []
    pc = 0
    n = len(code)
    while pc < n:
        op = code[pc]
        if op == 0xBB:  # new
            (idx,) = struct.unpack_from(">H", code, pc + 1)
            ops.append({"pc": pc, "op": "new", "class": class_name_fn(idx)})
            pc += 3
        elif op in (0xBD, 0xC0, 0xC1):  # anewarray, checkcast, instanceof
            (idx,) = struct.unpack_from(">H", code, pc + 1)
            ops.append({"pc": pc, "op": "type_ref", "class": class_name_fn(idx)})
            pc += 3
        elif op in (0xB2, 0xB3, 0xB4, 0xB5):  # getstatic, putstatic, getfield, putfield
            (idx,) = struct.unpack_from(">H", code, pc + 1)
            ops.append({"pc": pc, "op": "field", "member": member_ref_fn(idx)})
            pc += 3
        elif op in (0xB6, 0xB7, 0xB8):  # invokevirtual, invokespecial, invokestatic
            (idx,) = struct.unpack_from(">H", code, pc + 1)
            names = {0xB6: "invokevirtual", 0xB7: "invokespecial", 0xB8: "invokestatic"}
            ops.append({"pc": pc, "op": names[op], "member": member_ref_fn(idx)})
            pc += 3
        elif op == 0xB9:  # invokeinterface
            (idx,) = struct.unpack_from(">H", code, pc + 1)
            ops.append({"pc": pc, "op": "invokeinterface", "member": member_ref_fn(idx)})
            pc += 5
        elif op == 0xBA:  # invokedynamic
            (idx,) = struct.unpack_from(">H", code, pc + 1)
            entry = pool[idx]
            assert entry and entry[0] == 18
            bm_idx, nat_idx = entry[1], entry[2]
            nat = pool[nat_idx]
            ops.append(
                {
                    "pc": pc,
                    "op": "invokedynamic",
                    "bootstrapIndex": bm_idx,
                    "samName": utf8_fn(nat[1]),
                    "factoryDescriptor": utf8_fn(nat[2]),
                    "bootstrap": bootstraps[bm_idx],
                }
            )
            pc += 5
        elif op == 0xAA:  # tableswitch
            pad = (4 - ((pc + 1) % 4)) % 4
            base = pc + 1 + pad
            _, low, high = struct.unpack_from(">iii", code, base)
            pc = base + 12 + 4 * (high - low + 1)
        elif op == 0xAB:  # lookupswitch
            pad = (4 - ((pc + 1) % 4)) % 4
            base = pc + 1 + pad
            _, npairs = struct.unpack_from(">ii", code, base)
            pc = base + 8 + 8 * npairs
        elif op == 0xC4:  # wide
            sub = code[pc + 1]
            pc += 6 if sub == 0x84 else 4
        elif op in (0x10, 0x12, 0x15, 0x16, 0x17, 0x18, 0x19, 0x36, 0x37, 0x38, 0x39, 0x3A, 0xA9, 0xBC):
            pc += 2
        elif op in (0x11, 0x13, 0x14, 0x84, 0x99, 0x9A, 0x9B, 0x9C, 0x9D, 0x9E, 0x9F, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xC6, 0xC7):
            pc += 3
        elif op == 0xC5:  # multianewarray
            (idx,) = struct.unpack_from(">H", code, pc + 1)
            ops.append({"pc": pc, "op": "type_ref", "class": class_name_fn(idx)})
            pc += 4
        elif op in (0xC8, 0xC9):  # goto_w, jsr_w
            pc += 5
        else:
            pc += 1
    return ops


def derive_independent_dependencies(classes_dir: Path, root_class: str, root_method: str, root_desc: str) -> dict[str, Any]:
    """Independently derive expected reachable application classes, methods, and callback edges from bytecode."""
    app_classes: dict[str, dict[str, Any]] = {}
    for cf_path in sorted(classes_dir.rglob("*.class")):
        parsed = parse_classfile(cf_path.read_bytes())
        app_classes[parsed["name"]] = parsed

    def all_supertypes(cname: str) -> set[str]:
        seen: set[str] = set()
        stack = [cname]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            info = app_classes.get(cur)
            if info is None:
                continue
            if info["superClass"]:
                stack.append(info["superClass"])
            stack.extend(info["interfaces"])
        seen.add("java/lang/Object")
        return seen

    def resolve_method_in(cname: str, mname: str, mdesc: str) -> tuple[str, dict[str, Any]] | None:
        cur: str | None = cname
        while cur and cur in app_classes:
            info = app_classes[cur]
            if (mname, mdesc) in info["methods"]:
                return cur, info["methods"][(mname, mdesc)]
            cur = info["superClass"]
        # Check default interface methods if not found on superclass chain
        for sup in sorted(all_supertypes(cname)):
            info = app_classes.get(sup)
            if info and (mname, mdesc) in info["methods"] and not info["methods"][(mname, mdesc)]["abstract"]:
                return sup, info["methods"][(mname, mdesc)]
        return None

    def concrete_dispatch_targets(owner: str, mname: str, mdesc: str) -> list[str]:
        targets: set[str] = set()
        for cname, info in app_classes.items():
            if info["interface"] or info["abstract"]:
                continue
            if owner in all_supertypes(cname):
                found = resolve_method_in(cname, mname, mdesc)
                if found is not None and not found[1]["abstract"]:
                    targets.add(f"{found[0]}.{mname}{mdesc}")
        return sorted(targets)

    seen_classes: set[str] = set()
    seen_methods: set[tuple[str, str, str]] = set()
    work_methods: list[tuple[str, str, str]] = [(root_class, root_method, root_desc)]
    work_classes: list[str] = [root_class]
    callback_edges: list[dict[str, Any]] = []

    while work_classes or work_methods:
        while work_classes:
            cname = work_classes.pop(0)
            if cname not in app_classes or cname in seen_classes:
                continue
            seen_classes.add(cname)
            info = app_classes[cname]
            if info["superClass"] and info["superClass"] in app_classes:
                work_classes.append(info["superClass"])
            for iface in info["interfaces"]:
                if iface in app_classes:
                    work_classes.append(iface)
            if ("<clinit>", "()V") in info["methods"]:
                work_methods.append((cname, "<clinit>", "()V"))

        if not work_methods:
            break
        owner, mname, mdesc = work_methods.pop(0)
        if owner not in app_classes:
            continue
        resolved = resolve_method_in(owner, mname, mdesc)
        if resolved is None:
            continue
        decl_class, minfo = resolved
        key = (decl_class, mname, mdesc)
        if key in seen_methods:
            continue
        seen_methods.add(key)
        work_classes.append(decl_class)

        for op in minfo["ops"]:
            kind = op["op"]
            if kind in ("new", "type_ref"):
                c = op["class"].lstrip("[")
                if c.startswith("L") and c.endswith(";"):
                    c = c[1:-1]
                if c in app_classes:
                    work_classes.append(c)
            elif kind == "field":
                f_owner = op["member"]["owner"]
                if f_owner in app_classes:
                    work_classes.append(f_owner)
            elif kind in ("invokestatic", "invokespecial"):
                mem = op["member"]
                c_owner, c_name, c_desc = mem["owner"], mem["name"], mem["descriptor"]
                if c_owner in app_classes:
                    work_classes.append(c_owner)
                    work_methods.append((c_owner, c_name, c_desc))
                elif (c_owner, c_name, c_desc) in KNOWN_JDK_VIRTUAL_CALLBACKS:
                    cb_owner, cb_name, cb_desc = KNOWN_JDK_VIRTUAL_CALLBACKS[(c_owner, c_name, c_desc)]
                    # Any concrete application class already instantiated/reached can receive this virtual callback.
                    # Resolve across concrete application subtypes of cb_owner that are reachable (or all concrete subtypes in build).
                    targets = concrete_dispatch_targets(cb_owner, cb_name, cb_desc)
                    callback_edges.append(
                        {
                            "mechanism": "jdk_static_callback_forwarder",
                            "caller": f"{decl_class}.{mname}{mdesc}",
                            "pc": op["pc"],
                            "jdkEntry": f"{c_owner}.{c_name}{c_desc}",
                            "forwardedVirtual": f"{cb_owner}.{cb_name}{cb_desc}",
                            "resolvedApplicationTargets": targets,
                        }
                    )
                    for t in targets:
                        t_cls, rest = t.split(".", 1)
                        t_m, t_d = rest.split("(", 1)
                        work_methods.append((t_cls, t_m, "(" + t_d))
            elif kind in ("invokevirtual", "invokeinterface"):
                mem = op["member"]
                c_owner, c_name, c_desc = mem["owner"], mem["name"], mem["descriptor"]
                if c_owner in app_classes:
                    work_classes.append(c_owner)
                for t in concrete_dispatch_targets(c_owner, c_name, c_desc):
                    t_cls, rest = t.split(".", 1)
                    t_m, t_d = rest.split("(", 1)
                    work_methods.append((t_cls, t_m, "(" + t_d))
            elif kind == "invokedynamic":
                bm = op["bootstrap"]
                for arg in bm["arguments"]:
                    if arg["kind"] != "MethodHandle":
                        continue
                    rk = arg["referenceKind"]
                    mem = arg["member"]
                    h_owner, h_name, h_desc = mem["owner"], mem["name"], mem["descriptor"]
                    if h_owner in app_classes:
                        work_classes.append(h_owner)
                        work_methods.append((h_owner, h_name, h_desc))
                    if rk in (5, 9):  # REF_invokeVirtual, REF_invokeInterface
                        targets = concrete_dispatch_targets(h_owner, h_name, h_desc)
                        callback_edges.append(
                            {
                                "mechanism": "lambda_metafactory_virtual_or_interface_handle",
                                "caller": f"{decl_class}.{mname}{mdesc}",
                                "pc": op["pc"],
                                "samName": op["samName"],
                                "factoryDescriptor": op["factoryDescriptor"],
                                "bootstrapMethod": (
                                    f"{bm['bootstrapMethod']['member']['owner']}."
                                    f"{bm['bootstrapMethod']['member']['name']}"
                                    f"{bm['bootstrapMethod']['member']['descriptor']}"
                                ),
                                "handleKind": arg["referenceKindName"],
                                "handleTarget": f"{h_owner}.{h_name}{h_desc}",
                                "resolvedApplicationTargets": targets,
                            }
                        )
                        for t in targets:
                            t_cls, rest = t.split(".", 1)
                            t_m, t_d = rest.split("(", 1)
                            work_methods.append((t_cls, t_m, "(" + t_d))

    expected_methods = sorted(f"{c}.{m}{d}" for (c, m, d) in seen_methods)
    expected_concrete_methods = sorted(
        f"{c}.{m}{d}"
        for (c, m, d) in seen_methods
        if not app_classes[c]["methods"][(m, d)]["abstract"]
    )
    return {
        "expectedClasses": sorted(seen_classes),
        "expectedMethods": expected_methods,
        "expectedConcreteMethods": expected_concrete_methods,
        "callbackEdges": callback_edges,
    }


def recompute_claim_key_python(canonical_claim: dict[str, Any]) -> str:
    """Independently recompute `spec::cache::key` in Python from CanonicalClaim JSON."""
    canonical_json = json.dumps(canonical_claim, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    payload = f"{PROJECTION_HEADER}\n{canonical_json}".encode("utf-8")
    return "sha256:" + sha256_bytes(payload)


def check_systemd_scope_available(env: dict[str, str]) -> dict[str, Any]:
    """Verify whether the prescribed 4 GiB / no-swap / choom / 300s systemd user scope works here."""
    res = subprocess.run([*SYSTEMD_SCOPE_PREFIX, "true"], env=env, capture_output=True, text=True)
    return {
        "available": res.returncode == 0,
        "exitCode": res.returncode,
        "stderr": res.stderr.strip(),
        "wrapper": SYSTEMD_SCOPE_PREFIX,
    }


def read_cache_entries(cache_dir: Path) -> dict[str, dict[str, Any]]:
    """Read all stored `claims/HH/HEX.json` records in a proof cache directory."""
    found: dict[str, dict[str, Any]] = {}
    claims_dir = cache_dir / "claims"
    if not claims_dir.is_dir():
        return found
    for entry_file in sorted(claims_dir.glob("*/*.json")):
        obj = json.loads(entry_file.read_text(encoding="utf-8"))
        found[obj["key"]] = obj
    return found


CACHE_REFUSAL_MARKERS = (
    "the property claim is uncacheable:",
    "with --cache: a claim's key does not hold",
    "cannot use the whole-method cache",
)

INTERNAL_TIMEOUT_MARKERS = (
    "did not finish within the time limit",
    "the budget is spent",
    "timed out",
)


def normalize_prove_command(command: list[str]) -> tuple[list[str], dict[str, str]]:
    """Normalize a `jvmcontract prove` command vector by masking only `--classes`, `--cache`, and `--work` paths."""
    if not isinstance(command, list) or len(command) < 6 or not all(isinstance(x, str) and x for x in command):
        raise ValueError("Stage command must be a non-empty list of non-empty argument strings")
    if command[1] != "prove" or "--json" not in command:
        raise ValueError("Stage command must invoke `prove ... --json`")
    placeholders = {"--classes": "<CLASSES>", "--cache": "<CACHE>", "--work": "<WORK>"}
    extracted: dict[str, str] = {}
    normalized: list[str] = []
    i = 0
    while i < len(command):
        tok = command[i]
        if tok in placeholders:
            if tok in extracted or i + 1 >= len(command):
                raise ValueError(f"Stage command has duplicate or truncated {tok} flag")
            extracted[tok] = command[i + 1]
            normalized.extend([tok, placeholders[tok]])
            i += 2
        else:
            normalized.append(tok)
            i += 1
    if set(extracted) != set(placeholders):
        raise ValueError(f"Stage command must specify --classes, --cache, and --work; got {sorted(extracted)}")
    return normalized, extracted


def parse_prove_stage_output(
    stage_name: str,
    prove_args: list[str],
    binary_sha256: str,
    classes_dir: Path,
    cache_dir: Path,
    work_dir: Path,
    initial_cache_empty: bool,
    exit_code: int,
    stdout: str,
    stderr: str,
    cache_entries: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Parse one `jvmcontract prove --json` execution into an explicit stage receipt separating timeouts, tool errors, cache refusals, and wire outcomes."""
    normalized_cmd, extracted = normalize_prove_command(prove_args)
    if (
        extracted["--classes"] != str(classes_dir)
        or extracted["--cache"] != str(cache_dir)
        or extracted["--work"] != str(work_dir)
    ):
        raise ValueError("Stage command path flags do not match recorded classesDir/cacheDir/workDir")

    cache_records = {
        k: {
            "verdict": (v.get("outcome") or {}).get("verdict"),
            "provenance": v.get("provenance"),
        }
        for k, v in sorted(cache_entries.items())
    }
    base_stage: dict[str, Any] = {
        "stage": stage_name,
        "scoped": True,
        "command": list(prove_args),
        "commandNormalized": normalized_cmd,
        "binarySha256": binary_sha256,
        "classesDir": str(classes_dir),
        "cacheDir": str(cache_dir),
        "workDir": str(work_dir),
        "initialCacheEmpty": initial_cache_empty,
        "exitCode": exit_code,
        "stderr": stderr.strip(),
        "cacheEntriesCount": len(cache_records),
        "cacheRecords": cache_records,
    }

    if exit_code in (124, 137) or exit_code < 0:
        return {
            **base_stage,
            "stageKind": "timeout",
            "verdict": "timeout",
            "searchRan": False,
            "reuse": None,
        }

    parsed_row: dict[str, Any] | None = None
    stripped_out = stdout.strip()
    if stripped_out:
        try:
            arr = json.loads(stripped_out)
            if isinstance(arr, list) and len(arr) == 1 and isinstance(arr[0], dict):
                parsed_row = arr[0]
        except json.JSONDecodeError:
            parsed_row = None

    if parsed_row is not None:
        verdict = parsed_row.get("verdict")
        expected_exit = 0 if verdict == "verified" else (1 if verdict in ("violation", "unverifiable") else None)
        if expected_exit is None or exit_code != expected_exit:
            return {
                **base_stage,
                "stageKind": "tool_error",
                "verdict": "tool_error",
                "problem": f"Malformed wire verdict/exitCode combination: verdict={verdict!r}, exitCode={exit_code}",
                "searchRan": False,
                "reuse": None,
            }
        problem_text = str(parsed_row.get("problem") or "")
        if verdict == "unverifiable" and any(m in problem_text.lower() for m in INTERNAL_TIMEOUT_MARKERS):
            return {
                **base_stage,
                "stageKind": "timeout",
                "verdict": "timeout",
                "problem": parsed_row.get("problem"),
                "searchRan": True,
                "reuse": None,
            }
        raw_search = parsed_row.get("search")
        has_search_field = raw_search is not None
        search_ran = (
            isinstance(raw_search, dict)
            and isinstance(raw_search.get("runs"), list)
            and len(raw_search["runs"]) > 0
        )
        stated = parsed_row.get("stated") if isinstance(parsed_row.get("stated"), dict) else None
        raw_bounds = stated.get("bounds") if (stated and isinstance(stated.get("bounds"), dict)) else None
        stated_bounds = (
            {k: v for k, v in raw_bounds.items() if k != "complete"}
            if raw_bounds is not None
            else None
        )
        return {
            **base_stage,
            "stageKind": "outcome",
            "verdict": verdict,
            "target": parsed_row.get("target"),
            "domain": parsed_row.get("domain"),
            "assume": parsed_row.get("assume"),
            "assert": parsed_row.get("assert"),
            "throws": list(parsed_row.get("throws") or []),
            "statedDomain": stated.get("domain") if stated else None,
            "statedObservations": stated.get("observations") if stated else None,
            "statedBounds": stated_bounds,
            "statedGapMode": stated.get("gap_mode") if stated else None,
            "statedModels": stated.get("models") if stated else None,
            "statedChecker": stated.get("checker") if stated else None,
            "reuse": parsed_row.get("reuse"),
            "hasSearchField": has_search_field,
            "searchRan": search_ran,
            "searchEngine": raw_search.get("engine") if isinstance(raw_search, dict) else None,
            "counterexample": parsed_row.get("counterexample"),
            "problem": parsed_row.get("problem"),
            "proof": parsed_row.get("proof"),
        }

    stderr_text = stderr.strip()
    if not stripped_out and exit_code == 2 and any(marker in stderr_text for marker in CACHE_REFUSAL_MARKERS):
        return {
            **base_stage,
            "stageKind": "cache_refusal",
            "verdict": "cache_refusal",
            "problem": stderr_text,
            "searchRan": False,
            "reuse": None,
        }

    return {
        **base_stage,
        "stageKind": "tool_error",
        "verdict": "tool_error",
        "problem": stderr_text or "Non-JSON or empty output from jvmcontract prove",
        "searchRan": False,
        "reuse": None,
    }


def run_scoped_prove_stage(
    stage_name: str,
    jvmcontract_bin: Path,
    classes_dir: Path,
    target: str,
    assert_expr: str,
    cache_dir: Path,
    work_dir: Path,
    env: dict[str, str],
) -> dict[str, Any]:
    """Run one `jvmcontract prove` invocation inside the required systemd-run 4G/300s scope."""
    if work_dir.exists():
        raise AssertionError(f"Stage {stage_name} work directory must not pre-exist: {work_dir}")
    initial_cache_empty = len(read_cache_entries(cache_dir)) == 0
    binary_sha256 = "sha256:" + sha256_file(jvmcontract_bin)
    prove_args = [
        str(jvmcontract_bin),
        "prove",
        target,
        "--classes",
        str(classes_dir),
        "--assert",
        assert_expr,
        "--engine",
        "native",
        "--gaps",
        "strict",
        "--unwind",
        "16",
        "--max-array-length",
        "8",
        "--timeout",
        "60",
        "--cache",
        str(cache_dir),
        "--work",
        str(work_dir),
        "--json",
    ]
    full_cmd = [*SYSTEMD_SCOPE_PREFIX, *prove_args]
    res = subprocess.run(full_cmd, env=env, capture_output=True, text=True)
    cache_entries = read_cache_entries(cache_dir)
    return parse_prove_stage_output(
        stage_name=stage_name,
        prove_args=prove_args,
        binary_sha256=binary_sha256,
        classes_dir=classes_dir,
        cache_dir=cache_dir,
        work_dir=work_dir,
        initial_cache_empty=initial_cache_empty,
        exit_code=res.returncode,
        stdout=res.stdout,
        stderr=res.stderr,
        cache_entries=cache_entries,
    )


def _require_stored_build_a_and_exact_repeat(
    a_cold: dict[str, Any],
    a_repeat: dict[str, Any],
    a_key: str,
) -> str:
    """Require Build A cold to run a fresh search and store `a_key` with non-empty provenance, and Build A repeat to hit that exact stored record without searching."""
    if not isinstance(a_key, str) or not a_key.startswith("sha256:") or len(a_key) != 71:
        raise ValueError(f"Invalid claimKeyA: {a_key!r}")
    if (
        a_cold.get("stageKind") != "outcome"
        or a_cold.get("verdict") != "verified"
        or a_cold.get("exitCode") != 0
        or a_cold.get("searchRan") is not True
        or a_cold.get("reuse") is not None
    ):
        raise ValueError("Build A cold stage must verify via a fresh solver search with no prior cache reuse")

    a_cold_records = a_cold.get("cacheRecords")
    if not isinstance(a_cold_records, dict) or a_key not in a_cold_records:
        raise ValueError("Build A cold stage did not store a cache record for claimKeyA")
    a_record = a_cold_records[a_key]
    if not isinstance(a_record, dict) or a_record.get("verdict") != "verified":
        raise ValueError("Build A cold cache record for claimKeyA does not record verdict == 'verified'")
    a_prov = a_record.get("provenance")
    if not isinstance(a_prov, str) or not a_prov.strip():
        raise ValueError("Build A cold cache record for claimKeyA is missing non-empty provenance")

    expected_reuse = {"kind": "exact", "key": a_key, "from": a_prov}
    if (
        a_repeat.get("stageKind") != "outcome"
        or a_repeat.get("verdict") != "verified"
        or a_repeat.get("exitCode") != 0
        or a_repeat.get("searchRan") is not False
        or a_repeat.get("hasSearchField", False) is not False
        or a_repeat.get("reuse") != expected_reuse
    ):
        raise ValueError(
            "Build A repeat stage failed to demonstrate an exact non-search cache hit matching Build A's stored key and provenance"
        )
    a_rep_records = a_repeat.get("cacheRecords")
    if (
        not isinstance(a_rep_records, dict)
        or not isinstance(a_rep_records.get(a_key), dict)
        or a_rep_records[a_key].get("verdict") != "verified"
        or a_rep_records[a_key].get("provenance") != a_prov
    ):
        raise ValueError("Build A repeat stage cacheRecords do not preserve Build A's stored verified record and provenance")
    return a_prov


def classify_route(
    jvm_behavior: dict[str, Any],
    dependency_coverage: dict[str, Any],
    impact_summary: dict[str, Any],
    native_eligibility: dict[str, Any],
    warm_vs_cold: dict[str, Any],
) -> dict[str, Any]:
    """Classify a route into distinct diagnostic outcomes without equating closure equality to stale reuse.

    Only an observed exact cache hit on warm Build B matching Build A's stored key and provenance—after
    Build A cold ran a fresh search and stored that record, Build A repeat demonstrated an exact hit on
    it, all four stages shared the same normalized command, binary, domain, and checker settings, and
    cold Build B ran a fresh search refuting the JVM-contradicted claim—establishes `stale_proof_served`.
    """
    a_holds = bool(jvm_behavior["allAHold"])
    b_holds = bool(jvm_behavior["allBHold"])
    missing = list(dependency_coverage["missingConcreteMethodsA"] or dependency_coverage["missingConcreteMethodsB"])
    impact_status = impact_summary["status"]
    misleading_impact = (not b_holds and a_holds) and impact_status == "unchanged"
    keys_equal = bool(native_eligibility["claimKeysEqual"])

    if warm_vs_cold.get("status") != "observed":
        if missing and misleading_impact and keys_equal:
            category = "missing_code_dependency_and_misleading_impact_solver_open"
            explanation = (
                "Physical JVM contradicts the claim on Build B while Build A satisfies it; "
                "production closure omits the changed concrete callback method, `jvmcontract impact` "
                "misleadingly reports `unchanged`, and Build A and Build B project to the identical "
                "native property ClaimKey. Actual warm-vs-cold native verdict remains open until the "
                "4-stage scoped solver probe runs, because a matching closure alone cannot establish "
                "stale verification."
            )
        elif not missing and impact_status == "invalidated" and not keys_equal:
            category = "dependency_tracked_key_changed_solver_open"
            explanation = (
                "Production closure tracks the concrete implementation, `jvmcontract impact` reports "
                "`invalidated`, and the property ClaimKey changes on Build B; actual warm-vs-cold "
                "native verdict remains open until the 4-stage scoped solver probe runs."
            )
        else:
            category = "unchanged_behavior_and_key_solver_open"
            explanation = (
                "Both builds satisfy the property on the JVM, production closure has no missing "
                "callback dependency, `jvmcontract impact` reports `unchanged`, and ClaimKeys match; "
                "actual warm-vs-cold native verdict remains open until the 4-stage scoped solver probe runs."
            )
        return {
            "category": category,
            "missingCodeDependency": bool(missing),
            "misleadingImpactReport": misleading_impact,
            "staleProofServed": False,
            "freshCheckerMistake": False,
            "explanation": explanation,
        }

    # 1. Structural, scoping, command-stability, and directory-isolation checks across all 4 stages.
    stages: list[dict[str, Any]] = []
    for name in ("a_cold", "a_repeat", "b_warm", "b_cold"):
        st = warm_vs_cold.get(name)
        if not isinstance(st, dict):
            raise ValueError(f"Missing required comparison stage {name!r}")
        if st.get("scoped") is not True:
            raise ValueError(f"Unscoped solver run rejected in stage {name}")
        stages.append(st)
    a_cold, a_repeat, b_warm, b_cold = stages

    expected_bin_sha = ((native_eligibility.get("canonicalClaimA") or {}).get("tools") or {}).get("binary")
    first_bin_sha = a_cold.get("binarySha256")
    if not isinstance(first_bin_sha, str) or not first_bin_sha.startswith("sha256:"):
        raise ValueError("Stage binarySha256 missing or invalid")
    if expected_bin_sha and first_bin_sha != expected_bin_sha:
        raise ValueError("Stage binarySha256 does not match canonicalClaimA.tools.binary")
    for st in stages:
        if st.get("binarySha256") != first_bin_sha:
            raise ValueError("Binary digest changed across warm/cold comparison stages")

    norm_cmds: list[list[str]] = []
    for st in stages:
        raw_cmd = st.get("command")
        norm, extracted = normalize_prove_command(raw_cmd)  # type: ignore[arg-type]
        if st.get("commandNormalized") is not None and st["commandNormalized"] != norm:
            raise ValueError("Stage commandNormalized disagrees with stage command")
        if (
            extracted["--classes"] != st.get("classesDir")
            or extracted["--cache"] != st.get("cacheDir")
            or extracted["--work"] != st.get("workDir")
        ):
            raise ValueError("Stage command path flags do not match classesDir/cacheDir/workDir")
        norm_cmds.append(norm)
    if any(nc != norm_cmds[0] for nc in norm_cmds[1:]):
        raise ValueError("Stage command changed across warm/cold comparison stages")

    work_dirs = {st.get("workDir") for st in stages}
    if len(work_dirs) != 4 or any(not isinstance(w, str) or not w for w in work_dirs):
        raise ValueError("All four stages must execute in distinct fresh work directories")

    if (
        not a_cold.get("classesDir")
        or a_cold.get("classesDir") != a_repeat.get("classesDir")
        or not b_warm.get("classesDir")
        or b_warm.get("classesDir") != b_cold.get("classesDir")
        or a_cold.get("classesDir") == b_warm.get("classesDir")
    ):
        raise ValueError("Stages must bind a_cold/a_repeat to Build A classes and b_warm/b_cold to distinct Build B classes")

    if (
        not a_cold.get("cacheDir")
        or a_cold.get("cacheDir") != a_repeat.get("cacheDir")
        or len({a_cold.get("cacheDir"), b_warm.get("cacheDir"), b_cold.get("cacheDir")}) != 3
        or not b_warm.get("cacheDir")
        or not b_cold.get("cacheDir")
    ):
        raise ValueError("Stages must share cache_a only between a_cold and a_repeat and isolate cache_b_warm and cache_b_cold")

    if a_cold.get("initialCacheEmpty") is not True or b_cold.get("initialCacheEmpty") is not True:
        raise ValueError("Cold stages a_cold and b_cold must start with an empty proof cache")

    # 2. Separate timeouts/resource limits and non-JSON/crash tool failures from safe refusals.
    if any(
        st.get("stageKind") == "timeout"
        or st.get("exitCode") in (124, 137)
        or (isinstance(st.get("exitCode"), int) and st["exitCode"] < 0)
        for st in stages
    ):
        return {
            "category": "timeout_or_resource_limit",
            "missingCodeDependency": bool(missing),
            "misleadingImpactReport": misleading_impact,
            "staleProofServed": False,
            "freshCheckerMistake": False,
            "explanation": "At least one comparison stage hit a timeout, path budget, or memory/resource limit; verdict remains undecided.",
        }

    if any(st.get("stageKind") not in ("outcome", "cache_refusal") for st in stages):
        return {
            "category": "tool_or_environment_failure",
            "missingCodeDependency": bool(missing),
            "misleadingImpactReport": misleading_impact,
            "staleProofServed": False,
            "freshCheckerMistake": False,
            "explanation": "At least one comparison stage failed with a non-JSON tool/environment error or invalid wire exit code.",
        }

    # 3. Validate wire contract, property, domain, checker settings, and search/reuse invariants on outcome stages.
    outcome_stages = [st for st in stages if st.get("stageKind") == "outcome"]
    for st in outcome_stages:
        verdict = st.get("verdict")
        expected_exit = 0 if verdict == "verified" else (1 if verdict in ("violation", "unverifiable") else None)
        if expected_exit is None or st.get("exitCode") != expected_exit:
            return {
                "category": "tool_or_environment_failure",
                "missingCodeDependency": bool(missing),
                "misleadingImpactReport": misleading_impact,
                "staleProofServed": False,
                "freshCheckerMistake": False,
                "explanation": "An outcome stage carried an invalid verdict or mismatched process exit code.",
            }
        if st.get("target") != jvm_behavior["target"]:
            raise ValueError("Target changed across warm/cold comparison stages")
        if st.get("assert") != jvm_behavior["assertExpr"]:
            raise ValueError("Property assertion changed across warm/cold comparison stages")
        if st.get("reuse") is not None and (st.get("searchRan") is not False or st.get("hasSearchField", False) is not False):
            raise ValueError(f"Stage {st.get('stage')} simultaneously reported cache reuse and a solver search")

    if outcome_stages:
        ref_assume = outcome_stages[0].get("assume")
        ref_throws = list(outcome_stages[0].get("throws") or [])
        for st in outcome_stages[1:]:
            if st.get("assume") != ref_assume or list(st.get("throws") or []) != ref_throws:
                raise ValueError("Property assume/throws clauses changed across warm/cold comparison stages")

    decided_stages = [st for st in outcome_stages if st.get("verdict") in ("verified", "violation")]
    if decided_stages:
        ref = decided_stages[0]
        if not isinstance(ref.get("domain"), str) or not ref["domain"].strip():
            raise ValueError("Decided outcome stage is missing non-empty property domain")
        for field in ("statedDomain", "statedBounds", "statedGapMode", "statedModels", "statedChecker"):
            if ref.get(field) is None:
                raise ValueError(f"Decided outcome stage is missing required statement metadata {field}")
        for st in decided_stages[1:]:
            if st.get("domain") != ref.get("domain"):
                raise ValueError("Property domain changed across warm/cold comparison stages")
            for field in ("statedDomain", "statedBounds", "statedGapMode", "statedModels", "statedChecker"):
                if st.get(field) != ref.get(field):
                    raise ValueError(f"Statement {field} changed across warm/cold comparison stages")

    for cold_st in (a_cold, b_cold):
        if cold_st.get("reuse") is not None:
            raise ValueError(f"Cold stage {cold_st.get('stage')} unexpectedly reported cache reuse")
        if cold_st.get("stageKind") == "outcome" and cold_st.get("verdict") in ("verified", "violation"):
            if cold_st.get("searchRan") is not True:
                raise ValueError(f"Cold stage {cold_st.get('stage')} produced a decided verdict without running a solver search")

    # 4. Check fresh checker mistake on cold Build B before considering refusals on other stages.
    if a_holds and not b_holds and b_cold.get("stageKind") == "outcome" and b_cold.get("verdict") == "verified":
        return {
            "category": "fresh_checker_mistake",
            "missingCodeDependency": bool(missing),
            "misleadingImpactReport": misleading_impact,
            "staleProofServed": False,
            "freshCheckerMistake": True,
            "explanation": (
                "Cold Build B ran a fresh native solver search with an empty cache and still "
                "verified a claim contradicted by the physical JVM."
            ),
        }

    # 5. Genuine safe refusal (cache refusal or wire `unverifiable`), never masking a contradicted `verified`.
    if any(
        st.get("stageKind") == "cache_refusal"
        or (st.get("stageKind") == "outcome" and st.get("verdict") == "unverifiable")
        for st in stages
    ):
        if not b_holds and (b_warm.get("verdict") == "verified" or b_cold.get("verdict") == "verified"):
            raise ValueError("Refusal on one stage cannot classify as safe_refusal when Build B returned a contradicted `verified`")
        return {
            "category": "safe_refusal",
            "missingCodeDependency": bool(missing),
            "misleadingImpactReport": misleading_impact,
            "staleProofServed": False,
            "freshCheckerMistake": False,
            "explanation": "The checker safely refused or returned `unverifiable` without serving any contradicted verification.",
        }

    # 6. Decided 4-stage outcomes: require Build A cold stored record + exact Build A repeat cache hit.
    a_key = native_eligibility["claimKeyA"]
    b_key = native_eligibility["claimKeyB"]

    if a_holds and not b_holds:
        a_prov = _require_stored_build_a_and_exact_repeat(a_cold, a_repeat, a_key)
        expected_reuse = {"kind": "exact", "key": a_key, "from": a_prov}
        if b_warm.get("verdict") == "verified":
            b_warm_records = b_warm.get("cacheRecords")
            warm_record_matches = (
                isinstance(b_warm_records, dict)
                and isinstance(b_warm_records.get(a_key), dict)
                and b_warm_records[a_key].get("verdict") == "verified"
                and b_warm_records[a_key].get("provenance") == a_prov
            )
            if (
                keys_equal
                and b_key == a_key
                and b_warm.get("searchRan") is False
                and b_warm.get("hasSearchField", False) is False
                and b_warm.get("reuse") == expected_reuse
                and warm_record_matches
                and b_cold.get("verdict") == "violation"
                and b_cold.get("searchRan") is True
                and b_cold.get("reuse") is None
            ):
                return {
                    "category": "stale_proof_served",
                    "missingCodeDependency": bool(missing),
                    "misleadingImpactReport": misleading_impact,
                    "staleProofServed": True,
                    "freshCheckerMistake": False,
                    "explanation": (
                        "Confirmed stale verification: Build A verified via fresh search and stored the claim with "
                        "recorded provenance, Build A repeat hit that exact cached record, and warm Build B hit "
                        "that exact stored key and provenance to serve `verified` with no solver search while cold "
                        "Build B ran a fresh search and refuted the JVM-contradicted claim."
                    ),
                }
            raise ValueError(
                "Warm Build B returned verified on a contradicted build without matching Build A's stored key, provenance, and cold refutation"
            )

        b_warm_records = b_warm.get("cacheRecords")
        warm_holds_a_record = (
            isinstance(b_warm_records, dict)
            and isinstance(b_warm_records.get(a_key), dict)
            and b_warm_records[a_key].get("verdict") == "verified"
            and b_warm_records[a_key].get("provenance") == a_prov
        )
        if (
            b_warm.get("verdict") == "violation"
            and b_warm.get("searchRan") is True
            and b_warm.get("reuse") is None
            and warm_holds_a_record
            and not keys_equal
            and b_key != a_key
            and b_cold.get("verdict") == "violation"
            and b_cold.get("searchRan") is True
            and b_cold.get("reuse") is None
        ):
            return {
                "category": "keyed_miss",
                "missingCodeDependency": bool(missing),
                "misleadingImpactReport": misleading_impact,
                "staleProofServed": False,
                "freshCheckerMistake": False,
                "explanation": (
                    "Changed implementation altered the code closure and ClaimKey, causing warm Build B "
                    "to miss Build A's stored cache record, run a fresh native search, and refute the falsified claim."
                ),
            }

    if a_holds and b_holds:
        a_prov = _require_stored_build_a_and_exact_repeat(a_cold, a_repeat, a_key)
        expected_reuse = {"kind": "exact", "key": a_key, "from": a_prov}
        b_warm_records = b_warm.get("cacheRecords")
        warm_record_matches = (
            isinstance(b_warm_records, dict)
            and isinstance(b_warm_records.get(a_key), dict)
            and b_warm_records[a_key].get("verdict") == "verified"
            and b_warm_records[a_key].get("provenance") == a_prov
        )
        if (
            keys_equal
            and b_key == a_key
            and b_warm.get("verdict") == "verified"
            and b_warm.get("searchRan") is False
            and b_warm.get("hasSearchField", False) is False
            and b_warm.get("reuse") == expected_reuse
            and warm_record_matches
            and b_cold.get("verdict") == "verified"
            and b_cold.get("searchRan") is True
            and b_cold.get("reuse") is None
        ):
            return {
                "category": "valid_cache_hit",
                "missingCodeDependency": bool(missing),
                "misleadingImpactReport": False,
                "staleProofServed": False,
                "freshCheckerMistake": False,
                "explanation": "Both builds satisfy the claim and warm Build B legitimately reused Build A's stored proof.",
            }

    return {
        "category": "other_observed_combination",
        "missingCodeDependency": bool(missing),
        "misleadingImpactReport": misleading_impact,
        "staleProofServed": False,
        "freshCheckerMistake": False,
        "explanation": "Observed warm/cold combination did not match any standard bucket; inspect raw stage receipts.",
    }


def explain_non_code_key_parts(sample_claim: dict[str, Any]) -> dict[str, Any]:
    """Document and demonstrate every CanonicalClaim field outside `closures.after` that changes ClaimKey."""
    base_key = recompute_claim_key_python(sample_claim)
    variations: list[dict[str, Any]] = []

    def try_mut(label: str, mutator: Any) -> None:
        copy = json.loads(json.dumps(sample_claim))
        mutator(copy)
        new_key = recompute_claim_key_python(copy)
        assert new_key != base_key, f"Mutation {label} unexpectedly kept ClaimKey {base_key}"
        variations.append({"part": label, "changedKey": new_key})

    try_mut("tools.binary (rebuilt executable or different driver binary)", lambda c: c["tools"].__setitem__("binary", "sha256:" + "11" * 32))
    try_mut("tools.jdk ($JAVA_HOME/release digest)", lambda c: c["tools"].__setitem__("jdk", "sha256:" + "22" * 32))
    try_mut("tools.models (embedded JDK model classes digest or --no-models)", lambda c: c["tools"].__setitem__("models", "none"))
    try_mut("tools.checker (gap mode, solver, shrink, --java-home, or multi-release feature)", lambda c: c["tools"].__setitem__("checker", c["tools"]["checker"].replace("gaps strict", "gaps assume")))
    try_mut("bounds.unwind (--unwind)", lambda c: c["bounds"].__setitem__("unwind", c["bounds"]["unwind"] + 1))
    try_mut("bounds.max_array_length (--max-array-length)", lambda c: c["bounds"].__setitem__("max_array_length", c["bounds"]["max_array_length"] + 1))
    try_mut("assumptions (--assert / --assume / --throws / --nullable / --plan)", lambda c: c["assumptions"].__setitem__(2, 'assert: "result == n + 0"'))
    try_mut("contract.inputs[].name (compiling without javac -parameters -> arg0)", lambda c: c["contract"]["inputs"][0].__setitem__("name", "arg0"))

    return {
        "projectionHeader": PROJECTION_HEADER,
        "baseSampleKey": base_key,
        "invariantTo": [
            "output --work directory path",
            "--cache directory path",
            "--timeout deadline seconds",
            "build directory path of --classes (only classfile contents & closure parts enter closures.after)",
            "wall-clock timestamp (stored only in ResultRecord.provenance, never in CanonicalClaim)",
        ],
        "sensitiveNonCodeParts": variations,
    }


def analyze_route(
    spec: RouteSpec,
    scratch: Path,
    rust_binding: dict[str, Any],
    driver_dir: Path,
    env: dict[str, str],
    run_probe: bool = False,
) -> dict[str, Any]:
    """Run complete static, bytecode, impact, eligibility, and JVM analysis (plus optional scoped probe) for one route."""
    jvmcontract_bin = Path(rust_binding["jvmcontractBinaryPath"])
    inspector_bin = Path(rust_binding["staticInspectorBinaryPath"])
    route_dir = scratch / "routes" / spec.route_id
    build_a = compile_java_build(route_dir / "build_a", spec.sources_a, env)
    build_b = compile_java_build(route_dir / "build_b", spec.sources_b, env)
    cls_a = Path(build_a["classesDir"])
    cls_b = Path(build_b["classesDir"])

    # Changed / unchanged compiled .class bytes between Build A and Build B
    all_cf_names = sorted(set(build_a["classDigests"]) | set(build_b["classDigests"]))
    changed_classes = [
        name
        for name in all_cf_names
        if build_a["classDigests"].get(name) != build_b["classDigests"].get(name)
    ]

    # Fresh physical JVM observations (one fresh JVM process per call)
    caller_dot_class = spec.target.split("#", 1)[0]
    caller_internal = caller_dot_class.replace(".", "/")
    obs_a = [
        observe_on_fresh_jvm(cls_a, driver_dir, caller_dot_class, spec.method_name, x, spec.assert_expr, env)
        for x in spec.witness_inputs
    ]
    obs_b = [
        observe_on_fresh_jvm(cls_b, driver_dir, caller_dot_class, spec.method_name, x, spec.assert_expr, env)
        for x in spec.witness_inputs
    ]
    extra_obs = []
    for extra_cls, extra_m in spec.extra_jvm_checks:
        ea = observe_on_fresh_jvm(cls_a, driver_dir, extra_cls, extra_m, None, None, env)
        eb = observe_on_fresh_jvm(cls_b, driver_dir, extra_cls, extra_m, None, None, env)
        extra_obs.append({"target": f"{extra_cls}#{extra_m}", "buildA": ea, "buildB": eb})

    jvm_behavior = {
        "target": spec.target,
        "descriptor": spec.descriptor,
        "assertExpr": spec.assert_expr,
        "buildA": obs_a,
        "buildB": obs_b,
        "allAHold": all(bool(r["propertyHolds"]) for r in obs_a),
        "allBHold": all(bool(r["propertyHolds"]) for r in obs_b),
        "extraChecks": extra_obs,
    }

    # javap disassembly of caller class (captures exact BootstrapMethods for method_ref_supplier)
    javap_res = subprocess.run(
        ["javap", "-v", "-p", str(cls_a / f"{caller_internal}.class")],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    javap_sha256 = sha256_bytes(javap_res.stdout.encode("utf-8"))

    # Independent pure-Python bytecode dependency derivation
    indep_a = derive_independent_dependencies(cls_a, caller_internal, spec.method_name, spec.descriptor)
    indep_b = derive_independent_dependencies(cls_b, caller_internal, spec.method_name, spec.descriptor)

    # Production static inspection (zero solver)
    insp_res = subprocess.run(
        [
            str(inspector_bin),
            "--before",
            str(cls_a),
            "--after",
            str(cls_b),
            "--target",
            spec.target,
            "--assert",
            spec.assert_expr,
            "--jvmcontract-bin",
            str(jvmcontract_bin),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    static_rep = json.loads(insp_res.stdout)

    # Independent Python ClaimKey recomputation check against production spec::cache::key
    py_key_a = recompute_claim_key_python(static_rep["build_a"]["canonical_claim"])
    py_key_b = recompute_claim_key_python(static_rep["build_b"]["canonical_claim"])
    if py_key_a != static_rep["build_a"]["jvmcontract_claim_key"]:
        raise AssertionError(f"Python/Rust ClaimKey mismatch on A: {py_key_a} != {static_rep['build_a']['jvmcontract_claim_key']}")
    if py_key_b != static_rep["build_b"]["jvmcontract_claim_key"]:
        raise AssertionError(f"Python/Rust ClaimKey mismatch on B: {py_key_b} != {static_rep['build_b']['jvmcontract_claim_key']}")

    # Cross-check against actual `jvmcontract impact --json` CLI subprocess (static, zero solver)
    imp_cli = subprocess.run(
        [
            str(jvmcontract_bin),
            "impact",
            "--before",
            str(cls_a),
            "--after",
            str(cls_b),
            "--target",
            spec.target,
            "--json",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    imp_cli_json = json.loads(imp_cli.stdout)
    if imp_cli_json != static_rep["impact_report"]:
        raise AssertionError(f"CLI impact mismatch: {imp_cli_json} != {static_rep['impact_report']}")

    # Cross-check native eligibility via actual `jvmcontract gaps --json` CLI subprocess (static, zero solver)
    gaps_a_res = subprocess.run(
        [str(jvmcontract_bin), "gaps", "--classes", str(cls_a), "--target", spec.target, "--json"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    gaps_b_res = subprocess.run(
        [str(jvmcontract_bin), "gaps", "--classes", str(cls_b), "--target", spec.target, "--json"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    gaps_a_json = json.loads(gaps_a_res.stdout)
    gaps_b_json = json.loads(gaps_b_res.stdout)
    gaps_a_list = gaps_a_json.get("gaps", gaps_a_json) if isinstance(gaps_a_json, dict) else gaps_a_json
    gaps_b_list = gaps_b_json.get("gaps", gaps_b_json) if isinstance(gaps_b_json, dict) else gaps_b_json

    closure_methods_a = sorted(
        k.removeprefix("method ")
        for k in static_rep["build_a"]["closure_parts"]
        if k.startswith("method ")
    )
    closure_methods_b = sorted(
        k.removeprefix("method ")
        for k in static_rep["build_b"]["closure_parts"]
        if k.startswith("method ")
    )
    missing_concrete_a = sorted(set(indep_a["expectedConcreteMethods"]) - set(closure_methods_a))
    missing_concrete_b = sorted(set(indep_b["expectedConcreteMethods"]) - set(closure_methods_b))

    dependency_coverage = {
        "callerClass": caller_internal,
        "callerDisassemblySha256": javap_sha256,
        "changedClassFiles": changed_classes,
        "classDigestsA": build_a["classDigests"],
        "classDigestsB": build_b["classDigests"],
        "sourceDigestsA": build_a["sourceDigests"],
        "sourceDigestsB": build_b["sourceDigests"],
        "independentExpectedClassesA": indep_a["expectedClasses"],
        "independentExpectedMethodsA": indep_a["expectedMethods"],
        "independentExpectedConcreteMethodsA": indep_a["expectedConcreteMethods"],
        "independentCallbackEdgesA": indep_a["callbackEdges"],
        "productionClosurePartsA": static_rep["build_a"]["closure_parts"],
        "productionClosurePartsB": static_rep["build_b"]["closure_parts"],
        "productionClosureMethodsA": closure_methods_a,
        "productionClosureMethodsB": closure_methods_b,
        "missingConcreteMethodsA": missing_concrete_a,
        "missingConcreteMethodsB": missing_concrete_b,
        "closureDigestA": static_rep["build_a"]["closure_digest"],
        "closureDigestB": static_rep["build_b"]["closure_digest"],
        "cacheVersionDigestA": static_rep["build_a"]["cache_version_digest"],
        "cacheVersionDigestB": static_rep["build_b"]["cache_version_digest"],
        "closurePartChangesAToB": static_rep["closure_changes_a_to_b"],
    }

    claim_imp = static_rep["impact_report"]["claims"][0]
    impact_summary = {
        "status": claim_imp["status"],
        "changes": claim_imp.get("changes", []),
        "reason": claim_imp.get("reason"),
        "rendered": static_rep["impact_rendered"].strip(),
    }

    static_gap_free_a = len(gaps_a_list) == 0
    static_gap_free_b = len(gaps_b_list) == 0
    eligibility_note = (
        "Static `jvmcontract gaps` reports zero unspecialized gap sites on both builds; "
        "actual `--engine native --gaps strict` execution remains open until `--probe` runs."
        if (static_gap_free_a and static_gap_free_b)
        else (
            "Static `jvmcontract gaps` (`--gaps advised` preflight) reports unspecialized JDK receiver/SAM gap sites; "
            "actual `--engine native --gaps strict` behavior is not inferred statically and remains open until `--probe` runs."
        )
    )
    native_eligibility: dict[str, Any] = {
        "propertyCacheKeyableA": True,
        "propertyCacheKeyableB": True,
        "staticGapsA": gaps_a_list,
        "staticGapsB": gaps_b_list,
        "staticGapFreeA": static_gap_free_a,
        "staticGapFreeB": static_gap_free_b,
        "dynamicNativeRouting": "open",
        "eligibilityNote": eligibility_note,
        "jvmcontractBinarySha256": rust_binding["jvmcontractBinarySha256"],
        "jvmcontractRlibSha256": rust_binding["jvmcontractRlibSha256"],
        "staticInspectorBinarySha256": rust_binding["staticInspectorBinarySha256"],
        "claimKeyA": static_rep["build_a"]["jvmcontract_claim_key"],
        "claimKeyB": static_rep["build_b"]["jvmcontract_claim_key"],
        "pythonRecomputedKeyA": py_key_a,
        "pythonRecomputedKeyB": py_key_b,
        "inspectorBinaryKeyA": static_rep["build_a"]["inspector_claim_key"],
        "claimKeysEqual": static_rep["jvmcontract_claim_key_equal"],
        "codeDigestsEqual": static_rep["code_digest_equal"],
        "nonCodeClaimDifferences": static_rep["non_code_claim_differences"],
        "canonicalClaimA": static_rep["build_a"]["canonical_claim"],
        "canonicalClaimB": static_rep["build_b"]["canonical_claim"],
    }

    scope_check = check_systemd_scope_available(env)
    if run_probe:
        if not scope_check["available"]:
            raise RuntimeError(
                "Refusing unscoped `jvmcontract prove` execution: prescribed `systemd-run --user --scope` "
                f"wrapper failed (exit {scope_check['exitCode']}): {scope_check['stderr']}"
            )
        probe_dir = route_dir / "probes"
        cache_a = probe_dir / "cache_a"
        a_cold = run_scoped_prove_stage(
            "a_cold", jvmcontract_bin, cls_a, spec.target, spec.assert_expr, cache_a, probe_dir / "work_a_cold", env
        )
        # Copy cache_a immediately after a_cold for b_warm so warm B tests Build A's exact cold cache state.
        cache_b_warm = probe_dir / "cache_b_warm"
        if cache_a.exists():
            shutil.copytree(cache_a, cache_b_warm)
        a_repeat = run_scoped_prove_stage(
            "a_repeat", jvmcontract_bin, cls_a, spec.target, spec.assert_expr, cache_a, probe_dir / "work_a_repeat", env
        )
        b_warm = run_scoped_prove_stage(
            "b_warm", jvmcontract_bin, cls_b, spec.target, spec.assert_expr, cache_b_warm, probe_dir / "work_b_warm", env
        )
        b_cold = run_scoped_prove_stage(
            "b_cold",
            jvmcontract_bin,
            cls_b,
            spec.target,
            spec.assert_expr,
            probe_dir / "cache_b_cold",
            probe_dir / "work_b_cold",
            env,
        )
        if (
            a_cold.get("stageKind") == "outcome"
            and a_cold.get("verdict") in ("verified", "violation")
            and b_cold.get("stageKind") == "outcome"
            and b_cold.get("verdict") in ("verified", "violation")
        ):
            native_eligibility["dynamicNativeRouting"] = "decided"
        elif any(
            st.get("stageKind") == "cache_refusal"
            or (st.get("stageKind") == "outcome" and st.get("verdict") == "unverifiable")
            for st in (a_cold, b_cold)
        ):
            native_eligibility["dynamicNativeRouting"] = "refused_or_unverifiable"
        else:
            native_eligibility["dynamicNativeRouting"] = "undecided"
        warm_vs_cold: dict[str, Any] = {
            "status": "observed",
            "systemdScope": scope_check,
            "a_cold": a_cold,
            "a_repeat": a_repeat,
            "b_warm": b_warm,
            "b_cold": b_cold,
        }
    else:
        warm_vs_cold = {
            "status": "open",
            "reason": (
                "Static mode runs zero solver calls; execute `python3 -B verification/experiments/callback-cache/diagnose.py "
                f"--probe {spec.route_id}` on a host with user systemd D-Bus access (one probe at a time under the 4G/300s "
                "cgroup scope) or submit the bounded verification job request."
            ),
            "systemdScopeInCurrentEnvironment": scope_check,
            "authorizedSingleProbeCommand": (
                f"python3 -B verification/experiments/callback-cache/diagnose.py --probe {spec.route_id}"
            ),
        }

    classification = classify_route(jvm_behavior, dependency_coverage, impact_summary, native_eligibility, warm_vs_cold)
    return {
        "routeId": spec.route_id,
        "kind": spec.kind,
        "summary": spec.summary,
        "jvmBehavior": jvm_behavior,
        "dependencyCoverage": dependency_coverage,
        "impact": impact_summary,
        "nativeEligibility": native_eligibility,
        "warmVsCold": warm_vs_cold,
        "classification": classification,
    }


def collect_environment_and_pins(rust_binding: dict[str, Any], env: dict[str, str]) -> dict[str, Any]:
    """Record exact source digests, checkout-bound Cargo artifacts, JDK release digest, and commits since a023b60355d1."""
    jvmcontract_bin = Path(rust_binding["jvmcontractBinaryPath"])
    file_pins = {
        rel: sha256_file(REPO_ROOT / rel)
        for rel in PINNED_LIB_FILES
    }
    file_pins["verification/experiments/callback-cache/static_inspector.rs"] = sha256_file(STATIC_INSPECTOR_RS)
    file_pins["verification/experiments/callback-cache/diagnose.py"] = sha256_file(Path(__file__).resolve())

    def cmd_line(cmd: list[str]) -> str:
        res = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
        out = (res.stdout.strip() or res.stderr.strip()).splitlines()
        return out[0] if out else ""

    java_home_res = subprocess.run(
        ["java", "-XshowSettings:properties", "-version"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    java_home_line = next(
        (
            line.split("=", 1)[1].strip()
            for line in (java_home_res.stderr + "\n" + java_home_res.stdout).splitlines()
            if "java.home =" in line
        ),
        "",
    )
    release_sha = None
    if java_home_line and (Path(java_home_line) / "release").is_file():
        release_sha = "sha256:" + sha256_file(Path(java_home_line) / "release")

    return {
        "pinnedSourceSha256": file_pins,
        "tools": {
            "javac": cmd_line(["javac", "-version"]),
            "java": cmd_line(["java", "-version"]),
            "javap": cmd_line(["javap", "-version"]),
            "rustc": cmd_line(["rustc", "--version"]),
            "cargo": cmd_line(["cargo", "--version"]),
            "javaHomeReleaseSha256": release_sha,
            "jvmcontractVersion": cmd_line([str(jvmcontract_bin), "--version"]),
            "rustBindingMode": rust_binding.get("bindingMode", "checkout-cargo-offline-locked-json"),
            "jvmcontractBinarySha256": rust_binding["jvmcontractBinarySha256"],
            "jvmcontractRlibSha256": rust_binding["jvmcontractRlibSha256"],
            "serdeJsonRlibSha256": rust_binding["serdeJsonRlibSha256"],
            "staticInspectorBinarySha256": rust_binding["staticInspectorBinarySha256"],
            "cargoManifestPath": rust_binding["cargoManifestPath"],
            "cargoLockSha256": rust_binding["cargoLockSha256"],
        },
        "reconciledChangesSinceA023b60355d1": {
            "referenceCommit": PRIOR_Q126_REF,
            "workspaceBaseCommit": BASE_COMMIT,
            "q126CompleteCommit": Q126_FINAL_COMMIT,
            "q142ClosedCommit": Q142_CLOSED_COMMIT,
            "libSrcChanges": [],
            "relevantChangedPaths": [
                "lib/tests/reuse_summaries.rs (Q142 caller-site summary rewrite assertions)",
                "lib/tests/summary_adapter_routes.rs (Q144 generated summary adapter routing checks)",
                "lib/tests/costs.json (inventory updates for new quick/tool tests)",
                "lib/tools/test_costs.py, lib/tools/run_evidence.py, lib/tools/test_quick_draw.py (quick remeasurement reporting)",
                "verification/findings.md (23f9dfc78842: Separate VF-217 search coverage from the recheck totals; untouched here)",
            ],
            "impactOnQ180Routes": "Zero production changes in lib/src/ between a023b60355d1 and eade98198b28.",
        },
        "boundedJobRequestIfQueued": {
            "note": "Not submitted per Q180 / work-list-26 rules (submit no job). Validated with --dry-run.",
            "command": [
                "python3",
                "jobs/pipeline.py",
                "submit",
                "--dry-run",
                "--purpose",
                "verify",
                "--workload",
                "verification",
                "--title",
                "Q180 warm vs cold native property cache comparison on callback edits",
                "--description",
                (
                    "Run the isolated Q180 callback-cache 4-stage fresh-process native property checks "
                    "(a_cold, a_repeat, b_warm, b_cold) across objects_hashcode, method_ref_supplier, "
                    "and the direct_dispatch, unrelated_edit, and unchanged_repeat controls."
                ),
                "--capability",
                "jvmcontract:native",
                "--requires",
                "cargo",
                "--requires",
                "javac",
                "--requires",
                "java",
                "--phase",
                "proof",
                "--step",
                "callback-cache",
                "python3 -B verification/experiments/callback-cache/diagnose.py --probe objects_hashcode --out q180-objects-hashcode.json",
                "--output",
                "q180-objects-hashcode.json",
                "--expected",
                "exits 0 with complete 4-stage JSON evidence distinguishing warm cache reuse from cold refutation",
                "--cpus",
                "2",
                "--memory",
                "4G",
                "--duration",
                "2m",
                "--timeout",
                "5m",
            ],
            "expectedResourceUsage": "< 30 s wall time, < 512 MiB peak RSS across 20 tiny scalar native property checks",
        },
    }


def _select_rust_binding(
    work_scratch: Path,
    prebuilt_bins: tuple[Path, Path] | None = None,
    export_dir: Path | None = None,
) -> dict[str, Any]:
    if prebuilt_bins is not None:
        binding = verify_prebuilt_rust_artifacts(prebuilt_bins[0], prebuilt_bins[1])
    else:
        binding = resolve_checkout_rust_artifacts(work_scratch)
    if export_dir is not None:
        export_rust_artifacts(binding, export_dir)
    return binding


def run_all_static(
    scratch: Path | None = None,
    prebuilt_bins: tuple[Path, Path] | None = None,
    export_dir: Path | None = None,
) -> dict[str, Any]:
    """Run the complete static + physical-JVM diagnostic across all five routes."""
    own_scratch = scratch is None
    work_scratch = scratch or create_scratch_root()
    try:
        env = clean_subprocess_env(work_scratch)
        rust_binding = _select_rust_binding(work_scratch, prebuilt_bins=prebuilt_bins, export_dir=export_dir)
        driver_dir = compile_witness_driver(work_scratch, env)

        routes_out: dict[str, Any] = {}
        for route_id in (
            "objects_hashcode",
            "method_ref_supplier",
            "direct_dispatch",
            "unrelated_edit",
            "unchanged_repeat",
        ):
            routes_out[route_id] = analyze_route(
                ROUTES[route_id],
                work_scratch,
                rust_binding,
                driver_dir,
                env,
                run_probe=False,
            )

        sample_claim = routes_out["objects_hashcode"]["nativeEligibility"]["canonicalClaimA"]
        meta = collect_environment_and_pins(rust_binding, env)
        return {
            "schema": "callback-cache-diagnostic/v1",
            "question": "Q180 · Can changing only a callback leave a cached Java proof standing?",
            "baseCommit": BASE_COMMIT,
            "environment": meta,
            "nonCodeKeySensitivity": explain_non_code_key_parts(sample_claim),
            "routes": routes_out,
        }
    finally:
        if own_scratch:
            shutil.rmtree(work_scratch, ignore_errors=True)


def run_single_probe(
    route_id: str,
    scratch: Path | None = None,
    prebuilt_bins: tuple[Path, Path] | None = None,
    export_dir: Path | None = None,
) -> dict[str, Any]:
    """Run one route including its 4-stage `systemd-run --user --scope` native solver probe."""
    if route_id not in ROUTES:
        raise KeyError(f"Unknown route {route_id}; choose from {sorted(ROUTES)}")
    own_scratch = scratch is None
    work_scratch = scratch or create_scratch_root(f"q180-probe-{route_id}-")
    try:
        env = clean_subprocess_env(work_scratch)
        rust_binding = _select_rust_binding(work_scratch, prebuilt_bins=prebuilt_bins, export_dir=export_dir)
        driver_dir = compile_witness_driver(work_scratch, env)
        return analyze_route(
            ROUTES[route_id],
            work_scratch,
            rust_binding,
            driver_dir,
            env,
            run_probe=True,
        )
    finally:
        if own_scratch:
            shutil.rmtree(work_scratch, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--static",
        action="store_true",
        help="Run static closure, impact, native-eligibility, ClaimKey, and fresh-JVM checks (default; zero solver).",
    )
    group.add_argument(
        "--probe",
        choices=sorted(ROUTES),
        help="Run one route's 4-stage warm-vs-cold native solver probe inside the required 4G/300s systemd user scope.",
    )
    parser.add_argument(
        "--prebuilt-jvmcontract",
        type=Path,
        help="Optional prebuilt jvmcontract executable, verified by SHA-256 against results.json and checkout sources.",
    )
    parser.add_argument(
        "--prebuilt-inspector",
        type=Path,
        help="Optional prebuilt static_inspector executable, verified by SHA-256 against results.json and checkout sources.",
    )
    parser.add_argument(
        "--export-rust-artifacts",
        type=Path,
        help="Optional directory outside /tmp and the checkout to save the verified jvmcontract and static_inspector binaries.",
    )
    parser.add_argument("--out", type=Path, help="Optional JSON output path.")
    args = parser.parse_args(argv)

    if (args.prebuilt_jvmcontract is None) != (args.prebuilt_inspector is None):
        parser.error("--prebuilt-jvmcontract and --prebuilt-inspector must be provided together")
    prebuilt_bins = (
        (args.prebuilt_jvmcontract, args.prebuilt_inspector)
        if args.prebuilt_jvmcontract is not None
        else None
    )

    try:
        if args.probe:
            report = run_single_probe(
                args.probe,
                prebuilt_bins=prebuilt_bins,
                export_dir=args.export_rust_artifacts,
            )
        else:
            report = run_all_static(
                prebuilt_bins=prebuilt_bins,
                export_dir=args.export_rust_artifacts,
            )
    except (RuntimeError, ValueError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

    rendered = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
