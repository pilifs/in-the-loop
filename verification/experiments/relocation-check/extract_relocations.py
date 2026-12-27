#!/usr/bin/env python3
"""Disposable genuine-producer extractor and physical-JVM corroborator for Q204.

Stages a 0-byte-modified copy of `lib/` in disposable scratch under
`~/.cache/in-the-loop/`, compiles synthetic multi-provider two-version Java
deployments (2-level static dependency chain with a transitive old-only class,
colliding binary names across two old providers in reversed search orders, a
compile-time-only stub available exclusively in the new deployment, shared
`CONSTANT_Utf8` entries between class/descriptor references and `String`
literals, and intentionally extra build/literal-mentioned classes), invokes
unmodified `jvmcontract::relocate::with_closure`, validates through
`validate_relocation.py`, binds live `java -Xverify:all` execution and in-JVM
loaded-class SHA-256 digests comparing the old deployment alone against the
relocated copy beside the new deployment, and exercises harmless CP-renumbering,
behavioral mismatches (with fresh candidate digests), malformed bytes,
unresolved linkage, unsupported scope, and a second independent input tree.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import validate_relocation  # noqa: E402


PRODUCER_RUST_FILES = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/relocate.rs",
    "lib/src/classpath.rs",
    "lib/src/class_bindings.rs",
    "lib/src/classfile/mod.rs",
    "lib/src/classfile/bytecode.rs",
    "lib/src/equivalence.rs",
)


# ---------------------------------------------------------------------------
# Synthetic Two-Version Multi-Provider Java Sources
# ---------------------------------------------------------------------------

OLD_CORE_SOURCES = {
    "dep/Token.java": """package dep;
public final class Token {
    private final int units;
    public Token(int units) { this.units = units; }
    public int units() { return units; }
}
""",
    "dep/PolicyAbort.java": """package dep;
public final class PolicyAbort extends RuntimeException {
    private final int code;
    public PolicyAbort(int code) { this.code = code; }
    public int fallbackCode() { return code; }
}
""",
    "dep/OldOnlyLeaf.java": """package dep;
public final class OldOnlyLeaf {
    public static int adjust(int u) { return u * 10 + 73; }
    public static int bonus_(int u) { return u * 10 + 87; }
}
""",
    "dep/Hop1.java": """package dep;
public final class Hop1 {
    public static int compute(int u) {
        if (u < 0) {
            throw new PolicyAbort(-700 + u);
        }
        return OldOnlyLeaf.adjust(u) + ProviderCodec.encode(u);
    }
}
""",
    "dep/MentionedOnlyByLiteral.java": """package dep;
public final class MentionedOnlyByLiteral {
    public static int marker() { return 33; }
}
""",
    "dep/UnreferencedLib.java": """package dep;
public final class UnreferencedLib {
    public static int unused() { return 777; }
}
""",
}

OLD_ALPHA_SOURCES = {
    "dep/ProviderCodec.java": """package dep;
public final class ProviderCodec {
    public static int encode(int u) { return u + 1100; }
    public static int directTag() { return 11; }
}
""",
}

OLD_BETA_SOURCES = {
    "dep/ProviderCodec.java": """package dep;
public final class ProviderCodec {
    public static int encode(int u) { return u + 2200; }
    public static int directTag() { return 22; }
}
""",
}

COMPILE_ONLY_NEW_STUB = {
    "newonly/FutureGate.java": """package newonly;
public final class FutureGate {
    public static int eval(int u) { return u + 5555; }
}
""",
}

OLD_BUILD_SOURCES = {
    "app/OrderScorer.java": """package app;

import dep.Hop1;
import dep.PolicyAbort;
import dep.ProviderCodec;
import dep.Token;
import newonly.FutureGate;

public final class OrderScorer {
    // Shares CONSTANT_Utf8("dep/ProviderCodec") with CONSTANT_Class(dep/ProviderCodec).
    public static final String CODEC_INTERNAL_NAME = "dep/ProviderCodec";
    // Shares CONSTANT_Utf8("Ldep/Token;") with field descriptor of `lastToken`.
    public static final String TOKEN_DESC_LITERAL = "Ldep/Token;";
    public Token lastToken;

    public static String codecLiteral() {
        return CODEC_INTERNAL_NAME;
    }

    public static String tokenDescriptorLiteral() {
        return TOKEN_DESC_LITERAL;
    }

    public static int score(int units) {
        if (!"dep/ProviderCodec".equals(codecLiteral()) || codecLiteral().length() != 17) {
            return -999999;
        }
        if (!"Ldep/Token;".equals(tokenDescriptorLiteral()) || tokenDescriptorLiteral().length() != 11) {
            return -888888;
        }
        try {
            Token tok = new Token(units);
            return Hop1.compute(tok.units()) + ProviderCodec.directTag();
        } catch (PolicyAbort ex) {
            return ex.fallbackCode();
        }
    }

    public static int probeNewOnly(int units) {
        return FutureGate.eval(units);
    }
}
""",
    "app/ExtraBuildHelper.java": """package app;
public final class ExtraBuildHelper {
    public static String mentionedLibraryLiteral() {
        return "dep/MentionedOnlyByLiteral";
    }
    public static int ping() {
        return 42;
    }
}
""",
}

NEW_LIB_SOURCES = {
    "dep/Token.java": """package dep;
public final class Token {
    private final int units;
    public Token(int units) { this.units = units * 2; }
    public int units() { return units; }
}
""",
    "dep/PolicyAbort.java": """package dep;
public final class PolicyAbort extends RuntimeException {
    private final int code;
    public PolicyAbort(int code) { this.code = code; }
    public int fallbackCode() { return code; }
}
""",
    "dep/ProviderCodec.java": """package dep;
public final class ProviderCodec {
    public static int encode(int u) { return u + 9900; }
    public static int directTag() { return 99; }
}
""",
    "dep/Hop1.java": """package dep;
public final class Hop1 {
    public static int compute(int u) {
        if (u < 0) {
            throw new PolicyAbort(-9700 + u);
        }
        return (u + 9100) + ProviderCodec.encode(u);
    }
}
""",
    "newonly/FutureGate.java": COMPILE_ONLY_NEW_STUB["newonly/FutureGate.java"],
}

NEW_BUILD_SOURCES = {
    "app/OrderScorer.java": """package app;

import dep.Hop1;
import dep.PolicyAbort;
import dep.ProviderCodec;
import dep.Token;
import newonly.FutureGate;

public final class OrderScorer {
    public static String codecLiteral() {
        return "dep/ProviderCodec";
    }

    public static int score(int units) {
        try {
            Token tok = new Token(units);
            return Hop1.compute(tok.units()) + ProviderCodec.directTag() + FutureGate.eval(units);
        } catch (PolicyAbort ex) {
            return ex.fallbackCode();
        }
    }

    public static int probeNewOnly(int units) {
        return FutureGate.eval(units);
    }
}
""",
}


POSITIVE_CASES: list[dict[str, Any]] = [
    {
        "caseId": "order-alpha-first",
        "description": "Two-level closure relocated under 'before' with old_lib_alpha ahead of old_lib_beta",
        "prefix": "before",
        "oldLibraryOrder": ["old_lib_core", "old_lib_alpha", "old_lib_beta"],
        "expectedCodecProvider": "old_lib_alpha",
        "expectedScoreAt5": 1239,
        "entryPoints": [
            {"owner": "app/OrderScorer", "name": "score", "descriptor": "(I)I"},
            {"owner": "app/OrderScorer", "name": "probeNewOnly", "descriptor": "(I)I"},
            {"owner": "app/OrderScorer", "name": "codecLiteral", "descriptor": "()Ljava/lang/String;"},
            {"owner": "app/OrderScorer", "name": "tokenDescriptorLiteral", "descriptor": "()Ljava/lang/String;"},
        ],
    },
    {
        "caseId": "order-beta-first",
        "description": "Two-level closure relocated under 'before' with reversed provider order old_lib_beta ahead of old_lib_alpha",
        "prefix": "before",
        "oldLibraryOrder": ["old_lib_core", "old_lib_beta", "old_lib_alpha"],
        "expectedCodecProvider": "old_lib_beta",
        "expectedScoreAt5": 2350,
        "entryPoints": [
            {"owner": "app/OrderScorer", "name": "score", "descriptor": "(I)I"},
            {"owner": "app/OrderScorer", "name": "probeNewOnly", "descriptor": "(I)I"},
            {"owner": "app/OrderScorer", "name": "codecLiteral", "descriptor": "()Ljava/lang/String;"},
            {"owner": "app/OrderScorer", "name": "tokenDescriptorLiteral", "descriptor": "()Ljava/lang/String;"},
        ],
    },
]


# Second independent input tree (used for replay check without touching primary fixture).
SECOND_TREE_SOURCES = {
    "old_build": {
        "billing/InvoiceCalc.java": """package billing;
import tax.RateLookup;
public final class InvoiceCalc {
    public static final String LOOKUP_NAME = "tax/RateLookup";
    public static int total(int cents) {
        if (!"tax/RateLookup".equals(LOOKUP_NAME)) return -1;
        return cents + RateLookup.duty(cents);
    }
}
""",
    },
    "old_lib": {
        "tax/RateLookup.java": """package tax;
