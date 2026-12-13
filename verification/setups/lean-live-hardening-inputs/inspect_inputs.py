"""Offline readiness verifier for Brief 11 H3 (Lucene 8.11.0/9.0.0) and H4 (Codec 1.13/1.14/1.15) Lean inputs."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib/python"))
import lean_application as app
import lean_kernel as kernel


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def verify_toolchain() -> dict:
    lean, tool = kernel.resolve()
    lock = kernel.load(ROOT / "verification/setups/formal-verification-opportunities/input-lock.json")
    jdk = app.resolve_jdk(
        lock,
        "tool:jdk-21.0.13-9",
        "a5fd7c311fbd96adcbd43757dbb94461e14df353b6ae9f5c029c45805a39782c",
    )
    if not (jdk / "bin/javap").is_file():
        raise ValueError("locked JDK 21 lacks bin/javap")
    return {
        "lean": {"id": tool["id"], "version": tool["version"], "executableSha256": tool["executableSha256"], "treeSha256": tool["tree"]["sha256"]},
        "jdk": {"id": "tool:jdk-21.0.13-9", "modulesSha256": "a5fd7c311fbd96adcbd43757dbb94461e14df353b6ae9f5c029c45805a39782c"},
    }


def verify_lucene() -> dict:
    seq = json.loads((ROOT / "verification/beyond-jbmc/assurance/wire-sequence/receipt.json").read_bytes())
    observed = {}
    for release in ("8.11.0", "9.0.0"):
        artifact = f"lucene-core-{release}.jar"
        entry, = [r for r in seq["originalClasses"] if r["artifact"] == artifact]
        jar = app.resolve_jar(f"~/.cache/in-the-loop/beyond-jbmc/releases/lucene-core-{release}/lib/{artifact}", entry["sha256"])
        members = {}
        with zipfile.ZipFile(jar) as z:
            for cls, expected in sorted(entry["members"].items()):
                got = sha(z.read(cls + ".class"))
                if got != expected:
                    raise ValueError(f"{release}: {cls} digest mismatch: {got} != {expected}")
                members[cls] = got
        observed[release] = {"artifact": artifact, "jarSha256": entry["sha256"], "members": members}
    return {"schema": "lean-live-hardening-readiness-check/v1", "case": "lucene-wire-inputs", "toolchain": verify_toolchain(), "releases": observed}


def verify_codec() -> dict:
    seq = json.loads((ROOT / "verification/beyond-jbmc/assurance/seed-sequence/receipt.json").read_bytes())
    observed = {}
    for release in ("1.13", "1.14", "1.15"):
        artifact = f"commons-codec-{release}.jar"
        entry, = [r for r in seq["originalClasses"] if r["artifact"] == artifact]
        jar = app.resolve_jar(f"~/.cache/in-the-loop/beyond-jbmc/releases/commons-codec-{release}/lib/{artifact}", entry["sha256"])
        members = {}
        with zipfile.ZipFile(jar) as z:
            for cls, expected in sorted(entry["members"].items()):
                got = sha(z.read(cls + ".class"))
                if got != expected:
                    raise ValueError(f"{release}: {cls} digest mismatch: {got} != {expected}")
                members[cls] = got
        observed[release] = {"artifact": artifact, "jarSha256": entry["sha256"], "members": members}
    return {"schema": "lean-live-hardening-readiness-check/v1", "case": "codec-seed-inputs", "toolchain": verify_toolchain(), "releases": observed}


def main() -> None:
    mode = sys.argv[1]
    out_dir = Path(os.environ["ITL_READINESS_OUT"])
    out_dir.mkdir(parents=True, exist_ok=True)
    if mode == "lucene":
        (out_dir / "lucene-wire.json").write_text(json.dumps(verify_lucene(), indent=2) + "\n")
    elif mode == "codec":
        (out_dir / "codec-seed.json").write_text(json.dumps(verify_codec(), indent=2) + "\n")
    else:
        raise SystemExit(f"unknown mode: {mode}")


if __name__ == "__main__":
    main()
