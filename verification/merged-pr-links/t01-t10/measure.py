"""Compile an ordinary caller and retain the fields emitted in each clean JVM."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from replay import HERE, read, sha


def class_identity(name, entries):
    member = name.replace(".", "/") + ".class"
    for path in entries:
        if path.is_dir() and (path / member).is_file():
            return sha(path / member), path
        if path.is_file() and zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                try:
                    return hashlib.sha256(archive.read(member)).hexdigest(), path
                except KeyError:
                    pass
    raise ValueError("class missing from the ordered runtime: " + name)


def fields(output, entries, tree):
    values, bindings = {}, {}
    for line in output.splitlines():
        if line.startswith("T-FIELD\t"):
            _, name, value = line.split("\t")
            if name in values:
                raise ValueError("duplicate observation " + name)
            values[name] = base64.b64decode(value, validate=True).decode()
        if line.startswith("T-CLASS\t"):
            _, name, digest = line.split("\t")
            actual, selected = class_identity(name, entries)
            if actual != digest or not selected.is_relative_to(tree):
                raise ValueError("loaded class differs from pinned project output: " + name)
            bindings[name] = {"sha256": digest, "provider": str(selected.relative_to(tree))}
    return values, bindings


def measure(case, side, revision, classpath, out, tree, gradle):
    spec = read(HERE / "claims.json")[case]
    entries = [Path(p) for p in classpath.read_text().splitlines()]
    cp = os.pathsep.join(map(str, entries))
    java = Path(os.environ["JAVA_HOME"]) / "bin"
    # T10's API changes descriptors. Compile its normal source on each side. Its old client remains byte-identical.
    classes = out / ("caller-" + side if case == "T10" else "caller")
    source = HERE / "callers" / case
    legacy = out / "parent-client"
    legacy.mkdir(exist_ok=True)
    if side == "parent" and (source / "old").exists():
        subprocess.run([java / "javac", "-proc:none", "-cp", cp, "-d", legacy,
                        *sorted((source / "old").glob("*.java"))], check=True)
    if side == "parent" or case == "T10":
        classes.mkdir(exist_ok=True)
        subprocess.run([java / "javac", "-proc:none", "-cp", cp, "-d", classes, HERE / "Evidence.java",
                        *sorted(source.glob("*.java"))], check=True)
    if not (classes / "campaign/PublicCaller.class").is_file():
        raise ValueError("original parent caller unavailable")
    trials, bindings = {}, {}
    runtime = [{"jar": p.name, "sha256": sha(p)} if p.is_file()
               else {"directory": str(p.relative_to(tree)) if p.is_relative_to(tree) else p.name} for p in entries]
    record = {"revision": revision, "jdk": subprocess.check_output([java / "java", "-version"],
              stderr=subprocess.STDOUT, text=True).splitlines()[0], "gradle": gradle,
              "callerClasses": {str(f.relative_to(classes)): sha(f) for f in sorted(classes.rglob("*.class"))},
              "oldClasses": {str(f.relative_to(legacy)): sha(f) for f in sorted(legacy.rglob("*.class"))},
              "classpath": runtime, "bindings": bindings, "trials": trials}
    for i, claim in enumerate(spec["claims"], 1):
        scratch = out / f"{side}-{i}"
        scratch.mkdir()
        extra = [Path(os.environ["ITL_READINESS_M2"]) / path for path in claim.get("extraRuntime", [])]
        extras = [{"jar": p.name, "sha256": sha(p)} for p in extra]
        trial_cp = os.pathsep.join([str(classes), str(legacy), cp, *map(str, extra)])
        run = subprocess.run([java / "java", "-Xmx600m", "-XX:+EnableDynamicAgentLoading" if case != "T08"
                              else "-Djava.awt.headless=true", "--add-opens=java.base/java.lang=ALL-UNNAMED",
                              "-Djava.io.tmpdir=" + str(scratch), "-cp", trial_cp,
                              "campaign.Evidence", str(i), spec["binding"], *spec.get("additionalClasses", [])], text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=scratch, timeout=100)
        if run.returncode:
            print(run.stdout[-4500:], flush=True)
            trials[claim["id"]] = {"open": "Caller exited " + str(run.returncode),
                                   "diagnostic": run.stdout.splitlines()[-18:]}
            continue
        values, loaded = fields(run.stdout, entries, tree)
        expected = claim.get("expected", claim.get("supporting"))[side]
        if spec["binding"] not in loaded or not expected.keys() <= values.keys():
            raise ValueError("missing registered fields or product class for " + claim["id"])
        bindings.update(loaded)
        trials[claim["id"]] = {"fields": values}
        if extra:
            trials[claim["id"]]["additionalClasspath"] = extras
        if "limit" in claim:
            trials[claim["id"]]["open"] = claim["limit"]
    (out / (side + ".json")).write_text(json.dumps(record, indent=2) + "\n")
    print(case, side, sum("fields" in r for r in trials.values()), "histories recorded", flush=True)
    return all("fields" in trials[c["id"]] for c in spec["claims"])


if __name__ == "__main__":
    case, side, revision, classpath, out, tree, gradle = sys.argv[1:]
    sys.exit(0 if measure(case, side, revision, Path(classpath), Path(out), Path(tree), gradle) else 1)
