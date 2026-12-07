"""Commission the private null guard and erased callback bridge, or reopen the collected bytes."""
import argparse
from dataclasses import asdict
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "examples/tools"), str(ROOT / "jobs")]
import immutable
from targets import callback_entry, frame_transfer


def sha(data):
    return hashlib.sha256(data).hexdigest()


def refused(action):
    try:
        action()
    except ValueError as exc:
        return str(exc)
    raise ValueError("the registered negative control passed")


def check(classes, observed, spec):
    names = [spec[k] for k in ("owner", "interface", "implementation", "argumentInterface")]
    if set(classes) != set(names):
        raise ValueError("the class archive differs from the registered closure")
    measured = [name + " " + sha(classes[name]) for name in names]
    if observed.decode().splitlines() != measured + spec["independentJvm"]:
        raise ValueError("different loaded class, defining-loader check or original JVM controls")
    caller = spec["caller"]
    args = dict(owner=names[0], interface=names[1], implementation=names[2], argument=names[3],
                entry=caller["entry"], saved_local=caller["savedLocal"], callback=spec["callback"])
    owner = frame_transfer.Ref("owner")
    pools = frozenset(("A", "B"))
    def frame(saved):
        return frame_transfer.Frame(caller["entry"], (owner, saved), ())
    site = frame_transfer.instruction(classes[names[0]], caller["name"], caller["descriptor"], caller["entry"])
    initial = frame_transfer.Pair((frame(None), frame(None)), ())
    baseline = refused(lambda: frame_transfer.prefixes(initial, (site, site), None, "fresh"))
    if baseline != spec["expectedFirstStop"]:
        raise ValueError("the earlier executor stopped at a different operation")
    bound = callback_entry.bind(classes, method=caller["name"], descriptor=caller["descriptor"], **args)
    projected = []
    for identity, installation in spec["projections"]:
        saved = frame_transfer.Ref(identity, installation) if identity else None
        actual = bound.endpoint(frame(saved), owner, pools)
        expected = ({"outcome": "typed callback entry", "entries": 1, "pc": 0, "receiver": identity,
                     "installation": installation, "argument": "owner"} if saved else {"outcome": "normal return", "entries": 0})
        if actual != expected:
            raise ValueError("wrong typed callback entry, receiver, argument or installation")
        projected.append(actual)
    faults = {}
    for method, descriptor in spec["falsifiers"].items():
        faults[method] = refused(lambda: callback_entry.bind(classes, method=method, descriptor=descriptor, **args))
        if f"unsupported {method} instruction at PC " not in faults[method]:
            raise ValueError("the control stopped before its changed instruction")
    return {"registeredDomain": spec["domain"], "limits": spec["limits"], "firstStop": baseline,
            "binding": asdict(bound), "endpoints": projected, "rejectedControls": faults}


def run(destination, replay):
    registration = HERE / "guarded-delivery.json"
    spec = json.loads(registration.read_bytes())
    source = HERE / spec["source"]
    records = [spec["toolchains"], spec["priorExecutor"], *spec["checkerInputs"]]
    for path, digest in [(source, spec["sourceSha256"])] + [(ROOT / r["path"], r["sha256"]) for r in records]:
        if sha(path.read_bytes()) != digest:
            raise ValueError("different registered input: " + path.name)
    roles = json.loads((ROOT / spec["toolchains"]["path"]).read_bytes())
    jdks = {key: roles[key] for key in ("compileJdk", "jdk")}
    class_file, observations, result = (destination / f for f in ("classes.zip", "jvm.txt", "result.json"))
    if replay:
        archive_bytes, output = class_file.read_bytes(), observations.read_bytes()
    else:
        from targets import memory_order, runtime_jdk
        compiler, jvm = Path(runtime_jdk.build_home()), Path(runtime_jdk.home(21))
        if jdks != {"compileJdk": memory_order.jdk_identity(compiler), "jdk": memory_order.jdk_identity(jvm)}:
            raise ValueError("different compiler or observation JVM")
        with tempfile.TemporaryDirectory() as work:
            subprocess.run([compiler / "bin/javac", "--release", "21", "-g:none", "-d", work, source], check=True)
            output = subprocess.check_output([jvm / "bin/java", "-cp", work, spec["owner"]])
            buf = BytesIO()
            with ZipFile(buf, "w") as archive:
                for file in sorted(Path(work).glob("*.class")):
                    archive.writestr(ZipInfo(file.name), file.read_bytes())
            archive_bytes = buf.getvalue()
    with ZipFile(BytesIO(archive_bytes)) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names) or any(not n.endswith(".class") for n in names):
            raise ValueError("unexpected or duplicate class entry")
        classes = {n.removesuffix(".class"): archive.read(n) for n in names}
    data = {**check(classes, output, spec), "registrationSha256": sha(registration.read_bytes()), "jdkRoles": jdks,
            "checkerSha256": sha(Path(callback_entry.__file__).read_bytes()), "jvmSha256": sha(output),
            "classesSha256": sha(archive_bytes)}
    raw = immutable.encoded(data)
    if replay:
        if result.read_bytes() != raw:
            raise ValueError("compiled paths or endpoint observations differ from the collected result")
    else:
        immutable.publish(class_file, archive_bytes)
        immutable.publish(observations, output)
        immutable.publish(result, raw)
    return {"classes": len(classes), "endpoints": len(data["endpoints"]), "firstStop": data["firstStop"],
            "rejectedControls": data["rejectedControls"], "target": data["binding"]["target"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.destination, args.replay), indent=2))
