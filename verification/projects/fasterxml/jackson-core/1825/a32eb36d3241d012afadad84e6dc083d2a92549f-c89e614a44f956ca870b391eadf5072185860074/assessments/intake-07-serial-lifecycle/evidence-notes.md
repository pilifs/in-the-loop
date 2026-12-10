# Serial return to the owning deque

On parent `a32eb36d3241` and landing `c89e614a44f9`, one release put the original recycler into its owning deque. The next linked borrow removed that same object. A further borrow while it was held returned a distinct recycler. Each history started in a fresh JVM with freshly constructed pools and ended at the last readback. [First JVM measurements](runs/20261210-105006-pr-jackson-core-1825-review-d07f5f37/observations.json) · [Public caller](public/caller/PublicCaller.java)

| History | Public calls, in order | Counts at start and after each call, on both revisions | Identity, link state and exceptions |
|---|---|---|---|
| S1 | Borrow r from A, release r, borrow t from A | 0 → 0 → 1 → 0 | r linked, then unlinked. t was r and linked. All calls returned normally. |
| S2 | Borrow r, borrow t, release r | 0 → 0 → 0 → 1 | At the second borrow, r and t were distinct and linked. At release only r became unlinked. All calls returned normally. |
| S3 | Borrow r from A, borrow s from B, release r, borrow t from B, borrow u from A | (0,0) → (0,0) → (0,0) → (1,0) → (1,0) → (0,0) | A alone received r. During B’s second borrow r was unlinked and s and t were linked. t differed from r and s. u was r. All three held recyclers ended linked. All calls returned normally. |
| S4 | Raw borrow r, call r.releaseToPool(), raw return r, raw borrow t | 0 → 0 → 0 → 1 → 0 | Every sampled link was empty. t was r. All calls returned normally. |
| S5 | S1, then borrow u while holding t | 0 → 0 → 1 → 0 → 0 | The entire S1 prefix held. u differed from t and both stayed linked. All calls returned normally. |
| Occupied non-null control | Borrow r from A, call r.withPool(B), release r, borrow t from A | (0,0) → (0,0) → (0,0) → (1,0) → (0,0) | Both revisions entered the duplicate handler with IllegalStateException. The link states were true, true, false, true and t was r. |
| Q6 | Same occupied-link history, passing null | Same count and link histories as the non-null control | The parent entered the duplicate handler with IllegalStateException. The landing entered the outer handler with NullPointerException. Both revisions then returned r to A and lent it back to t. |

S3 controls for pool ownership independently of the one-pool histories. S4 tests the raw, unlinked API as S3’s control. Q6 changes only the rejected argument in its non-null control. Its compatibility consequence depends on which exception a caller may rely on when both preconditions fail. The candidate and the maintainer question retain their identifiers across assessments. [Registered questions, controls and falsifiers](plan.json) · [Earlier Q6 comparison](../pool-link-coverage-3/review.md)

## Evidence reused

- All seven histories use the ordered recording pattern in Jackson Core #1695’s `PublicCaller.java`, repository revision `e998e90c8943`, upstream fix `05ad83b681e6`. Here the two live deques, their counts and Java reference comparisons supply the observations. [Earlier recording fixture](../../../../1695/bed91e176ec56a132c08bf55e8377954fdd79670-05ad83b681e60f5724c1a72094065d28a2069f74/public/caller/PublicCaller.java)
- S1 and S5 extend round 6’s Q12-serial on this same upstream pair, run at repository revision `a77c24d3a2e1`. That caller checked the two borrower identities and final count. This caller also samples the link and count at the release and first reborrow. S2, S3 and S4 add fresh call sequences for reversed order, separate owners and raw return. [Round 6 caller](../pool-link-coverage-6/public/caller/PublicCaller.java) · [Round 6 observations](../pool-link-coverage-6/runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)
- The occupied-link pair adapts round 3’s Q3 and Q6 at repository revision `aefdd5ae4a2f`. The earlier recording pool identified callback delivery. This caller observes which deque can actually lend the recycler back after rejection. [Earlier Q6 paired receipt](../pool-link-coverage-3/runs/20261206-071605-pr-jackson-core-1825-review-794919a7/change-plan/receipts/c9e492f8364bec5b262700c7b37d04306bd4ef46419fbbacecff2d802898dd9d.json)

## What the concurrency evidence covers

| Ownership obligation | Evidence on this pair | Boundary |
|---|---|---|
| Install one non-null owner, return the receiver, preserve the incumbent on a rejected second link | Earlier Q3 observed the returned identity, IllegalStateException and the incumbent’s callback. This assessment’s occupied non-null control also recovered r from A. | Two competing link attempts require a schedule. |
| Clear an installed owner, deliver once, leave an empty release silent | S1, S4 and S5 measure the shipped deque. Earlier Q4 and Q19/Q20 observed distinct receivers and ordered typed deliveries. Round 6 also observed the peer release after the first callback had begun. | Q10 and Q11 concern an earlier owner-capture point. The callback-entry histories leave that interval open. |
| Allow at most one typed delivery per installation and exactly one in a completed link-and-two-release wave | Round 8 established Q17 and Q18 on the landing, with two already-running actors, sequentially consistent operations and an exact normally returning callback. The independent reconstruction agreed on all 189,376 labelled edges. | The full public history includes actor construction and the shipped deque. Q12’s borrowers after overlapping releases remain open on both revisions. |

The first unmodeled operation on the strict landed driver was `java.lang.Thread.<init>()V` at bytecode offset 1 of `PoolPrefix$Other.<init>`. The checker stopped before it could compare the competing releases. Its original receipt used unwind 32 and maximum array length 96. An end-to-end answer still requires the original actor and pool operations through both returns and the post-race borrows. [Strict driver receipt](../pool-link-coverage-3/runs/20261206-071605-pr-jackson-core-1825-review-794919a7/strict-fix.json) · [Previous two-revision scope](../pool-link-coverage-8/runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/prior-scope.json) · [Round 8 conditional proof and controls](../pool-link-coverage-8/evidence-notes.md)

## Deployment and upstream tests

The caller was compiled separately with the receipt’s Temurin 21.0.13+9-LTS JDK. Both runs used that caller first, their own Jackson Core archive second and FastDoubleParser 2.0.1 third. The plan pins the caller class and its archive, the original class definitions, the runtime order and both roles. Setup used the same reconstructed jackson-bom 3.3.1-SNAPSHOT at `7643214f68f5` for both builds. [Prepared caller archive](serial-reborrow-caller.jar) · [Original deployments](original-deployment.json) · [Readiness and toolchains](handoff.json)

The frozen routing assigns the credits and version note to documentation and the upstream test to repository-test scope. Setup ran the pinned BufferRecyclerTest suites offline, with 11 tests on the parent and 13 on the landing. The landing added concurrent release and concurrent link checks. These are individual test executions. The caller measurements above cover the named serial histories. [Frozen routing](routing.json) · [Setup and test receipts](member-setup.md)
