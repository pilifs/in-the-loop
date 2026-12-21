"""Query repeated copies of the actual graph. The copies add no new evidence."""
import json
import resource
import statistics
import subprocess
import sys
from time import perf_counter
from review import load
from itl_inference import DEPENDENCIES, encode, require


def measure(h, data, binary, copies=180):
    slots = {r["id"]:i for i,r in enumerate(h.rows())}
    graph = [(r["mode"],[slots[k] for rel,k,*_ in r["links"] if rel in DEPENDENCIES]) for r in h.rows()]
    edits = list(range(1000))
    times = []
    with subprocess.Popen([binary,"inference","--stdio"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        def send(frame):
            proc.stdin.write(encode(frame)+b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        def query(base, head, arm):
            keys = [f"{arm}-{i}" for i in edits]
            targets = [base+slots["prompt/"+k] for k in keys]
            tick = perf_counter()
            found = send(dict(frontier=dict(head=head,targets=targets,hold=[])))
            times.append(1000*(perf_counter()-tick))
            require(len(found["inputs"])==len(keys),"missing rows")
            for k,answers in zip(keys,found["inputs"]):
                expected = [base+slots["post/"+parent] for parent in data["events"][k]["parents"]]
                require(answers==expected,"a second edit has different inputs")
            return found

        tick = perf_counter()
        count = len(graph)
        for i in range(copies):
            base = i*count
            frame = [[mode,[base+k for k in inputs]] for mode,inputs in graph]
            require(send(dict(append=frame))==dict(head=base+count),"incomplete graph")
            if i==0:
                first = query(0,count,"short")
                print("First graph and 1,000 answers (ms)",round(1000*(perf_counter()-tick),3))
        print("Nodes",count*copies,"links",copies*sum(len(p) for _,p in graph),
              "load including encoding (s)",round(perf_counter()-tick,3))
        require(query(0,count,"short")==first,"old answer changed")
        times.clear()
        for i in range(copies):
            query(i*count,count*copies,("short","full","repeat")[i%3])
        proc.stdin.close()
        require(proc.wait()==0,"native error")
    print("Requests",len(times)*len(edits),"batch",len(edits),
          "median (ms)",round(statistics.median(times),3),
          "p95 (ms)",round(sorted(times)[len(times)*95//100-1],3),
          "peak native KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    measure(*load(),sys.argv[1] if len(sys.argv)>1 else "itl")
