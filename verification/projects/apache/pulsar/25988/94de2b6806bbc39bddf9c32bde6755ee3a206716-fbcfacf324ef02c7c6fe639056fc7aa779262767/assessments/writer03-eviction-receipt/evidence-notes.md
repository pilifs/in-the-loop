# Pulsar #25988 · Eviction ownership on the original managers

On parent `94de2b6806bb`, after A and B had both read an empty marker at 99 bytes, each returned its own pending future and submitted a threshold job. On landing `fbcfacf324ef` they shared the first installer’s pending future and its one job. Releasing B first moved ownership to B on the landing. The public insertion control accepted no job at 98 bytes and exactly Y’s job at 99 on both revisions. All eight registered predictions matched on each side. [Fresh JVM observations](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

Both revisions left two threshold jobs pending when the periodic pass ran between A’s and B’s insertions (T2.7, `RC-153b6e4e8d`). When the maximum rose to 200, B’s trigger returned empty while A’s handle remained pending and subsequently completed normally (T2.8, `RC-ad7f9728d7`). Whether the in-progress return contract extends across that configuration change is the separate question `RC-ce7704309e`. [Findings and maintainer question](review.json)

## Fresh attempt and output digests

Job `20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9` started once, as `20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9.001.f5df25`, at 20:08:45 UTC on December 9, 2026 and finished at 20:11:57 UTC. It ran at source commit `52971b1e8446dd454c3037c247f1f5da22ed8904`. The result and all three output digests were verified against the collector’s retained tree `6817ebe9c427c0b449034377d1d57d1b4ec37f6c`. The measurement record explicitly requests and records a fresh run. The matching historical and fresh observation digests reflect identical measured values. [Collector receipt](eviction-futures-receipt.json) · [Batch manifest](job.manifest.json)

| Record | SHA-256 |
|---|---|
| Input lock | `079be08ef99a7830188a49ccfe48578103e24d09663eaba392ce46ce48d12291` |
| [Collector receipt](eviction-futures-receipt.json) | `3bf0f301134ec66480e6e015d5d1c29b553722da57c065c1a9afe76e5d394922` |
| [Execution](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/execution.json) | `0d4f8d6b8cf8812f344ee864c15d3743bf49218d179c78614bca47103ac45629` |
| [Observations](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json) | `2bb21be60f91f6fe7688bd46e12422432bcfaf12bce2996a56e8a7daed0ac271` |
| [Executed runtime](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/runtime.json) | `40104b0ed98330ee8ab3b538b58a117ff345d7ff20ef6ca3b4213c82591267a3` |

## What the caller measures

Each history starts with a fresh manager, a named ledger and an accepting executor. Inserts go through the real cache returned by `getEntryCache`. The same-package bridge exposes the optional returned by `triggerEvictionWhenNeeded`. The recorder independently identifies the actor whose runnable the executor accepted. Draining those runnables one at a time links each future’s completion to its submitter. [Caller](public/caller/PublicCaller.java) · [Package bridge](public/caller/org/apache/bookkeeper/mledger/impl/cache/EvictionTrigger.java)

| Histories | Deciding observation | Independent unchanged control |
|---|---|---|
| T2.1, T2.2 | Both actors have read an empty marker at 99 bytes. Release them through return in opposite orders across the two trials. Compare future identities, completion states and ordered admissions. | T2.5 counts work across the threshold through public insertion. |
| T2.3 | At 97 bytes the bridge observes the idle return and the executor counts submissions. | T2.5 crosses the boundary. |
| T2.4 | After A’s runnable completes and clears the marker, B calls at the same size. | T2.3 checks an idle manager below threshold. |
| T2.5 | Two public inserts at fresh positions take the cache from 97 to 98 to 99 bytes. Read size and admissions after each call. | T2.3 checks the below-threshold return directly. |
| T2.6 | B has selected A’s handle. Finish A’s worker and witness the empty marker before B returns. | T2.4 enters after clearing. |
| T2.7 | Run only the periodic pass between A’s and B’s public inserts. Count pending threshold jobs and their starts at 101 bytes. | T2.5 observes the same insertion and admission paths without a periodic pass. |
| T2.8 | A owns an outstanding job. Raise the maximum from 100 to 200 before B calls. Check A’s handle before and after its worker runs. | T2.4 observes completion with the original maximum. |

The debugger witnesses the two empty reads on the original method for T2.1 and T2.2. For T2.6 it checks B’s selected object and the subsequent clearing. A missed stop produces an unobserved history. All eight claims bind to `subject-af0190bfc1b8`, the shipped manager. The compile and observation roles use Eclipse Adoptium Temurin `25.0.5+8-LTS` from the `landed-tests` receipt. Each deployment specifies the manager JAR followed by its 142 runtime entries. Setup built both pins offline and selected zero upstream tests. [Observer](public/caller/ScheduledTriggers.java) · [Routing](routing.json) · [Role admission](handoff.json) · [Ordered deployments](original-deployment.json)

## Reused fixture and first attempts

The three caller sources and the two public manifests match the predecessor’s `public/` tree at repository commit `0f45a83ecb03abb3c8101f4e8ce018606e91845f`. The predecessor’s revision-1 plan has SHA-256 `5eefefbe29b14213728db1eac553c31a50dcb5709bc087681856e6db33d5264d`. Its first job was `20261207-223121-pr-pulsar-25988-5088-review-a9f129ca`, with collector receipt SHA-256 `97c527dad4761bc5305981d721413234a8ea470f903a81ed8d173513dfe7696b`. The successor registers each reused file by digest and requests fresh execution of every history. [Source tree at the recorded revision](https://github.com/pilifs/in-the-loop/tree/0f45a83ecb03abb3c8101f4e8ce018606e91845f/verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/public) · [Predecessor registration](../../plan-revisions/1.plan.json) · [First review](../../review-under-revision-1.md) · [Successor registration](plan.json)

## Limits and later evidence

The fresh job covers eight finite histories. The first revision-1 checker attempt at T2.9 stopped at the manager’s marker read, `AtomicReference.get` at bytecode index 27 on both revisions. Its compiled-interval route produced zero states and zero transitions. A separate assessment subsequently produced a parent counterexample and a landed schedule cover for two callers, one above-threshold call each, and one epoch with the worker held. That result has its own registration and receipt. [First failed operations](../../runs/20261207-223121-pr-pulsar-25988-5088-review-a9f129ca/first-stop.json) · [Separate bounded schedule review](../schedule-cover-1/review.md)

T2.10 remains open for arbitrarily many successive eviction epochs. The first checker attempt lacked a transition rule for the conditional installation, `AtomicReference.updateAndGet` at index 47 on the parent and `AtomicReference.compareAndSet` at index 54 on the landing. Neither side produced an induction certificate. [Parent checker receipt](../../runs/20261207-223121-pr-pulsar-25988-5088-review-a9f129ca/shared-eviction-coverage/parent.json) · [Landed checker receipt](../../runs/20261207-223121-pr-pulsar-25988-5088-review-a9f129ca/shared-eviction-coverage/fix.json)

T2.11 belongs to predecessor plan revision 2 and job `20261207-223121-pr-pulsar-25988-5088-review-8c9acb04`. At both pins C inserted during cleanup at 100 bytes and saw A’s completed future. No threshold job remained when A exited. D’s insertion after clearing admitted a new job, giving the cumulative order `[A,D]`. The finding `RC-c91e199513` and its separate maintainer question `RC-32990e68ea` remain attached to that receipt. The question is whether C is meant to wait for another insertion or a periodic pass. [Historical observations](../../runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json) · [Historical candidates](../../review.json)
