#!/usr/bin/env python3
"""Setup of pr-resilience4j-2510-508c5babb80c, task micrometer-configurations: one step a pin.

    python3 verification/setups/pr-resilience4j-2510-508c5babb80c/configurations.py SIDE

Checks the pin out from the bare mirror (the template's way, jobs/case_task.py), runs the pin's own Gradle (the
wrapper's distribution, pinned in the view) on the case's JDK behind the readiness door, and writes
`configurations-SIDE.json` into `$ITL_READINESS_OUT`: for `:resilience4j-micrometer`, the ordered entries of its
unmodified `testRuntimeClasspath` and `runtimeClasspath`, and, resolved apart from them in a configuration of its
own, the closure of `io.micrometer:micrometer-registry-prometheus:1.16.0`, each entry by kind, id, file name,
bytes and SHA-256 (a module's also by its path in Maven's layout). A configuration that does not resolve fails the
step. It looks no class up: which entry provides which class is the domain work's.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import case_task  # noqa: E402

SPEC = HERE / "cases/pr-2510.json"
PROJECT = ":resilience4j-micrometer"
EXPORTER = "io.micrometer:micrometer-registry-prometheus:1.16.0"
SCOPES = ("testRuntimeClasspath", "runtimeClasspath", "exporterClosure")


def entry(kind: str, ident: str, file: Path) -> dict:
    data = file.read_bytes()
    row = {"kind": kind, "id": ident, "file": file.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if kind == "module":
        group, artifact, version = ident.split(":")
        row["m2"] = f"{group.replace('.', '/')}/{artifact}/{version}/{file.name}"
    return row


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in ("fix", "parent"):
        print(__doc__, file=sys.stderr)
        return 2
    side = argv[0]
    spec = json.loads(SPEC.read_text())
    revision = spec["revisions"][side]
    out = Path(os.environ["ITL_READINESS_OUT"]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    viewed = os.environ.get(spec.get("viewEnv") or "ITL_READINESS_VIEW") or os.environ.get("ITL_READINESS_VIEW")
    view = Path(viewed) if viewed else None
    lasting = os.environ.get("ITL_READINESS_SCRATCH")
    work = Path(tempfile.mkdtemp(prefix=f".configurations-{side}-", dir=lasting or out))
    scratch = Path(lasting) if lasting else work
    try:
        tree = work / "tree"
        case_task.checkout(os.path.expanduser(spec["mirror"]), revision, tree)
        java_home = case_task.jdk_home(next(j for j in spec["jdks"] if j["id"] == spec["jdk"]), view, scratch)
        props = (tree / "gradle/wrapper/gradle-wrapper.properties").read_text()
        version = props.split("distributionUrl=", 1)[1].split("gradle-", 1)[1].split("-bin.zip", 1)[0]
        packed = view / f"downloads/gradle-{version}-bin.zip" if view else None
        if packed is None or not packed.is_file():
            print(f"Gradle {version} is not pinned at downloads/gradle-{version}-bin.zip in the view ({view})")
            return 2
        dist = scratch / f"gradle-dist-{version}"
        if not (dist / f"gradle-{version}/bin/gradle").is_file():
            unpacking = work / f"gradle-dist-{version}"
            with zipfile.ZipFile(packed) as z:
                z.extractall(unpacking)
            for f in (unpacking / f"gradle-{version}/bin").iterdir():
                f.chmod(0o755)
            if unpacking != dist:
                shutil.rmtree(dist, ignore_errors=True)
                os.replace(unpacking, dist)
        listed = work / "configurations"
        env = {**os.environ, "JAVA_HOME": str(java_home), "PATH": f"{java_home}/bin:{os.environ.get('PATH', '')}",
               "GRADLE_USER_HOME": str(scratch / f"gradle-home-configurations-{side}"),
               "ITL_CONFIG_TREE": str(tree), "ITL_CONFIG_PROJECT": PROJECT, "ITL_CONFIG_EXPORTER": EXPORTER, "ITL_CONFIG_OUT": str(listed)}
        Path(env["GRADLE_USER_HOME"]).mkdir(parents=True, exist_ok=True)
        door = os.environ.get("ITL_READINESS_DOOR")
        inits = [os.environ["ITL_READINESS_GRADLE_INIT"]] if os.environ.get("ITL_READINESS_GRADLE_INIT") else []
        inits.append(str(HERE / "configurations.gradle"))
        cmd = [str(dist / f"gradle-{version}/bin/gradle"), *([] if door else ["--offline"]), *(a for i in inits for a in ("-I", i)),
               "--no-daemon", "--console=plain", "--max-workers=4", "--no-build-cache", "-Dorg.gradle.caching=false", "--no-configuration-cache",
               "--no-scan", "-Porg.gradle.java.installations.auto-detect=false", "-Porg.gradle.java.installations.auto-download=false",
               f"-Porg.gradle.java.installations.paths={java_home}", f"-Dmaven.repo.local={work / 'mavenlocal-empty'}",
               f"{PROJECT}:itlConfigurations"]
        print(f"side={side} revision={revision} gradle={version} jdk={case_task.release_of(java_home)['version']} door={door or 'none'}")
        print("build: " + " ".join(cmd))
        sys.stdout.flush()
        code = subprocess.run(cmd, cwd=tree, env=env).returncode
        print(f"build-exit={code}")
        if code:
            return code
        scopes = {}
        for scope in SCOPES:
            lines = (listed / f"{scope}.tsv").read_text().splitlines()
            scopes[scope] = {"resolved": True,
                             "entries": [dict(entry(*line.split("\t")[:2], Path(line.split("\t")[2])), index=n) for n, line in enumerate(lines)]}
        document = {"schema": "pr-2510-configurations/v1", "case": spec["case"], "side": side, "revision": revision, "project": PROJECT,
                    "gradle": version, "jdk": case_task.release_of(java_home)["version"],
                    "configurations": {k: scopes[k] for k in ("testRuntimeClasspath", "runtimeClasspath")},
                    "exporterClosure": {"requested": EXPORTER, "how": "a detached configuration of the module (java-runtime, library, jar, external), "
                                        "apart from the module's own configurations", **scopes["exporterClosure"]},
                    "recipe": {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (HERE / "configurations.py", HERE / "configurations.gradle")}}
        (out / f"configurations-{side}.json").write_text(json.dumps(document, indent=2) + "\n")
        for scope in SCOPES:
            print(f"{scope}: {len(scopes[scope]['entries'])} entries")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