public final class RateLookup {
    public static int duty(int cents) { return LegacySchedule.step(cents) + 40; }
}
""",
        "tax/LegacySchedule.java": """package tax;
public final class LegacySchedule {
    public static int step(int cents) { return cents / 10 + 7; }
}
""",
    },
    "new_build": {
        "billing/InvoiceCalc.java": """package billing;
import tax.RateLookup;
public final class InvoiceCalc {
    public static int total(int cents) { return cents + RateLookup.duty(cents); }
}
""",
    },
    "new_lib": {
        "tax/RateLookup.java": """package tax;
public final class RateLookup {
    public static int duty(int cents) { return cents / 5 + 900; }
}
""",
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_scratch_dir(prefix: str = "lc-5-q204-") -> Path:
    given = os.environ.get("TMPDIR")
    base: Path | None = None
    if given:
        cand = Path(given).expanduser().resolve()
        if cand.is_dir() and not cand.is_relative_to(Path("/tmp")) and not cand.is_relative_to(REPO_ROOT):
            base = cand
    if base is None:
        host_home = Path(os.environ.get("HOME") or str(Path.home())).resolve()
        cache_root = Path(os.environ.get("XDG_CACHE_HOME") or str(host_home / ".cache")).resolve() / "in-the-loop"
        cache_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        base = cache_root
    return Path(tempfile.mkdtemp(prefix=f"{prefix}{os.getpid()}-", dir=base)).resolve()


def collect_tool_and_source_pins() -> tuple[dict[str, str], dict[str, str]]:
    producer_hashes = {
        rel: sha256_bytes((REPO_ROOT / rel).read_bytes())
        for rel in PRODUCER_RUST_FILES
    }
    manifest_rows = []
    for p in sorted((REPO_ROOT / "lib").rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(REPO_ROOT).as_posix()
        if rel.startswith("lib/target/") or rel.startswith("lib/tests/"):
            continue
        if p.suffix in (".rs", ".toml", ".lock", ".class", ".json"):
            manifest_rows.append(f"{rel}:{sha256_bytes(p.read_bytes())}")
    crate_manifest_sha = sha256_bytes("\n".join(manifest_rows).encode())

    def cmd_first_line(*argv: str) -> str:
        done = subprocess.run(argv, capture_output=True, text=True, check=True)
        text = (done.stdout + "\n" + done.stderr).strip()
        return " | ".join(line.strip() for line in text.splitlines() if line.strip())

    head_sha = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    tools = {
        "baseGitCommit": head_sha,
        "javac": cmd_first_line("javac", "-version"),
        "java": cmd_first_line("java", "-version"),
        "rustc": cmd_first_line("rustc", "--version"),
        "cargo": cmd_first_line("cargo", "--version"),
        "python": sys.version.split()[0],
        "libCrateManifestSha256": crate_manifest_sha,
    }
    return producer_hashes, tools


def compile_java_unit(
    scratch: Path,
    label: str,
    sources: dict[str, str],
    classpath_dirs: list[Path] | None = None,
    debug_info: bool = True,
) -> tuple[Path, dict[str, bytes]]:
    src_dir = scratch / "java-src" / label
    out_dir = scratch / "java-classes" / label
    src_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    java_paths = []
    for rel, code in sorted(sources.items()):
        target = src_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(code)
        java_paths.append(str(target))
    cmd = ["javac", "-g" if debug_info else "-g:none", "-proc:none", "-nowarn"]
    if classpath_dirs:
        cmd.extend(["-cp", os.pathsep.join(str(p) for p in classpath_dirs)])
    cmd.extend(["-d", str(out_dir), *java_paths])
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"javac failed for {label}:\n{done.stderr}\n{done.stdout}")
    compiled = validate_relocation._load_dir_classes(out_dir)
    return out_dir, compiled


def build_disposable_rust_extractor(scratch: Path) -> Path:
    """Stage a 0-byte-modified copy of `lib/` in scratch and build an offline locked example calling `relocate::with_closure`."""
    staged_lib = scratch / "staged-lib"
    staged_lib.mkdir(parents=True, exist_ok=True)
    for item in ("Cargo.toml", "Cargo.lock", "src", "models", "solvers", "lean"):
        src = REPO_ROOT / "lib" / item
        dst = staged_lib / item
        if src.is_dir():
            shutil.copytree(src, dst, symlinks=True)
        elif src.is_file():
            shutil.copy2(src, dst)

    for rel in PRODUCER_RUST_FILES:
        sub = rel.removeprefix("lib/")
        if sha256_bytes((staged_lib / sub).read_bytes()) != sha256_bytes((REPO_ROOT / rel).read_bytes()):
            raise RuntimeError(f"staged {rel} differed from checkout")

    examples_dir = staged_lib / "examples"
    examples_dir.mkdir(parents=True, exist_ok=True)
    (examples_dir / "q204_relocation_extractor.rs").write_text(
        r'''use std::collections::BTreeSet;
use std::path::PathBuf;
use jvmcontract::classpath::ClassPath;
use jvmcontract::relocate;
use serde::{Deserialize, Serialize};

#[derive(Deserialize)]
struct JobSpec {
    #[serde(rename = "oldBuildDir")]
    old_build_dir: PathBuf,
    #[serde(rename = "oldLibraryDirs")]
    old_library_dirs: Vec<PathBuf>,
    #[serde(rename = "newClasspathDirs")]
    new_classpath_dirs: Vec<PathBuf>,
    #[serde(rename = "outputDir")]
    output_dir: PathBuf,
    prefix: String,
}

#[derive(Serialize)]
struct JobOut {
    #[serde(rename = "producerReturnedOwn")]
    producer_returned_own: Vec<String>,
    #[serde(rename = "computedAbsent")]
    computed_absent: Vec<String>,
}

fn main() {
    let spec_path = std::env::args().nth(1).expect("job spec json path");
    let raw = std::fs::read_to_string(&spec_path).expect("read spec");
    let jobs: Vec<JobSpec> = serde_json::from_str(&raw).expect("parse spec");
    let mut outs = Vec::with_capacity(jobs.len());
    for job in jobs {
        let mut before_cp = ClassPath::new();
        before_cp.add(&job.old_build_dir).expect("add old_build_dir");
        let mut closure_cp = ClassPath::new();
        for d in &job.old_library_dirs {
            before_cp.add(d).expect("add old_lib to before_cp");
            closure_cp.add(d).expect("add old_lib to closure_cp");
        }
        let mut after_cp = ClassPath::new();
        for d in &job.new_classpath_dirs {
            after_cp.add(d).expect("add new_cp");
        }
        let old_classes: BTreeSet<String> = before_cp
            .application_class_names()
            .expect("old names")
            .into_iter()
            .collect();
        let new_classes = after_cp.application_class_names().expect("new names");
        let absent: BTreeSet<String> = new_classes
            .iter()
            .filter(|n| !old_classes.contains(*n))
            .cloned()
            .collect();

        let own = relocate::with_closure(
            &job.old_build_dir,
            &closure_cp,
            &absent,
            &job.output_dir,
            &job.prefix,
        )
        .expect("relocate::with_closure succeeded");

        outs.push(JobOut {
            producer_returned_own: own.into_iter().collect(),
            computed_absent: absent.into_iter().collect(),
        });
    }
    println!("{}", serde_json::to_string(&outs).unwrap());
}
'''
    )
    target_dir = scratch / "cargo-target"
    env = {**os.environ, "CARGO_TARGET_DIR": str(target_dir)}
    build = subprocess.run(
        [
            "cargo",
            "build",
            "--offline",
            "--locked",
            "--example",
            "q204_relocation_extractor",
            "--manifest-path",
            str(staged_lib / "Cargo.toml"),
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    if build.returncode != 0:
        raise RuntimeError(f"cargo build of relocation extractor failed:\n{build.stderr}\n{build.stdout}")
    return target_dir / "debug" / "examples" / "q204_relocation_extractor"


# ---------------------------------------------------------------------------
# Constant-Pool Patch & Renumbering Helpers for Harmless & Negative Controls
# ---------------------------------------------------------------------------


def replace_utf8_text_in_class_pool(raw: bytes, old_text: str, new_text: str) -> bytes:
    """Replace exact `CONSTANT_Utf8(old_text)` entry bytes with `new_text` inside a `.class` constant pool."""
    old_b = old_text.encode("utf-8")
    new_b = new_text.encode("utf-8")
    cur = validate_relocation._ByteCursor(raw, "patch_utf8")
    header = cur.take(8)
    cp_count = cur.u16()
    out_cp = bytearray()
    replaced = 0
    i = 1
    while i < cp_count:
        tag = cur.u8()
        out_cp.append(tag)
        if tag == 1:
            ln = cur.u16()
            payload = cur.take(ln)
            if payload == old_b:
                out_cp.extend(struct.pack(">H", len(new_b)))
                out_cp.extend(new_b)
                replaced += 1
            else:
                out_cp.extend(struct.pack(">H", ln))
                out_cp.extend(payload)
            i += 1
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            out_cp.extend(cur.take(4))
            i += 1
        elif tag in (5, 6):
            out_cp.extend(cur.take(8))
            i += 2
        elif tag in (7, 8, 16, 19, 20):
            out_cp.extend(cur.take(2))
            i += 1
        elif tag == 15:
            out_cp.extend(cur.take(3))
            i += 1
        else:
            raise ValueError(f"unknown cp tag {tag}")
    if replaced == 0:
        raise RuntimeError(f"UTF-8 entry {old_text!r} not found in constant pool")
    return header + struct.pack(">H", cp_count) + bytes(out_cp) + raw[cur.pos :]


def redirect_string_literal_to_renamed_utf8(raw: bytes, orig_literal: str, renamed_literal: str) -> bytes:
    """Point `CONSTANT_String(orig_literal)` back to `CONSTANT_Utf8(renamed_literal)` (simulating shared-UTF8 clobber)."""
    pcls = validate_relocation.parse_class_bytes(raw, "string_redirect")
    orig_u_idx = None
    ren_u_idx = None
    for idx, ent in enumerate(pcls.pool):
        if ent and ent[0] == "Utf8":
            if ent[1].text == orig_literal:
                orig_u_idx = idx
            elif ent[1].text == renamed_literal:
                ren_u_idx = idx
    if orig_u_idx is None or ren_u_idx is None:
        raise RuntimeError(f"could not find both {orig_literal!r} and {renamed_literal!r} in pool")

    cur = validate_relocation._ByteCursor(raw, "string_redirect_patch")
    header = cur.take(8)
    cp_count = cur.u16()
    out_cp = bytearray()
    patched = 0
    i = 1
    while i < cp_count:
        tag = cur.u8()
        out_cp.append(tag)
        if tag == 1:
            ln = cur.u16()
            out_cp.extend(struct.pack(">H", ln))
            out_cp.extend(cur.take(ln))
            i += 1
        elif tag == 8:
            u_idx = cur.u16()
            if u_idx == orig_u_idx:
                out_cp.extend(struct.pack(">H", ren_u_idx))
                patched += 1
            else:
                out_cp.extend(struct.pack(">H", u_idx))
            i += 1
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            out_cp.extend(cur.take(4))
            i += 1
        elif tag in (5, 6):
            out_cp.extend(cur.take(8))
            i += 2
        elif tag in (7, 16, 19, 20):
            out_cp.extend(cur.take(2))
            i += 1
        elif tag == 15:
            out_cp.extend(cur.take(3))
            i += 1
        else:
            raise ValueError(f"unknown tag {tag}")
    if patched == 0:
        raise RuntimeError("no CONSTANT_String pointed to orig_literal")
    return header + struct.pack(">H", cp_count) + bytes(out_cp) + raw[cur.pos :]


def shift_and_renumber_constant_pool(raw: bytes, pad_count: int = 7) -> bytes:
    """Prepend `pad_count` unused UTF-8 entries at #1..#pad_count and shift every CP reference in a simple class.

    Suitable for simple ordinary classes (such as `before/dep/ProviderCodec.class` or `-g:none` classes)
    whose attributes are `Code` (with optional `LineNumberTable`) and `SourceFile`, shifting every CP index
    while preserving 100% of resolved JVMS semantics and passing `java -Xverify:all`.
    """
    cur = validate_relocation._ByteCursor(raw, "renumber_cp")
    header = cur.take(8)
    old_cp_count = cur.u16()

    def m(idx: int) -> int:
        return 0 if idx == 0 else idx + pad_count

    pad_entries = bytearray()
    for p in range(pad_count):
        b = f"__harmless_cp_pad_{p}__".encode("utf-8")
        pad_entries.append(1)
        pad_entries.extend(struct.pack(">H", len(b)))
        pad_entries.extend(b)

    shifted_cp = bytearray()
    utf8_by_new_idx: dict[int, str] = {}
    i = 1
    while i < old_cp_count:
        tag = cur.u8()
        shifted_cp.append(tag)
        if tag == 1:
            ln = cur.u16()
            b = cur.take(ln)
            shifted_cp.extend(struct.pack(">H", ln))
            shifted_cp.extend(b)
            _, txt = validate_relocation.decode_modified_utf8_units(b)
            if txt is not None:
                utf8_by_new_idx[i + pad_count] = txt
            i += 1
        elif tag in (3, 4):
            shifted_cp.extend(cur.take(4))
            i += 1
        elif tag in (5, 6):
            shifted_cp.extend(cur.take(8))
            i += 2
        elif tag in (7, 8, 16, 19, 20):
            shifted_cp.extend(struct.pack(">H", m(cur.u16())))
            i += 1
        elif tag in (9, 10, 11, 12):
            shifted_cp.extend(struct.pack(">HH", m(cur.u16()), m(cur.u16())))
            i += 1
        elif tag == 15:
            rk = cur.u8()
            shifted_cp.extend(struct.pack(">BH", rk, m(cur.u16())))
            i += 1
        elif tag in (17, 18):
            bsm, nat = cur.u16(), cur.u16()
            shifted_cp.extend(struct.pack(">HH", bsm, m(nat)))
            i += 1
        else:
            raise ValueError(f"unsupported tag {tag}")

    body = bytearray()
    acc, this_c, super_c, icnt = cur.u16(), cur.u16(), cur.u16(), cur.u16()
    body.extend(struct.pack(">HHHH", acc, m(this_c), m(super_c), icnt))
    for _ in range(icnt):
        body.extend(struct.pack(">H", m(cur.u16())))

    def rewrite_code_bytes(code_raw: bytes) -> bytes:
        cc = validate_relocation._ByteCursor(code_raw, "rewrite_code")
        out_c = bytearray()
        while cc.pos < len(code_raw):
            pc = cc.pos
            op = cc.u8()
            out_c.append(op)
            if op in (0x12,):  # ldc u8
                old_i = cc.u8()
                new_i = m(old_i)
                if new_i >= 256:
                    raise ValueError("ldc overflowed u8 in simple shift helper")
                out_c.append(new_i)
            elif op in (0x13, 0x14, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xBB, 0xBD, 0xC0, 0xC1):
                out_c.extend(struct.pack(">H", m(cc.u16())))
            elif op == 0xB9:
                out_c.extend(struct.pack(">H", m(cc.u16())))
                out_c.extend(cc.take(2))
            elif op == 0xC5:
                out_c.extend(struct.pack(">H", m(cc.u16())))
                out_c.extend(cc.take(1))
            elif op in (0x10, 0x15, 0x16, 0x17, 0x18, 0x19, 0x36, 0x37, 0x38, 0x39, 0x3A, 0xA9, 0xBC):
                out_c.extend(cc.take(1))
            elif op in (0x11, 0x84, 0x99, 0x9A, 0x9B, 0x9C, 0x9D, 0x9E, 0x9F, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xC6, 0xC7):
                out_c.extend(cc.take(2))
            elif op in (0xC8, 0xC9):
                out_c.extend(cc.take(4))
            elif op == 0xC4:
                wop = cc.u8()
                out_c.append(wop)
                out_c.extend(cc.take(4 if wop == 0x84 else 2))
            elif op == 0xAA:
                while cc.pos % 4 != 0:
                    out_c.extend(cc.take(1))
                hdr = cc.take(12)
                out_c.extend(hdr)
                _, lo, hi = struct.unpack(">iii", hdr)
                out_c.extend(cc.take(4 * (hi - lo + 1)))
            elif op == 0xAB:
                while cc.pos % 4 != 0:
                    out_c.extend(cc.take(1))
                hdr = cc.take(8)
                out_c.extend(hdr)
                _, npairs = struct.unpack(">ii", hdr)
                out_c.extend(cc.take(8 * npairs))
            else:
                # 1-byte opcodes
                pass
        return bytes(out_c)

    def copy_filtered_attrs(c: validate_relocation._ByteCursor, is_method: bool = False) -> bytes:
        acnt = c.u16()
        kept: list[bytes] = []
        for _ in range(acnt):
            an_old = c.u16()
            an_new = m(an_old)
            alen = c.u32()
            adata = c.take(alen)
            aname = utf8_by_new_idx.get(an_new, "")
            if aname in ("ConstantValue", "Signature"):
                ac = validate_relocation._ByteCursor(adata, aname)
                new_d = struct.pack(">H", m(ac.u16()))
                kept.append(struct.pack(">HI", an_new, len(new_d)) + new_d)
            elif aname == "Exceptions":
                ac = validate_relocation._ByteCursor(adata, aname)
                n_e = ac.u16()
                new_d = struct.pack(">H", n_e) + b"".join(struct.pack(">H", m(ac.u16())) for _ in range(n_e))
                kept.append(struct.pack(">HI", an_new, len(new_d)) + new_d)
            elif is_method and aname == "Code":
                cc = validate_relocation._ByteCursor(adata, "Code")
                ms, ml, clen = cc.u16(), cc.u16(), cc.u32()
                cbytes = rewrite_code_bytes(cc.take(clen))
                exlen = cc.u16()
                ex_out = bytearray()
                for _ in range(exlen):
                    sp, ep, hp, ct = cc.u16(), cc.u16(), cc.u16(), cc.u16()
                    ex_out.extend(struct.pack(">HHHH", sp, ep, hp, m(ct)))
                # Strip debug sub-attributes (`LineNumberTable`, `LocalVariableTable`) like `-g:none` recompile,
                # keeping only rewritten `StackMapTable` if present!
                sub_cnt = cc.u16()
                kept_sub: list[bytes] = []
                for _ in range(sub_cnt):
                    sn_new = m(cc.u16())
                    slen = cc.u32()
                    sdata = cc.take(slen)
                    if utf8_by_new_idx.get(sn_new) == "StackMapTable":
                        sc = validate_relocation._ByteCursor(sdata, "SMT")
                        n_fr = sc.u16()
                        sm_out = bytearray(struct.pack(">H", n_fr))

                        def copy_vtype() -> None:
                            vt = sc.u8()
                            sm_out.append(vt)
                            if vt == 7:
                                sm_out.extend(struct.pack(">H", m(sc.u16())))
                            elif vt == 8:
                                sm_out.extend(sc.take(2))

                        for _ in range(n_fr):
                            ft = sc.u8()
                            sm_out.append(ft)
                            if ft <= 63:
                                pass
                            elif ft <= 127:
                                copy_vtype()
                            elif ft == 247:
                                sm_out.extend(sc.take(2))
                                copy_vtype()
                            elif 248 <= ft <= 251:
                                sm_out.extend(sc.take(2))
                            elif 252 <= ft <= 254:
                                sm_out.extend(sc.take(2))
                                for _ in range(ft - 251):
                                    copy_vtype()
                            elif ft == 255:
                                sm_out.extend(sc.take(2))
                                nl = sc.u16()
                                sm_out.extend(struct.pack(">H", nl))
                                for _ in range(nl):
                                    copy_vtype()
                                ns = sc.u16()
                                sm_out.extend(struct.pack(">H", ns))
                                for _ in range(ns):
                                    copy_vtype()
                        kept_sub.append(struct.pack(">HI", sn_new, len(sm_out)) + bytes(sm_out))
                new_code = (
                    struct.pack(">HHI", ms, ml, len(cbytes))
                    + cbytes
                    + struct.pack(">H", exlen)
                    + bytes(ex_out)
                    + struct.pack(">H", len(kept_sub))
                    + b"".join(kept_sub)
                )
                kept.append(struct.pack(">HI", an_new, len(new_code)) + new_code)
            # Drop optional debug attributes (`SourceFile`, etc.) as in `-g:none`.
        return struct.pack(">H", len(kept)) + b"".join(kept)

    fcnt = cur.u16()
    body.extend(struct.pack(">H", fcnt))
    for _ in range(fcnt):
        f_acc, f_n, f_d = cur.u16(), cur.u16(), cur.u16()
        body.extend(struct.pack(">HHH", f_acc, m(f_n), m(f_d)))
        body.extend(copy_filtered_attrs(cur, is_method=False))

    mcnt = cur.u16()
    body.extend(struct.pack(">H", mcnt))
    for _ in range(mcnt):
        m_acc, m_n, m_d = cur.u16(), cur.u16(), cur.u16()
        body.extend(struct.pack(">HHH", m_acc, m(m_n), m(m_d)))
        body.extend(copy_filtered_attrs(cur, is_method=True))

    body.extend(copy_filtered_attrs(cur, is_method=False))
    return header + struct.pack(">H", old_cp_count + pad_count) + bytes(pad_entries) + bytes(shifted_cp) + bytes(body)


# ---------------------------------------------------------------------------
# Physical JVM Observation & Loaded-Class Byte-Digest Corroborator
# ---------------------------------------------------------------------------


JVM_CORROBORATOR_JAVA = r"""package drv;

