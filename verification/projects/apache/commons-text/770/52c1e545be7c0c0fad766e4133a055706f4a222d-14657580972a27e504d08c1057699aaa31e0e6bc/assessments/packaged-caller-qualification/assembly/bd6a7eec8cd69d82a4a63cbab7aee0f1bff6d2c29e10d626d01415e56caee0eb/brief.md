# Apache Commons Text — qualifying the edit distance of one equal character

## Objective

Does the shipped distance calculator charge an edit for an accented character compared with itself? Establish the score through the public API on both revisions, then independently qualify the bounded predicate for that same call. The attached tests JAR has a second consumer who reads the supplied examples in order.

## apache/commons-text#770 · Value equality in DamerauLevenshteinDistance

**Change and revisions.** The single-commit landing changes substitution and adjacent-transposition comparisons to use value equality. The parent and recorded target tip are `52c1e545be7c0c0fad766e4133a055706f4a222d`. The submitted head was `9dde1b8d6abcfea813f0866fad4922c1e32b275e`. The landed commit is `14657580972a27e504d08c1057699aaa31e0e6bc`. [PR #770](https://github.com/apache/commons-text/pull/770) · [Immutable comparison](https://github.com/apache/commons-text/compare/52c1e545be7c0c0fad766e4133a055706f4a222d...14657580972a27e504d08c1057699aaa31e0e6bc) · [Comparison record](../../verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/packaged-caller-qualification/comparison.json)

**Routing.** The complete two-file inventory has decision digest `bce1c44fbc0768f69bdd5169e20159edacaa79d5d7745f3ab3b9044257a0b068`. No audit was requested, no input was missing from classification, and no routing correction is proposed. [Frozen classification](pr-commons-text-770-14083ddc97d3-brief.routing.json)

| Subject | Consumer | Decision and method | Smallest prerequisite |
|---|---|---|---|
| shipped-runtime · `subject-35d5acf78d59` | Callers of the shipped API | build-proof · original-jvm | Original module JAR, ordered dependencies and observation JVM |
| published-test-tooling · `subject-a01f163e392e` | Consumers of the attached tests JAR | focused · artifact-check | Matching commons-text tests archive, member inventory and consumer |

**Public scenario.** Construct `new DamerauLevenshteinDistance()` with no threshold. Call `apply("é", "é")` on precomposed U+00E9 and read the returned Integer. Keep the receiver and left argument, change only the right argument to U+00E8, and repeat. Record both scores in that order. The parent prediction relies on the recorded JDK boxing U+00E9 separately on successive reads. The generic overload lets a caller test the equality rule independently of character caching.

### Claims

| ID and role | Public call or history | Parent → landing | Independent basis | What would refute it |
|---|---|---|---|---|
| 770.1 · Intent | Unlimited `apply("é","é")` | 1 → 0 | An empty edit history suffices. Repairing only the swap guard would leave the score at 1. | Any other score on its respective pin, or an exception |
| 770.2 · Variation | After 770.1 on the same receiver, call `apply("é","è")` | 1 → 1 | Exactly one substitution changes the right-hand value. | Either score differs from 1 |
| 770.3 · Control | Unlimited `apply("a","a")` | 0 → 0 | Equal ASCII units require zero edits and their boxes are cached. | Either score differs from 0 |
| 770.4 · Challenge | Call generic `apply(left,right)` on two singleton `SimilarityInput<String>` values. Each reports length 1 and returns its own stored `new String("tile")` at index 0. | 1 → 0 | Equal token values require zero edits even when the objects differ. A Character-only repair misses this call. | Either pin yields a different score or throws |
| 770.5 · Remaining defect | Unlimited `apply("CA","ABC")` | 3 → 3, overcounting the unrestricted minimum on both | Transpose CA to AC, then insert B. One insertion alone cannot reverse C and A. | A 2 on either pin restores the missing property there. Any other score also contradicts the numeric prediction. |
| 770.6 · Artifact intent | From the attached archive read the limited String provider, retaining rows with any non-ASCII unit in the left argument. | Empty → the five rows below in encounter order | The pinned provider appends these examples. Shipping a stale or reordered provider changes the readback. | A missing, extra, reordered or different tuple |
| 770.7 · Control | Read the first limited tuple, then the first unlimited tuple, from the attached archive. | Both yield `("", "test", 10, 4)` followed by `("", "test", 4)` | The original head of each provider describes four insertions. | A different first tuple in either stream |
| 770.8 · Control | Unlimited `apply("a","b")` | 1 → 1 | One substitution is necessary and sufficient. | Either score differs from 1 |
| accent-score-is-zero · Formal obligation | Call the separately compiled `PublicCaller#accentScoreIsZero(int)` with selector 0. Independently read the integer in 770.1 and both ASCII controls. | false → true | Zero edits suffice. The guard admits exactly selector 0. | A different Boolean, or disagreement with the independent score, refutes the corresponding prediction. |

The exact 770.6 sequence, with fields (left, right, threshold, score), is:

1. `("café","café",1,0)`
2. `("你好","你好",1,0)`
3. `("naïve","naïve",1,0)`
4. `("caféè","cafèé",1,1)`
5. `("你好","好你",1,1)`

**Evidence and limits.** The PR reports overcharging on accented equality and adjacent swaps. The landed regression exercises both thresholded and unlimited examples. Testing ASCII equality alone would also pass on the parent. The predecessor observed all eight finite readbacks and false → true at selector zero on the original JVM. Its checker candidates awaited independent qualification, with later target attempts stopping at caller bytecode matching. Whether the API promises unrestricted distance for overlapping edits or intends optimal string alignment remains a maintainer question. [Predecessor review](../../verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/packaged-caller-qualification/../single-character-registered/review.md) · [Pinned implementation and API description](https://github.com/apache/commons-text/blob/14657580972a27e504d08c1057699aaa31e0e6bc/src/main/java/org/apache/commons/text/similarity/DamerauLevenshteinDistance.java) · [Pinned regression](https://github.com/apache/commons-text/blob/14657580972a27e504d08c1057699aaa31e0e6bc/src/test/java/org/apache/commons/text/similarity/DamerauLevenshteinDistanceTest.java)

**Technical notes.** Use the root Maven module, its original main JAR followed by Commons Lang 3.20.0, and the setup's Temurin 21.0.13. The attached-archive reads require the same-package reader because the providers are package-access. Read `Arguments.get()` from `limitedDamerauLevenshteinDistanceTestCases()` and `unlimitedDamerauLevenshteinDistanceTestCases()` in the matching tests JAR, with the test dependencies in recorded order. A call to the production calculator cannot identify the examples shipped to this consumer. The formal row requires a separate checker attempt to qualify the bounded result. Keep unwind 32 and maximum array length 96. [POM](https://github.com/apache/commons-text/blob/14657580972a27e504d08c1057699aaa31e0e6bc/pom.xml) · [Ordered deployments](../../verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/packaged-caller-qualification/public/runtime.json) · [Registered plan](../../verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/packaged-caller-qualification/plan.json)

**Earlier evidence and reuse.** The original setup request is `verification/setups/pr-commons-text-770-f21c1d94a919/request.json`, case `pr-770`. Its record supplies three ready tasks, landed-tests, caller-runtime and attached-test-jar, with nothing withheld. Use the original collector receipts for the six archive inventories. The earlier tree intake also pins these revisions. The lookup found no shared-fixture proposal. Its catalog examples 308 and 349 concern other APIs. [Earlier-work lookup](pr-commons-text-770-14083ddc97d3-brief.earlier-work.json) · [Setup record](../../verification/setups/pr-commons-text-770-f21c1d94a919/setup-record.json) · [Earlier tree intake](../../verification/setups/merge-intake-hardening-trees/request.json)

The sibling assessment supplies the unchanged caller, package reader, runtime manifest and independent controls. Its packaged reader is `public/caller/org/apache/commons/text/similarity/PackagedDistanceCases.java`, SHA-256 `57c384e3dc93feafe3811ec207afe45886693de7d192acffa2c9374ef988e646`. This assessment adds independent qualification on its own receipts. Generate its first native parent and fix receipts, then register the numbered target using each complete compiled-member digest map exactly as recorded, including the package path. Record per-pin target and publication outcomes separately, including the first stopping point if either remains open. Identify which observations ran anew. [Caller and controls](../../verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/packaged-caller-qualification/../single-character-registered/public) · [Recovery instructions](../../verification/experiments/merge-intake-hardening/recovery/packaged-caller.md)

For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.
