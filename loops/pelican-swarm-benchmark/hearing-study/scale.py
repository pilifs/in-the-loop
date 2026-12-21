"""Check two million paths with and without routing controls on replicated ledgers."""
import json
import resource
from statistics import median
import subprocess
import sys
from time import perf_counter

from review import load
from routes import probes
from itl_inference import DEPENDENCIES, encode, require


def measure(h,data,binary,copies=16,batches=1000):
    ids = {r["id"]:i for i,r in enumerate(h.rows())}
    graph = []
    for r in h.rows():
        links = [(ids[k],1 if label=="dispatch control" else 2)
                 for rel,k,label,*_ in r["links"] if rel in DEPENDENCIES]
        graph.append((r["mode"],links))
    tests = [(tuple(ids[x] for x in triple),full,filtered) for triple,full,filtered in probes(data)]
    size = len(graph)
    with subprocess.Popen([binary,"inference","--stdio"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        def send(frame):
            proc.stdin.write(encode(frame)+b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        def query(head,offset,start,filtered=False):
            block = [tests[i%len(tests)] for i in range(start,start+1000)]
            triples = [[a+offset,b+offset,c+offset] for (a,b,c),_,_ in block]
            tick = perf_counter()
            result = send(dict(bypass=dict(head=head,triples=triples,hold=[],exclude_labels=[1] if filtered else [])))
            elapsed = 1000*(perf_counter()-tick)
            require(result==[list(test[1+filtered]) for test in block],"different handoff routes")
            return elapsed

        start = perf_counter()
        for i in range(copies):
            offset = i*size
            for start_row in range(0,size,8192):
                frame = [[mode,[offset+x for x,_ in parents],[label for _,label in parents]] for mode,parents in graph[start_row:start_row+8192]]
                require(send(dict(labeled=frame))==dict(head=offset+start_row+len(frame)),"wrong head")
            if not i:
                query(size,0,0)
                print("First copy and answer (ms)",round(1000*(perf_counter()-start),3))
        print("Nodes",size*copies,"links",copies*sum(len(parents) for _,parents in graph),
              "load including encoding (s)",round(perf_counter()-start,3))
        query(size,0,0)
        samples = [[],[]]
        for i in range(batches):
            for filtered in (i%2,1-i%2):
                samples[filtered].append(query(size*copies,(i%copies)*size,i*1000,filtered))
        proc.stdin.close()
        require(proc.wait()==0,"native error")
    for filtered,times in enumerate(samples):
        print("Filtered",bool(filtered),"paths",len(times)*1000,"batch",1000,"median (ms)",round(median(times),3),
          "p95 (ms)",round(sorted(times)[len(times)*95//100-1],3),
          "peak native KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    measure(*load(),sys.argv[1] if len(sys.argv)>1 else "itl")