import java.io.InputStream;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.net.URL;
import java.security.MessageDigest;

public final class RelocationCorroborator {
    interface Call {
        Object run() throws Throwable;
    }

    static String outcome(Call c) {
        try {
            return "RET:" + c.run();
        } catch (InvocationTargetException e) {
            Throwable t = e.getCause() != null ? e.getCause() : e;
            return "EXC:" + t.getClass().getName();
        } catch (Throwable t) {
            return "EXC:" + t.getClass().getName();
        }
    }

    static String loadedClassSha256(String dottedName) {
        try {
            Class<?> cls = Class.forName(dottedName);
            String res = dottedName.replace('.', '/') + ".class";
            ClassLoader cl = cls.getClassLoader();
            URL url = cl != null ? cl.getResource(res) : ClassLoader.getSystemResource(res);
            if (url == null) return "MISSING_RESOURCE";
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            try (InputStream in = url.openStream()) {
                byte[] buf = new byte[4096];
                int n;
                while ((n = in.read(buf)) > 0) {
                    md.update(buf, 0, n);
                }
            }
            StringBuilder sb = new StringBuilder();
            for (byte b : md.digest()) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (Throwable t) {
            return "ERR:" + t.getClass().getName();
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args[0];
        String rootPrefix = mode.equals("old_alone") ? "" : "before.";
        String scorerName = rootPrefix + "app.OrderScorer";

        Class<?> scorer = Class.forName(scorerName);
        Method score = scorer.getDeclaredMethod("score", int.class);
        Method probeNew = scorer.getDeclaredMethod("probeNewOnly", int.class);
        Method codecLit = scorer.getDeclaredMethod("codecLiteral");
        Method tokenLit = scorer.getDeclaredMethod("tokenDescriptorLiteral");

        System.out.println("SCORE_0=" + outcome(() -> score.invoke(null, 0)));
        System.out.println("SCORE_5=" + outcome(() -> score.invoke(null, 5)));
        System.out.println("SCORE_NEG3=" + outcome(() -> score.invoke(null, -3)));
        System.out.println("PROBE_NEW_5=" + outcome(() -> probeNew.invoke(null, 5)));
        System.out.println("CODEC_LIT=" + outcome(() -> codecLit.invoke(null, new Object[0])));
        System.out.println("TOKEN_LIT=" + outcome(() -> tokenLit.invoke(null, new Object[0])));

        for (String rel : new String[]{"app.OrderScorer", "dep.Hop1", "dep.OldOnlyLeaf", "dep.ProviderCodec", "dep.PolicyAbort", "dep.Token"}) {
            System.out.println("SHA_" + rel + "=" + loadedClassSha256(rootPrefix + rel));
        }

        if (mode.equals("side_by_side")) {
            Class<?> newScorer = Class.forName("app.OrderScorer");
            Method newScore = newScorer.getDeclaredMethod("score", int.class);
            Method newProbe = newScorer.getDeclaredMethod("probeNewOnly", int.class);
            System.out.println("NEW_SCORE_5=" + outcome(() -> newScore.invoke(null, 5)));
            System.out.println("NEW_PROBE_5=" + outcome(() -> newProbe.invoke(null, 5)));
            System.out.println("NEW_SHA_app.OrderScorer=" + loadedClassSha256("app.OrderScorer"));
            System.out.println("NEW_SHA_dep.Hop1=" + loadedClassSha256("dep.Hop1"));
            System.out.println("NEW_SHA_dep.ProviderCodec=" + loadedClassSha256("dep.ProviderCodec"));
            System.out.println("NEW_SHA_newonly.FutureGate=" + loadedClassSha256("newonly.FutureGate"));
        }
    }
}
"""


def run_jvm_probe(classpath_dirs: list[Path], mode: str) -> dict[str, Any]:
    done = subprocess.run(
        [
            "java",
            "-Xverify:all",
            "-XX:-OmitStackTraceInFastThrow",
            "-cp",
            os.pathsep.join(str(p) for p in classpath_dirs),
            "drv.RelocationCorroborator",
            mode,
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if done.returncode != 0:
        return {
            "jvmVerifyPassed": False,
            "exitCode": done.returncode,
            "stderr": done.stderr.strip(),
        }
    kv = dict(ln.strip().split("=", 1) for ln in done.stdout.splitlines() if "=" in ln)
    return {"jvmVerifyPassed": True, "observations": kv}


def write_classes_to_dir(target_dir: Path, classes: dict[str, bytes]) -> Path:
    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    for iname, blob in sorted(classes.items()):
        p = target_dir / f"{iname}.class"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(blob)
    return target_dir


# ---------------------------------------------------------------------------
# Full Extraction, Corroboration & Negative/Harmless/Second-Tree Suite
# ---------------------------------------------------------------------------


def _serialize_unit(provider_id: str, classes: dict[str, bytes]) -> dict[str, Any]:
    return {
        "providerId": provider_id,
        "classes": [
            {
                "internalName": name,
                "byteLength": len(blob),
                "sha256": sha256_bytes(blob),
                "bytesHex": blob.hex(),
            }
            for name, blob in sorted(classes.items())
        ],
    }


def extract_and_validate_all(
    *,
    write_outputs: bool = False,
    output_dir: Path | None = None,
    keep_scratch: bool = False,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    scratch = create_scratch_dir()
    try:
        producer_hashes, tool_ids = collect_tool_and_source_pins()
        extractor_bin = build_disposable_rust_extractor(scratch)

        # Compile providers cleanly:
        # 1. old_lib_alpha and old_lib_beta first (define dep.ProviderCodec)
        alpha_dir, alpha_classes = compile_java_unit(scratch, "old_lib_alpha", OLD_ALPHA_SOURCES)
        beta_dir, beta_classes = compile_java_unit(scratch, "old_lib_beta", OLD_BETA_SOURCES)
        # 2. old_lib_core against alpha_dir (same ProviderCodec signature)
        core_dir, core_classes = compile_java_unit(scratch, "old_lib_core", OLD_CORE_SOURCES, [alpha_dir])
        # 3. compile-time-only FutureGate stub (excluded from old runtime classpath!)
        stub_dir, _ = compile_java_unit(scratch, "compile_only_future", COMPILE_ONLY_NEW_STUB)
        # 4. old_build against [core_dir, alpha_dir, stub_dir]
        old_build_dir, old_build_classes = compile_java_unit(
            scratch, "old_build", OLD_BUILD_SOURCES, [core_dir, alpha_dir, stub_dir]
        )
        # 5. new_lib and new_build
        new_lib_dir, new_lib_classes = compile_java_unit(scratch, "new_lib", NEW_LIB_SOURCES)
        new_build_dir, new_build_classes = compile_java_unit(scratch, "new_build", NEW_BUILD_SOURCES, [new_lib_dir])
        # 6. JVM observation driver
        drv_dir, _ = compile_java_unit(scratch, "jvm_driver", {"drv/RelocationCorroborator.java": JVM_CORROBORATOR_JAVA})

        provider_dirs = {
            "old_lib_core": (core_dir, core_classes),
            "old_lib_alpha": (alpha_dir, alpha_classes),
            "old_lib_beta": (beta_dir, beta_classes),
        }

        # Also compile second independent input tree (`billing/InvoiceCalc -> tax/RateLookup -> tax/LegacySchedule`).
        s_old_lib_dir, s_old_lib_cls = compile_java_unit(scratch, "s2_old_lib", SECOND_TREE_SOURCES["old_lib"])
        s_old_bld_dir, s_old_bld_cls = compile_java_unit(
            scratch, "s2_old_build", SECOND_TREE_SOURCES["old_build"], [s_old_lib_dir]
        )
        s_new_lib_dir, s_new_lib_cls = compile_java_unit(scratch, "s2_new_lib", SECOND_TREE_SOURCES["new_lib"])
        s_new_bld_dir, s_new_bld_cls = compile_java_unit(
            scratch, "s2_new_build", SECOND_TREE_SOURCES["new_build"], [s_new_lib_dir]
        )

        # Invoke unmodified `jvmcontract::relocate::with_closure` across both provider orders + second tree.
        rust_jobs = []
        reloc_out_dirs: dict[str, Path] = {}
        for case in POSITIVE_CASES:
            cid = case["caseId"]
            odir = scratch / "relocated-out" / cid
            odir.mkdir(parents=True, exist_ok=True)
            reloc_out_dirs[cid] = odir
            rust_jobs.append(
                {
                    "oldBuildDir": str(old_build_dir),
                    "oldLibraryDirs": [str(provider_dirs[pid][0]) for pid in case["oldLibraryOrder"]],
                    "newClasspathDirs": [str(new_build_dir), str(new_lib_dir)],
                    "outputDir": str(odir),
                    "prefix": case["prefix"],
                }
            )

        s2_out_dir = scratch / "relocated-out" / "second-tree"
        s2_out_dir.mkdir(parents=True, exist_ok=True)
        rust_jobs.append(
            {
                "oldBuildDir": str(s_old_bld_dir),
                "oldLibraryDirs": [str(s_old_lib_dir)],
                "newClasspathDirs": [str(s_new_bld_dir), str(s_new_lib_dir)],
                "outputDir": str(s2_out_dir),
                "prefix": "prev",
            }
        )

        spec_path = scratch / "relocation-jobs.json"
        spec_path.write_text(json.dumps(rust_jobs, indent=2))
        ran = subprocess.run([str(extractor_bin), str(spec_path)], capture_output=True, text=True, check=True)
        rust_outputs = json.loads(ran.stdout)

        dest_root = (output_dir or HERE).resolve()
        artifacts_dir = dest_root / "artifacts"
        requests_dir = dest_root / "requests"
        results_dir = dest_root / "results"
        if write_outputs:
            artifacts_dir.mkdir(parents=True, exist_ok=True)
            requests_dir.mkdir(parents=True, exist_ok=True)
            results_dir.mkdir(parents=True, exist_ok=True)

        positive_results = []
        saved_requests: dict[str, dict[str, Any]] = {}
        saved_relocated_maps: dict[str, dict[str, bytes]] = {}
        saved_old_alone_jvm: dict[str, dict[str, Any]] = {}

        for case, rout in zip(POSITIVE_CASES, rust_outputs[: len(POSITIVE_CASES)]):
            cid = case["caseId"]
            reloc_map = validate_relocation._load_dir_classes(reloc_out_dirs[cid])
            saved_relocated_maps[cid] = reloc_map

            old_lib_units = [
                validate_relocation.ProviderUnit(provider_id=pid, classes=provider_dirs[pid][1])
                for pid in case["oldLibraryOrder"]
            ]
            old_b_unit = validate_relocation.ProviderUnit(provider_id="old_build", classes=old_build_classes)
            new_units = [
                validate_relocation.ProviderUnit(provider_id="new_build", classes=new_build_classes),
                validate_relocation.ProviderUnit(provider_id="new_lib", classes=new_lib_classes),
            ]

            provider_pins = {
                "old_build": {k: sha256_bytes(v) for k, v in sorted(old_build_classes.items())},
                **{
                    u.provider_id: {k: sha256_bytes(v) for k, v in sorted(u.classes.items())}
                    for u in [*old_lib_units, *new_units]
                },
            }
            reloc_pins = {k: sha256_bytes(v) for k, v in sorted(reloc_map.items())}

            bundle = {
                "schema": "relocation-check-artifact-bundle/v1",
                "caseId": cid,
                "producerDiagnosticOnly": rout,
                "oldBuild": _serialize_unit("old_build", old_build_classes),
                "oldLibraries": [_serialize_unit(u.provider_id, u.classes) for u in old_lib_units],
                "newClasspath": [_serialize_unit(u.provider_id, u.classes) for u in new_units],
                "relocatedClasses": _serialize_unit("relocated", reloc_map)["classes"],
            }
            req = {
                "schema": "relocation-check-request/v1",
                "requestId": cid,
                "description": case["description"],
                "artifactBundle": f"../artifacts/{cid}.artifact.json",
                "prefix": case["prefix"],
                "oldBuildProvider": "old_build",
                "oldLibraryOrder": list(case["oldLibraryOrder"]),
                "newClasspathOrder": ["new_build", "new_lib"],
                "entryPoints": copy.deepcopy(case["entryPoints"]),
                "pins": {
                    "providerClassSha256": provider_pins,
                    "relocatedClassSha256": reloc_pins,
                    "producerRustFiles": producer_hashes,
                    "toolIdentities": tool_ids,
                },
            }
            saved_requests[cid] = req
            if write_outputs:
                (artifacts_dir / f"{cid}.artifact.json").write_text(json.dumps(bundle, indent=2) + "\n")
                (requests_dir / f"{cid}.json").write_text(json.dumps(req, indent=2) + "\n")

            val_rep = validate_relocation.validate_relocation(
                old_build=old_b_unit,
                old_libraries=old_lib_units,
                new_classpath=new_units,
                relocated_classes=reloc_map,
                request=req,
                verify_pins=True,
            )
            if val_rep["verdict"] != "accepted":
                raise RuntimeError(f"genuine relocation {cid} failed validation: {val_rep}")

            # Verify shared UTF-8 entry really existed in input `app/OrderScorer`!
            if len(val_rep["sharedUtf8ClassAndStringEntries"]) < 2:
                raise RuntimeError(f"expected >=2 genuinely shared CONSTANT_Utf8 entries, got {val_rep['sharedUtf8ClassAndStringEntries']}")

            # Physical JVM comparison: old deployment alone vs relocated copy beside new deployment!
            old_cp_dirs = [old_build_dir, *(provider_dirs[pid][0] for pid in case["oldLibraryOrder"]), drv_dir]
            jvm_old = run_jvm_probe(old_cp_dirs, "old_alone")
            saved_old_alone_jvm[cid] = jvm_old

            side_cp_dirs = [reloc_out_dirs[cid], new_build_dir, new_lib_dir, drv_dir]
            jvm_side = run_jvm_probe(side_cp_dirs, "side_by_side")
            if not jvm_old["jvmVerifyPassed"] or not jvm_side["jvmVerifyPassed"]:
                raise RuntimeError(f"JVM run failed on {cid}: old={jvm_old} side={jvm_side}")

            obs_old = jvm_old["observations"]
            obs_side = jvm_side["observations"]
            for outcome_key in ("SCORE_0", "SCORE_5", "SCORE_NEG3", "PROBE_NEW_5", "CODEC_LIT", "TOKEN_LIT"):
                if obs_old[outcome_key] != obs_side[outcome_key]:
                    raise RuntimeError(f"JVM outcome diverged on {cid} {outcome_key}: {obs_old[outcome_key]} vs {obs_side[outcome_key]}")
            if obs_side["SCORE_5"] != f"RET:{case['expectedScoreAt5']}":
                raise RuntimeError(f"unexpected SCORE_5 on {cid}: {obs_side['SCORE_5']}")
            if obs_side["SCORE_NEG3"] != "RET:-703":
                raise RuntimeError(f"unexpected catch-type outcome SCORE_NEG3 on {cid}: {obs_side['SCORE_NEG3']}")
            if obs_side["PROBE_NEW_5"] != "EXC:java.lang.NoClassDefFoundError":
                raise RuntimeError(f"new-only class leaked on {cid}: {obs_side['PROBE_NEW_5']}")
            if obs_side["NEW_SCORE_5"] != "RET:24679":
                raise RuntimeError(f"unexpected new deployment NEW_SCORE_5: {obs_side['NEW_SCORE_5']}")
            if obs_side["NEW_PROBE_5"] != "RET:5560":
                raise RuntimeError(f"new deployment FutureGate failed in side-by-side JVM: {obs_side['NEW_PROBE_5']}")

            # Bind in-JVM loaded `.class` SHA-256 digests directly to validator-selected old, relocated, AND new class bytes!
            bindings_by_name = {b["internalName"]: b for b in val_rep["providerBindings"]}
            for dotted in ("app.OrderScorer", "dep.Hop1", "dep.OldOnlyLeaf", "dep.ProviderCodec", "dep.PolicyAbort", "dep.Token"):
                iname = dotted.replace(".", "/")
                b_entry = bindings_by_name[iname]
                if obs_old[f"SHA_{dotted}"] != b_entry["selectedOriginalSha256"]:
                    raise RuntimeError(f"old-alone JVM loaded wrong bytes for {dotted} on {cid}")
                if obs_side[f"SHA_{dotted}"] != b_entry["emittedRelocatedSha256"]:
                    raise RuntimeError(f"side-by-side JVM loaded wrong relocated bytes for before.{dotted} on {cid}")
            expected_new_shas = {
                "app.OrderScorer": sha256_bytes(new_build_classes["app/OrderScorer"]),
                "dep.Hop1": sha256_bytes(new_lib_classes["dep/Hop1"]),
                "dep.ProviderCodec": sha256_bytes(new_lib_classes["dep/ProviderCodec"]),
                "newonly.FutureGate": sha256_bytes(new_lib_classes["newonly/FutureGate"]),
            }
            for dotted_new, exp_new_sha in expected_new_shas.items():
                if obs_side.get(f"NEW_SHA_{dotted_new}") != exp_new_sha:
                    raise RuntimeError(
                        f"side-by-side JVM loaded wrong new bytes for {dotted_new}: {obs_side.get(f'NEW_SHA_{dotted_new}')} != {exp_new_sha}"
                    )
            if b_entry := bindings_by_name["dep/ProviderCodec"]:
                if b_entry["selectedProvider"] != case["expectedCodecProvider"]:
                    raise RuntimeError(f"selected provider {b_entry['selectedProvider']} != {case['expectedCodecProvider']}")

            positive_results.append(
                {
                    "caseId": cid,
                    "validator": val_rep,
                    "jvmOldAlone": obs_old,
                    "jvmRelocatedBesideNew": obs_side,
                }
            )

        # -------------------------------------------------------------------
        # Second Independent Input Tree Replay (`prev/billing/InvoiceCalc`)
        # -------------------------------------------------------------------
        s2_reloc_map = validate_relocation._load_dir_classes(s2_out_dir)
        s2_req = {
            "requestId": "second-tree-billing-ledger",
            "prefix": "prev",
            "oldBuildProvider": "s2_old_build",
            "oldLibraryOrder": ["s2_old_lib"],
            "newClasspathOrder": ["s2_new_build", "s2_new_lib"],
            "entryPoints": [{"owner": "billing/InvoiceCalc", "name": "total", "descriptor": "(I)I"}],
            "pins": {
                "providerClassSha256": {
                    "s2_old_build": {k: sha256_bytes(v) for k, v in sorted(s_old_bld_cls.items())},
                    "s2_old_lib": {k: sha256_bytes(v) for k, v in sorted(s_old_lib_cls.items())},
                    "s2_new_build": {k: sha256_bytes(v) for k, v in sorted(s_new_bld_cls.items())},
                    "s2_new_lib": {k: sha256_bytes(v) for k, v in sorted(s_new_lib_cls.items())},
                },
                "relocatedClassSha256": {k: sha256_bytes(v) for k, v in sorted(s2_reloc_map.items())},
                "producerRustFiles": producer_hashes,
                "toolIdentities": tool_ids,
            },
        }
        s2_val = validate_relocation.validate_relocation(
            old_build=validate_relocation.ProviderUnit("s2_old_build", s_old_bld_cls),
            old_libraries=[validate_relocation.ProviderUnit("s2_old_lib", s_old_lib_cls)],
            new_classpath=[
                validate_relocation.ProviderUnit("s2_new_build", s_new_bld_cls),
                validate_relocation.ProviderUnit("s2_new_lib", s_new_lib_cls),
            ],
            relocated_classes=s2_reloc_map,
            request=s2_req,
            verify_pins=True,
        )
        if s2_val["verdict"] != "accepted":
            raise RuntimeError(f"second tree replay failed: {s2_val}")

        # -------------------------------------------------------------------
        # Harmless CP-Renumbering & Debug-Stripped Recompile Control (`H1`)
        # -------------------------------------------------------------------
        alpha_reloc = copy.deepcopy(saved_relocated_maps["order-alpha-first"])
        alpha_req_base = saved_requests["order-alpha-first"]
        alpha_old_b = validate_relocation.ProviderUnit("old_build", old_build_classes)
        alpha_old_libs = [
            validate_relocation.ProviderUnit(pid, provider_dirs[pid][1])
            for pid in ["old_lib_core", "old_lib_alpha", "old_lib_beta"]
        ]
        new_units_std = [
            validate_relocation.ProviderUnit("new_build", new_build_classes),
            validate_relocation.ProviderUnit("new_lib", new_lib_classes),
        ]

        h1_map = dict(alpha_reloc)
        h1_map["before/dep/ProviderCodec"] = shift_and_renumber_constant_pool(
            alpha_reloc["before/dep/ProviderCodec"], pad_count=7
        )
        h1_map["before/app/OrderScorer"] = shift_and_renumber_constant_pool(
            alpha_reloc["before/app/OrderScorer"], pad_count=5
        )
        h1_req = copy.deepcopy(alpha_req_base)
        h1_req["requestId"] = "H1-harmless-cp-renumber-and-debug-strip"
        h1_req["pins"]["relocatedClassSha256"] = {k: sha256_bytes(v) for k, v in sorted(h1_map.items())}
        h1_val = validate_relocation.validate_relocation(
            old_build=alpha_old_b,
            old_libraries=alpha_old_libs,
            new_classpath=new_units_std,
            relocated_classes=h1_map,
            request=h1_req,
            verify_pins=True,
        )
        h1_dir = write_classes_to_dir(scratch / "controls" / "h1", h1_map)
        h1_jvm = run_jvm_probe([h1_dir, new_build_dir, new_lib_dir, drv_dir], "side_by_side")
        if (
            h1_val["verdict"] != "accepted"
            or h1_val["inventoryTotals"]["harmlessEncodingOrPoolDiffs"] == 0
            or not h1_jvm["jvmVerifyPassed"]
            or h1_jvm["observations"]["SCORE_5"] != "RET:1239"
        ):
            raise RuntimeError(f"harmless CP-renumber control failed: {h1_val} / {h1_jvm}")

        # -------------------------------------------------------------------
        # Behavioral / Relocation Mismatch Controls (Fresh Candidate Digests + JVM!)
        # -------------------------------------------------------------------
        beta_reloc = saved_relocated_maps["order-beta-first"]

        m1_map = dict(alpha_reloc)
        m1_map["before/dep/ProviderCodec"] = beta_reloc["before/dep/ProviderCodec"]

        m2_map = dict(alpha_reloc)
        del m2_map["before/dep/OldOnlyLeaf"]

        m3_map = dict(alpha_reloc)
        m3_map["before/app/OrderScorer"] = redirect_string_literal_to_renamed_utf8(
            alpha_reloc["before/app/OrderScorer"],
            "dep/ProviderCodec",
            "before/dep/ProviderCodec",
        )

        m4_map = dict(alpha_reloc)
        m4_map["before/dep/Hop1"] = replace_utf8_text_in_class_pool(
            alpha_reloc["before/dep/Hop1"],
            "before/dep/ProviderCodec",
            "dep/ProviderCodec",
        )

        m5_map = dict(alpha_reloc)
        m5_map["before/app/OrderScorer"] = replace_utf8_text_in_class_pool(
            alpha_reloc["before/app/OrderScorer"],
            "before/newonly/FutureGate",
            "newonly/FutureGate",
        )

        m6_map = dict(alpha_reloc)
        m6_map["before/app/OrderScorer"] = replace_utf8_text_in_class_pool(
            alpha_reloc["before/app/OrderScorer"],
            "before/dep/PolicyAbort",
            "dep/PolicyAbort",
        )

        # M7: Reviewer lc-r-5's independent pre-worker transitive-edge perturbation (`q204-edge`):
        # In ONLY the relocated intermediate class `before/dep/Hop1`, redirect the called method name
        # `adjust` to `bonus_` on the same transitive old-only class `before/dep/OldOnlyLeaf` (same provider,
        # same class names, same `(I)I` descriptor, same opcodes -> 100% verifier-legal, shifts SCORE_5 by +14!).
        m7_map = dict(alpha_reloc)
        m7_map["before/dep/Hop1"] = replace_utf8_text_in_class_pool(
            alpha_reloc["before/dep/Hop1"],
            "adjust",
            "bonus_",
        )

        mismatch_specs = [
            ("M1-wrong-provider-beta-for-alpha", m1_map, "operation_mismatch", "SCORE_5", "RET:2350"),
            ("M2-missing-transitive-old-only-class", m2_map, "missing_relocated_class", "SCORE_5", "EXC:java.lang.NoClassDefFoundError"),
            ("M3-altered-shared-string-literal", m3_map, "altered_string_literal", "SCORE_5", "RET:-999999"),
            ("M4-cross-version-redirection-to-new-codec", m4_map, "wrong_rewritten_reference", "SCORE_5", "RET:10039"),
            ("M5-cross-version-newonly-leak", m5_map, "wrong_rewritten_reference", "PROBE_NEW_5", "RET:5560"),
            ("M6-unrewritten-catch-type", m6_map, "wrong_catch_type", "SCORE_NEG3", "EXC:before.dep.PolicyAbort"),
            ("M7-transitive-method-edge-redirect-reviewer-selection", m7_map, "wrong_rewritten_reference", "SCORE_5", "RET:1253"),
        ]

        mismatch_controls = []
        old_alone_alpha = saved_old_alone_jvm["order-alpha-first"]["observations"]
        for cid, mut_map, exp_cat, probe_key, exp_bad_jvm in mismatch_specs:
            mreq = copy.deepcopy(alpha_req_base)
            mreq["requestId"] = cid
            # Fresh candidate digests so rejection is 100% structural/semantic, never stale-hash!
            mreq["pins"]["relocatedClassSha256"] = {k: sha256_bytes(v) for k, v in sorted(mut_map.items())}
            mval = validate_relocation.validate_relocation(
                old_build=alpha_old_b,
                old_libraries=alpha_old_libs,
                new_classpath=new_units_std,
                relocated_classes=mut_map,
                request=mreq,
                verify_pins=True,
            )
            if mval["verdict"] != "mismatch" or mval.get("category") != exp_cat:
                raise RuntimeError(f"mismatch control {cid} gave unexpected verdict: {mval}")

            mdir = write_classes_to_dir(scratch / "controls" / cid, mut_map)
            mjvm = run_jvm_probe([mdir, new_build_dir, new_lib_dir, drv_dir], "side_by_side")
            if not mjvm["jvmVerifyPassed"]:
                raise RuntimeError(f"JVM verify failed on {cid}: {mjvm}")
            got_probe = mjvm["observations"][probe_key]
            if got_probe != exp_bad_jvm or got_probe == old_alone_alpha[probe_key]:
                raise RuntimeError(
                    f"JVM probe {probe_key} on {cid} gave {got_probe!r}, expected {exp_bad_jvm!r} (old_alone={old_alone_alpha[probe_key]!r})"
                )

            mismatch_controls.append(
                {
                    "controlId": cid,
                    "validator": mval,
                    "probeKey": probe_key,
                    "oldAloneOutcome": old_alone_alpha[probe_key],
                    "mutatedRelocatedBesideNewOutcome": got_probe,
                }
            )

        # -------------------------------------------------------------------
        # Invalid ClassFile (`exit 2`), Unsupported Scope (`exit 3`), and Unresolved Linkage (`exit 4`)
        # -------------------------------------------------------------------
        bad_magic_map = dict(alpha_reloc)
        bad_magic_map["before/app/OrderScorer"] = b"\xca\xfe\xba\xbf" + alpha_reloc["before/app/OrderScorer"][4:]
        trunc_map = dict(alpha_reloc)
        trunc_map["before/dep/Hop1"] = alpha_reloc["before/dep/Hop1"][:-6]

        invalid_controls = []
        for iid, bad_map in [("I1-bad-magic", bad_magic_map), ("I2-truncated-relocated-class", trunc_map)]:
            ireq = copy.deepcopy(alpha_req_base)
            ireq["requestId"] = iid
            ival = validate_relocation.validate_relocation(
                old_build=alpha_old_b,
                old_libraries=alpha_old_libs,
                new_classpath=new_units_std,
                relocated_classes=bad_map,
                request=ireq,
                verify_pins=False,
            )
            if (ival["verdict"], ival["exitCode"]) != ("invalid_classfile", 2):
                raise RuntimeError(f"invalid control {iid} unexpected: {ival}")
            invalid_controls.append(ival)

        # Unsupported scope controls:
        # U1: unnamed-package class
        _, u_unnamed_cls = compile_java_unit(
            scratch, "u1_unnamed", {"PlainRoot.java": "public class PlainRoot { public static int f() { return 1; } }"}
        )
        # U2: runtime annotation attribute (`@Deprecated`)
        _, u_annot_cls = compile_java_unit(
            scratch, "u2_annot", {"u/Annotated.java": "package u; @Deprecated public class Annotated { public static int f() { return 1; } }"}
        )
        # U3: reflective Class.forName inside relocated class
        _, u_refl_cls = compile_java_unit(
            scratch,
            "u3_refl",
            {
                "u/Reflector.java": (
                    "package u; public class Reflector { public static int f() throws Exception { "
                    "return Class.forName(\"dep.ProviderCodec\") != null ? 1 : 0; } }"
                )
            },
        )
        unsupported_controls = []
        for uid, ucls_map, uowner in [
            ("U1-unnamed-package-class", u_unnamed_cls, "PlainRoot"),
            ("U2-runtime-annotation-metadata", u_annot_cls, "u/Annotated"),
            ("U3-reflective-class-forname", u_refl_cls, "u/Reflector"),
        ]:
            ureq = {
                "requestId": uid,
                "prefix": "before",
                "entryPoints": [{"owner": uowner, "name": "f", "descriptor": "()I"}],
            }
            uval = validate_relocation.validate_relocation(
                old_build=validate_relocation.ProviderUnit("u_build", ucls_map),
                old_libraries=[],
                new_classpath=[],
                relocated_classes={},
                request=ureq,
                verify_pins=False,
            )
            if (uval["verdict"], uval["exitCode"]) != ("unsupported_scope", 3):
                raise RuntimeError(f"unsupported control {uid} unexpected: {uval}")
            unsupported_controls.append(uval)

        # Unresolved linkage controls (`exit 4`):
        # L1: reference to `newonly/FutureGate` when `newClasspath` is empty (missing from BOTH old and new!)
        l1_req = copy.deepcopy(alpha_req_base)
        l1_req["requestId"] = "L1-reference-absent-from-both-old-and-new"
        l1_req["newClasspathOrder"] = []
        l1_val = validate_relocation.validate_relocation(
            old_build=alpha_old_b,
            old_libraries=alpha_old_libs,
            new_classpath=[],  # FutureGate missing everywhere!
            relocated_classes=alpha_reloc,
            request=l1_req,
            verify_pins=False,
        )
        if (l1_val["verdict"], l1_val["exitCode"]) != ("unresolved_linkage", 4):
            raise RuntimeError(f"unresolved linkage control L1 unexpected: {l1_val}")

        summary = {
            "schema": "relocation-check-results/v1",
            "question": "Q204",
            "handoff": "java/relocation-check",
            "edition": 1,
            "elapsedSeconds": round(time.perf_counter() - t0, 3),
            "toolIdentities": tool_ids,
            "validatorScriptSha256": sha256_bytes((HERE / "validate_relocation.py").read_bytes()),
            "producerRustFilesSha256": producer_hashes,
            "reviewerPreWorkerSelection": {
                "selectionPath": "/home/filip/.cache/in-the-loop/lc-r-5-204.DSbiYDeS/choice.txt",
                "selectionSha256": "63e5516bbf52b9e3b791f33cf9a08dae7854780ca150b990f44e126072fe216b",
                "independentLogPath": "/home/filip/.cache/in-the-loop/lc-r-5-204.DSbiYDeS/independent.log",
                "independentLogSha256": "74d2535f4caa6edbbb3f1a6197363fe5899d10c10612f5042bcad699745227bf",
                "corroboratedInControl": "M7-transitive-method-edge-redirect-reviewer-selection",
            },
            "genuinePositiveRuns": positive_results,
            "secondInputTreeReplay": s2_val,
            "harmlessRenumberAndRecompileControl": {
                "validator": h1_val,
                "jvmSideBySideScore5": h1_jvm["observations"]["SCORE_5"],
            },
            "behavioralMismatchControls": mismatch_controls,
            "invalidClassfileControls": invalid_controls,
            "unsupportedScopeControls": unsupported_controls,
            "unresolvedLinkageControls": [l1_val],
            "reopeningTriggers": [
                "Any byte change to lib/src/relocate.rs, lib/src/classpath.rs, lib/src/class_bindings.rs, or lib/src/equivalence.rs",
                "Any byte change to validate_relocation.py or extract_relocations.py (pinned by the reviewed repository revision and validatorScriptSha256)",
                "Any change to ordered old/new classpath providers, prefix, entry points, or compiled class files",
                "Any JDK / javac / rustc upgrade changing constant-pool sharing, StackMapTable emission, or class-loader resolution",
            ],
        }
        if write_outputs:
            (results_dir / "relocation-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        return summary
    finally:
        if not keep_scratch:
            shutil.rmtree(scratch, ignore_errors=True)


def verify_saved_evidence(root_dir: Path = HERE) -> int:
    """Offline zero-Cargo replay verifying saved filenames, requestIds, provider pins, and pairwise-distinct outputs."""
    req_dir = root_dir / "requests"
    art_dir = root_dir / "artifacts"
    summary_path = root_dir / "results" / "relocation-summary.json"
    saved_summary = json.loads(summary_path.read_text())

    cases_by_id = {c["caseId"]: c for c in POSITIVE_CASES}
    expected_ids = set(cases_by_id.keys())

    found_req = {p.name: p for p in sorted(req_dir.glob("*.json"))}
    if set(found_req.keys()) != {f"{cid}.json" for cid in expected_ids}:
        raise ValueError(f"request files {sorted(found_req)} != expected")

    found_art = {p.name: p for p in sorted(art_dir.glob("*.artifact.json"))}
    if set(found_art.keys()) != {f"{cid}.artifact.json" for cid in expected_ids}:
        raise ValueError(f"artifact files {sorted(found_art)} != expected")

    sum_rows = saved_summary.get("genuinePositiveRuns", [])
    sum_by_id = {r["caseId"]: r for r in sum_rows}
    if len(sum_rows) != len(sum_by_id) or set(sum_by_id.keys()) != expected_ids:
        raise ValueError("summary genuinePositiveRuns caseId set mismatch")

    seen_codec_reloc_shas: set[str] = set()
    for cid in sorted(expected_ids):
        case = cases_by_id[cid]
        req_file = found_req[f"{cid}.json"]
        art_file = found_art[f"{cid}.artifact.json"]
        req = json.loads(req_file.read_text())
        bundle = json.loads(art_file.read_text())

        if req.get("requestId") != cid:
            raise ValueError(f"{req_file.name}: requestId {req.get('requestId')!r} != {cid!r}")
        if req.get("artifactBundle") != f"../artifacts/{cid}.artifact.json":
            raise ValueError(f"{req_file.name}: unexpected artifactBundle {req.get('artifactBundle')!r}")
        if bundle.get("caseId") != cid:
            raise ValueError(f"{art_file.name}: bundle caseId {bundle.get('caseId')!r} != {cid!r}")
        if req.get("prefix") != case["prefix"] or req.get("entryPoints") != case["entryPoints"]:
            raise ValueError(f"{req_file.name}: prefix or entryPoints mismatch")
        if req.get("oldBuildProvider") != "old_build" or req.get("oldLibraryOrder") != case["oldLibraryOrder"]:
            raise ValueError(f"{req_file.name}: caller-owned oldLibraryOrder {req.get('oldLibraryOrder')} != {case['oldLibraryOrder']}")
        if req.get("newClasspathOrder") != ["new_build", "new_lib"]:
            raise ValueError(f"{req_file.name}: unexpected newClasspathOrder {req.get('newClasspathOrder')}")
        if [u["providerId"] for u in bundle["oldLibraries"]] != case["oldLibraryOrder"]:
            raise ValueError(f"{art_file.name}: oldLibraries order mismatch")

        old_b, old_libs, new_cp, reloc_map = validate_relocation.load_units_from_request(req_file, req)
        res = validate_relocation.validate_relocation(
            old_build=old_b,
            old_libraries=old_libs,
            new_classpath=new_cp,
            relocated_classes=reloc_map,
            request=req,
            verify_pins=True,
        )
        if res["verdict"] != "accepted" or not res["artifacts"].get("classBytePinsVerified"):
            raise ValueError(f"saved verification failed on {cid}: {res}")

        codec_binding = next(b for b in res["providerBindings"] if b["internalName"] == "dep/ProviderCodec")
        if codec_binding["selectedProvider"] != case["expectedCodecProvider"]:
            raise ValueError(f"{cid}: expected codec provider {case['expectedCodecProvider']}, got {codec_binding}")
        if res["providerBindings"] != sum_by_id[cid]["validator"]["providerBindings"]:
            raise ValueError(f"{cid}: providerBindings mismatch against relocation-summary.json")

        # Cross-check saved JVM outcomes and in-JVM loaded-class SHA-256 observations against pinned old, relocated, and new class hashes!
        obs_old = sum_by_id[cid]["jvmOldAlone"]
        obs_side = sum_by_id[cid]["jvmRelocatedBesideNew"]
        if obs_old.get("SCORE_5") != f"RET:{case['expectedScoreAt5']}" or obs_side.get("SCORE_5") != f"RET:{case['expectedScoreAt5']}":
            raise ValueError(f"{cid}: saved SCORE_5 mismatch")
        if obs_side.get("NEW_SCORE_5") != "RET:24679" or obs_side.get("NEW_PROBE_5") != "RET:5560":
            raise ValueError(f"{cid}: saved new-deployment marker mismatch")
        bmap = {b["internalName"]: b for b in res["providerBindings"]}
        for dotted in ("app.OrderScorer", "dep.Hop1", "dep.OldOnlyLeaf", "dep.ProviderCodec", "dep.PolicyAbort", "dep.Token"):
            b_ent = bmap[dotted.replace(".", "/")]
            if obs_old.get(f"SHA_{dotted}") != b_ent["selectedOriginalSha256"]:
                raise ValueError(f"{cid}: saved jvmOldAlone SHA_{dotted} != selectedOriginalSha256")
            if obs_side.get(f"SHA_{dotted}") != b_ent["emittedRelocatedSha256"]:
                raise ValueError(f"{cid}: saved jvmRelocatedBesideNew SHA_{dotted} != emittedRelocatedSha256")
        prov_pins = req["pins"]["providerClassSha256"]
        exp_new_pins = {
            "app.OrderScorer": prov_pins["new_build"]["app/OrderScorer"],
            "dep.Hop1": prov_pins["new_lib"]["dep/Hop1"],
            "dep.ProviderCodec": prov_pins["new_lib"]["dep/ProviderCodec"],
            "newonly.FutureGate": prov_pins["new_lib"]["newonly/FutureGate"],
        }
        for dotted_new, exp_sha in exp_new_pins.items():
            if obs_side.get(f"NEW_SHA_{dotted_new}") != exp_sha:
                raise ValueError(f"{cid}: saved NEW_SHA_{dotted_new} != pinned new class sha256")

        seen_codec_reloc_shas.add(codec_binding["emittedRelocatedSha256"])

    if len(seen_codec_reloc_shas) != len(expected_ids):
        raise ValueError("duplicate relocated ProviderCodec sha256 across distinct provider orders")
    return len(expected_ids)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verify-saved", action="store_true", help="Verify committed requests & bundles offline without Cargo")
    parser.add_argument("--no-write", action="store_true", help="Run full scratch extraction and JVM checks without writing outputs")
    parser.add_argument("--output-dir", type=Path, help="Write regenerated artifacts/requests/results to DIR (e.g. scratch)")
    parser.add_argument("--write-checkout", action="store_true", help="Explicitly write outputs into the checkout experiment directory")
    parser.add_argument("--keep-scratch", action="store_true", help="Keep disposable build scratch directory")
    args = parser.parse_args(argv)

    if args.verify_saved:
        try:
            checked = verify_saved_evidence(HERE)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(f"verified {checked} genuine relocation closure cases offline against saved provider orders, filenames, and pins")
        return 0

    if args.no_write:
        write_outputs = False
        out_dir = None
    elif args.output_dir is not None:
        write_outputs = True
        out_dir = args.output_dir.resolve()
    elif args.write_checkout:
        write_outputs = True
        out_dir = HERE
    else:
        write_outputs = False
        out_dir = None

    summary = extract_and_validate_all(
        write_outputs=write_outputs,
        output_dir=out_dir,
        keep_scratch=args.keep_scratch,
    )
    dest_note = f" (written to {out_dir})" if write_outputs and out_dir is not None else " (scratch only; checkout untouched)"
    print(
        f"extracted & verified {len(summary['genuinePositiveRuns'])} genuine provider-order closures, "
        f"1 second-tree replay, 1 harmless CP-renumber control, "
        f"{len(summary['behavioralMismatchControls'])} JVM-corroborated behavioral mismatches, "
        f"{len(summary['invalidClassfileControls'])} invalid-classfile, "
        f"{len(summary['unsupportedScopeControls'])} unsupported-scope, and "
        f"{len(summary['unresolvedLinkageControls'])} unresolved-linkage controls in {summary['elapsedSeconds']}s{dest_note}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
