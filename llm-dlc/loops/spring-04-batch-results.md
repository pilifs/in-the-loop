# Spring Batch · Failure recovery, checkpoints and callback order

**All ten changes met their primary predictions.** The 41 requested histories produced 28 changed outcomes and 13 stable ones, including all ten independent controls. Two additional histories tested exception retention and manager reuse. All 86 observations across the 43 histories matched the registered predictions, including the predicted failures.

| Finding | What both revisions did | Candidate |
|---|---|---|
| [J02.5 · Replace an exit code](../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/evidence-notes.md) | Dropped the original exception while retaining the description. | `RC-352996179f` |
| [J02.6 · Append a description](../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/evidence-notes.md) | Dropped the original exception while retaining the exit code. | `RC-5481539ce2`, supplemental |
| [J07.5 · Reopen after a successful close](../../verification/projects/spring-projects/spring-batch/5540/c15bfcea73563f46fa030e1e978c50666b422019-2c02bb783ae8461c697ce47c1966a8da01ef2278/evidence-notes.md) | When the second acquisition failed, cleanup invoked close a second time on the old manager. | `RC-75fcad9b1e`, supplemental |

The two status methods promise to preserve the other properties. [VF-065 entry 34](../../verification/findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report) keeps the reproduction for the user to report or dismiss. The change to `and` fixes a different problem.

**One maintainer question remains** (`RC-8d19d47a6c`). May cleanup call close on a manager released in the previous lifecycle? If each successful acquisition permits one close, J07.5 violates that contract. If repeated closes are permitted, this trace alone establishes no adverse provider effect.

These are finite original-JVM observations. J01–J08 used the full selected modules. J09 and J10 ran the original readers compiled from a subset of their pinned sources. Their complete Gradle deployments remain open. There is no strict bounded proof or symbolic counterexample. Each linked review retains both sides, the control, an alternative each observation distinguishes and the outcome of each attempt.

[Brief](spring-04-batch.md) · [Ordered comparisons](../../verification/project-submissions/cc7eebdef84d126118102cfa7d094da0761a5fa1aebf2ab05368f1278f6e533e/20452c18347c9f1dfe1b3f43a955f2fe81ef55b0a28274caf68bcc5c69f69c9b.json) · [Input lock](../../verification/setups/spring-04-batch/input-lock.json) · [Setup record](../../verification/setups/spring-04-batch/setup-record.md) · [Observation jobs](../../verification/batches/spring-04-batch-observations.json)

## J01 · #5050 rejects unnamed parameters

`b848638e5798` → `d6ce9f60c3b8` · [Review](../../verification/projects/spring-projects/spring-batch/5050/b848638e5798a19d847798891b586908426487b0-d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/5050/b848638e5798a19d847798891b586908426487b0-d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/5050/b848638e5798a19d847798891b586908426487b0-d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/5050/b848638e5798a19d847798891b586908426487b0-d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/5050/b848638e5798a19d847798891b586908426487b0-d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/runtime.json)

| Case | Call | Parent | Landing |
|---|---|---|---|
| J01.1 | Null name, value `v`, identifying | Record with null name and flag true | Name error |
| J01.2 | Same with flag false | Record with null name and flag false | Name error |
| J01.3 · Control | Name `p`, value `v` | `(p,v,String.class,true)` | Same record fields |
| J01.4 | Three arguments, name `p` and null value | Name error | Value error |

Both diagnostics are `IllegalArgumentException` with no cause. The exact messages are `name must not be null` and `value must not be null`. Testing only rejection would miss the change in J01.4. Other component types, null types and persistence remain open.

**Reuse.** Fresh fixture and caller. No earlier project result reused. The class check pins the [first caller digest](../../verification/projects/spring-projects/spring-batch/5050/b848638e5798a19d847798891b586908426487b0-d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/runs/20261215-000136-spring-04-batch-obse-j01-5fd500d7/observations.json) from the job built at `aad0ecde59df`. [Provider checks](../../verification/projects/spring-projects/spring-batch/5050/b848638e5798a19d847798891b586908426487b0-d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/evidence-notes.md).

