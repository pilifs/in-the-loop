"""Time the public lineage protocol on 10,000 synthetic 1,024-step sessions.

Each derived observation depends on the last one and on the session assignment.
This tests indexing and historical queries. It does not simulate agent behavior.
"""
import json
import resource
import statistics
import subprocess
import sys
from time import perf_counter


def run(binary):
    size = 1024
    count = size * 10000
    samples = []
    start = perf_counter()
    with subprocess.Popen([binary, "inference", "--stdio"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        def send(raw):
            proc.stdin.write(raw + b"\n")
            proc.stdin.flush()
            return proc.stdout.readline()

        def compare(base, head):
            request = {"origins": dict(head=head, left=base+511, right=base+1023, hold=[])}
            tick = perf_counter()
            result = json.loads(send(json.dumps(request).encode()))
            samples.append(1e6 * (perf_counter()-tick))
            # Root appears via the direct link on both sides. Intermediates occur
            # on both sides until the earlier target becomes a later input.
            rows = [[base, base+511, base+1023]]
            rows.extend([j, j+1 if j < base+511 else None, j+1] for j in range(base+1, base+1023))
            if result != dict(inputs=rows, held=[], stops=[]):
                raise ValueError("unexpected origin or next hop")
            return result

        for base in range(0, count, 4096):
            rows = (b'["external",[]]' if i%size == 0 else
                    b'["derived",[%d,%d]]' % (i-1, i-i%size) for i in range(base, base+4096))
            if json.loads(send(b'{"append":[' + b','.join(rows) + b']}')) != dict(head=base+4096):
                raise ValueError("partial append")
            if base == 0:
                initial = compare(0,4096)
                print("First answer (ms)", 1000*(perf_counter()-start))
        print("Full load (s)", perf_counter()-start)
        if compare(0,4096) != initial:
            raise ValueError("changed answer at original head")
        samples.clear()
        for i in range(10000):
            compare(i*size, count)
        proc.stdin.close()
        if proc.wait():
            raise ValueError("client failed")
    print("Checks",len(samples),"median (us)", statistics.median(samples),
          "p95 (us)", sorted(samples)[9499], "native peak (KiB)",
          resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv)>1 else "itl")
