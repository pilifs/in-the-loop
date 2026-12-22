# Proof Workflow review

Spring Boot #50373 · Follow the parent links in a mappings report

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U31.1 to U31.4 are the brief’s. Rows U31.5 to U31.6 were added by this run and registered with them, before any measurement. The observations are of `MappingsEndpoint` in the two pinned spring-boot-actuator archives (3.5.15-SNAPSHOT) with Spring Framework 6.2.18 on Temurin 17.0.21+9. The pins are on the 3.5.x line, whose Gradle 8.14.4 does not run on Java 25, so setup built and tested them on Temurin 17.0.21+9 (its J4), and the caller is compiled and run on that JDK too. The contexts are plain `GenericApplicationContext` instances with no mapping provider, so the rows read the hierarchy and no request mapping. No web server takes part, and the JSON form of the report is not read. Two contexts with the same ID share one key in the report on both revisions; the rows use distinct IDs, as the brief says. U31.5 runs the landed test with JUnit Jupiter 5.12.2 inside the observation JVM: it shows that this one test tells the revisions apart, and is no run of the module’s test suite. The class path is the module’s `testRuntimeClasspath` as setup recorded it (its J2 and J5): one resolution by the build itself, which brings the context runner, AssertJ and the JUnit launcher that U31.5 needs. The sibling jars built from the same two pins differ between the sides in their bytes and not in their entries (setup’s J8); the changed module’s jar alone differs in what it holds. It holds jffi 1.3.9 as two files, the jar and its native classifier, and no library at two versions. It holds Spring GraphQL 1.4.6-SNAPSHOT as repo.spring.io served it on 2026-06-10, the same file on both sides (setup’s J7); the caller names no class of it.

| Subject | Registered method |
|---|---|
| repository-test | pinned-source |
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `f6ef0c1f69ae`.** The original JVM observation was `{"return": "asked on C; keys [C, P]; under C: parentId C; under P: parentId null; live: C -> P -> null"}`.

