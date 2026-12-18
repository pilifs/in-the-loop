"""Scale the recorded dependency graph and queries. Copies supply no new model evidence."""
import json
import resource
import statistics
import subprocess
import sys
from time import perf_counter
from review import load
from itl_inference import DEPENDENCIES, encode, require


def measure(h, data, binary, copies=80, repetitions=1000):
    ids = {r["id"]:i for i,r in enumerate(h.rows())}
    graph = [(r["mode"],[ids[k] for rel,k,*_ in r["links"] if rel in DEPENDENCIES]) for r in h.rows()]
    pairs = [(ids[f"prompt/forward-{i}"],ids[f"prompt/reverse-{i}"]) for i in range(len(data["cases"]))]
    with subprocess.Popen([binary,"inference","--stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        def send(frame):
            proc.stdin.write(encode(frame)+b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        def compare(head, offset):
            query = [(a+offset,b+offset) for a,b in pairs]
            tick = perf_counter()
            result = send(dict(align=dict(head=head,pairs=query)))
            elapsed = (perf_counter()-tick)*1000
            require(len(result)==len(query),"missing comparisons")
            for row,(a,b) in zip(result,pairs):
                require(row["positions"]==[1,0] and not row["added"]
                        and row["left"]==row["right"][::-1]
                        and row["left"]==[offset+x for x in graph[a][1]],"changed occurrence")
            return result,elapsed

        tick = perf_counter()
        size = len(graph)
        for i in range(copies):
            offset = i*size
            frame = [[mode,[offset+x for x in parents]] for mode,parents in graph]
            require(send(dict(append=frame))==dict(head=offset+size),"wrong head")
            if i==0:
                original,_ = compare(size,0)
                print("First copy and answer (ms)",round(1000*(perf_counter()-tick),3))
        print("Nodes",size*copies,"links",copies*sum(len(parents) for _,parents in graph),
              "load including encoding (s)",round(perf_counter()-tick,3))
        require(compare(size,0)[0]==original,"old answer changed")
        times = [compare(size*copies,(i%copies)*size)[1] for i in range(repetitions)]
        proc.stdin.close()
        require(proc.wait()==0,"native error")
    print("Comparisons",len(times)*len(pairs),"batch",len(pairs),"median (ms)",round(statistics.median(times),3),
          "p95 (ms)",round(sorted(times)[len(times)*95//100-1],3),
          "peak native KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    measure(*load(),sys.argv[1] if len(sys.argv)>1 else "itl")
