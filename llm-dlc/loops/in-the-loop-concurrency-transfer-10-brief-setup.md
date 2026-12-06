# Setup: concurrency transfer (10)

Setup phase of [`in-the-loop-concurrency-transfer-10-brief.md`](in-the-loop-concurrency-transfer-10-brief.md), done
through `/run-setup` (`jobs/setup.py`). The request is
[`verification/setups/concurrency-transfer-10/request.json`](../../verification/setups/concurrency-transfer-10/request.json).

## What was asked

One request for the batch: the ten merged PRs of the brief (T1 Commons Pool #452, T2 Pulsar #25988, T3 RxJava #8405,
T4 Hadoop #8518, T5 Vert.x #6112, T6 JUnit #6261, X1 Flink #29386, X2 Lucene #15590, X3 Ratis #1617, X4
Resilience4j #2506), each a case of the task template `landed-tests` with its two pins from the brief's comparison
links, and `runtime: true`, so that each changed module's runtime closure is kept and a caller's class path comes
from the receipt. Where a landing added a regression test the template runs it at `tests-run` on the fix (and on the
parent where its copy exists); where it added none (Pulsar, Lucene, likely Ratis) the task is at `builds`.

Dependencies resolve from the S-batch mirror on this machine first, then Maven Central, the Gradle plugin portal and
Central's snapshot repository. The pins come from each project's GitHub repository through the pin job:
five mirrors are missing here and five are shallow without the pins.

## What was decided

The judgment calls are in the record below (J1, J2, ...). In short: runtime closures for all ten; Resilience4j on
JDK 21 as its two earlier setups found; `github.com/eclipse-vertx/` named although it is not on the machine's list
(Vert.x's own repository; its fetch is warned and the source proposed for the user); the S batch's retained keys
(GitHub's web-flow key) for signatures; a larger estimate for the pin job, which clones Hadoop, Flink and Pulsar.

No comparison or plan exists for any case yet: the brief leaves creating them to the domain run.
