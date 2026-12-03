# Generated files and processor paths

The corrected processor compiled the same Alpha and Zeta configurations in opposite file orders on both revisions. The two metadata streams were identical on the parent as well as on landed. The predicted parent metadata difference was absent for this fixture. Varying the declarations of host and port produced different parent schema bytes and identical landed schema bytes. An independent parser recovered the same names and types in every output.

| Output and revision | Original bytes for the two permutations |
|---|---|
| Metadata, parent | [0f44ab2f5d3a](generated/20261203-125200-verification-intake-micronaut-core-14581-377dee78/metadata-parent-1.json) and [0f44ab2f5d3a](generated/20261203-125200-verification-intake-micronaut-core-14581-377dee78/metadata-parent-2.json) |
| Metadata, landed | [9e6df4dad047](generated/20261203-125200-verification-intake-micronaut-core-14581-377dee78/metadata-fix-1.json) and [9e6df4dad047](generated/20261203-125200-verification-intake-micronaut-core-14581-377dee78/metadata-fix-2.json) |
| Schema, parent | [dd68bdaaf82f](generated/20261203-125200-verification-intake-micronaut-core-14581-377dee78/schema-parent-1.json) and [abd4f66ea343](generated/20261203-125200-verification-intake-micronaut-core-14581-377dee78/schema-parent-2.json) |
| Schema, landed | [abd4f66ea343](generated/20261203-125200-verification-intake-micronaut-core-14581-377dee78/schema-fix-1.json) and [abd4f66ea343](generated/20261203-125200-verification-intake-micronaut-core-14581-377dee78/schema-fix-2.json) |

The first processor path threw on all six invocations. Replaying it separately in the corrected job identified `org.jspecify.annotations.Nullable` on both JVMs. Adding the pinned JSpecify 1.0.1 JAR produced the files above with unchanged caller and fixture bytes. [Two-deployment observations](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json) · [First assessment](../../review.md)

The project's own metadata regression includes three configuration classes and a different declaration permutation. The logs identify both the metadata-order and schema-order tests individually. Both passed on the landed revision and failed when the landed tests were transplanted onto the original parent. This supporting evidence has its own fixture and is counted separately. [Named upstream tests and collector digests](upstream-order-tests.json)
