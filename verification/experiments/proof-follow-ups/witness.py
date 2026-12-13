"""Boundary experiment on three isolated original JVMs. Retain the observed values on either outcome."""
from pathlib import Path
import sys
import time
from urllib.parse import unquote, urlparse

from inputs import CODEC, HERE, REG, compile_at, java, jdk, original, require, sha, write


def run(dest):
    start = time.monotonic()
    home = jdk()
    codec = [original("codec-" + v) for v in ("1.13", "1.14")]
    helper = original("lz4-1.8.0")
    classes = dest / "caller"
    binaries = compile_at(home, classes, [codec[0]], *sorted((CODEC / "adapter/streams").glob("*.java")),
                          CODEC / "replay/streams/ReleaseReplay.java")
    auxiliary = compile_at(home, dest / "independent", [helper], HERE / "java/OneShot.java")
    provider, *vectors = java(home, [dest / "independent", helper], "OneShot")
    name, url = provider.split()
    require(Path(unquote(urlparse(url).path)).samefile(helper) and name.endswith("XXHash32JavaSafe"),
            "one-shot provider changed")
    oracle = {(int(s), int(n)): value for s, n, value in map(str.split, vectors)}
    require(len(oracle) == len(vectors) == 8 and oracle[0, 0] == "02cc5d05", "one-shot vector")
    results = {}
    for jar in codec:
        origin, *lines = java(home, [classes, jar], "streams.ReleaseReplay")
        require(Path(unquote(urlparse(origin).path)).samefile(jar), "foreign Codec class origin")
        rows = []
        for line in lines:
            selector, seed, payload, cuts, expected, observed, again, result = line.split()
            require(expected == oracle[int(seed), len(payload) // 2], "scalar differs from one-shot")
            rows.append(dict(selector=int(selector), seed=int(seed), payload=payload, cuts=cuts,
                             expected=expected, observed=observed, again=again, result=int(result)))
        require([r["selector"] for r in rows] == [base + x for base in (0, 131072)
                for x in (32768, 49152, 16384, 65536)], "witness coverage")
        results[jar.name] = dict(origin=origin, sha256=sha(jar), rows=rows)
    record = dict(schema="stripe-witness/v1", deployment=sha(HERE / "registration.json"),
                  modules=REG["modules"], caller=binaries, helper=auxiliary, oneShot=provider,
                  vectors=vectors, results=results, wall=time.monotonic() - start)
    write(dest / "witness.json", record)
    for name, row in results.items():
        for w in row["rows"]:
            print(name, w["selector"], w["cuts"], w["expected"], w["observed"], w["result"])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
