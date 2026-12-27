#!/usr/bin/env python3
"""Disposable genuine-producer extractor and physical-JVM corroborator for Q182.

Stages a 0-byte-modified copy of `lib/` in disposable scratch outside `/tmp` and
outside the checkout, compiles the `a.Rates.fee(I)J` variants (indexed, for-each,
capped, superset-field) plus held-back helpers (`b.WindowLedger`) with the local
approved JDK (`javac -g -parameters -proc:none -nowarn`), invokes the unmodified
production Rust `jvmcontract::reuse::footprint::{footprint, lift}` functions to
emit genuine lifted `.class` bytes, validates all positive, harmless-encoding,
semantic-mismatch, invalid-classfile, unsupported-fragment, and provenance-pin
cases through `validate_lift.py`, corroborates positive pairs and semantic
mismatches on the physical JVM (`java -Xverify:all`), and writes reproducible
artifacts (`artifacts/*.artifact.json`), caller-owned requests (`requests/*.json`),
and `results/summary.json`.
"""
from __future__ import annotations

import argparse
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

import validate_lift  # noqa: E402


PRODUCER_RUST_FILES = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/reuse/footprint.rs",
    "lib/src/reuse.rs",
    "lib/src/classfile/mod.rs",
    "lib/src/classfile/bytecode.rs",
    "lib/src/classfile/writer.rs",
    "lib/src/equivalence.rs",
)


# Exact Java fixtures from `lib/tests/reuse_summaries.rs:724-785`, plus held-back helpers in the same fragment.
RATES_INDEXED_JAVA = """package a;
public class Rates {
    long base;
    int[] tiers;
    public Rates(long base, int[] tiers) { this.base = base; this.tiers = tiers; }
    long fee(int lines) {
        long s = base;
        for (int i = 0; i < tiers.length; i++) {
            if (lines > i) { s += tiers[i]; }
        }
        return s;
    }
}
"""

RATES_FOREACH_JAVA = """package a;
public class Rates {
    long base;
    int[] tiers;
    public Rates(long base, int[] tiers) { this.base = base; this.tiers = tiers; }
    long fee(int lines) {
        long s = base;
        int i = 0;
        for (int t : tiers) {
            if (i < lines) { s += t; }
            i++;
        }
        return s;
    }
}
"""

RATES_CAPPED_JAVA = """package a;
public class Rates {
    long base;
    int[] tiers;
    public Rates(long base, int[] tiers) { this.base = base; this.tiers = tiers; }
    long fee(int lines) {
        long s = base;
        for (int i = 0; i < tiers.length && i < 8; i++) {
            if (lines > i) { s += tiers[i]; }
        }
        return s;
    }
}
"""

RATES_SUPERSET_JAVA = """package a;
public class Rates {
    long base;
    long floor;
    int[] tiers;
    public Rates(long base, long floor, int[] tiers) {
        this.base = base;
        this.floor = floor;
        this.tiers = tiers;
    }
    long fee(int lines) {
        long s = base;
        for (int i = 0; i < tiers.length; i++) {
            if (lines > i) { s += tiers[i]; }
        }
        return s;
    }
}
"""

HELDBACK_MATH_UTIL_JAVA = """package b;
public class MathUtil {
    public static long mix(long acc, long delta) {
        long shifted = (acc >>> 13) ^ (delta << 3);
        return shifted + (delta / 3L);
    }
}
"""

HELDBACK_WINDOW_LEDGER_JAVA = """package b;
public class WindowLedger {
    long bias;
    int[] weights;
    short scale;
    long unusedFloor;

    public WindowLedger(long bias, int[] weights, short scale, long unusedFloor) {
        this.bias = bias;
        this.weights = weights;
        this.scale = scale;
        this.unusedFloor = unusedFloor;
    }

    long checksum(int limit, long seed) {
        long acc = bias ^ seed;
        for (int i = 0; i < weights.length; i++) {
            if (i < limit) {
                int w = weights[i];
                short narrowed = (short) (w + scale);
                acc = MathUtil.mix(acc + (long) narrowed, seed + (long) i);
            }
        }
        return Math.max(acc, bias / 5L);
    }

    long elementAt(int idx) {
        return (long) weights[idx] * (long) scale + bias;
    }
}
"""