## J02 · #5367 preserves the earlier result but still loses exceptions on copy

`2dd83d7342fe` → `c91b8ac7b34b` · [Review](../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/runs/20261215-000136-spring-04-batch-obse-j02-29565841/runtime.json)

`a` and `b` both start with code `FAILED` and description `d`. Only `b` has a failure. The caller compares exception references within each JVM. The letters `e` and `f` denote distinct instances.

| Case | Call | Parent | Landing |
|---|---|---|---|
| J02.1 | `a.and(b)` | Result, a and b carry e | Result and b carry e, a stays clear |
| J02.2 | `b.and(a)` | Result and b carry e, a stays clear | Same |
| J02.3 · Control | `a.and(null)` | Same a with no exception | Same a with no exception |
| J02.4 | Combine a with b, then a with a fresh twin carrying f | First result changes from e to f. Second carries f. | First keeps e. Second carries f. |
| J02.5 · Remaining defect | `b.replaceExitCode("STOPPED")` | STOPPED, d, null | STOPPED, d, null |
| J02.6 · Supplemental defect | `b.addExitDescription("detail")` | FAILED, `d; detail`, null | FAILED, `d; detail`, null |

The equal descriptions matter. They let the parent return the receiver from an intermediate operation and then mutate it. In the last two rows the original b still holds e. Both copy methods promise to preserve other properties. [Minimal reproduction and code paths](../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/evidence-notes.md). The changed sample `LocalChunkingJobConfiguration` and combinations with different severities remain unexamined.

**Reuse.** Fresh fixture and caller. No earlier project result reused.

## J03 · #5393 distinguishes a missing boxed integer from zero

`899411a7bfc4` → `5ef9af379755` · [Review](../../verification/projects/spring-projects/spring-batch/5393/899411a7bfc4da01ed8260c7c709c61d1488deac-5ef9af379755ce6d5ec34945e72f98cc085f3a13/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/5393/899411a7bfc4da01ed8260c7c709c61d1488deac-5ef9af379755ce6d5ec34945e72f98cc085f3a13/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/5393/899411a7bfc4da01ed8260c7c709c61d1488deac-5ef9af379755ce6d5ec34945e72f98cc085f3a13/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/5393/899411a7bfc4da01ed8260c7c709c61d1488deac-5ef9af379755ce6d5ec34945e72f98cc085f3a13/runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/5393/899411a7bfc4da01ed8260c7c709c61d1488deac-5ef9af379755ce6d5ec34945e72f98cc085f3a13/runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/runtime.json)

| Case | Named fields | Parent | Landing |
|---|---|---|---|
| J03.1 | Empty id, name foo | Rejects id | `User(null,foo)` |
| J03.2 | Same pairs with name first | Rejects id | `User(null,foo)` |
| J03.3 · Control | id `0`, name foo | `User(0,foo)` | `User(0,foo)` |
| J03.4 | Reuse the mapper on `7` then empty | Keeps `User(7,foo)` and rejects the second id | Keeps the first record and creates a distinct `User(null,foo)` |

The rejection was `IllegalArgumentException` with no cause and the message `Cannot convert field 'id' to required type 'java.lang.Integer'`. The two field orders distinguish name-based mapping from a positional interpretation. Primitive components and malformed nonempty numbers remain open.

**Reuse.** Fresh fixture and caller. No earlier project result reused.

## J04 · #4885 detects competing mappers before reading

