# First assessment

DD.longValue() returns -1 for a value in (-1, 0) instead of 0

Parent `b839749b5cbba8960925774ad5574e4fea3ce75b` and landed `1e98cfad5931f9a024d9ad34e1a2face9c43146c`.

The source-only classifier recorded the following questions before measurement. [Frozen source and packaging evidence](routing.json)

- What does the change to shipped-runtime mean for callers of the shipped API? Consumer: callers of the shipped API. Method: `original-jvm`.
- What does the change to published-test-tooling mean for downstream consumers of the attached test JAR? Consumer: downstream consumers of the attached test JAR. Method: `artifact-check`.

## Guided registration

On both pins the exact fraction (-2^k+1)/2^k truncates to zero through DD.longValue().

All eight integer exponents 55 through 62 on the pinned JDK. One caller using the original DD.ofSum and longValue; an independent signed-integer fraction oracle for each exponent.

Independent control. The mirrored positive fractions and exact -1 on both pins.

Falsifier. A nonzero result for any negative fraction, or failure of the controls.

Evidence ceiling. Strict bounded checker when qualified; otherwise exhaustive finite observations and the first checker operation.

The caller author had read the evaluator notes and setup decisions. The isolated classifier saw upstream sources and packaging.