POSITIVE_CASES: list[dict[str, Any]] = [
    {
        "caseId": "rates-indexed",
        "description": "Original indexed-loop a.Rates.fee(I)J lifted over [base:J, tiers:[I] -> (IJ[I)J",
        "sources": {"a/Rates.java": RATES_INDEXED_JAVA},
        "targetMethod": {"owner": "a/Rates", "name": "fee", "descriptor": "(I)J"},
        "liftedMethod": {"owner": "a/Rates$Footprint$fee", "name": "fee", "descriptor": "(IJ[I)J"},
        "fieldOrder": [
            {"declaredBy": "a/Rates", "name": "base", "descriptor": "J"},
            {"declaredBy": "a/Rates", "name": "tiers", "descriptor": "[I"},
        ],
    },
    {
        "caseId": "rates-foreach",
        "description": "Rewritten for-each a.Rates.fee(I)J keeping tiers:[I in a local, lifted over [base:J, tiers:[I] -> (IJ[I)J",
        "sources": {"a/Rates.java": RATES_FOREACH_JAVA},
        "targetMethod": {"owner": "a/Rates", "name": "fee", "descriptor": "(I)J"},
        "liftedMethod": {"owner": "a/Rates$Footprint$fee", "name": "fee", "descriptor": "(IJ[I)J"},
        "fieldOrder": [
            {"declaredBy": "a/Rates", "name": "base", "descriptor": "J"},
            {"declaredBy": "a/Rates", "name": "tiers", "descriptor": "[I"},
        ],
    },
    {
        "caseId": "rates-capped",
        "description": "Capped variant a.Rates.fee(I)J (i < tiers.length && i < 8) compared to its OWN lift -> (IJ[I)J",
        "sources": {"a/Rates.java": RATES_CAPPED_JAVA},
        "targetMethod": {"owner": "a/Rates", "name": "fee", "descriptor": "(I)J"},
        "liftedMethod": {"owner": "a/Rates$Footprint$fee", "name": "fee", "descriptor": "(IJ[I)J"},
        "fieldOrder": [
            {"declaredBy": "a/Rates", "name": "base", "descriptor": "J"},
            {"declaredBy": "a/Rates", "name": "tiers", "descriptor": "[I"},
        ],
    },
    {
        "caseId": "rates-indexed-superset-field",
        "description": "Indexed a.Rates.fee(I)J lifted over union field list [base:J, floor:J, tiers:[I] -> (IJJ[I)J with unread floor:J",
        "sources": {"a/Rates.java": RATES_SUPERSET_JAVA},
        "targetMethod": {"owner": "a/Rates", "name": "fee", "descriptor": "(I)J"},
        "liftedMethod": {"owner": "a/Rates$Footprint$fee", "name": "fee", "descriptor": "(IJJ[I)J"},
        "fieldOrder": [
            {"declaredBy": "a/Rates", "name": "base", "descriptor": "J"},
            {"declaredBy": "a/Rates", "name": "floor", "descriptor": "J"},
            {"declaredBy": "a/Rates", "name": "tiers", "descriptor": "[I"},
        ],
    },
    {
        "caseId": "heldback-window-checksum",
        "description": "Held-back valid helper b.WindowLedger.checksum(IJ)J with 2-slot long arg, 3 fields, conversions, constant div, and static callees",
        "sources": {
            "b/MathUtil.java": HELDBACK_MATH_UTIL_JAVA,
            "b/WindowLedger.java": HELDBACK_WINDOW_LEDGER_JAVA,
        },
        "targetMethod": {"owner": "b/WindowLedger", "name": "checksum", "descriptor": "(IJ)J"},
        "liftedMethod": {"owner": "b/WindowLedger$Footprint$checksum", "name": "checksum", "descriptor": "(IJJS[I)J"},
        "fieldOrder": [
            {"declaredBy": "b/WindowLedger", "name": "bias", "descriptor": "J"},
            {"declaredBy": "b/WindowLedger", "name": "scale", "descriptor": "S"},
            {"declaredBy": "b/WindowLedger", "name": "weights", "descriptor": "[I"},
        ],
    },
    {
        "caseId": "heldback-indexed-element",
        "description": "Held-back valid helper b.WindowLedger.elementAt(I)J lifted over union [bias:J, scale:S, unusedFloor:J, weights:[I] exercising AIOOBE",
        "sources": {
            "b/MathUtil.java": HELDBACK_MATH_UTIL_JAVA,
            "b/WindowLedger.java": HELDBACK_WINDOW_LEDGER_JAVA,
        },
        "targetMethod": {"owner": "b/WindowLedger", "name": "elementAt", "descriptor": "(I)J"},
        "liftedMethod": {"owner": "b/WindowLedger$Footprint$elementAt", "name": "elementAt", "descriptor": "(IJSJ[I)J"},
        "fieldOrder": [
            {"declaredBy": "b/WindowLedger", "name": "bias", "descriptor": "J"},
            {"declaredBy": "b/WindowLedger", "name": "scale", "descriptor": "S"},
            {"declaredBy": "b/WindowLedger", "name": "unusedFloor", "descriptor": "J"},
            {"declaredBy": "b/WindowLedger", "name": "weights", "descriptor": "[I"},
        ],
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_scratch_dir(prefix: str = "lc-5-q182-") -> Path:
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


def collect_tool_and_source_pins() -> tuple[dict[str, str], dict[str, str], str]:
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
    return producer_hashes, tools, crate_manifest_sha


def compile_java_sources(scratch: Path, label: str, sources: dict[str, str], cp: str | None = None) -> dict[str, bytes]:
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
    cmd = ["javac", "-g", "-parameters", "-proc:none", "-nowarn"]
    if cp:
        cmd.extend(["-cp", cp])
    cmd.extend(["-d", str(out_dir), *java_paths])
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"javac failed for {label}:\n{done.stderr}\n{done.stdout}")
    compiled: dict[str, bytes] = {}
    for cf in sorted(out_dir.rglob("*.class")):
        internal = cf.relative_to(out_dir).with_suffix("").as_posix()
        compiled[internal] = cf.read_bytes()
    return compiled


def build_disposable_rust_extractor(scratch: Path) -> Path:
    """Stage a 0-byte-modified copy of `lib/` in scratch and compile a small Rust driver calling `footprint::lift`."""
    staged_lib = scratch / "staged-lib"
    staged_lib.mkdir(parents=True, exist_ok=True)
    for item in ("Cargo.toml", "Cargo.lock", "src", "models", "solvers", "lean"):
        src = REPO_ROOT / "lib" / item
        dst = staged_lib / item
        if src.is_dir():
            shutil.copytree(src, dst, symlinks=True)
        elif src.is_file():
            shutil.copy2(src, dst)

    # Verify 0-byte modification against checkout's producer files before compiling.
    for rel in PRODUCER_RUST_FILES:
        sub = rel.removeprefix("lib/")
        if sha256_bytes((staged_lib / sub).read_bytes()) != sha256_bytes((REPO_ROOT / rel).read_bytes()):
            raise RuntimeError(f"staged {rel} differed from checkout")

    examples_dir = staged_lib / "examples"
    examples_dir.mkdir(parents=True, exist_ok=True)
    (examples_dir / "q182_lift_extractor.rs").write_text(
        r'''use std::path::PathBuf;
use jvmcontract::classfile::MemberRef;
use jvmcontract::classpath::ClassPath;
use jvmcontract::reuse::footprint::{self, FieldRead};
use serde::{Deserialize, Serialize};

#[derive(Deserialize)]
struct FieldSpec {
    #[serde(rename = "declaredBy")]
    declared_by: String,
    name: String,
    descriptor: String,
}

#[derive(Deserialize)]
struct JobSpec {
    #[serde(rename = "classesDir")]
    classes_dir: PathBuf,
    owner: String,
    name: String,
    descriptor: String,
    #[serde(rename = "fieldOrder")]
    field_order: Vec<FieldSpec>,
}

#[derive(Serialize)]
struct FieldOut {
    #[serde(rename = "declaredBy")]
    declared_by: String,
    name: String,
    descriptor: String,
}

#[derive(Serialize)]
struct JobOut {
    #[serde(rename = "footprintReads")]
    footprint_reads: Vec<FieldOut>,
    #[serde(rename = "liftedOwner")]
    lifted_owner: String,
    #[serde(rename = "liftedName")]
    lifted_name: String,
    #[serde(rename = "liftedDescriptor")]
    lifted_descriptor: String,
    #[serde(rename = "liftedBytesHex")]
    lifted_bytes_hex: String,
}

fn to_hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        use std::fmt::Write;
        let _ = write!(&mut s, "{b:02x}");
    }
    s
}

fn main() {
    let spec_path = std::env::args().nth(1).expect("job spec json path");
    let raw = std::fs::read_to_string(&spec_path).expect("read spec");
    let jobs: Vec<JobSpec> = serde_json::from_str(&raw).expect("parse spec");
    let mut outputs = Vec::with_capacity(jobs.len());
    for job in jobs {
        let mut cp = ClassPath::new();
        cp.add(&job.classes_dir).expect("add classes_dir");
        let cp = cp.with_default_jdk();
        let helper = MemberRef::new(&job.owner, &job.name, &job.descriptor);
        let fp = footprint::footprint(&cp, &helper).expect("footprint::footprint succeeded");
        let req_fields: Vec<FieldRead> = job
            .field_order
            .iter()
            .map(|f| FieldRead {
                name: f.name.clone(),
                descriptor: f.descriptor.clone(),
                declared_by: f.declared_by.clone(),
            })
            .collect();
        let lifted = footprint::lift(&cp, &fp, &req_fields).expect("footprint::lift succeeded");
        outputs.push(JobOut {
            footprint_reads: fp
                .fields
                .iter()
                .map(|f| FieldOut {
                    declared_by: f.declared_by.clone(),
                    name: f.name.clone(),
                    descriptor: f.descriptor.clone(),
                })
                .collect(),
            lifted_owner: lifted.method.owner,
            lifted_name: lifted.method.name,
            lifted_descriptor: lifted.method.descriptor,
            lifted_bytes_hex: to_hex(&lifted.bytes),
        });
    }
    println!("{}", serde_json::to_string(&outputs).unwrap());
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
            "q182_lift_extractor",
            "--manifest-path",
            str(staged_lib / "Cargo.toml"),
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    if build.returncode != 0:
        raise RuntimeError(f"cargo build of lift extractor failed:\n{build.stderr}\n{build.stdout}")
    return target_dir / "debug" / "examples" / "q182_lift_extractor"


# ---------------------------------------------------------------------------
# Minimal ClassFile Assembler Helpers (for Harmless-Encoding & Negative Controls)
# ---------------------------------------------------------------------------


def build_single_method_class_bytes(
    *,
    class_name: str,
    method_name: str,
    method_descriptor: str,
    method_access: int,
    max_stack: int,
    max_locals: int,
    code_bytes: bytes,
    extra_pool_entries: list[tuple[int, bytes]] | None = None,
    exception_table: list[tuple[int, int, int, int]] | None = None,
    class_access: int = 0x0021,  # ACC_PUBLIC | ACC_SUPER
    major: int = 49,
) -> bytes:
    """Assemble a clean Java class file from exact constant-pool entries and raw method bytecode."""
    cp_items: list[bytes] = []
    cp_count = 1
    utf8_map: dict[str, int] = {}
    class_map: dict[str, int] = {}

    def add_raw(entry: bytes, slots: int = 1) -> int:
        nonlocal cp_count
        idx = cp_count
        cp_items.append(entry)
        cp_count += slots
        return idx

    def add_utf8(s: str) -> int:
        if s in utf8_map:
            return utf8_map[s]
        enc = s.encode("utf-8")
        idx = add_raw(b"\x01" + struct.pack(">H", len(enc)) + enc, 1)
        utf8_map[s] = idx
        return idx

    def add_class(internal: str) -> int:
        if internal in class_map:
            return class_map[internal]
        u = add_utf8(internal)
        idx = add_raw(b"\x07" + struct.pack(">H", u), 1)
        class_map[internal] = idx
        return idx

    for slots, raw_entry in extra_pool_entries or []:
        add_raw(raw_entry, slots)

    this_cls = add_class(class_name)
    super_cls = add_class("java/lang/Object")
    m_name_idx = add_utf8(method_name)
    m_desc_idx = add_utf8(method_descriptor)
    code_attr_idx = add_utf8("Code")

    ex_rows = exception_table or []
    ex_bytes = b"".join(struct.pack(">HHHH", sp, ep, hp, ct) for sp, ep, hp, ct in ex_rows)
    code_attr_body = (
        struct.pack(">HHI", max_stack, max_locals, len(code_bytes))
        + code_bytes
        + struct.pack(">H", len(ex_rows))
        + ex_bytes
        + struct.pack(">H", 0)
    )
    method_entry = (
        struct.pack(">HHHH", method_access, m_name_idx, m_desc_idx, 1)
        + struct.pack(">HI", code_attr_idx, len(code_attr_body))
        + code_attr_body
    )

    header = struct.pack(">IHH", 0xCAFEBABE, 0, major)
    pool_blob = struct.pack(">H", cp_count) + b"".join(cp_items)
    body = (
        struct.pack(">HHHH", class_access, this_cls, super_cls, 0)
        + struct.pack(">H", 0)  # 0 fields
        + struct.pack(">H", 1)  # 1 method
        + method_entry
        + struct.pack(">H", 0)  # 0 class attrs
    )
    return header + pool_blob + body


def patch_method_code_bytes_in_lifted_class(lifted_raw: bytes, old_seq: bytes, new_seq: bytes) -> bytes:
    """Replace an exact instruction sequence inside the single Code attribute of a lifted class (same byte length)."""
    assert len(old_seq) == len(new_seq), "same-length patch helper requires equal length"
    pcls = validate_lift.parse_class_bytes(lifted_raw, "patch_source")
    assert len(pcls.methods) == 1 and pcls.methods[0].code is not None
    orig_code = pcls.methods[0].code.code_bytes
    pos = orig_code.find(old_seq)
    if pos < 0:
        raise RuntimeError(f"sequence {old_seq.hex()} not found in lifted code {orig_code.hex()}")
    new_code = orig_code[:pos] + new_seq + orig_code[pos + len(old_seq) :]
    pos_in_file = lifted_raw.rfind(orig_code)
    if pos_in_file < 0:
        raise RuntimeError("could not locate code_bytes inside lifted class bytes")
    return lifted_raw[:pos_in_file] + new_code + lifted_raw[pos_in_file + len(orig_code) :]


def build_harmless_encoding_variant_of_rates_indexed() -> bytes:
    """Construct a valid lifted `a/Rates$Footprint$fee.fee(IJ[I)J` using alternative harmless JVM encodings.

    Uses:
      - padded/permuted constant pool (`CONSTANT_Integer(0)` at #3, `CONSTANT_Long(999)` unused at #1..2),
      - `lload_1` (`0x1f`, 1 byte) instead of `lload 1` (`0x16 0x01`, 2 bytes),
      - `ldc #3` (`CONSTANT_Integer(0)`, 2 bytes) and `sipush 0` (3 bytes) instead of `iconst_0` (`0x03`, 1 byte),
      - `aload_3` (`0x2d`, 1 byte) instead of `aload 3` (`0x19 0x03`, 2 bytes),
      - `wide iload 0` (`0xc4 0x15 0x00 0x00`, 4 bytes) instead of `iload 0` (`0x15 0x00`, 2 bytes),
      - `goto_w` (`0xc8`, 5 bytes) instead of `goto` (`0xa7`, 3 bytes),
    shifting nearly every bytecode PC offset and constant-pool index while preserving exact resolved semantics!
    """
    # Extra pool entries:
    #   #1..2: Long(999) (2 slots)
    #   #3:    Integer(0) (1 slot)
    extra_pool = [
        (2, b"\x05" + struct.pack(">q", 999)),
        (1, b"\x03" + struct.pack(">i", 0)),
    ]
    # Trace exact step-by-step code bytes matching `RATES_INDEXED_JAVA`:
    # Step 0: lload_1                   (pc 0, len 1)  [orig: aload_0; getfield base]
    # Step 1: lstore 4                  (pc 1, len 2)  [orig: lstore_2]
    # Step 2: ldc #3 (int 0)            (pc 3, len 2)  [orig: iconst_0]
    # Step 3: istore 6                  (pc 5, len 2)  [orig: istore 4]
    # Step 4 (loop header, pc 7):
    #         iload 6                   (pc 7, len 2)
    # Step 5: aload_3                   (pc 9, len 1)  [orig: aload_0; getfield tiers]
    # Step 6: arraylength               (pc 10, len 1)
    # Step 7: if_icmpge -> Step 18      (pc 11, len 3)
    # Step 8: wide iload 0              (pc 14, len 4) [orig: iload_1]
    # Step 9: iload 6                   (pc 18, len 2)
    # Step 10: if_icmple -> Step 16     (pc 20, len 3)
    # Step 11: lload 4                  (pc 23, len 2)
    # Step 12: aload_3                  (pc 25, len 1)
    # Step 13: iload 6                  (pc 26, len 2)
    # Step 14: iaload                   (pc 28, len 1)
    # Step 15: i2l                      (pc 29, len 1)
    #          ladd                     (pc 30, len 1)
    #          lstore 4                 (pc 31, len 2)
    # Step counter iinc: iinc 6, 1      (pc 33, len 3)
    #          goto_w -> pc 7           (pc 36, len 5)
    # Return:  lload 4                  (pc 41, len 2)
    #          lreturn                  (pc 43, len 1)
    code = bytearray()
    code.extend(b"\x1f")                        # pc 0:  lload_1
    code.extend(b"\x37\x04")                    # pc 1:  lstore 4
    code.extend(b"\x12\x03")                    # pc 3:  ldc #3 (0)
    code.extend(b"\x36\x06")                    # pc 5:  istore 6
    pc_loop = len(code)                         # pc 7
    code.extend(b"\x15\x06")                    # pc 7:  iload 6
    code.extend(b"\x2d")                        # pc 9:  aload_3
    code.extend(b"\xbe")                        # pc 10: arraylength
    pc_if_end = len(code)                       # pc 11
    code.extend(b"\xa2\x00\x00")                # pc 11: if_icmpge -> pc_ret
    code.extend(b"\xc4\x15\x00\x00")            # pc 14: wide iload 0
    code.extend(b"\x15\x06")                    # pc 18: iload 6
    pc_if_skip = len(code)                      # pc 20
    code.extend(b"\xa4\x00\x00")                # pc 20: if_icmple -> pc_inc
    code.extend(b"\x16\x04")                    # pc 23: lload 4
    code.extend(b"\x2d")                        # pc 25: aload_3
    code.extend(b"\x15\x06")                    # pc 26: iload 6
    code.extend(b"\x2e")                        # pc 28: iaload
    code.extend(b"\x85")                        # pc 29: i2l
    code.extend(b"\x61")                        # pc 30: ladd
    code.extend(b"\x37\x04")                    # pc 31: lstore 4
    pc_inc = len(code)                          # pc 33
    code.extend(b"\x84\x06\x01")                # pc 33: iinc 6, 1
    pc_goto = len(code)                         # pc 36
    code.extend(b"\xc8" + struct.pack(">i", pc_loop - pc_goto))  # pc 36: goto_w pc_loop
    pc_ret = len(code)                          # pc 41
    code.extend(b"\x16\x04")                    # pc 41: lload 4
    code.extend(b"\xad")                        # pc 43: lreturn

    code[pc_if_end + 1 : pc_if_end + 3] = struct.pack(">h", pc_ret - pc_if_end)
    code[pc_if_skip + 1 : pc_if_skip + 3] = struct.pack(">h", pc_inc - pc_if_skip)

    return build_single_method_class_bytes(
        class_name="a/Rates$Footprint$fee",
        method_name="fee",
        method_descriptor="(IJ[I)J",
        method_access=0x0009,  # PUBLIC | STATIC
        max_stack=4,
        max_locals=7,
        code_bytes=bytes(code),
        extra_pool_entries=extra_pool,
    )


def retarget_goto_to_return_in_lifted_class(lifted_raw: bytes) -> bytes:
    """Retarget the loop back-edge `goto` in lifted `rates-indexed` from loop header to `lload 4; lreturn` (1 iteration)."""
    pcls = validate_lift.parse_class_bytes(lifted_raw, "retarget_source")
    assert len(pcls.methods) == 1 and pcls.methods[0].code is not None
    insns = validate_lift.decode_method_bytecode(pcls, pcls.methods[0])
    br = next(ins for ins in insns if ins.op == "Goto")
    ret_load_pc = insns[-2].pc
    orig_code = pcls.methods[0].code.code_bytes
    old_seq = orig_code[br.pc : br.pc + 3]
    new_seq = bytes([br.raw_opcode]) + struct.pack(">h", ret_load_pc - br.pc)
    return patch_method_code_bytes_in_lifted_class(lifted_raw, old_seq, new_seq)


def mutate_second_lstore4_to_field_slot1(lifted_raw: bytes) -> bytes:
    """Mutate the loop-body `lstore 4` (`s += tiers[i]`) in lifted `rates-indexed` into `lstore 1` (mutating `base:J`)."""
    pcls = validate_lift.parse_class_bytes(lifted_raw, "field_overwrite_source")
    assert len(pcls.methods) == 1 and pcls.methods[0].code is not None
    insns = validate_lift.decode_method_bytecode(pcls, pcls.methods[0])
    stores = [ins for ins in insns if ins.op == "Store" and ins.arg == ("Long", 4)]
    assert len(stores) >= 2, f"expected >=2 lstore 4 instructions, found {stores}"
    target = stores[1]
    assert target.length == 2
    orig_code = pcls.methods[0].code.code_bytes
    new_code = bytearray(orig_code)
    new_code[target.pc : target.pc + 2] = b"\x37\x01"
    pos_in_file = lifted_raw.rfind(orig_code)
    if pos_in_file < 0:
        raise RuntimeError("could not locate code_bytes inside lifted class bytes")
    return lifted_raw[:pos_in_file] + bytes(new_code) + lifted_raw[pos_in_file + len(orig_code) :]


# ---------------------------------------------------------------------------
# Physical JVM Differential Corroboration (`java -Xverify:all`)
# ---------------------------------------------------------------------------


JVM_DRIVER_JAVA = r"""package drv;

import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public final class LiftCorroborator {
    private static String callOutcome(ThrowingSupplier s) {
        try {
            return "RET:" + s.get();
        } catch (InvocationTargetException e) {
            Throwable cause = e.getCause() != null ? e.getCause() : e;
            return "EXC:" + cause.getClass().getName();
        } catch (Throwable t) {
            return "EXC:" + t.getClass().getName();
        }
    }

    @FunctionalInterface
    interface ThrowingSupplier {
        Object get() throws Throwable;
    }

    public static void main(String[] args) throws Exception {
        String mode = args[0];
        if (mode.equals("rates3")) {
            Class<?> ratesCls = Class.forName("a.Rates");
            Constructor<?> ctor = ratesCls.getDeclaredConstructor(long.class, int[].class);
            Method orig = ratesCls.getDeclaredMethod("fee", int.class);
            orig.setAccessible(true);
            Class<?> liftCls = Class.forName("a.Rates$Footprint$fee");
            Method lift = liftCls.getDeclaredMethod("fee", int.class, long.class, int[].class);

            long[] bases = {
                0L, 1L, -1L,
                Long.MIN_VALUE, Long.MAX_VALUE,
                0x0000_0005_0000_0000L,      // non-zero high 32 bits, zero low 32 bits
                0x0000_0001_0000_0005L,      // 4294967301L (reviewer prediction anchor)
                0x0000_0005_89AB_CDEFL,
                0x0000_0009_89AB_CDEFL
            };
            int[][] tierCases = {
                null,
                {},
                {41},
                {1},
                {100, 200},
                {10, -20, 35, 7},
                {1, 2, 3, 4, 5, 6, 7, 8},
                {0, 0, 0, 0, 0, 0, 0, 0, 37},
                {1, 2, 3, 4, 5, 6, 7, 8, 9, 10}
            };
            int[] lineCases = {Integer.MIN_VALUE, -1, 0, 1, 2, 7, 8, 9, 10, Integer.MAX_VALUE};

            int total = 0;
            int mismatches = 0;
            String firstMismatch = "";

            for (long base : bases) {
                for (int[] template : tierCases) {
                    for (int lines : lineCases) {
                        int[] arr1 = template == null ? null : template.clone();
                        int[] arr2 = template == null ? null : template.clone();
                        Object recv = ctor.newInstance(base, arr1);
                        String want = callOutcome(() -> orig.invoke(recv, lines));
                        String got = callOutcome(() -> lift.invoke(null, lines, base, arr2));
                        total++;
                        if (!want.equals(got)) {
                            mismatches++;
                            if (firstMismatch.isEmpty()) {
                                firstMismatch = "base=" + base + " lines=" + lines + " len=" + (template == null ? -1 : template.length) + " orig=" + want + " lift=" + got;
                            }
                        }
                    }
                }
            }

            // Explicit live element mutation between two calls on the same array (including reviewer's prediction):
            int[] shared = {0, 0, 0, 0, 0, 0, 0, 0, 37};
            long anchorBase = 4294967301L;
            Object pRecv = ctor.newInstance(anchorBase, shared);
            String c1Orig = callOutcome(() -> orig.invoke(pRecv, 9));
            String c1Lift = callOutcome(() -> lift.invoke(null, 9, anchorBase, shared));
            shared[8] = -11;
            shared[0] = 77;
            String c2Orig = callOutcome(() -> orig.invoke(pRecv, 9));
            String c2Lift = callOutcome(() -> lift.invoke(null, 9, anchorBase, shared));
            total += 2;
            if (!c1Orig.equals(c1Lift) && firstMismatch.isEmpty()) {
                mismatches++;
                firstMismatch = "live_before_write: orig=" + c1Orig + " lift=" + c1Lift;
            }
            if (!c2Orig.equals(c2Lift)) {
                mismatches++;
                if (firstMismatch.isEmpty()) {
                    firstMismatch = "live_after_write: orig=" + c2Orig + " lift=" + c2Lift;
                }
            }

            // Specific reviewer prediction probes printed explicitly:
            int[] predCappedArr = {0, 0, 0, 0, 0, 0, 0, 0, 37};
            Object predRecv = ctor.newInstance(4294967301L, predCappedArr);
            String p8Orig = callOutcome(() -> orig.invoke(predRecv, 8));
            String p8Lift = callOutcome(() -> lift.invoke(null, 8, 4294967301L, predCappedArr));
            String p9Orig = callOutcome(() -> orig.invoke(predRecv, 9));
            String p9Lift = callOutcome(() -> lift.invoke(null, 9, 4294967301L, predCappedArr));
            predCappedArr[8] = -11;
            String p9MutOrig = callOutcome(() -> orig.invoke(predRecv, 9));
            String p9MutLift = callOutcome(() -> lift.invoke(null, 9, 4294967301L, predCappedArr));

            int[] predIdxArr = {41};
            Object predIdxRecv = ctor.newInstance(4294967301L, predIdxArr);
            String pIdxOrig = callOutcome(() -> orig.invoke(predIdxRecv, 1));
            String pIdxLift = callOutcome(() -> lift.invoke(null, 1, 4294967301L, predIdxArr));

            System.out.println("TOTAL=" + total + "\tMISMATCHES=" + mismatches + "\tFIRST=" + firstMismatch);
            System.out.println("PROBE_L8=" + p8Orig + "/" + p8Lift + "\tPROBE_L9=" + p9Orig + "/" + p9Lift + "\tPROBE_L9_MUT=" + p9MutOrig + "/" + p9MutLift + "\tPROBE_IDX1=" + pIdxOrig + "/" + pIdxLift);
        } else if (mode.equals("rates4")) {
            Class<?> ratesCls = Class.forName("a.Rates");
            Constructor<?> ctor = ratesCls.getDeclaredConstructor(long.class, long.class, int[].class);
            Method orig = ratesCls.getDeclaredMethod("fee", int.class);
            orig.setAccessible(true);
            Class<?> liftCls = Class.forName("a.Rates$Footprint$fee");
            Method lift = liftCls.getDeclaredMethod("fee", int.class, long.class, long.class, int[].class);

            long[][] bfPairs = {
                {0x0000_0005_0000_0000L, 7L},
                {Long.MAX_VALUE, -99L},
                {-1L, 123456789L}
            };
            int[][] tierCases = {null, {}, {1, 20, -5}};
            int[] linesCases = {-1, 0, 1, 3};
            int total = 0, mismatches = 0;
            String first = "";
            for (long[] bf : bfPairs) {
                for (int[] t : tierCases) {
                    for (int ln : linesCases) {
                        Object r = ctor.newInstance(bf[0], bf[1], t);
                        String want = callOutcome(() -> orig.invoke(r, ln));
                        String got = callOutcome(() -> lift.invoke(null, ln, bf[0], bf[1], t));
                        total++;
                        if (!want.equals(got)) {
                            mismatches++;
                            if (first.isEmpty()) first = "base=" + bf[0] + " floor=" + bf[1] + " lines=" + ln + " orig=" + want + " lift=" + got;
                        }
                    }
                }
            }
            System.out.println("TOTAL=" + total + "\tMISMATCHES=" + mismatches + "\tFIRST=" + first);
        } else if (mode.equals("heldback_checksum")) {
            Class<?> cls = Class.forName("b.WindowLedger");
            Constructor<?> ctor = cls.getDeclaredConstructor(long.class, int[].class, short.class, long.class);
            Method orig = cls.getDeclaredMethod("checksum", int.class, long.class);
            orig.setAccessible(true);
            Method lift = Class.forName("b.WindowLedger$Footprint$checksum").getDeclaredMethod("checksum", int.class, long.class, long.class, short.class, int[].class);

            long[] biases = {0L, -17L, 0x0000_0007_0000_0003L, Long.MAX_VALUE, Long.MIN_VALUE};
            long[] seeds = {0L, 0x0102_0304_0506_0708L, -999999999999L};
            short[] scales = {-3, 0, 12};
            int[][] arrays = {null, {}, {5, -10, 32767, -32768}};
            int[] limits = {-1, 0, 2, 5};
            int total = 0, mismatches = 0;
            String first = "";
            for (long b : biases) for (long sd : seeds) for (short sc : scales) for (int[] arr : arrays) for (int lim : limits) {
                Object r = ctor.newInstance(b, arr, sc, 777L);
                String want = callOutcome(() -> orig.invoke(r, lim, sd));
                String got = callOutcome(() -> lift.invoke(null, lim, sd, b, sc, arr));
                total++;
                if (!want.equals(got)) {
                    mismatches++;
                    if (first.isEmpty()) first = "bias=" + b + " seed=" + sd + " lim=" + lim + " orig=" + want + " lift=" + got;
                }
            }
            System.out.println("TOTAL=" + total + "\tMISMATCHES=" + mismatches + "\tFIRST=" + first);
        } else if (mode.equals("heldback_element")) {
            Class<?> cls = Class.forName("b.WindowLedger");
            Constructor<?> ctor = cls.getDeclaredConstructor(long.class, int[].class, short.class, long.class);
            Method orig = cls.getDeclaredMethod("elementAt", int.class);
            orig.setAccessible(true);
            Method lift = Class.forName("b.WindowLedger$Footprint$elementAt").getDeclaredMethod("elementAt", int.class, long.class, short.class, long.class, int[].class);

            int[][] arrays = {null, {}, {10, -25, Integer.MAX_VALUE}};
            int[] idxs = {Integer.MIN_VALUE, -1, 0, 1, 2, 3, Integer.MAX_VALUE};
            int total = 0, mismatches = 0, aioobe = 0, npe = 0;
            String first = "";
            for (int[] arr : arrays) for (int idx : idxs) {
                long bias = 0x0000_0003_0000_0009L;
                short scale = 7;
                Object r = ctor.newInstance(bias, arr, scale, 99999L);
                String want = callOutcome(() -> orig.invoke(r, idx));
                String got = callOutcome(() -> lift.invoke(null, idx, bias, scale, 99999L, arr));
                total++;
                if (want.contains("ArrayIndexOutOfBoundsException")) aioobe++;
                if (want.contains("NullPointerException")) npe++;
                if (!want.equals(got)) {
                    mismatches++;
                    if (first.isEmpty()) first = "idx=" + idx + " orig=" + want + " lift=" + got;
                }
            }
            System.out.println("TOTAL=" + total + "\tMISMATCHES=" + mismatches + "\tAIOOBE=" + aioobe + "\tNPE=" + npe + "\tFIRST=" + first);
        }
    }
}
"""


def run_jvm_corroboration(
    scratch: Path,
    label: str,
    orig_classes: dict[str, bytes],
    lifted_internal_name: str,
    lifted_bytes: bytes,
    driver_classes: dict[str, bytes],
    mode: str,
) -> dict[str, Any]:
    run_dir = scratch / "jvm-runs" / label
    run_dir.mkdir(parents=True, exist_ok=True)
    for internal, blob in {**orig_classes, **driver_classes, lifted_internal_name: lifted_bytes}.items():
        target = run_dir / f"{internal}.class"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)

    done = subprocess.run(
        ["java", "-Xverify:all", "-XX:-OmitStackTraceInFastThrow", "-cp", str(run_dir), "drv.LiftCorroborator", mode],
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
    lines = [ln.strip() for ln in done.stdout.splitlines() if ln.strip()]
    kv: dict[str, str] = {}
    for ln in lines:
        for part in ln.split("\t"):
            if "=" in part:
                k, v = part.split("=", 1)
                kv[k] = v
    return {
        "jvmVerifyPassed": True,
        "totalCases": int(kv.get("TOTAL", "0")),
        "mismatches": int(kv.get("MISMATCHES", "0")),
        "firstMismatch": kv.get("FIRST", ""),
        **({"aioobeMatches": int(kv["AIOOBE"]), "npeMatches": int(kv["NPE"])} if "AIOOBE" in kv else {}),
        **(
            {
                "reviewerPredictionProbes": {
                    "lines8": kv.get("PROBE_L8"),
                    "lines9": kv.get("PROBE_L9"),
                    "lines9AfterLiveElementWrite": kv.get("PROBE_L9_MUT"),
                    "indexedLines1": kv.get("PROBE_IDX1"),
                }
            }
            if "PROBE_L8" in kv
            else {}
        ),
    }


def extract_and_validate_all(
    *,
    write_outputs: bool = True,
    output_dir: Path | None = None,
    keep_scratch: bool = False,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    scratch = create_scratch_dir()
    try:
        producer_hashes, tool_ids, _ = collect_tool_and_source_pins()
        extractor_bin = build_disposable_rust_extractor(scratch)
        driver_classes = compile_java_sources(scratch, "jvm-driver", {"drv/LiftCorroborator.java": JVM_DRIVER_JAVA})

        compiled_by_case: dict[str, dict[str, bytes]] = {}
        rust_jobs = []
        for case in POSITIVE_CASES:
            cid = case["caseId"]
            classes = compile_java_sources(scratch, cid, case["sources"])
            compiled_by_case[cid] = classes
            rust_jobs.append(
                {
                    "classesDir": str(scratch / "java-classes" / cid),
                    "owner": case["targetMethod"]["owner"],
                    "name": case["targetMethod"]["name"],
                    "descriptor": case["targetMethod"]["descriptor"],
                    "fieldOrder": case["fieldOrder"],
                }
            )

        spec_file = scratch / "lift-jobs.json"
        spec_file.write_text(json.dumps(rust_jobs, indent=2))
        ran = subprocess.run([str(extractor_bin), str(spec_file)], capture_output=True, text=True, check=True)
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
        saved_bundles: dict[str, dict[str, Any]] = {}
        saved_requests: dict[str, dict[str, Any]] = {}

        mode_by_case = {
            "rates-indexed": "rates3",
            "rates-foreach": "rates3",
            "rates-capped": "rates3",
            "rates-indexed-superset-field": "rates4",
            "heldback-window-checksum": "heldback_checksum",
            "heldback-indexed-element": "heldback_element",
        }

        for case, rout in zip(POSITIVE_CASES, rust_outputs):
            cid = case["caseId"]
            orig_map = compiled_by_case[cid]
            lifted_bytes = bytes.fromhex(rout["liftedBytesHex"])
            lifted_sha = sha256_bytes(lifted_bytes)
            expected_lifted = dict(case["liftedMethod"])
            emitted_lifted = {
                "owner": rout["liftedOwner"],
                "name": rout["liftedName"],
                "descriptor": rout["liftedDescriptor"],
            }
            if emitted_lifted != expected_lifted:
                raise RuntimeError(f"producer emitted identity {emitted_lifted} != caller-owned {expected_lifted} on {cid}")

            bundle = {
                "schema": "lift-equivalence-artifact-bundle/v1",
                "caseId": cid,
                "javaSourceSha256": {rel: sha256_bytes(src.encode()) for rel, src in sorted(case["sources"].items())},
                "originalClasses": [
                    {
                        "internalName": name,
                        "byteLength": len(blob),
                        "sha256": sha256_bytes(blob),
                        "bytesHex": blob.hex(),
                    }
                    for name, blob in sorted(orig_map.items())
                ],
                "producerFootprintReads": rout["footprintReads"],
                "liftedClass": {
                    "internalName": rout["liftedOwner"],
                    "methodName": rout["liftedName"],
                    "methodDescriptor": rout["liftedDescriptor"],
                    "byteLength": len(lifted_bytes),
                    "sha256": lifted_sha,
                    "bytesHex": lifted_bytes.hex(),
                },
            }
            # Caller-owned request takes `liftedMethod` strictly from `case["liftedMethod"]`, never from `rout`.
            req = {
                "schema": "lift-equivalence-request/v1",
                "requestId": cid,
                "description": case["description"],
                "artifactBundle": f"../artifacts/{cid}.artifact.json",
                "targetMethod": dict(case["targetMethod"]),
                "liftedMethod": expected_lifted,
                "fieldOrder": [dict(f) for f in case["fieldOrder"]],
                "pins": {
                    "originalClassSha256ByInternalName": {
                        name: sha256_bytes(blob) for name, blob in sorted(orig_map.items())
                    },
                    "liftedClassSha256": lifted_sha,
                    "javaSourceSha256": bundle["javaSourceSha256"],
                    "producerRustFiles": producer_hashes,
                    "toolIdentities": tool_ids,
                },
            }
            saved_bundles[cid] = bundle
            saved_requests[cid] = req
            if write_outputs:
                (artifacts_dir / f"{cid}.artifact.json").write_text(json.dumps(bundle, indent=2) + "\n")
                (requests_dir / f"{cid}.json").write_text(json.dumps(req, indent=2) + "\n")

            val_report = validate_lift.validate_pair(
                original_class_bytes_list=[blob for _, blob in sorted(orig_map.items())],
                lifted_class_bytes=lifted_bytes,
                request=req,
                verify_pins=True,
            )
            if val_report["verdict"] != "accepted":
                raise RuntimeError(f"genuine lift {cid} rejected unexpectedly: {val_report}")

            jvm_corrob = run_jvm_corroboration(
                scratch,
                f"pos-{cid}",
                orig_map,
                rout["liftedOwner"],
                lifted_bytes,
                driver_classes,
                mode_by_case[cid],
            )
            if not jvm_corrob["jvmVerifyPassed"] or jvm_corrob["mismatches"] != 0:
                raise RuntimeError(f"JVM corroboration failed on genuine lift {cid}: {jvm_corrob}")

            positive_results.append(
                {
                    "caseId": cid,
                    "validator": val_report,
                    "jvmCorroboration": jvm_corrob,
                }
            )

        # -------------------------------------------------------------------
        # Harmless Encoding Control (refreshed disposable pins -> ACCEPTED + 0 JVM mismatches)
        # -------------------------------------------------------------------
        harmless_bytes = build_harmless_encoding_variant_of_rates_indexed()
        harmless_req = json.loads(json.dumps(saved_requests["rates-indexed"]))
        harmless_req["requestId"] = "H1-harmless-encoding-rates-indexed"
        harmless_req["pins"]["liftedClassSha256"] = sha256_bytes(harmless_bytes)
        harmless_val = validate_lift.validate_pair(
            original_class_bytes_list=[blob for _, blob in sorted(compiled_by_case["rates-indexed"].items())],
            lifted_class_bytes=harmless_bytes,
            request=harmless_req,
            verify_pins=True,
        )
        harmless_jvm = run_jvm_corroboration(
            scratch,
            "harmless-rates-indexed",
            compiled_by_case["rates-indexed"],
            "a/Rates$Footprint$fee",
            harmless_bytes,
            driver_classes,
            "rates3",
        )
        if harmless_val["verdict"] != "accepted" or harmless_jvm["mismatches"] != 0:
            raise RuntimeError(f"harmless encoding control failed: {harmless_val} / {harmless_jvm}")

        # -------------------------------------------------------------------
        # Semantic Mismatch Controls (refreshed disposable pins -> REJECTED + physical JVM mismatch!)
        # -------------------------------------------------------------------
        idx_lift = bytes.fromhex(saved_bundles["rates-indexed"]["liftedClass"]["bytesHex"])
        cap_lift = bytes.fromhex(saved_bundles["rates-capped"]["liftedClass"]["bytesHex"])
        sup_lift = bytes.fromhex(saved_bundles["rates-indexed-superset-field"]["liftedClass"]["bytesHex"])

        semantic_specs = [
            {
                "controlId": "M1-wrong-field-slot-base-to-floor",
                "baseCase": "rates-indexed-superset-field",
                "mutatedBytes": patch_method_code_bytes_in_lifted_class(sup_lift, b"\x16\x01", b"\x16\x03"),
                "jvmMode": "rates4",
                "expectedCategory": "wrong_field_slot_mapping",
            },
            {
                "controlId": "M2-wrong-local-slot-lines-to-i-reviewer-prediction",
                "baseCase": "rates-indexed",
                "mutatedBytes": patch_method_code_bytes_in_lifted_class(idx_lift, b"\x15\x00\x15\x06\xa4", b"\x15\x06\x15\x06\xa4"),
                "jvmMode": "rates3",
                "expectedCategory": "wrong_local_slot_mapping",
            },
            {
                "controlId": "M3-wrong-loop-bound-capped-8-to-9-reviewer-prediction",
                "baseCase": "rates-capped",
                "mutatedBytes": patch_method_code_bytes_in_lifted_class(cap_lift, b"\x10\x08", b"\x10\x09"),
                "jvmMode": "rates3",
                "expectedCategory": "operation_mismatch",
            },
            {
                "controlId": "M4-wrong-branch-condition-le-to-lt",
                "baseCase": "rates-indexed",
                "mutatedBytes": patch_method_code_bytes_in_lifted_class(idx_lift, b"\x15\x00\x15\x06\xa4", b"\x15\x00\x15\x06\xa1"),
                "jvmMode": "rates3",
                "expectedCategory": "wrong_branch_condition",
            },
            {
                "controlId": "M5-wrong-branch-destination-single-iteration",
                "baseCase": "rates-indexed",
                "mutatedBytes": retarget_goto_to_return_in_lifted_class(idx_lift),
                "jvmMode": "rates3",
                "expectedCategory": "wrong_branch_destination",
            },
            {
                "controlId": "M6-field-parameter-slot-mutated",
                "baseCase": "rates-indexed",
                "mutatedBytes": mutate_second_lstore4_to_field_slot1(idx_lift),
                "jvmMode": "rates3",
                "expectedCategory": "field_parameter_mutated",
            },
            {
                "controlId": "M7-cross-version-indexed-orig-vs-capped-lift",
                "baseCase": "rates-indexed",
                "mutatedBytes": cap_lift,
                "jvmMode": "rates3",
                "expectedCategory": "wrong_branch_destination",
            },
        ]

        semantic_controls = []
        for mspec in semantic_specs:
            bc = mspec["baseCase"]
            m_bytes = mspec["mutatedBytes"]
            m_req = json.loads(json.dumps(saved_requests[bc]))
            m_req["requestId"] = mspec["controlId"]
            # Refresh disposable metadata so rejection is purely semantic, never stale-hash!
            m_req["pins"]["liftedClassSha256"] = sha256_bytes(m_bytes)
            m_val = validate_lift.validate_pair(
                original_class_bytes_list=[blob for _, blob in sorted(compiled_by_case[bc].items())],
                lifted_class_bytes=m_bytes,
                request=m_req,
                verify_pins=True,
            )
            if m_val["verdict"] != "mismatch" or m_val.get("category") != mspec["expectedCategory"]:
                raise RuntimeError(f"semantic control {mspec['controlId']} gave unexpected verdict: {m_val}")

            m_jvm = run_jvm_corroboration(
                scratch,
                mspec["controlId"],
                compiled_by_case[bc],
                "a/Rates$Footprint$fee",
                m_bytes,
                driver_classes,
                mspec["jvmMode"],
            )
            if not m_jvm["jvmVerifyPassed"] or m_jvm["mismatches"] == 0:
                raise RuntimeError(f"semantic control {mspec['controlId']} was not corroborated on physical JVM: {m_jvm}")

            semantic_controls.append(
                {
                    "controlId": mspec["controlId"],
                    "validator": m_val,
                    "jvmCorroboration": m_jvm,
                }
            )

        # -------------------------------------------------------------------
        # Invalid ClassFile Controls (verdict == invalid_classfile, exitCode == 2)
        # -------------------------------------------------------------------
        mid_branch_class = build_single_method_class_bytes(
            class_name="a/Rates$Footprint$fee",
            method_name="fee",
            method_descriptor="(IJ[I)J",
            method_access=0x0009,
            max_stack=4,
            max_locals=4,
            # sipush 0 (3 bytes at pc 0..2), goto -2 (at pc 3 -> targets pc 1 mid-instruction!)
            code_bytes=b"\x11\x00\x00\xa7\xff\xfe",
        )
        invalid_specs = [
            ("I1-bad-magic", b"\xca\xfe\xba\xbf" + idx_lift[4:]),
            ("I2-mid-instruction-branch-target", mid_branch_class),
            ("I3-truncated-classfile", idx_lift[:-5]),
            ("I4-trailing-bytes", idx_lift + b"\x00\x00"),
        ]
        invalid_controls = []
        for iid, bad_bytes in invalid_specs:
            ireq = json.loads(json.dumps(saved_requests["rates-indexed"]))
            ireq["requestId"] = iid
            ival = validate_lift.validate_pair(
                original_class_bytes_list=[blob for _, blob in sorted(compiled_by_case["rates-indexed"].items())],
                lifted_class_bytes=bad_bytes,
                request=ireq,
                verify_pins=False,
            )
            if ival["verdict"] != "invalid_classfile" or ival["exitCode"] != 2:
                raise RuntimeError(f"invalid control {iid} gave unexpected verdict: {ival}")
            invalid_controls.append(ival)

        # -------------------------------------------------------------------
        # Unsupported Fragment Controls (verdict == unsupported_fragment, exitCode == 3)
        # -------------------------------------------------------------------
        unsupported_java_cases = [
            (
                "U1-exception-handler",
                {
                    "u/Bad.java": (
                        "package u; public class Bad { long base; int[] tiers; "
                        "long fee(int n) { try { return base + tiers[n]; } catch (RuntimeException e) { return base; } } }"
                    )
                },
                {"owner": "u/Bad", "name": "fee", "descriptor": "(I)J"},
            ),
            (
                "U2-field-mutation",
                {
                    "u/Bad.java": (
                        "package u; public class Bad { long base; long fee(int n) { base += n; return base; } }"
                    )
                },
                {"owner": "u/Bad", "name": "fee", "descriptor": "(I)J"},
            ),
            (
                "U3-external-or-virtual-call",
                {
                    "u/Bad.java": (
                        "package u; public class Bad { long base; long fee(int n) { return base + System.nanoTime(); } }"
                    )
                },
                {"owner": "u/Bad", "name": "fee", "descriptor": "(I)J"},
            ),
            (
                "U4-variable-division-may-throw",
                {
                    "u/Bad.java": (
                        "package u; public class Bad { long base; long fee(int n) { return base / (long) n; } }"
                    )
                },
                {"owner": "u/Bad", "name": "fee", "descriptor": "(I)J"},
            ),
            (
                "U5-ambiguous-array-reference-join",
                {
                    "u/Bad.java": (
                        "package u; public class Bad { int[] a; int[] b; "
                        "long fee(int n) { int[] t = n > 0 ? a : b; return t.length; } }"
                    )
                },
                {"owner": "u/Bad", "name": "fee", "descriptor": "(I)J"},
            ),
            (
                "U6-overridden-package-visible-helper",
                {
                    "u/Bad.java": "package u; public class Bad { long base; long fee(int n) { return base + n; } }",
                    "u/Sub.java": "package u; public class Sub extends Bad { long fee(int n) { return 0L; } }",
                },
                {"owner": "u/Bad", "name": "fee", "descriptor": "(I)J"},
            ),
        ]
        unsupported_controls = []
        for uid, usources, utarget in unsupported_java_cases:
            uclasses = compile_java_sources(scratch, uid, usources)
            ureq = {
                "requestId": uid,
                "targetMethod": utarget,
                "liftedMethod": {"owner": f"{utarget['owner']}$Footprint$fee", "name": "fee", "descriptor": "(IJ)J"},
                "fieldOrder": [{"declaredBy": utarget["owner"], "name": "base", "descriptor": "J"}],
            }
            uval = validate_lift.validate_pair(
                original_class_bytes_list=[blob for _, blob in sorted(uclasses.items())],
                lifted_class_bytes=idx_lift,
                request=ureq,
                verify_pins=False,
            )
            if uval["verdict"] != "unsupported_fragment" or uval["exitCode"] != 3:
                raise RuntimeError(f"unsupported control {uid} gave unexpected verdict: {uval}")
            unsupported_controls.append(uval)

        summary = {
            "schema": "lift-equivalence-study-results/v1",
            "question": "Q182",
            "handoff": "java/lift-equivalence",
            "edition": 1,
            "elapsedSeconds": round(time.perf_counter() - t0, 3),
            "toolIdentities": tool_ids,
            "producerRustFilesSha256": producer_hashes,
            "reviewerPreWorkerPrediction": {
                "notePath": "/home/filip/.cache/in-the-loop/lc-r-5-q182.YsqkDsm6/prediction.md",
                "noteSha256": "16cbe9f9280b66b745ae356dccb0eb36a0d6b6e64fd355b166daf2f4935bcc19",
                "ownLogSha256": "f75b53326ac46c67b3732d97a8550472f50294445bfb43a54fbcf5f52ea1b770",
                "corroboratedInControls": [
                    "M2-wrong-local-slot-lines-to-i-reviewer-prediction",
                    "M3-wrong-loop-bound-capped-8-to-9-reviewer-prediction",
                ],
            },
            "genuinePositivePairs": positive_results,
            "harmlessEncodingControl": {
                "validator": harmless_val,
                "jvmCorroboration": harmless_jvm,
            },
            "semanticMismatchControls": semantic_controls,
            "invalidClassfileControls": invalid_controls,
            "unsupportedFragmentControls": unsupported_controls,
            "reopeningTriggers": [
                "Any byte change to lib/src/reuse/footprint.rs, lib/src/reuse.rs, or lib/src/classfile/{mod,bytecode,writer}.rs",
                "Any change to the compiled .class bytes or Java sources of the target helper or reachable static callees",
                "Any change to caller-requested fieldOrder or JDK / javac / rustc major bytecode emission behavior",
            ],
        }
        if write_outputs:
            (results_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        return summary
    finally:
        if not keep_scratch:
            shutil.rmtree(scratch, ignore_errors=True)


def verify_saved_evidence(root_dir: Path = HERE) -> int:
    """Strictly verify saved requests, artifacts, and summary without Cargo, tying filenames, IDs, and digests."""
    req_dir = root_dir / "requests"
    art_dir = root_dir / "artifacts"
    summary_path = root_dir / "results" / "summary.json"
    saved_summary = json.loads(summary_path.read_text())

    cases_by_id = {c["caseId"]: c for c in POSITIVE_CASES}
    expected_ids = set(cases_by_id.keys())

    found_req_files = {p.name: p for p in sorted(req_dir.glob("*.json"))}
    expected_req_files = {f"{cid}.json" for cid in expected_ids}
    if set(found_req_files.keys()) != expected_req_files:
        raise ValueError(f"request filename set {sorted(found_req_files)} != expected {sorted(expected_req_files)}")

    found_art_files = {p.name: p for p in sorted(art_dir.glob("*.artifact.json"))}
    expected_art_files = {f"{cid}.artifact.json" for cid in expected_ids}
    if set(found_art_files.keys()) != expected_art_files:
        raise ValueError(f"artifact filename set {sorted(found_art_files)} != expected {sorted(expected_art_files)}")

    summary_rows = saved_summary.get("genuinePositivePairs", [])
    summary_by_id = {row["caseId"]: row for row in summary_rows}
    if len(summary_rows) != len(summary_by_id) or set(summary_by_id.keys()) != expected_ids:
        raise ValueError(f"summary genuinePositivePairs IDs {sorted(summary_by_id)} != expected {sorted(expected_ids)}")

    seen_lifted_shas: set[str] = set()
    for cid in sorted(expected_ids):
        case = cases_by_id[cid]
        req_file = found_req_files[f"{cid}.json"]
        art_file = found_art_files[f"{cid}.artifact.json"]
        req = json.loads(req_file.read_text())
        bundle = json.loads(art_file.read_text())

        if req.get("requestId") != cid:
            raise ValueError(f"{req_file.name}: requestId {req.get('requestId')!r} != filename stem {cid!r}")
        expected_bundle_rel = f"../artifacts/{cid}.artifact.json"
        if req.get("artifactBundle") != expected_bundle_rel:
            raise ValueError(f"{req_file.name}: artifactBundle {req.get('artifactBundle')!r} != {expected_bundle_rel!r}")
        if bundle.get("caseId") != cid:
            raise ValueError(f"{art_file.name}: bundle caseId {bundle.get('caseId')!r} != {cid!r}")
        if req.get("targetMethod") != case["targetMethod"]:
            raise ValueError(f"{req_file.name}: targetMethod {req.get('targetMethod')} != expected {case['targetMethod']}")
        if req.get("liftedMethod") != case["liftedMethod"]:
            raise ValueError(f"{req_file.name}: liftedMethod {req.get('liftedMethod')} != expected {case['liftedMethod']}")
        if req.get("fieldOrder") != case["fieldOrder"]:
            raise ValueError(f"{req_file.name}: fieldOrder {req.get('fieldOrder')} != expected {case['fieldOrder']}")

        orig_blobs, lifted_raw = validate_lift.load_artifacts_from_request(req_file, req)
        res = validate_lift.validate_pair(
            original_class_bytes_list=orig_blobs,
            lifted_class_bytes=lifted_raw,
            request=req,
            verify_pins=True,
        )
        if res["verdict"] != "accepted" or not res["artifacts"].get("classBytePinsVerified"):
            raise ValueError(f"SAVED VERIFY FAILED on {req_file.name}: {res}")

        sum_art = summary_by_id[cid]["validator"]["artifacts"]
        if res["artifacts"]["originalClassesSha256"] != sum_art["originalClassesSha256"]:
            raise ValueError(f"{cid}: originalClassesSha256 mismatch against results/summary.json")
        if res["artifacts"]["liftedClassSha256"] != sum_art["liftedClassSha256"]:
            raise ValueError(f"{cid}: liftedClassSha256 mismatch against results/summary.json")
        seen_lifted_shas.add(res["artifacts"]["liftedClassSha256"])

    if len(seen_lifted_shas) != len(expected_ids):
        raise ValueError("duplicate liftedClassSha256 across distinct genuine positive cases")
    return len(expected_ids)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verify-saved", action="store_true", help="Replay validate_lift.py offline on committed requests without Cargo")
    parser.add_argument("--no-write", action="store_true", help="Run full extraction and JVM corroboration in scratch without writing outputs")
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Write regenerated artifacts/requests/results to DIR (use scratch to preserve committed checkout evidence)",
    )
    parser.add_argument(
        "--write-checkout",
        action="store_true",
        help="Explicitly overwrite artifacts/, requests/, and results/summary.json in the checkout directory",
    )
    parser.add_argument("--keep-scratch", action="store_true", help="Keep disposable build scratch directory")
    args = parser.parse_args(argv)

    if args.verify_saved:
        try:
            checked = verify_saved_evidence(HERE)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(f"verified {checked} genuine producer lift pairs offline against saved requests, filenames, and pins")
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
        # Preserve initial checkout evidence by default when invoked without --write-checkout / --output-dir.
        write_outputs = False
        out_dir = None

    summary = extract_and_validate_all(
        write_outputs=write_outputs,
        output_dir=out_dir,
        keep_scratch=args.keep_scratch,
    )
    dest_note = f" (written to {out_dir})" if write_outputs and out_dir is not None else " (scratch only; checkout untouched)"
    print(
        f"extracted & verified {len(summary['genuinePositivePairs'])} genuine pairs, "
        f"1 harmless-encoding control, {len(summary['semanticMismatchControls'])} JVM-corroborated semantic mutants, "
        f"{len(summary['invalidClassfileControls'])} invalid-classfile controls, and "
        f"{len(summary['unsupportedFragmentControls'])} unsupported-fragment controls in {summary['elapsedSeconds']}s{dest_note}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
