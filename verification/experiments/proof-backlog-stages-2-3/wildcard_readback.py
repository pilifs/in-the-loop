"""Replay the original and shrunk mutation inputs on the locked 306 pair, without a proof."""
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from backlog_product import check
from numbered import select
from stage2 import HERE, INDEX, ROOT, dump, read, require, route, sidecar
from targets import runtime, runtime_jdk


def observe(out, work):
    record = read(HERE / "wildcard-models.json")
    case, = [p for p in read(INDEX)["positions"] if p["id"] == "R04"]
    folder = ROOT / case["predecessor"]
    oracle = runpy.run_path(str(folder / "controls/oracle.py"))
    plan = route.resolve(folder, read(folder/"example.json"),
                         sidecar.load(folder, read(folder/"example.json")), "mutant-preservation")
    report = dict(product=check(), prior=record["job"], observations=[])
    for side in plan.revisions:
        prepared = runtime.prepare(plan, side, work/side)
        require(prepared.stage == "artifacts-ready", prepared.diagnostic)
        hashes = {a.path:a.sha256 for a in prepared.artifacts}
        identity = [hashes[k] for k in prepared.classpath]
        require(identity == record["classpath"][side], "different deployment")
        for feature in ("21", "25"):
            home = Path(runtime_jdk.home(feature))
            for key, inputs in record["models"].items():
                first, second = [v["value"]["units"] for v in inputs]
                require(all(len(u) <= 6 and all(0 <= n <= 65535 for n in u) for u in (first,second)), key)
                expected = oracle["expected"](first, second)
                args = [oracle["token"](a) for a in (first,second)]
                cmd = [home/"bin/java", *runtime.CONTROL_FLAGS, "-cp", os.pathsep.join(prepared.classpath),
                       prepared.source["driver"]["main"], *args]
                process = subprocess.run(cmd, cwd=prepared.workdir, env=runtime.CONTROL_ENV, check=True,
                                         timeout=30, text=True, capture_output=True)
                result, = oracle["read"](process.stdout.splitlines(), [(first,second)]).values()
                report["observations"].append(dict(side=side, feature=feature, jdk=runtime_jdk.identity(home),
                    model=key, expected=expected, observed=result, inputs=inputs, argv=list(map(str,cmd)),
                    classpath=identity))
                dump(out/"control.json", report)
    require(len(report["observations"]) == 8, "incomplete readback")


if __name__ == "__main__":
    select("R04")
    out = HERE/"runs"/"wildcard-readback"
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        observe(out, Path(tmp))
