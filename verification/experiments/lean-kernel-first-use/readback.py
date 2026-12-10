"""Open the committed first-use reviews through two ordinary readers in a second offline checkout."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def inspect(revision):
    resolved = subprocess.check_output(["git","-C",ROOT,"rev-parse","--verify",revision+"^{commit}"],text=True).strip()
    with tempfile.TemporaryDirectory(prefix="lean-second-workspace-") as temp:
        scope = Path(temp)
        other, home = scope/"checkout", scope/"reader-home"
        home.mkdir()
        env = {**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home/"config"),
               "XDG_STATE_HOME":str(home/"state"),"GIT_CONFIG_NOSYSTEM":"1","GIT_TERMINAL_PROMPT":"0",
               "VERIFY_REPO":str(other), "VERIFY_RUNNER_ROOT":str(other)}
        def call(directory, args):
            return subprocess.run(args,cwd=directory,env=env,check=True,capture_output=True).stdout
        call(scope,["git","clone","--shared","--no-checkout","--quiet",str(ROOT),str(other)])
        releases = ["verification/projects/apache/commons-codec/releases","verification/projects/threeten/threetenbp/releases"]
        names = {"lean-codec-first-use","lean-threeten-first-use","lean-threeten-divisor-control"}
        tracked = call(ROOT,["git","ls-tree","-r","--name-only",resolved,"--",*releases]).decode().splitlines()
        cases = sorted(p.parent for name in tracked if (p := Path(name)).name == "review.json" and p.parent.name in names)
        if len(cases) < 2:
            raise ValueError("the selected revision lacks the two real first-use reviews")
        call(other,["git","sparse-checkout","set","--cone","jobs","llm-dlc/tools","llm-dlc/loops/queue-journal",
                    "examples/tools","lib/tools","lib/python","lib/lean","verification/schema",*map(str,cases)])
        call(other,["git","checkout","--detach","--quiet",resolved])
        results = {}
        for path in cases:
            pair = json.loads((other/path/"comparison.json").read_bytes())
            short = ["python3","jobs/lean.py","show",str(path)]
            lookup = ["python3","llm-dlc/tools/brief_queue.py","report",pair["url"],"--assessment",pair["assessment"],"--json"]
            summary = call(other,short)
            report = json.loads(call(other,lookup))
            data = (other/path/"review.json").read_bytes()
            if json.loads(data) != report or report != json.loads(call(other,short+["--json"])):
                raise ValueError("project lookup and receipt reader differ")
            latest = report["attempts"][-1]
            model = json.loads((other/path/latest["raw"]).read_bytes())
            streams = {entry[channel]["file"] for entry in model["logs"].values() for channel in ("stdout", "stderr")}
            results[pair["assessment"]] = {"review":str(path/"review.json"),"reviewSha256":hashlib.sha256(data).hexdigest(),
                                          "model":report["model"],"attempt":latest["attempt"],"diagnosticFiles":len(streams),
                                          "lookup":lookup,"replay":short,"visibleBytes":len(summary),
                                          "summary":summary.decode().strip(),"metrics":report["metrics"]}
        return {"schema":"lean-second-workspace-readback/v1","revision":resolved,"at":datetime.now(timezone.utc).isoformat(),
                "workspace":"fresh local Git clone with a new reader home","cases":results}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("revision")
    ap.add_argument("--record",type=Path)
    args = ap.parse_args()
    result = inspect(args.revision)
    if args.record:
        args.record.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v["metrics"] for k,v in result["cases"].items()}))