`673cfe3013cc` → `c329b9fd9b45` · [Review](../../verification/projects/spring-projects/spring-batch/4885/673cfe3013ccc3f73df4b05f894bb5e1ece48f06-c329b9fd9b4559ad1bc952119718994933db5817/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/4885/673cfe3013ccc3f73df4b05f894bb5e1ece48f06-c329b9fd9b4559ad1bc952119718994933db5817/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/4885/673cfe3013ccc3f73df4b05f894bb5e1ece48f06-c329b9fd9b4559ad1bc952119718994933db5817/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/4885/673cfe3013ccc3f73df4b05f894bb5e1ece48f06-c329b9fd9b4559ad1bc952119718994933db5817/runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/4885/673cfe3013ccc3f73df4b05f894bb5e1ece48f06-c329b9fd9b4559ad1bc952119718994933db5817/runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/runtime.json) · [EW-1](../../verification/projects/spring-projects/spring-batch/4885/673cfe3013ccc3f73df4b05f894bb5e1ece48f06-c329b9fd9b4559ad1bc952119718994933db5817/public/caller/LineHistory.java)

| Case | Setter order | Parent | Landing |
|---|---|---|---|
| J04.1 | Target then custom | `A`, EOF, zero custom calls | Build rejection |
| J04.2 | Custom then target | `A`, EOF, zero custom calls | Build rejection |
| J04.3 · Control | Target only | `A`, EOF | `A`, EOF |
| J04.4 | Custom only | `custom`, EOF, one custom call | Same |

The landed builder threw `IllegalStateException` with no cause and the message `Either a TargetType or FieldSetMapper can be set, can't be both.` Both rejected histories stopped before opening, tokenization or custom mapping. Every successful history opened, tokenized the one line, read to EOF and closed. The alternative whole-line mapper branch remains open.

**Reuse.** Shared EW-1 with J10 at `59e445c22354`. The Maven adapter supplies a tokenizer and competing field mappers. No earlier verdict was reused.

## J05 · #5046 forwards the actual update context

`114f0f3148f6` → `63c970d41350` · [Review](../../verification/projects/spring-projects/spring-batch/5046/114f0f3148f6e0225b960343029dec5994645838-63c970d413508552a9c01cfeb34efa7ae4d20c1d/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/5046/114f0f3148f6e0225b960343029dec5994645838-63c970d413508552a9c01cfeb34efa7ae4d20c1d/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/5046/114f0f3148f6e0225b960343029dec5994645838-63c970d413508552a9c01cfeb34efa7ae4d20c1d/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/5046/114f0f3148f6e0225b960343029dec5994645838-63c970d413508552a9c01cfeb34efa7ae4d20c1d/runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/5046/114f0f3148f6e0225b960343029dec5994645838-63c970d413508552a9c01cfeb34efa7ae4d20c1d/runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/runtime.json)

| Case | Delegate and input | Parent events | Landing events |
|---|---|---|---|
| J05.1 | Stream, `a, bbb` | write(1,3) | open(c), write(1,3), update(c), close |
| J05.2 | Stream, `bbb, a` | write(3,1) | open(c), write(3,1), update(c), close |
| J05.3 · Control | Plain writer, `a, bbb` | write(1,3) | write(1,3) |
| J05.4 | Stream, open with c and update with d | write(1,3) | open(c), write(1,3), update(d), close |

In J05.4 both contexts stayed empty on the parent. On the landing only d had `seen=2`, computed from the actual chunk. The trace uses object identity to distinguish the two initially empty contexts. The control considers the downstream calls. No step transaction, rollback or restart was involved.

**Reuse.** Fresh fixture and caller. No earlier project result reused.

## J06 · #5282 preserves the opening failure through cleanup

`ed3b2a9f55f8` → `28b7509e25bc` · [Review](../../verification/projects/spring-projects/spring-batch/5282/ed3b2a9f55f811ce7b589559150a16626633c44e-28b7509e25bc29282a7eafc66efd51f174670457/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/5282/ed3b2a9f55f811ce7b589559150a16626633c44e-28b7509e25bc29282a7eafc66efd51f174670457/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/5282/ed3b2a9f55f811ce7b589559150a16626633c44e-28b7509e25bc29282a7eafc66efd51f174670457/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/5282/ed3b2a9f55f811ce7b589559150a16626633c44e-28b7509e25bc29282a7eafc66efd51f174670457/runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/5282/ed3b2a9f55f811ce7b589559150a16626633c44e-28b7509e25bc29282a7eafc66efd51f174670457/runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/runtime.json)

