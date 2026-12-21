"""Measure route queries on copies of an observed graph. No new agent calls or evidence."""
import json
from pathlib import Path
import resource
import statistics
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import edition_review
from itl_inference import DEPENDENCIES, encode, pin, require


def stress(binary, h, copies=800):
    # One frame per whole graph. Number the nodes anew on every copy.
    slots = {row["id"]:i for i,row in enumerate(h.rows())}
    rows, checks = [], []
    for row in h.rows():
        key = row["id"]
        parents = [slots[k] for rel,k,*_ in row["links"] if rel in DEPENDENCIES]
        rows.append((row["mode"], parents))
        if row["kind"] == "edition":
            f = row["facts"]
            checks.append((slots["check/"+key],slots["draft/"+key],slots["current/"+f["case"]],f["shown"]))
    samples = []
    count = len(rows)
    with subprocess.Popen([binary, "inference", "--stdio"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        def send(request):
            proc.stdin.write(request + b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        def verify(base, head, which):
            target, via, source, shown = checks[which]
            raw = encode(dict(via=dict(target=base+target, handoff=base+via, head=head, hold=[])))
            tick = perf_counter()
            answer = send(raw)
            samples.append(1e6*(perf_counter()-tick))
            hops = {node:(a,b) for node,a,b in answer["inputs"]}
            require(hops[base+source] == (base+target, base+via if shown else None)
                    and hops[base+via] == (base+target,None), "different card route")
            return answer

        start = perf_counter()
        for n in range(copies):
            base = count*n
            request = encode(dict(append=[[mode,[base+i for i in parents]] for mode,parents in rows]))
            require(send(request) == dict(head=base+count), "partial append")
            if not n:
                initial = verify(0,count,0)
                print("First graph and answer (ms)",1000*(perf_counter()-start))
        print("Observations",count*copies,"edges",copies*sum(len(x) for _,x in rows),
              "load including encoding (s)",perf_counter()-start)
        require(verify(0,count,0) == initial, "prefix changed")
        samples.clear()
        for i in range(len(checks)*5):
            verify(count*(i%copies),count*copies,i%len(checks))
        proc.stdin.close()
        require(proc.wait()==0, "native query failure")
    print("Routes checked",len(samples),"median (us)",statistics.median(samples),
          "p95 (us)",sorted(samples)[len(samples)*95//100-1],"peak native KiB",
          resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__ == "__main__":
    raw = (ROOT/"lines.csv").read_bytes()
    require(pin(raw) == "c6f7f8f2eefbbe2f45c0b52a23cb0c39aabd0e1d989eb3adcdf0e117a5e9e9dd", "edition counts changed")
    h,_ = edition_review.decode_rows(raw,(ROOT.parent/"roundtable-study/scores.csv").read_bytes())
    stress(sys.argv[1] if len(sys.argv)>1 else "itl",h)
