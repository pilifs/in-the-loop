"""Fresh bounded original-JVM history replay for H5 (lz4-java 1.7.1 and 1.8.0) on readiness f6a03a02680d."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib/python"))
import lean_application as app

READINESS_KEY = "f6a03a02680dffaf8d34e35a51987064c4059b7a2c5adb27197ef6bb8ae159ab"
LOCK_PATH = ROOT / "verification/setups/formal-verification-opportunities/input-lock.json"
JDK_MODULES_SHA = "a5fd7c311fbd96adcbd43757dbb94461e14df353b6ae9f5c029c45805a39782c"

RELEASES = {
    "1.7.1": {
        "revision": "45639f68a3c46df4ddb17ec28ce05738272e3349",
        "jarRel": "m2/org/lz4/lz4-java/1.7.1/lz4-java-1.7.1.jar",
        "jarSha256": "f1167a45d4b8002053670ef6991ca66d1bab9dcc03e4ef00183674d2f3fb9cac",
        "historicalFullReceipt": "verification/experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-jvm-history-1-7-1-bde88edb/result.json",
        "coldNativeBoundary": "java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:164",
    },
    "1.8.0": {
        "revision": "78eae489e8163e4df56735a79dd8ef9c4f4ec056",
        "jarRel": "m2/org/lz4/lz4-java/1.8.0/lz4-java-1.8.0.jar",
        "jarSha256": "d74a3334fb35195009b338a951f918203d6bbca3d1d359033dc33edd1cadc9ef",
        "historicalFullReceipt": "verification/experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-jvm-history-1-8-0-58268cc5/result.json",
        "coldNativeBoundary": "java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:166",
    },
}

SLICES = [
    {"label": "seed-0-prefix", "seed": 0, "low": 0, "high": 1024},
    {"label": "seed-neg1-prefix", "seed": -1, "low": 131072, "high": 132096},
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def locate_bundle_jar(jar_rel: str, expected_sha: str) -> Path:
    receipt = json.loads((ROOT / "verification/readiness/receipts" / f"{READINESS_KEY}.json").read_bytes())
    if receipt["state"] != "ready" or receipt["key"] != READINESS_KEY:
        raise ValueError(f"readiness {READINESS_KEY} is not ready")
    candidates = []
    if view := os.environ.get("FVO_VIEW"):
        candidates.append(Path(view) / jar_rel)
    candidates.append(Path(receipt["bundle"]["path"]) / jar_rel)
    for cand in candidates:
        if cand.is_file() and sha(cand) == expected_sha:
            return cand
    raise FileNotFoundError(f"unable to locate {jar_rel} at SHA-256 {expected_sha}")


def historical_grid(version: str) -> dict:
    meta = RELEASES[version]
    receipt = ROOT / meta["historicalFullReceipt"]
    ref = {"job": receipt.parent.name, "receiptSha256": sha(receipt),
           "archiveSha256": sha(receipt.with_name("evidence.tar.gz"))}
    attempt, _ = app.archive(ROOT, ref)
    binding, obs = attempt["binding"], attempt["observation"]
    originals = [entry["sha256"] for entry in binding["classpath"] if entry["role"] == "original"]
    if (attempt["side"] != version or binding["revision"] != meta["revision"] or originals != [meta["jarSha256"]]
            or obs["histories"] != 262144 or obs["failures"] != 0):
        raise ValueError(f"{version}: historical JVM grid or original release differs")
    return {"histories": obs["histories"], "receipt": meta["historicalFullReceipt"],
            "receiptSha256": ref["receiptSha256"], "coldNativeBoundary": meta["coldNativeBoundary"]}


def replay_release(version: str, out_path: Path) -> dict:
    meta = RELEASES[version]
    historical = historical_grid(version)
    jar = locate_bundle_jar(meta["jarRel"], meta["jarSha256"])
    lock = json.loads(LOCK_PATH.read_bytes())
    jdk = app.resolve_jdk(lock, "tool:jdk-21.0.13-9", JDK_MODULES_SHA)
    ex = ROOT / "examples/649-lz4-streaming-xxh32"
    sources = [
        ex / "adapter/streams/Scalar32.java",
        ex / "adapter/streams/Partitions.java",
        ex / "driver/streams/HistoryCases.java",
    ]
    source_digests = {str(p.relative_to(ROOT)): sha(p) for p in sources}

    with tempfile.TemporaryDirectory(prefix=f"h5-jvm-{version}-") as tmp:
        classes = Path(tmp) / "classes"
        classes.mkdir()
        env = {"PATH": f"{jdk / 'bin'}:/usr/bin:/bin", "JAVA_HOME": str(jdk), "HOME": tmp}
        subprocess.run(
            [str(jdk / "bin/javac"), "-cp", str(jar), "-d", str(classes), *(str(s) for s in sources)],
            check=True,
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
        cp = f"{classes}:{jar}"
        runs = []
        total_histories = 0
        total_failures = 0
        selection = None
        for sl in SLICES:
            proc = subprocess.run(
                [str(jdk / "bin/java"), "-XX:-UsePerfData", "-cp", cp, "streams.HistoryCases", str(sl["low"]), str(sl["high"])],
                check=True,
                capture_output=True,
                text=True,
                env=env,
                timeout=120,
            )
            lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
            sel_line = next(ln for ln in lines if ln.startswith("selection "))
            hist_line = next(ln for ln in lines if ln.startswith("histories "))
            parts = hist_line.split()
            if parts != ["histories", str(sl["high"] - sl["low"]), "failures", "0"]:
                raise ValueError(f"{version} slice {sl['label']} unexpected result: {hist_line}")
            count, fails = int(parts[1]), int(parts[3])
            selection = sel_line.split()[1]
            if selection != "net.jpountz.xxhash.StreamingXXHash32JavaSafe":
                raise ValueError(f"{version}: unexpected receiver selection {selection}")
            total_histories += count
            total_failures += fails
            runs.append({**sl, "histories": count, "failures": fails, "selection": selection, "emptyControl": "0x02cc5d05"})

    result = {
        "schema": "h5-xxh32-jvm-readback/v1",
        "kind": "fresh-original-jvm-readback",
        "scopeNote": (
            "Fresh bounded original-JVM readback (2,048 histories across seeds 0 and -1) on the pinned release JAR. "
            "Does not replace the retained exhaustive 262,144-history historical receipt and preserves the cold native "
            "ClassLoader.loadClass boundary unchanged."
        ),
        "job": os.environ.get("VERIFY_JOB_ID"),
        "attempt": os.environ.get("VERIFY_ATTEMPT_ID"),
        "sourceCommit": os.environ.get("VERIFY_SOURCE_COMMIT"),
        "readiness": READINESS_KEY,
        "release": version,
        "revision": meta["revision"],
        "jarSha256": meta["jarSha256"],
        "jdkModulesSha256": JDK_MODULES_SHA,
        "receiver": selection,
        "emptyVectorControl": "0x02cc5d05",
        "slices": runs,
        "totalHistories": total_histories,
        "totalFailures": total_failures,
        "sources": source_digests,
        "retainedHistoricalFullGrid": historical,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return result


def main() -> None:
    version = sys.argv[1]
    out_path = Path(sys.argv[2])
    res = replay_release(version, out_path)
    print(json.dumps({"release": res["release"], "receiver": res["receiver"], "totalHistories": res["totalHistories"], "totalFailures": res["totalFailures"]}))


if __name__ == "__main__":
    main()