| Case | Call | Parent | Landing |
|---|---|---|---|
| J06.1 | Gson, acquisition fails | Open throws e. Close throws NPE. | Open throws e. Close returns. |
| J06.2 | Jackson 3, same failure | Open throws e. Close throws NPE. | Open throws e. Close returns. |
| J06.3 · Control | Each provider on `[]` | Opens, reads null and closes the stream | Same |
| J06.4 | Each provider inside `JsonItemReader` | Open wraps e. Close wraps NPE. | Open wraps e. Close returns. |

Each resource recorded one acquisition attempt. The caller caught open and close separately. `e` is the identical `IOException` the resource threw, NPE is `NullPointerException`, and the wrapper is `ItemStreamException`. The control reads the stream's final state without requiring a particular number of nested close calls. The evidence excludes malformed JSON and failures after acquisition.

**Reuse.** Fresh fixture and caller. No earlier project result reused. The class check pins the [first caller digest](../../verification/projects/spring-projects/spring-batch/5282/ed3b2a9f55f811ce7b589559150a16626633c44e-28b7509e25bc29282a7eafc66efd51f174670457/runs/20261215-000136-spring-04-batch-obse-j06-20257527/observations.json) from the job built at `aad0ecde59df`. [Provider checks](../../verification/projects/spring-projects/spring-batch/5282/ed3b2a9f55f811ce7b589559150a16626633c44e-28b7509e25bc29282a7eafc66efd51f174670457/evidence-notes.md).

## J07 · #5540 permits retry after a failed first open

`c15bfcea7356` → `2c02bb783ae8` · [Review](../../verification/projects/spring-projects/spring-batch/5540/c15bfcea73563f46fa030e1e978c50666b422019-2c02bb783ae8461c697ce47c1966a8da01ef2278/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/5540/c15bfcea73563f46fa030e1e978c50666b422019-2c02bb783ae8461c697ce47c1966a8da01ef2278/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/5540/c15bfcea73563f46fa030e1e978c50666b422019-2c02bb783ae8461c697ce47c1966a8da01ef2278/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/5540/c15bfcea73563f46fa030e1e978c50666b422019-2c02bb783ae8461c697ce47c1966a8da01ef2278/runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/5540/c15bfcea73563f46fa030e1e978c50666b422019-2c02bb783ae8461c697ce47c1966a8da01ef2278/runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/runtime.json)

| Case | History | Parent | Landing |
|---|---|---|---|
| J07.1 | Close an initialized, unopened reader | Wrapped NPE, no manager calls | Normal, no manager calls |
| J07.2 | Acquisition one throws e, then close | Wrapped e, then wrapped NPE | Wrapped e, then normal close |
| J07.3 · Control | Open and close | create(m1), close(m1) | Same |
| J07.4 | Retry J07.2 on the same reader with a working factory | Wrapped illegal-state error before another factory call | create(m2), close(m2), both operations return |
| J07.5 · Supplemental | Open, close, then fail acquisition two and clean up | Two close calls on m1 | Two close calls on m1 |

All wrappers are `ItemStreamException`. The injected `IllegalStateException` is compared by identity. On J07.4 the parent's retry cause is a different exception. A null guard that skipped the superclass reset would have left that retry broken.

J07.5 starts with a real successful acquisition through the recording factory. The second acquisition throws before assigning a new manager. Both versions still call the old manager again. [Trace and contract question](../../verification/projects/spring-projects/spring-batch/5540/c15bfcea73563f46fa030e1e978c50666b422019-2c02bb783ae8461c697ce47c1966a8da01ef2278/evidence-notes.md). A recording proxy accepted both closes. No reader query ran. Provider reactions, transactions and database effects remain open.

**Reuse.** Fresh fixture and caller. No earlier project result reused.

## J08 · #5532 finds each skip annotation independently

