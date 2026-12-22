"""Priority 6 five-archive evaluation: transfer frozen checksum_view unchanged across 1.7.1, 1.8.0, base, mask, head."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "lib/python"))
sys.path.insert(0, str(ROOT / "verification/experiments/proof-follow-ups"))

import checksum_view  # noqa: E402
import inputs  # noqa: E402
import lean_application  # noqa: E402

MATRIX_PATH = (
    ROOT
    / "verification/projects/lz4/lz4-java/181"
    / "a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904"
    / "compatibility/matrix.json"
)
REG_PATH = HERE / "five-archives-registration.json"
SEALED_REG_PATH = ROOT / "verification/experiments/proof-follow-ups/registration.json"
RECIPE_PATH = ROOT / "lib/benchmark/stripe-stream/xxh32-checksum-view.lean-recipe.json"

ARCHIVES = [
    ("lz4-1.7.1", "mask28", 14),
    ("lz4-1.8.0", "mask28", 14),
    ("lz4-base", "mask28", 14),
    ("lz4-mask", "mask32", 0),
    ("lz4-head", "mask32", 0),
]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    try:
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    except OSError:
        pass
    t0 = time.monotonic()
    reg = json.loads(REG_PATH.read_bytes())
    matrix = json.loads(MATRIX_PATH.read_bytes())
    jdk_lock = json.loads((ROOT / "verification/setups/pr-lz4-java-181-39dcb2b5bb15/input-lock.json").read_bytes())
    jdk_home = lean_application.resolve_jdk(jdk_lock, "tool:jdk-21.0.13-9", reg["modules"])

    joined = checksum_view.join_compatibility_matrix(matrix, reg)
    if (
        joined["matchedArchives"] != 5
        or joined["totalSafeSnapshots"] != 140
        or joined["totalScalarMatches"] != 140
        or joined["totalHighNibbleLosses"] != 42
    ):
        raise ValueError(f"unexpected compatibility matrix join totals: {joined}")

    cache = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
    archive_results = {}
    controls_by_archive = {}
    with tempfile.TemporaryDirectory(prefix="view-transfer-", dir=cache) as tmp:
        work = Path(tmp)
        scalar_src = ROOT / "examples/649-lz4-streaming-xxh32/adapter/streams/Scalar32.java"
        first_jar = lean_application.resolve_jar(
            reg["files"]["lz4-1.7.1"]["path"], reg["files"]["lz4-1.7.1"]["sha256"]
        )
        caller_dir = work / "scalar"
        compiled = inputs.compile_at(jdk_home, caller_dir, [first_jar], scalar_src)

        for key, expected_mask, expected_losses in ARCHIVES:
            entry = reg["files"][key]
            jar = lean_application.resolve_jar(entry["path"], entry["sha256"])
            u0 = resource.getrusage(resource.RUSAGE_SELF)
            w0 = time.monotonic()
            res = checksum_view.check_archive(
                jar, jdk_home, expected_mask=expected_mask, longest=33, caller_dir=caller_dir
            )
            wall = round(time.monotonic() - w0, 4)
            u1 = resource.getrusage(resource.RUSAGE_SELF)
            cpu = round((u1.ru_utime - u0.ru_utime) + (u1.ru_stime - u0.ru_stime), 4)

            m_row = joined["archives"][key]
            if m_row["highNibbleLosses"] != expected_losses or m_row["scalarMatches"] != 28:
                raise ValueError(f"matrix mismatch for {key}: {m_row}")
            expected_b00 = "0f65b03e" if expected_mask == "mask28" else "cf65b03e"
            if (
                res["vectors"]["byte00"]["stream"] != "cf65b03e"
                or res["vectors"]["byte00"]["view"] != expected_b00
                or res["vectors"]["byte07"]["stream"] != "002e0d32"
                or res["vectors"]["byte07"]["view"] != "002e0d32"
            ):
                raise ValueError(f"vector mismatch on {key}: {res['vectors']}")

            res["cost"] = {"wallSeconds": wall, "cpuSeconds": cpu}
            archive_results[key] = res

        # Run all four negative bytecode controls on both a 28-bit release (lz4-1.8.0) and the 32-bit PR head (lz4-head).
        for ctrl_key in ("lz4-1.8.0", "lz4-head"):
            entry = reg["files"][ctrl_key]
            jar = lean_application.resolve_jar(entry["path"], entry["sha256"])
            controls_by_archive[ctrl_key] = checksum_view.run_negative_controls(jar, jdk_home)

    usage = [resource.getrusage(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    out_doc = {
        "schema": "xxh32-checksum-view-transfer/v1",
        "job": os.environ["VERIFY_JOB_ID"],
        "readiness": os.environ["ITL_READINESS_KEY"],
        "pinnedCpus": len(os.sched_getaffinity(0)),
        "frozenArtifacts": {
            "checksumViewPySha256": digest(ROOT / "lib/python/checksum_view.py"),
            "leanApplicationPySha256": digest(ROOT / "lib/python/lean_application.py"),
            "checksumViewLeanSha256": digest(ROOT / "lib/benchmark/stripe-stream/ChecksumView.lean"),
            "leanRecipeSha256": digest(RECIPE_PATH),
        },
        "inputs": {
            "registrationSha256": digest(REG_PATH),
            "sealedRegistrationSha256": digest(SEALED_REG_PATH),
            "matrixSha256": digest(MATRIX_PATH),
            "jdkModulesSha256": reg["modules"],
            "compiledScalar": compiled,
        },
        "finiteEvidence": joined,
        "bytecodeEvidence": {
            "archives": archive_results,
            "negativeControls": controls_by_archive,
        },
        "outOfScope": [
            "default LZ4 block-format compatibility",
            "XXHashFactory fastestInstance / fastestJavaInstance provider selection",
            "JNI and Unsafe XXH32 implementations",
        ],
        "cost": {
            "elapsedSeconds": round(time.monotonic() - t0, 4),
            "cpuSeconds": round(sum(u.ru_utime + u.ru_stime for u in usage), 4),
            "peakRssBytes": max(u.ru_maxrss for u in usage) * 1024,
        },
    }
    (HERE / "checksum-view-five-archives.json").write_text(json.dumps(out_doc, indent=2) + "\n")


if __name__ == "__main__":
    main()