**Landed revision `9b00740823bf`.** The original JVM observation was `{"return": "asked on C; keys [C, P]; under C: parentId P; under P: parentId null; live: C -> P -> null"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a...9b00740823bf57ebd96c0c3b854625db39a89581) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50373) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U31.1

The ID is `C` → `P`. Both keys must resolve.

Read the descriptor keyed by `C` with the link `C → P`.

The two instances have different IDs and `child.getParent().getId()` is `P`.

Falsifier — A missing descriptor, a null child link or a self-reference on the merge.

Alternative implementation — A missing descriptor, a null child link or a self-reference on the merge.

Distinguishing public observation — Read the descriptor keyed by `C` with the link `C → P`. The ID is `C` → `P`. Both keys must resolve.

Independent control — U31.3 — The root has no outgoing edge.

Independent control — U31.3

- **parent** · finite original JVM · matched. {"return": "asked on C; keys [C, P]; under C: parentId C; under P: parentId null; live: C -> P -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)
- **fix** · finite original JVM · matched. {"return": "asked on C; keys [C, P]; under C: parentId P; under P: parentId null; live: C -> P -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)

### Variation · U31.2

The ID under `P` is `P` → `C`.

Reverse only the direction of the link, making `P` the reporting child of `C`.

Reversing the single relationship exchanges the two roles while retaining the same names.

Falsifier — The merged link still points at `P` or disappears.

Alternative implementation — The merged link still points at `P` or disappears.

Distinguishing public observation — Reverse only the direction of the link, making `P` the reporting child of `C`. The ID under `P` is `P` → `C`.

Independent control — U31.3 — The root has no outgoing edge.

Independent control — U31.3

- **parent** · finite original JVM · matched. {"return": "asked on P; keys [C, P]; under P: parentId P; under C: parentId null; live: P -> C -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)
- **fix** · finite original JVM · matched. {"return": "asked on P; keys [C, P]; under P: parentId C; under C: parentId null; live: P -> C -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)

### Control · U31.3

Both return one descriptor under `P` with a null parent ID.

Ask the endpoint on `P` alone with no parent.

The root has no outgoing edge.

Falsifier — An invented ancestor or an absent root.

Alternative implementation — An invented ancestor or an absent root.

Distinguishing public observation — Ask the endpoint on `P` alone with no parent. Both return one descriptor under `P` with a null parent ID.

Independent control — The root has no outgoing edge.

Independent control — U31.3

- **parent** · finite original JVM · matched. {"return": "asked on P; keys [P]; descriptors 1; under P: parentId null; live: P -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)
- **fix** · finite original JVM · matched. {"return": "asked on P; keys [P]; descriptors 1; under P: parentId null; live: P -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)

### Challenge · U31.4

The walk repeats `L` immediately → visits `L`, `C`, `P` in that order and stops at null.

Add a leaf `L` under `C` in the original tree. Start at `L` and follow returned IDs, stopping at null or the first repeat.

Walking the independently built context references gives exactly two parent edges.

Falsifier — A loop, a missing key or a direct jump from `L` to `P` on the merge.

Alternative implementation — The merge could link every descriptor to the root, or to the context the endpoint was asked on. With two contexts the immediate parent and the root are the same context, so only a third level tells these apart.

Distinguishing public observation — Build P, C under P and L under C. Ask the endpoint on L, start at the key `L` and follow each returned parent ID by keyed lookup, stopping at null, at an ID without a descriptor or at the first repeat. Print the contexts’ own `getParent()` chain beside the walk.

Independent control — U31.3 — The root has no outgoing edge.

Independent control — U31.3

- **parent** · finite original JVM · matched. {"return": "mappings report asked on L; keys [C, L, P]; walk: L -> L (repeat); live: L -> C -> P -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)
- **fix** · finite original JVM · matched. {"return": "mappings report asked on L; keys [C, L, P]; walk: L -> C -> P -> null; live: L -> C -> P -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)

### Challenge · U31.5

One test is found and it fails with an assertion error → the same test passes.

Compile `MappingsEndpointTests.java` as the landed revision has it under `module/` (Git blob `1f1522e62ebe`) beside the caller, and run that class with the JUnit Platform launcher of the module’s own test class path.

The upstream regression starts a parent and a child context with `ApplicationContextRunner` and asserts that the child’s descriptor names the parent’s ID. The pinned 3.5.x build does not compile files under `module/`, so no setup task ran it (setup’s J3 and J6).

Falsifier — The landed test passes on the parent, fails on the landing, or is not found.

Alternative implementation — The landed regression might not tell the two revisions apart, or might not run against this branch’s module at all. The four existing tests that setup ran pass on both revisions and say nothing about the parent link.

Distinguishing public observation — Compile `MappingsEndpointTests.java` as the landed revision has it under `module/` (Git blob `1f1522e62ebe`) beside the caller, and run that class with the JUnit Platform launcher of the module’s own test class path. One test is found and it fails with an assertion error → the same test passes.

Independent control — U31.3 — The root has no outgoing edge.

Independent control — U31.3

- **parent** · finite original JVM · matched. {"return": "tests found 1, started 1, succeeded 0, failed 1, aborted 0, skipped 0; failure in mappingsParentIdMatchesParentContextId(): an AssertionError true"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)
- **fix** · finite original JVM · matched. {"return": "tests found 1, started 1, succeeded 1, failed 0, aborted 0, skipped 0"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)

### Control · U31.6

Both reports list `C`, `L` and `P` on both revisions, and the beans report’s walk is `L`, `C`, `P`, null on both.

On the tree of U31.4, ask `new BeansEndpoint(L).beans()` as well and walk its parent IDs in the same way. Read the keys of the mappings report beside it.

The beans endpoint of the same module reads `getParent().getId()` and is not changed by this pull request. It is an independent report of the same three contexts.

Falsifier — The beans report’s chain differs between the revisions, or differs from the contexts’ own chain.

Alternative implementation — The beans report’s chain differs between the revisions, or differs from the contexts’ own chain.

Distinguishing public observation — On the tree of U31.4, ask `new BeansEndpoint(L).beans()` as well and walk its parent IDs in the same way. Read the keys of the mappings report beside it. Both reports list `C`, `L` and `P` on both revisions, and the beans report’s walk is `L`, `C`, `P`, null on both.

Independent control — The beans endpoint of the same module reads `getParent().getId()` and is not changed by this pull request. It is an independent report of the same three contexts.

Independent control — U31.6

- **parent** · finite original JVM · matched. {"return": "both asked on L; mappings report keys [C, L, P]; beans report keys [C, L, P]; beans report walk: L -> C -> P -> null; live: L -> C -> P -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)
- **fix** · finite original JVM · matched. {"return": "both asked on L; mappings report keys [C, L, P]; beans report keys [C, L, P]; beans report walk: L -> C -> P -> null; live: L -> C -> P -> null"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json)

## Preservation and coverage

Registered controls include U31.3, U31.6.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.4 minutes after submission.

[`20261222-054808-boot-u31-u35-actuato-u31-3b82642d` job specification](../../../../../jobs/2026/12/22/20261222-054808-boot-u31-u35-actuato-u31-3b82642d.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/fresh-builds.json)

- fix spring-boot-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-actuator-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-autoconfigure-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-test-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-test-support-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-actuator-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-autoconfigure-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-test-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-test-support-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/execution.json)

examples/621-boot-jersey-management-json/caller/PublicCaller.java (as of 34da303ab808), the fixture the brief names, reads a management report over HTTP and finds the context that holds a fixture bean. What is kept is reading the report independently of how it is rendered: each descriptor is looked up by its key and the walk follows the returned IDs. Its Jersey and Tomcat transport, its mapper and its beans are not used, and no observation or verdict of it is reused. MappingsEndpointTests.java is the landed revision’s own regression (Git blob 1f1522e62ebec6871ab02fba9cc0067b7620900f at 9b00740823bf), byte for byte, and U31.5 alone uses it. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and a value with its class. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