`980f8ccd7a43` → `abb16b8b7958` · [Review](../../verification/projects/spring-projects/spring-batch/5532/980f8ccd7a4371108a890c1ee9204cdac7370b2e-abb16b8b795846ce2f7661636e23bc3b19e3de98/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/5532/980f8ccd7a4371108a890c1ee9204cdac7370b2e-abb16b8b795846ce2f7661636e23bc3b19e3de98/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/5532/980f8ccd7a4371108a890c1ee9204cdac7370b2e-abb16b8b795846ce2f7661636e23bc3b19e3de98/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/5532/980f8ccd7a4371108a890c1ee9204cdac7370b2e-abb16b8b795846ce2f7661636e23bc3b19e3de98/runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/5532/980f8ccd7a4371108a890c1ee9204cdac7370b2e-abb16b8b795846ce2f7661636e23bc3b19e3de98/runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/runtime.json)

| Case | Tokens and listener | Parent callbacks | Landing callbacks |
|---|---|---|---|
| J08.1 | R, P, W with all annotations | None | read(R), process(P,P), write(W,W) |
| J08.2 | W, P, R with all annotations | None | write(W,W), process(P,P), read(R) |
| J08.3 · Control | A, B with all annotations | None | None |
| J08.4 | R, P, W in three fresh steps with one annotation each | None in each step | Only read(R), only process(P,P), only write(W,W), respectively |

Every step finished `COMPLETED`. Every failing sequence skipped once per phase, wrote no successful item and reported three skips. The control wrote A then B with zero skips. A phase's final argument above is the exception message. Reversing the tokens reverses callback order. Each single-method listener worked without the other two. This covers a sequential chunk size of one and an in-memory repository.

**Reuse.** Fresh fixture and caller. No earlier project result reused.

## J09 · #3682 resumes on a different reader

`0ecc0521908a` → `b9fa9c378678` · [Review](../../verification/projects/spring-projects/spring-batch/3682/0ecc0521908a9892e4e18e09cee20dfd20580871-b9fa9c37867829762e61e499c1d16a20b1c9e9c9/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/3682/0ecc0521908a9892e4e18e09cee20dfd20580871-b9fa9c37867829762e61e499c1d16a20b1c9e9c9/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/3682/0ecc0521908a9892e4e18e09cee20dfd20580871-b9fa9c37867829762e61e499c1d16a20b1c9e9c9/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/3682/0ecc0521908a9892e4e18e09cee20dfd20580871-b9fa9c37867829762e61e499c1d16a20b1c9e9c9/runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/3682/0ecc0521908a9892e4e18e09cee20dfd20580871-b9fa9c37867829762e61e499c1d16a20b1c9e9c9/runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/runtime.json)

| Case | Input and name | Parent | Landing |
|---|---|---|---|
| J09.1 | 1, 2 unnamed | Open fails, empty context | Reads 1, default count 1 |
| J09.2 | 2, 1 unnamed | Open fails, empty context | Reads 2, default count 1 |
| J09.3 · Control | 1, 2 with `importA` | Reads 1, only `importA.read.count=1` | Same |
| J09.4 | Reopen the original resource on a fresh unnamed instance | No checkpoint | Reads 1, saves count 1, closes. Second reader returns 2 then EOF and closes. |

The parent threw `IllegalArgumentException` for a missing key prefix with no cause. Cleanup returned on both sides. The caller queried `JsonItemReader.read.count` literally, kept the context through close and passed that object to the second reader. The reversal keeps the checkpoint count independent of the first id. [Exact source coverage and blocked full build](../../verification/projects/spring-projects/spring-batch/3682/0ecc0521908a9892e4e18e09cee20dfd20580871-b9fa9c37867829762e61e499c1d16a20b1c9e9c9/evidence-notes.md).

**Reuse.** Fresh fixture and caller. No earlier project result reused. The class check pins the [first caller digest](../../verification/projects/spring-projects/spring-batch/3682/0ecc0521908a9892e4e18e09cee20dfd20580871-b9fa9c37867829762e61e499c1d16a20b1c9e9c9/runs/20261215-000136-spring-04-batch-obse-j09-7b410e43/observations.json) from the job built at `59e445c22354`.

