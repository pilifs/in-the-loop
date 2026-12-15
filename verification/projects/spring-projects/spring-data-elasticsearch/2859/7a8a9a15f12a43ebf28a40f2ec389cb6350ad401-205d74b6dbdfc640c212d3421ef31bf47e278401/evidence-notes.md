# Two paths for one keyword field

[Registration](plan.json) · [Caller](public/caller/PublicCaller.java) · [Observations](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json) · [Review](review.md)

The parent witness is choice 0. Its two descriptors miss in the independent HashMap lookup D01.4. On the landing, reading through the second object gives 7 and writing through it replaces the first value with 9. The map has one entry. The changed-path pair stays unequal.

## First strict attempt

Choice 0 builds two descriptors for authors. Choice 1 uses authors and editors. The property checks both directions and hash consistency when equal. [Predicate](public/caller/FieldLaw.java)

| Revision | Independent JVM predicates in choice order | Native output |
|---|---|---|
| Parent | `[false, true]` | [Violation](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/native-parent.json) |
| Landing | `[true, true]` | [Verified, complete and non-vacuous](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/native-fix.json) |

The checker ran in strict mode with unwind 32, an array limit of 96 and the registered integer guard. The only parameter is an int. The engine assumes successful JDK initialization. Each side ran on the original module with the dependencies in [execution order](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/execution.json). The predicate classes were compiled once against the parent, separately from the ordinary caller used for the requested histories.

The first execution by itself leaves the independent proof grade open. The [fresh module JARs](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/fresh-builds.json) match setup by contents. Both have different whole-archive hashes. A numbered caller target requires the earlier whole-archive identity on another build. The [separate selector registration](../../../../../experiments/spring-05-data/checks/registration.json) retains the predicate bytecode digests and requires one observation for every admitted selector, a second public oracle and a false assertion after the same call. That assessment has its own deployment and grade.
