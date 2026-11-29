"""Compare the frozen source projections and scopes against actual native and JBMC output bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"examples/tools"))
from targets import change_evidence, preservation_routes

EXAMPLE=next((ROOT/"examples").glob("197-*"))
ENTRY="arrays.Update#apply([I[I)I"
TASKS=("return-only","right-root","both-roots")


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(path):
    return {"file":str(path.relative_to(ROOT)),"sha256":sha(path)}


def inspect(path, claim, engine):
    raw=load(path)
    if isinstance(raw,list):
        raw,=raw
    spec=preservation_routes.dispatch(claim,ENTRY,"explicit array roots",engine)
    imported=preservation_routes.import_proof(spec,claim,raw,source(path))
    if imported["status"] not in ("established","refuted"):
        raise ValueError(f"{path}: {imported['firstBlocker']}")
    return {**imported,"request":spec["request"]}


def run_recheck(output):
    checker=Path(os.environ["JVMCONTRACT"])
    jdk=Path.home()/".sdkman/candidates/java/21.0.9-tem"
    javac=jdk/"bin/javac" if jdk.is_dir() else "javac"
    with tempfile.TemporaryDirectory(prefix="preservation-roots-") as folder:
        work=Path(folder)
        for revision in ("baseline","alternative"):
            subprocess.run([javac,"-g","-parameters","-d",work/revision,EXAMPLE/revision/"arrays/Update.java"], check=True)
        for engine in ("native","jbmc"):
            for task in TASKS:
                claim=load(EXAMPLE/"claims"/(task+".json"))
                argv=[checker,"equivalence","--before",work/"baseline","--after",work/"alternative","--target","arrays.Update#apply",
                      "--engine",engine,"--gaps","strict","--unwind","8","--max-array-length","2","--assume",claim["assume"],
                      "--timeout","90","--json","--work",work/(engine+"-"+task),"--nullable","left","--nullable","right","--may-alias","left,right"]
                for obs in claim["observations"]:
                    argv.extend(["--observe",json.dumps(obs)])
                done=subprocess.run(argv,capture_output=True,timeout=125)
                if done.returncode not in (0,1):
                    raise ValueError(f"{engine}/{task} failed, exit {done.returncode}: {done.stderr.decode()[-320:]}")
                path=output/(engine+"-"+task+".json")
                path.write_bytes(done.stdout)
                # An exit alone is insufficient. Require the projected verdict and original witness.
                row=inspect(path,claim,engine)
                expected="established" if task=="return-only" else "refuted"
                if row["status"]!=expected:
                    raise ValueError(f"{engine}/{task} returned {row['status']}")


def campaign():
    rows=[]
    for task in TASKS:
        claim=load(EXAMPLE/"claims"/(task+".json"))
        receipt=sorted((EXAMPLE/"receipts"/task).glob("*/result.json"))[-1]
        data=load(receipt)
        raw=receipt.parent/"records/verifier.stdout"
        member=next(a for a in data["bundle"]["artifacts"] if a["path"]=="records/verifier.stdout")
        if sha(raw)!=member["sha256"] or sha(EXAMPLE/"claims"/(task+".json"))!=data["claim"]["statement"]["claim"]["sha256"]:
            raise ValueError("stale native receipt or source claim")
        rows.append({"task":task,"route":"explicit array roots","engine":"native",**inspect(raw,claim,"native")})
        for route in ("generic paired execution","ordinary equivalence"):
            rows.append({"task":task,"route":route,**preservation_routes.dispatch(claim,ENTRY,route,"native")})
        if task=="return-only":
            continue
        name,folder=(("wide-array-checks","wide-array-checks") if task=="both-roots" else
                     ("shared-right-array-projection","qualified-array-projections"))
        historical=load(ROOT/"verification"/(name+".json"))
        for r in historical["rows"]:
            file=ROOT/"verification"/folder/r["verifierOutput"]
            if sha(file)!=r["verifierOutputSha256"]:
                raise ValueError("stale JBMC stdout")
            rows.append({"task":task,"pair":r["pair"],"route":"explicit array roots","engine":"jbmc",**inspect(file,claim,"jbmc")})
    claim=load(EXAMPLE/"claims/both-roots.json")
    rows.append(preservation_routes.dispatch({**claim,"allowedChange":"left != null"},ENTRY,"explicit array roots","native"))
    return {"schema":"preservation-route-audit/v1","rows":rows}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--rerun",action="store_true")
    args=parser.parse_args()
    args.output=args.output.resolve()
    if args.rerun:
        args.output.mkdir(parents=True,exist_ok=True)
        run_recheck(args.output)
    else:
        change_evidence.write_json(args.output,campaign())
