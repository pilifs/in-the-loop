# Scope and provenance of the singleton scores

The comparison uses parent `52c1e545be7c0c0fad766e4133a055706f4a222d` and landing `14657580972a27e504d08c1057699aaa31e0e6bc`. The lock pins the Git trees by commit ID. The batch lacked the keys to verify their signatures. Maven 3.10.0 built both root modules with Java release 8 on Temurin 21.0.13+9-LTS. The same JDK supplies the compiler and launchers. The setup’s landed-tests job counted 886 executions. [Input lock](../../../../../../../setups/pr-commons-text-770-f21c1d94a919/input-lock.json) · [Member setup](member-setup.md)

| Registered histories | Earlier material used on these pins |
|---|---|
| q1–q3 and accent-score-is-zero | The one-character accent, the same-receiver variation, the equal ASCII call and the selector-zero predicate are new callers. The sibling supplied the registrations. [Sibling plan](../single-character/plan.json) |
| q4, q5 and q8 | The original comparison supplied the generic singleton fixture, overlapping-edit witness and unequal ASCII control. The current caller measures them alongside q1. [Original caller](../../public/caller/PublicCaller.java) |
| q6 and q7 | The packaged-provider reader is byte-for-byte the original comparison’s Java source. It verifies the JUnit parameters archive, reads every selected tuple in provider order, and reads the two first tuples separately. [Original reader](../../public/caller/org/apache/commons/text/similarity/PackagedDistanceCases.java) |

The shared setup’s caller-runtime producer supplied the per-pin main archive inventory and runtime closure. The attached-test-jar producer supplied the paired main and tests archive inventories and ordered test dependencies. Its offline package step runs inside the review job to stage the original archives for that job. The main deployment loads Commons Text followed by Commons Lang 3.20.0. The fixture deployment loads the tests archive, its matching main archive, then all 32 registered test dependencies. [Producer jobs and archive member inventories](handoff.json) · [Ordered classpaths and SHA-256 digests](public/runtime.json)

| Defining archive member | Parent SHA-256 | Landed SHA-256 |
|---|---|---|
| Main JAR, DamerauLevenshteinDistance.class | `9a158f753f4eabd00623c170dd2c8e75516fbaa19725672c3c2e1df77233e959` | `6892f393138ba8700f52053641d1a34b0457983dfa096bf6f64ff47c5a58a601` |
| Tests JAR, DamerauLevenshteinDistanceTest.class | `fb1444a9a3d845b0b8035c8da6c893126c6bb1e93e547c0fab50309912245640` | `08aaaf0e5645ea2c08658c621ab08342a2c5d9500c3990659cbe7a1ef973403f` |

The claim about unrestricted distance uses a two-edit witness. Transposing C and A yields AC, then inserting B yields ABC. A single insertion preserves the order of the original characters, so two edits are necessary. The plan records the contract question separately. The finite results concern the registered inputs and this JVM. Arbitrary UTF-16 sequences, generic element types and thresholds remain open.

## Integer scores and archive readbacks

The original JVM returned **3 on each revision** for `apply("CA", "ABC")`. The equal accented singleton changed from **1 to 0**. The next call on the same receiver changed only the right accent and returned **1** on each revision. [All sixteen readbacks](runs/20261211-221252-pr-commons-text-770-review-5d37589d/observations.json)

| Unlimited public call | Parent | Landing |
|---|---:|---:|
| `apply("é", "é")` | 1 | 0 |
| `apply("é", "è")` after the equal call | 1 | 1 |
| `apply("a", "a")` | 0 | 0 |
| Two singleton inputs with separately allocated equal String values | 1 | 0 |
| `apply("CA", "ABC")` | 3 | 3 |
| `apply("a", "b")` | 1 | 1 |

