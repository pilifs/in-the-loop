"""Run the change-plan acceptance gates from a fresh job checkout, including a second capture and a warm resume."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from campaign import HERE
from targets import change_evidence


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    results={}
    with tempfile.TemporaryDirectory(prefix="preservation-gate-") as tmp:
        for program in ("replay","entrypoint","resume","proof_binding","scope_controls","watcher_check","log4j_inventory"):
            output=Path(tmp)/(program+".json")
            subprocess.run([sys.executable,HERE/(program+".py"),"--output",output],check=True)
            data=json.loads(output.read_bytes())
            if program=="replay":
                results["cohort"]={k:data[k] for k in ("attempted","detected","inputHistories","jvmLaunches","warmLaunches","falseFindings")}
            elif program=="entrypoint":
                results["planner"]={k:v for k,v in data.items() if k!="watcherFirstScreen"}
            elif program=="resume":
                results["resume"]=data
            elif program=="proof_binding":
                results["directProof"]={k:data[k] for k in ("directCheck","methodsWithoutCheck","afterGraphChange","runtimeHits")}
            elif program=="scope_controls":
                results["weakerScopesRefused"]=len(data["refusedWeakerEvidence"])
                results["scopedSibling"]=data["scopedSibling"]["finiteJvm"][-1]["status"]
            elif program=="log4j_inventory":
                saved = json.loads((HERE/"log4j-method-sizes.json").read_bytes())
                if saved != data:
                    raise ValueError("the independent Log4j inventory differs from the retained measurements")
                results["log4jBodyInstructions"] = data["unexaminedBodyInstructions"]
            else:
                results["watcher"]=data
    change_evidence.write_json(args.output,results)


if __name__=="__main__":
    main()
