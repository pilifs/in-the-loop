"""Compare emitted SMT bytes to complete historical records. No proof or solver invocation."""
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "examples/tools"))
import build
from targets import array_induction_native as adapter, sidecar


def main(case):
    os.environ.update(JAVA_HOME=str(Path.home()/".sdkman/candidates/java/25.0.5.0+8-tem"), JVMCONTRACT_Z3="off")
    example, contract = case.split("-",1)
    folder, = build.EXAMPLES.glob(example + "-*")
    target = sidecar.load(folder,build.load_example(folder))
    spec, = [s for s in target["arrayContracts"] if s["id"]==contract]
    out = HERE/"formulas"/(case+".json")
    out.parent.mkdir(exist_ok=True)
    result = dict(schema="jvmcontract-array-formula-comparison/v1",case=case,job=os.environ["VERIFY_JOB_ID"],
                  libTree=os.environ["JVMCONTRACT_LIB_TREE"],freshVerdict=False)
    try:
        if not adapter.run(folder,target,spec,60,compare=True,emit_only=True,measurement=result):
            raise ValueError("no complete historical certificate matched the emitted formula")
        if result["status"]!="generated" or result["solver"] is not None:
            raise ValueError("unexpected solver result")
    except Exception as error:
        result["firstBlocker"]=str(error)[:350]
        raise
    finally:
        out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main(sys.argv[1])