## J10 · #733 retains a hash-prefixed line in both positions

`5ee6699ce319` → `e5855c7e6bfb` · [Review](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/review.md) · [Plan](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/plan.json) · [Caller](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/runtime.json) · [EW-1](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/public/caller/LineHistory.java)

| Case | Setup | Parent mapper trace | Landing mapper trace |
|---|---|---|---|
| J10.1 | Empty prefixes, `#A` first | (B,2) | (#A,1), (B,2) |
| J10.2 | Empty prefixes, `#A` last | (B,1) | (B,1), (#A,2) |
| J10.3 · Control | Prefix `#`, original order | (B,2) | (B,2) |
| J10.4 | Omit prefixes and compare with a fresh empty list | (B,2) in each | (#A,1), (B,2) in each |

Every mapper result was returned in order, followed by EOF and a successful close. The filtered first line still counted toward the physical line number. The direct reader's defaults and other line endings remain open. [Exact source coverage and blocked full build](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/evidence-notes.md).

**Reuse.** Shared EW-1 with J04 at `aad0ecde59df`. The JDK 8 adapter supplies a line mapper and prefix settings. No earlier verdict was reused. The class check pins the [first caller digest](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/runs/20261215-000136-spring-04-batch-obse-j10-8cdb6be1/observations.json) from the job built at `59e445c22354`.

## Inputs and coverage limits

The ten parent and landing pairs come from the [brief](spring-04-batch.md). All ten routing digests matched the pinned changes. Each landing named the supplied parent as its sole parent. The mirror did not retain submitted heads. Seven of twenty Batch commits had verified signatures. Thirteen were unsigned and pinned by Git object ID. The [initial setup](spring-04-batch-setup.md) at `e1514b7bc219` supplied the first eight deployments and the original stops for J09 and J10.

| Case | Temurin | Build | Entries per side | Parent tests | Landing tests | Landing tests on parent code |
|---|---|---|---:|---:|---:|---|
| J01 | 17 | Maven 3.8.6 | 33 | 6 | 9 | 2 failures |
| J02 | 25 | Maven 3.9.9 | 33 | 37 | 35 | 35 passed |
| J03 | 25 | Maven 3.9.9 | 69 | 4 | 5 | 1 error |
| J04 | 21 | Maven 3.8.6 | 70 | 25 | 26 | 1 failure |
| J05 | 21 | Maven 3.8.6 | 69 | 3 | 5 | Did not compile |
| J06 | 25 | Maven 3.9.9 | 69 | 14 | 14 | 14 passed |
| J07 | 25 | Maven 3.9.9 | 67 | Build only | 2 | 1 failure |
| J08 | 25 | Maven 3.9.9 | 32 | 16 | 17 | 1 failure |
| J09 | 8 | Source subset, Gradle 6.0.1 dependencies | 6 | — | — | — |
| J10 | 8 | Source subset, Gradle 4.10.3 dependencies | 7 | — | — | — |

The [setup tasks](../../verification/batches/spring-04-batch.json) recorded 105 parent and 113 landing tests without failures on their own code. The last column describes a separate transplant. J02's landed tests passed on the parent even though a retained result changed. J05 needed a caller using only the shared interfaces. J06 added no tests and the neighboring tests passed on both implementations. J07's parent lacked the new test class. The public callers ran independently of those tests.

**Runtime conditions.** Both sides of each pair used the same external libraries in the same positions. All 910 classpath positions were checked. The toolchains were Temurin 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS and 8u512. The exact compiler and launcher trees are registered in each plan. The runtime includes the sibling infrastructure JAR on J01, J02 and J08. Across 13 archive pairs, 5,519 member names matched. Fifteen class files differed by digest, including nested classes. This count gives no measure of branch coverage.

- J01 used Spring Framework 7.0.0-SNAPSHOT rebuilt at `830f846766e8`. Each side verified the same tree. The published historical snapshot bytes remain unknown.
- Spring Core on J02 and J03 was `7.0.7-20260416.214440-72`, on J04 `7.0.0-20251113.091409-1122`, on J05 `7.0.0-M9`, on J06 `7.0.8-20260608.164224-52` and on J07 and J08 `7.1.0-20261113.124602-603`. The last two also used Micrometer Core `1.18.0-20261116.155816-313`. These are the inputs available during setup. Historical CI could have used different snapshots.
- J09 and J10 could not resolve `io.spring.gradle:spring-io-plugin:0.0.5.RELEASE`. The released-input matcher stopped at the mirror lookup in its empty job home before comparing any candidate. The [supplemental task](../../verification/setups/spring-04-batch/reader_sources.py) at `3755f425b480` compiled the original reader roots and transitive Batch sources using javac 8. J09 used Spring Core 5.2.4.RELEASE for the snapshot default and Jackson 2.10.1. J10 used Spring Context 5.2.0.RELEASE. Neither deployment included external Batch classes.
- The earlier-work lookup found the shared builder source path in J04 and J10. Their byte-array reader history is identical at [J04](../../verification/projects/spring-projects/spring-batch/4885/673cfe3013ccc3f73df4b05f894bb5e1ece48f06-c329b9fd9b4559ad1bc952119718994933db5817/public/caller/LineHistory.java) (`aad0ecde59df`) and [J10](../../verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/public/caller/LineHistory.java) (`59e445c22354`). Both were compiled separately. No Maven-era class was carried into an old Gradle deployment.

## Verification and first attempts

The [manifest](../../verification/experiments/spring-04-batch/observations.manifest.json) preserves a row per case. Each job compiled one public caller against the landing and ran those same classes on the two deployments, starting a fresh JVM for each side of each history. Step and reader reuse occurs only within the registered history.

The first ten jobs produced the expected observations. Four publication checks required another registration. J01's Assert class came from the reconstructed tree outside the bundle. J06's Jackson-only call did not reach the Gson provider named as primary. On J09 and J10 the explicit classpath included external supporting classes that the publisher could not qualify as project classes. Each case retains the first refusal, original registration and observations. The follow-ups bound the first caller class digest and per-side Batch class digests before remeasurement. J06 also required the common JsonObjectReader interface and the selected implementations and libraries. No prediction, control, caller source or input changed.

The audit reopened 14 observation jobs, verified 50 collected outputs and reproduced the four repeated callers byte for byte. Those four checks repeated 32 observations. The 43-history count includes each question once. The audit checked 360 provider selections across all attempts and independently read back the alias, checkpoint, lifecycle and callback sequences. The role and classpath checks rejected 20 substituted JDK trees, 20 order changes and 20 altered module digests.

All ten reviews reproduced byte for byte from the receipts. Appending one byte to each final observation payload in a private copy prevented publication in all ten cases. All 118 single-sided execution substitutions disagreed with the independent JVM readbacks. Changing a control on either side reopened its dependent claims in all 20 checks. The 66 other substitutions refuted their predictions. Each of 32 altered class bindings lost qualification.

The four memory messages in J08 came from an upstream test deliberately throwing `OutOfMemoryError("Simulated OOM")`. [Test sites and job interpretation](../../verification/projects/spring-projects/spring-batch/5532/980f8ccd7a4371108a890c1ee9204cdac7370b2e-abb16b8b795846ce2f7661636e23bc3b19e3de98/evidence-notes.md).

Reopen the ordered evidence with the following command.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/cc7eebdef84d126118102cfa7d094da0761a5fa1aebf2ab05368f1278f6e533e/20452c18347c9f1dfe1b3f43a955f2fe81ef55b0a28274caf68bcc5c69f69c9b.json
```

## Stopping point

Reached for all ten comparisons and all 41 requested histories, plus two supplemental histories. There are no unexpected caller differences and no remaining measurement retries. The live reports retain the complete module build limitations for J09 and J10. A verified copy of the missing plugin and its dependencies would let the upstream builds proceed. A mirror available inside the matching job would let the release comparison start. J02 sample behavior, real JPA provider effects, other inputs and later revisions remain outside this evidence.
