"""Run a case's registered observer on the already-built, digest-checked setup artifacts."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[3]
JDK = Path("/home/filip/.sdkman/candidates/java/21.0.13.0+9-tem")
DELTA = "org.apache.spark.sql.delta.sources.DeltaDataSource"
CSV = "org.apache.spark.sql.execution.datasources.v2.csv.CSVDataSourceV2"
HUDI = "org.apache.hudi.BaseDefaultSource"
SERVICE = "META-INF/services/org.apache.spark.sql.sources.DataSourceRegister"


def digest(path):
    with path.open("rb") as contents:
        return hashlib.file_digest(contents, "sha256").hexdigest()


def archives(spec, side):
    store = Path(os.environ.get("ITL_READINESS_STORE", "/home/filip/.cache/in-the-loop/readiness"))
    key = spec["readinessKey"]
    files = []
    for entry in spec["sides"][side]:
        if entry["kind"] in ("own", "sibling"):
            candidates = sorted((store / "work").glob(key[:16] + "-*/out-*/artifacts/" + entry["file"]))
        else:
            candidates = [store / "bundles" / key / entry["bundle"]]
        original = next((p for p in candidates if p.is_file() and digest(p) == entry["sha256"]), None)
        if not original:
            raise ValueError("recover the setup archive " + entry["file"] + " at " + entry["sha256"])
        files.append(original)
    return files


def java(work, cp, source, args, options=()):
    classes = work / "classes"
    classes.mkdir()
    path = os.pathsep.join(map(str, cp))
    subprocess.run([JDK / "bin/javac", "-proc:none", "-cp", path or str(classes), "-d", classes, source], check=True)
    cmd = [JDK / "bin/java", "-Xmx384m", *options, "-cp", str(classes) + os.pathsep + path, source.stem, *args]
    raw = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120)
    return {"callerClassSha256":digest(classes / (source.stem + ".class")),
            "rows":[line.split("\t") for line in raw.stdout.splitlines() if "\t" in line],
            "jvmOptions":list(options)}


def observe(case, folder, work, spec, side, cp):
    if case == "xtable-906":
        jar, = cp
        with zipfile.ZipFile(jar) as archive:
            descriptor = archive.read(SERVICE)
        sha = hashlib.sha256(descriptor).hexdigest()
        if sha != spec["sides"][side][0]["descriptorSha256"]:
            raise ValueError("service descriptor differs from the original setup inventory")
        result = java(work, [], folder / "observer/Providers.java", [str(jar), DELTA, CSV, HUDI])
        result.update(descriptor=descriptor.decode(), descriptorSha256=sha, bundle=jar.name,
                      loader="URLClassLoader with the Java platform parent and the single original bundle")
        return result
    if case == "arrow-java-1459":
        log = work / "loaded"
        options = ["--add-opens=java.base/java.nio=ALL-UNNAMED", "-Darrow.allocation.manager.type=Netty",
                   "-Xlog:class+load=info:file=" + str(log)]
        result = java(work, cp, folder / "observer/SuccessfulHandoff.java", [], options)
        result["jvmOptions"] = options[:2]
        result["origins"] = {}
        for line in log.read_text().splitlines():
            for name in ("org.apache.arrow.memory.netty.NettyAllocationManager",
                         "org.apache.arrow.memory.netty.DefaultAllocationManagerFactory",
                         "org.apache.arrow.driver.jdbc.utils.AvaticaParameterBinder"):
                if (" " + name + " source: file:") in line:
                    result["origins"][name] = Path(line.split(" source: file:", 1)[1]).name
        return result
    if case == "maven-12744":
        module = importlib.util.spec_from_file_location("consumer_pom_observer",folder / "observer/consumer.py")
        observer = importlib.util.module_from_spec(module)
        module.loader.exec_module(observer)
        return observer.observe(folder, work, spec, side, cp, JDK)
    raise ValueError("unknown registered measurement")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("registration")
    args = parser.parse_args()
    folder = args.folder.resolve()
    job = os.environ["VERIFY_JOB_ID"]
    specfile = folder / "observer-inputs.json"
    if not folder.is_relative_to(ROOT / "verification/projects") or digest(specfile) != args.registration:
        raise ValueError("job and observer registration differ")
    spec = json.loads(specfile.read_bytes())
    setup = ROOT / spec["setupResult"]
    if digest(setup) != spec["setupResultSha256"] or digest(ROOT / spec["inputLock"]) != spec["inputLockSha256"]:
        raise ValueError("the collected setup or input lock differs")
    receipt = json.loads(setup.read_bytes())
    inventory = {r["path"]:r for r in receipt["outputs"]}
    if receipt["id"] != spec["setupJob"] or receipt["status"] != "passed":
        raise ValueError("a passed original setup receipt is required")
    for item in spec["inventory"].values():
        actual = inventory[item["path"]]
        if any(actual[k] != item[k] for k in ("sha256","bytes")):
            raise ValueError("the registered inventory differs from the setup job")
    result = {"schema":"guided-artifact-measurement/v1","job":job,"registrationSha256":digest(specfile),
              "revisions":spec["revisions"],"case":spec["case"],"jdkReleaseSha256":digest(JDK / "release"),"sides":{}}
    dest = folder / "measurements" / job / "result.json"
    dest.parent.mkdir(parents=True,exist_ok=True)
    for side in ("parent","fix"):
        row = result["sides"][side] = {"revision":spec["revisions"][side],"stage":"bind-original-artifacts"}
        try:
            cp = archives(spec,side)
            row["orderedArchives"] = [{"file":f.name,"sha256":r["sha256"]} for f,r in zip(cp,spec["sides"][side],strict=True)]
            row["stage"] = "run-registered-observer"
            with tempfile.TemporaryDirectory() as scratch:
                row["readback"] = observe(spec["case"],folder,Path(scratch),spec,side,cp)
            row["stage"] = "observed"
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            row["firstFailedOperation"] = str(exc)[:1500]
            if isinstance(exc,subprocess.CalledProcessError):
                row["diagnostic"] = str(exc.stderr or exc.stdout or "")[-2400:]
        finally:
            dest.write_text(json.dumps(result,indent=2) + "\n")
    print([(s,r["stage"]) for s,r in result["sides"].items()])
    return int(any(r["stage"] != "observed" for r in result["sides"].values()))


if __name__ == "__main__":
    sys.exit(main())
