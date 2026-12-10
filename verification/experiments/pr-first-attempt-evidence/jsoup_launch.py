"""Run the registered direct call on its two prepared deployments, including the historical facade control."""
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "java-pr-proof-transfer-20"))
sys.path.insert(0, str(ROOT / "examples/tools"))
import deployment
from targets import public_comparison as public, upgrade_replay


def run(case, work):
    request = public.read(case / "call-path.json")
    origin = ROOT / request["asset"]
    inputs = public.read(origin / "comparison.json")
    runtime = public.read(origin / "runtime.json")
    for name, expected in request["inputs"].items():
        if deployment.sha(ROOT / name) != expected:
            raise ValueError(f"changed registered input {name}")
    jdk, release = deployment.stock_jdk(deployment.INPUTS[7])
    if release != request["jdk"]:
        raise ValueError("the registered observation JDK differs")
    deploy = runtime["deployments"]["pins"]
    paths, inventories = {}, {}
    for side in public.SIDES:
        paths[side], inventories[side] = deployment.original_archives(request["readiness"], side, 8, ["."])
        if [p.name for p in paths[side]] != [Path(p).name for p in deploy["classpath"][side]]:
            raise ValueError(f"{side}: ordered setup deployment differs")
        if [row["sha256"] for row in inventories[side]] != [runtime["sha256"][p] for p in deploy["classpath"][side]]:
            raise ValueError(f"{side}: original artifact bytes differ")
    classes = work / "caller"
    public.compile_java(jdk, os.pathsep.join(map(str, paths["fix"])), classes,
                        [upgrade_replay.LAUNCHER, origin / "caller/PublicCaller.java"], ["-parameters"])
    selected = {q["id"]: q for q in inputs["questions"]}
    result = {"schema":"project-call-path/v1", "job":os.environ["VERIFY_JOB_ID"],
              "registrationSha256":deployment.sha(case / "call-path.json"), "revisions":inputs["revisions"],
              "jdk":release, "deployments":inventories, "sides":{}}
    for side in public.SIDES:
        rows = result["sides"][side] = {}
        cp = os.pathsep.join(map(str, [classes, *paths[side]]))
        for ident in request["questions"]:
            q = selected[ident]
            providers = public.call_providers({"id":ident, "callProviders": request["questions"][ident]["providers"]}, deploy)
            required = {name:paths[side][i] for name,i in providers.items()}
            placed = {**required, "PublicCaller":classes}
            prepared = {name:(p,request["classes"][side][name]) for name,p in placed.items()}
            trial = work / side / ident
            trial.mkdir(parents=True)
            bindings = {}
            actual = public.observe(jdk, cp, trial, "PublicCaller", q["args"], required, label=f"{side} {ident}",
                                    prepared=prepared, bindings=bindings)
            rows[ident] = {"bindings":bindings,"outcome":actual,"expected":q["expected"][side]}
            if actual != q["expected"][side]:
                raise ValueError(f"{side} {ident}: original caller disagrees with the frozen prediction")
            if ident == request["primary"]:
                wrong = work / side / "facade"
                wrong.mkdir()
                try:
                    public.observe(jdk, cp, wrong, "PublicCaller", q["args"], {"org.jsoup.Jsoup":paths[side][0]},
                                   label=f"{side} direct-parser facade control")
                except ValueError as exc:
                    if "org.jsoup.Jsoup did not load" not in str(exc):
                        raise
                    rows[ident]["wrongProvider"] = str(exc).strip()
                else:
                    raise ValueError("the direct-parser observation accepted the unrelated facade")
    return result


if __name__ == "__main__":
    case = ROOT / sys.argv[1]
    with tempfile.TemporaryDirectory() as tmp:
        result = run(case, Path(tmp))
    dest = case / "runs" / result["job"] / "call-path.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(result, indent=2) + "\n")
    print("Two original deployments, four observations and two rejected facade bindings.")
