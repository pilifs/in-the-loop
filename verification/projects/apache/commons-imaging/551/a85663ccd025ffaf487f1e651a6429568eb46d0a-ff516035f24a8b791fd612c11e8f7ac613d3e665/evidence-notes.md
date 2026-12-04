# Commons Imaging #551

With a 32-byte limit, both revisions rejected a generic array with three slots and a declared charge of 6,000,000,000 bytes before invoking the factory. The parent reported a request of 1,705,032,704 and a null cause. The landing reported the exact 6,000,000,000 and an `ArithmeticException`. An ordinary 36-byte request exposed a second change. On the landing the exception reported a request of 3 against the limit of 32. [Original JVM observations](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json) · [Paired change-plan receipts](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/change-plans.json)

## What the caller observed

`E(limit, request, cause)` gives the public getters of the exact `AllocationRequestException` class. The request is a `BigInteger`, and `none` denotes a null cause. An empty callback history is `[]`. For 551.1–551.7 each JVM started the allocator with its canonical property set to 32. The columns follow the merge's first parent and landing in that order. [Caller and fixture](public/caller/PublicCaller.java) · [Execution record](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/execution.json)

| Claim | Parent · `a85663ccd025` | Landing · `ff516035f24a` |
|---|---|---|
| 551.1 · Three slots at declared width 2,000,000,000 | `E(32,1705032704,none)`, calls `[]` | `E(32,6000000000,ArithmeticException)`, calls `[]` |
| 551.2 · Same three slots at width 8 | Called with `[3]` and returned the identical three-slot array | Called with `[3]` and returned the identical three-slot array |
| 551.3 · Unchanged `intArray(8)`, then `intArray(9)` | Eight zeroes, then `E(32,9,none)` | Eight zeroes, then `E(32,9,none)` |
| 551.4 · Four slots at width 1,500,000,000, then public `check` with the same arguments | Array gave `E(32,1705032704,none)`, calls `[]`. The check gave `E(32,6000000000,ArithmeticException)` | Both calls gave `E(32,6000000000,ArithmeticException)`. Array calls `[]` |
| 551.5 · List with capacity three | `E(32,36,none)` | Initial size 0, add returned true, index 0 held `x`, final size 1 |
| 551.6 · Same list operations with capacity two | Initial size 0, add returned true, index 0 held `x`, final size 1 | Initial size 0, add returned true, index 0 held `x`, final size 1 |
| 551.7 · Three slots at width 12 | `E(32,36,none)`, calls `[]` | `E(32,3,none)`, calls `[]` |
| 551.8 · Only the documented property set to 32, then `byteArray(33)` | Returned a byte array of length 33 | Returned a byte array of length 33 |

The two six-billion-byte histories used pre-created arrays with three or four actual slots. The charge came from the declared width. In 551.4 the unchanged public check supplied the exact product on both revisions. In 551.7 the landing's ordinary rejection reported an element count, while its overflow rejection reported bytes. For 551.8, setting only `org.apache.commons.imaging.common.mylzw.AllocationChecker` allowed the 33-byte call on both revisions. The documented configuration mismatch predates this merge. [Allocator change-plan results](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/pins/change-plan/result.json) · [Fresh initialization result](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/documented-property/change-plan/result.json)

## What the attached test JAR delivered

The consumer opened each pin's `commons-imaging-1.0.0-alpha7-SNAPSHOT-tests.jar` and called `JarFile.getJarEntry` with the full name shown. The parent classifier SHA-256 was `6d8a399709e11d5b8f227a63051070eb2406c83db6938a530a48acb23c8d0bb3`. The landing classifier SHA-256 was `5b9835f26177d47e12d71f9e2cf3d3985aa0482802d92b68d78cf6a3442002b3`. [Archive identities and four lookups](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/archive-lookups.json) · [Classifier change-plan results](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/attached-tests/change-plan/result.json)

| Claim and member | Parent | Landing |
|---|---|---|
| 551.9 · `org/apache/commons/imaging/common/AllocatorTest.class` | Absent from the identified archive | Present as a file |
| 551.10 · `org/apache/commons/imaging/common/RationalNumberTest.class` | Present as a file | Present as a file, identical member SHA-256 |

## First failed operation

During initial registration, `project-setup` asked for the ordered runtime classpath. The subsequent handoff used the order from the `caller-runtime` receipt and the classifier from `attached-test-jar`. During the first proof job, the shared worker then tried to open `jars/fix/commons-imaging-1.0.0-alpha7-SNAPSHOT.jar` for hashing and raised `FileNotFoundError`. The classifier build had staged that file under `jars/fix/main/`. The case adapter recovered both pins from the setup's declared paths and matched the SHA-256 of every selected JAR before the callers ran. The first operation and the successful measurements belong to the same job. [First-stop receipt](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/first-stop.json) · [Classifier readiness receipt](../../../../../readiness/receipts/2cac701336aad011ba5d5e20e5f986d75c6dfd8a6be5a9168fb69381e8b994d6.json) · [Case adapter](public/adapter/review.py)

