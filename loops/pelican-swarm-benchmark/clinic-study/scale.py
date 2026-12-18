"""Replicate the checked graph, never the claim of a live observation."""
import json
import resource
from statistics import median
import subprocess
import sys
from time import perf_counter
from review import load
from itl_inference import DEPENDENCIES, encode, require


def measure(h, data, binary, copies=50, batches=1000):
    ids = {r["id"]:i for i,r in enumerate(h.rows())}
    graph = [(r["mode"],[ids[k] for rel,k,*_ in r["links"] if rel in DEPENDENCIES]) for r in h.rows()]
    sources = [ids["test/"+c["base"]] for c in data["cases"]]
    replies = [ids[f"post/report-{i}"] for i in range(len(sources))]
    size = len(graph)
    with subprocess.Popen([binary,"inference","--stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        def send(frame):
            proc.stdin.write(encode(frame)+b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        def query(head, offset):
            keys = [x+offset for x in sources]
            tick = perf_counter()
            result = send(dict(consumers=dict(head=head,sources=keys,hold=[])))
            elapsed = (perf_counter()-tick)*1000
            require(result["consumers"]==[[x+offset] for x in replies] and not result["held"]
                    and result["stops"]==[[x+offset,"external"] for x in sorted(replies)],
                    "different consumers at scale")
            return elapsed

        start = perf_counter()
        for i in range(copies):
            offset = i*size
            frame = [[mode,[offset+x for x in parents]] for mode,parents in graph]
            require(send(dict(append=frame))==dict(head=offset+size),"wrong head")
            if not i:
                query(size, 0)
                print("First copy and answer (ms)",round(1000*(perf_counter()-start),3))
        print("Nodes",size*copies,"links",copies*sum(len(parents) for _,parents in graph),
              "load including encoding (s)",round(perf_counter()-start,3))
        query(size, 0)
        times = [query(size*copies,(i%copies)*size) for i in range(batches)]
        proc.stdin.close()
        require(proc.wait()==0,"native error")
    print("Sources",len(times)*len(sources),"batch",len(sources),"median (ms)",round(median(times),3),
          "p95 (ms)",round(sorted(times)[len(times)*95//100-1],3),
          "peak native KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    measure(*load(),sys.argv[1] if len(sys.argv)>1 else "itl")
