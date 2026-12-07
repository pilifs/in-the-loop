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

## How it went

The first pin job (`20261206-023956-concurrency-transfer-pin-0cc27522`) passed and cloned or deepened all ten
mirrors; the lock holds every revision. Most are verified against GitHub's web-flow key. Commons Pool's parent
is signed by a key the batch does not hold (`530AA5F25C25011F`, not looked up), and Flink's two pins and Lucene's
parent carry no signature: those revisions are pinned by their ids alone.

`expand` then read each build at its pins. Six cases run their landed tests (`tests-run`): Commons Pool, RxJava,
Hadoop, JUnit, Flink and Resilience4j. Four have no landed test class and are at `builds`: Pulsar, Vert.x, Lucene
and Ratis. The brief's properties for those are the domain agent's own observers, so no upstream test was put in
the template's place (J7–J10). Pulsar builds with Gradle at these pins; Resilience4j's build agrees with J4
(JDK 21). The tools `expand` added (Maven 3.10.0, four Gradle releases, JDK 11) are pinned by a second pin job.

That second pin job (`20261206-023956-concurrency-transfer-pin-0bb26033`) passed, and the lock was composed again
from it: 41 entries, no problems, every JDK and build tool pinned. `setup.py tasks` then wrote one readiness
operation for each of the ten `landed-tests` tasks (batch `concurrency-transfer-10`), with the default resources:
none of the ten has yet shown in a withheld log that it needs more.
