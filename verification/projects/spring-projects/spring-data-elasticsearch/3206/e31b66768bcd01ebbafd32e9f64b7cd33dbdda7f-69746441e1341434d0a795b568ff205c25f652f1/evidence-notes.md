# Stored reference or missing action

[Registration](plan.json) · [Caller](public/caller/PublicCaller.java) · [Observations](runs/20261215-023957-spring-05-data-obser-d07-05c30e63/observations.json) · [Review](review.md)

The parent witness is choice 1. The parent rejects either name as it rejects a missing action. The landing still rejects an id alone. D07.4 separately checks the parameterized model, including the nested name and step as an Integer. No script is executed.

## First strict attempt

Choice 0 supplies only the id. Choices 1 and 2 supply inc and decrement. The property requires rejection in the first case and checks id, name, source and document in the others. [Predicate](public/caller/StoredAction.java)

| Revision | Independent JVM predicates in choice order | Native output |
|---|---|---|
| Parent | `[true, false, false]` | [Violation](runs/20261215-023957-spring-05-data-obser-d07-05c30e63/native-parent.json) |
| Landing | `[true, true, true]` | [Verified, complete and non-vacuous](runs/20261215-023957-spring-05-data-obser-d07-05c30e63/native-fix.json) |

The checker ran in strict mode with unwind 32, an array limit of 96 and the registered integer guard. The only parameter is an int. The engine assumes successful JDK initialization. Each side ran on the original module with the dependencies in [execution order](runs/20261215-023957-spring-05-data-obser-d07-05c30e63/execution.json). The predicate classes were compiled once against the parent, separately from the ordinary caller used for the requested histories.

The first execution by itself leaves the independent proof grade open. The [fresh module JARs](runs/20261215-023957-spring-05-data-obser-d07-05c30e63/fresh-builds.json) match setup by contents. Both have different whole-archive hashes. A numbered caller target requires the earlier whole-archive identity on another build. The [separate selector registration](../../../../../experiments/spring-05-data/checks/registration.json) retains the predicate bytecode digests and requires one observation for every admitted selector, a second public oracle and a false assertion after the same call. That assessment has its own deployment and grade.