The parent tests JAR yielded an empty non-ASCII selection. The landing yielded all five registered rows in order. Both limited and unlimited providers retained their first empty-to-test tuple. For every trial, the JVM observer checked the defining archive of the registered provider. The executed archive digests matched the setup inventories, which bind the class member digests above. [Executed deployment](runs/20261211-221252-pr-commons-text-770-review-5d37589d/runtime.json) · [Setup archive inventory](handoff.json)

At selector zero the independent Boolean readbacks were false on the parent and true on the landing. The first native attempts reported a violation and a verification candidate respectively at unwind 32 and maximum array length 96. [Parent native receipt](runs/20261211-221252-pr-commons-text-770-review-5d37589d/native-parent.json) · [Landing native receipt](runs/20261211-221252-pr-commons-text-770-review-5d37589d/native-fix.json)

The first publication stopped when it tried to reopen the classifier producer’s inventory in this phase checkout. The publisher recovered after reading the six original inventory files from the shared setup, each checked against its recorded SHA-256 and handoff contents. [First publication stop](first-publication-stop.json)

## Where independent qualification stopped

The parent-first job completed its numbered target and reproduced the selector-zero counterexample on the original JVM. Its next operation compared the inventory of independently compiled caller classes with the first native attempt. The project worker keyed that first inventory by filename and the numbered target inventory by JAR member path. The nested package of the unchanged fixture reader gives those keys different spellings. The parent attempt stopped at `the parent target compiled different caller bytecode` before dispatching the landing. [Parent-first registration](qualification/parent-first-target.json) · [First failed operation](runs/20261211-221252-pr-commons-text-770-review-835374d8/execution.json) · [Worker comparison](../../../../../../../../llm-dlc/tools/project_worker.py)

The follow-up ran the landed target first. Each numbered target completed its bounded native check and independent JVM replay. Both used selector 0, unwind 32, maximum array length 96, Temurin 21.0.13+9-LTS and the original main-JAR-first deployment. The parent target reproduced its counterexample. The landed target established the predicate non-vacuously.

| Revision | Predicate at 0 | Direct accent score | ASCII equal, unequal | Numbered target conclusion | Receipts |
|---|---|---:|---|---|---|
| parent | false | 1 | 0, 1 | refuted | [Target](runs/20261211-221252-pr-commons-text-770-review-835374d8/receipts/equal-accent-zero-parent/20261211T231407Z-450637f9/result.json) · [Independent JVM](runs/20261211-221252-pr-commons-text-770-review-835374d8/receipts/equal-accent-zero-parent/20261211T231407Z-450637f9/records/execution.json) |
| fix | true | 0 | 0, 1 | established | [Target](runs/20261211-221252-pr-commons-text-770-review-8868a867/receipts/equal-accent-zero-fix/20261211T232343Z-af3015d0/result.json) · [Independent JVM](runs/20261211-221252-pr-commons-text-770-review-8868a867/receipts/equal-accent-zero-fix/20261211T232343Z-af3015d0/records/execution.json) |

Both independent compiles produced the same caller JAR, SHA-256 `52a6cd63ffdc83ac1a1a9ac7da739d27cec46486c84e20f38d0517e962a15362`. The entry class digest on both matched the first native receipts, `f38160aad68224d1fe56b6a72720b71b4c8e7d7285fee41a91cc98cf92cf76d9`. The landed JVM read all three caller member digests. Matching each member by its unique filename reproduced **all three** digests in both first native receipts. Only the key for `org/apache/commons/text/similarity/PackagedDistanceCases.class` changes when the package path is included. The target controls also confirmed that the pinned JVM boxed the accented unit separately on each read.

The shared workflow stopped at this inventory comparison on both sides, after each target wrote its result. The published formal obligation therefore stays open at the step that binds the first candidate to its numbered target. The two target receipts above retain their individual conclusions. The bounded predicate concerns the single registered selector and makes no claim about other inputs. [Landed failed operation](runs/20261211-221252-pr-commons-text-770-review-8868a867/execution.json) · [Landed-first registration](caller-target.json)
