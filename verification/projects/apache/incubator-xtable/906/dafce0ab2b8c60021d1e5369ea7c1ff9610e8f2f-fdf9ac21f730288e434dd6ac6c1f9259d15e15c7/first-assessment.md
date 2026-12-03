# First assessment

[905] Merge ServiceLoader registrations when shading xtable-utilities

Parent `dafce0ab2b8c60021d1e5369ea7c1ff9610e8f2f` and landed `fdf9ac21f730288e434dd6ac6c1f9259d15e15c7`.

The source-only classifier recorded the following questions before measurement. [Frozen source and packaging evidence](routing.json)

- What does the change to ci-build mean for build and CI users? Consumer: build and CI users. Method: `artifact-check`.

## Guided registration

The landed shaded utilities bundle advertises the Delta provider while retaining an existing Spark provider.

The two original utility bundles, one service and a loader excluding loose Delta providers. Compare the physical service descriptors and enumerate providers from a clean loader with separately identified Spark prerequisites.

Independent control. A known existing Spark provider must be found and its origin checked. Loading a class by name is insufficient.

Falsifier. Delta comes from a loose JAR, a known provider disappears, or enumeration fails before the readback.

Evidence ceiling. Artifact membership and successfully observed runtime selection have separate verdicts.

The caller author had read the evaluator notes and setup decisions. The isolated classifier saw upstream sources and packaging.