## Scope and maintainer question

All ten finite change-plan predictions agreed with the independent original-JVM readbacks on both revisions, including the three unchanged controls. The general allocation guarantee over all counts and widths remains open. Both overflow fixtures were rejected on the parent, so the evidence for them establishes a change in diagnostics. Actual JVM object footprint also remains unmeasured. The classifier results establish delivery of the two named class files. [Qualification by deployment and claim](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/change-plans.json)

Should the list budget retain the parent's fixed 24-byte allowance? With that allowance, capacity three costs 36 and landing admission is a policy regression. Under a per-slot budget, three slots cost 12 and admission is consistent with the policy. The observed change in admission holds under either interpretation. [Registered list claim and control](plan.json)

## Original inputs and controls

The parent is `a85663ccd025ffaf487f1e651a6429568eb46d0a` and the landing is `ff516035f24a8b791fd612c11e8f7ac613d3e665`. They are the merge's first parent and the landed merge. The two main JARs both have the Maven version `1.0.0-alpha7-SNAPSHOT`. Their SHA-256 digests are `772a8df893f7b413b2a512873fdf08e7aa90182eed8a6a76780b08cece21c76a` and `5366776f46b38e751ba0e6ff8ae0e9aa3a1b521e2551647e184ad9b13b74239f`, respectively. The observation classpath follows the main JAR with Commons IO 2.22.0 and Commons Lang 3.20.0 in that order. The setup pinned both Git trees by commit ID. Neither signing key was available to the pin job. [Comparison](comparison.json) · [Input lock](../../../../../setups/pr-commons-imaging-551-f04bd1e4ad54/input-lock.json) · [Original launch order](original-deployment.json)

The runtime and checker roles use the `caller-runtime` receipt. The compile role uses `attached-test-jar`, which packaged each revision's own test tree with Maven 3.10.0. All three roles select Eclipse Adoptium 21.0.13+9-LTS by its tree digest. The recorded JVM observations use a fresh process for every input. For 551.1–551.7 the caller sets `org.apache.commons.imaging.common.Allocator=32` before initialization. For 551.8 it clears that property and sets only the Javadoc key to 32. The archive consumer locates its classifier through a third, unchanged class, `RgbBufferedImageFactoryTest`. This keeps the source of the archive independent of both member lookups. [Role and claim registration](plan.json) · [Caller](public/caller/PublicCaller.java) · [Verified task inventories](handoff.json)

The primitive-array control (551.3) exercises equality and rejection through the unchanged `intArray` entry point. The list control (551.6) uses capacity two with the same append and readback as capacity three. The classifier control (551.10) looks up the existing `RationalNumberTest.class` in the same archive as 551.9. The independent bases and falsifiers for all ten claims were frozen before measurement. [Frozen questions](assembly/cc51f1034e82ad97b6db1208e7e2bacabc3a01331b096a6204ada1f29c941704/questions.json) · [Executable predictions](public/comparison.json)

## Upstream tests

The setup's landed test job recorded two tests, both passing, in `AllocatorTest`. The original parent build ran zero because its test tree lacked that class. A separate attempt to run the landed tests on the parent ended with a Surefire fork reporting `OutOfMemoryError: Java heap space`, build exit 1 and zero reported tests. The landed test count therefore supplies no parent test verdict. [Landed test log](../../../../../results/2026/12/03/20261203-224444-pr-commons-imaging-5-pr-551-landed-tests-85d72682/logs/1-fix.log) · [Parent build log](../../../../../results/2026/12/03/20261203-224444-pr-commons-imaging-5-pr-551-landed-tests-85d72682/logs/2-parent.log) · [Transplant attempt](../../../../../results/2026/12/03/20261203-224444-pr-commons-imaging-5-pr-551-landed-tests-85d72682/logs/3-transplant.log)

## Earlier evidence and fixtures

For 551.1–551.8 the recording factory, primitive-array boundary, list history and property fixtures were written for these pins. For 551.9–551.10 the `JarFile` consumer and its two member names were registered here. No earlier allocator or archive observation was reused. Example 433's TIFF caller and the #558 dependency comparison concern other revisions and supply none of these inputs. [Earlier-work lookup](../../../../../../llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.earlier-work.json) · [Project caller](public/caller/PublicCaller.java)

The case adapter follows Commons Collections #731's handling of the classifier staging paths and its per-deployment change-plan check, available at workflow revision `3e9e144bc0eda767df4ba23435164704c8da9c6b`. The shared tracer and `UpgradeProbe` were taken from the workflow base `c0cad4d018811e3cd968c51db7e3191eb2f9d6a5`. The plan pins their digests. All product JARs, member inventories and runtime dependencies come from the #551 setup for this exact comparison. [Earlier adapter](../../../commons-collections/731/b76ec29cbf3b5659de244fe643b4875726a8fa49-b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb/public/adapter/review.py) · [Tracer](../../../../../../verification/experiments/java-pr-fast-follow/measure.py) · [Setup record](../../../../../setups/pr-commons-imaging-551-f04bd1e4ad54/setup-record.md)
