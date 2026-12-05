# Guava #8850

**Covered.** Both revisions matched the independent legacy oracle for 480 calls. On the merge all 5,376 legal bounded slices matched, including overlap, aliasing, an empty needle and a match ending at the upper bound.

Parent `1b402e477ebdc9b032cd1761882480a93d75224b` and merge `d0eedd30a2c4f3ac140aefff77444cd2a4beae1c`. [Upstream PR](https://github.com/google/guava/pull/8850)

## Registered question

The earliest complete int sub-array match in the selected half-open interval is returned and both inputs are preserved.

Domain — binary haystacks length 0..4, needles 0..3, every legal interval and alias within these bounds.

Preservation control — legacy public entry on both original revisions.

Falsifier — omit final candidate; use scalar-search bytecode certificate against array-target descriptor.

## Evidence

- [Original JVM receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/guided/20/20261205-020000-java-pr-proof-transf-guided-20-b6374762/result.json) — passed.
- [Independent bytecode and control receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/assurance/20/20261205-020000-java-pr-proof-transf-assurance-20-a1a1d738/result.json) — passed.
- [Independent reproduction receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/reproduction/20/20261205-020000-java-pr-proof-transf-reproduction-20-30a9dd56/result.json) — passed.

| Original side | Independent check |
|---|---|
| parent | range overload absent, whole-array preservation rule checked |
| fix | checked bytecode family rule on landed range overload |

A specialized induction rule matches the nested original bytecode, the bounds helpers and both loop branches. A mismatch advances the candidate, a match advances the needle index, and neither input is written. The checker validates signed bounds and decreasing measures. A scalar-search certificate and an altered last-candidate bound are both refused. The family result rests on the reviewed induction rule and sequential JVM semantics. [Rules and assurance assumptions](../../../../../experiments/java-pr-proof-transfer-20/assurance/README.md)

The separately compiled evaluator variants rejected by the checks are `p20-omit-last`.

Independent execution used the same ordered original archives and JDK.
The driving code has its own source and class identities.

[Independent operator's scope judgment](../../../../../experiments/java-pr-proof-transfer-20/reproduction/review.json)

## Remaining obligation

The independent rule assumes sequential JVM int and array semantics, valid bounds and stable input arrays. It covers the matched JRE class and descriptor. Other primitive classes, Android code, concurrent mutation and resource failures remain open.

[Study index](../../../../../experiments/java-pr-proof-transfer-20/results.json) · [Original setup record](../../../../../setups/java-pr-proof-transfer-20/setup-record.json)
