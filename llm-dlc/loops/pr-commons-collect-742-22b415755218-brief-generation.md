# Generation record — Apache Commons Collections #742

**State on 2026-12-04.** Written, 1 of 1. The input list assigns no alternate case ID. The case is `apache/commons-collections#742`. [Brief](pr-commons-collect-742-22b415755218-brief.md) · [Input list](../../verification/projects/apache/commons-collections/742/a350e2c73bf61230afad1bf6f3dc770b2ddb36ee-237cc935eb769417d2f09bb8e05a77776400f6a0/pr-commons-collect-742-22b415755218-urls.md) · [Plan](../../verification/projects/apache/commons-collections/742/a350e2c73bf61230afad1bf6f3dc770b2ddb36ee-237cc935eb769417d2f09bb8e05a77776400f6a0/plan.json)

| Authoring check | Input and outcome |
|---|---|
| Revision discovery and whole-PR coverage | The PR API reports one commit, one changed file, and a merge on 2026-09-29. The PR body states only the version bump and cites no issue. The submitted commit has the same POM patch and postimage blob as the landing, although their parents differ. The landed comparison is exactly one commit ahead of its first parent. [PR](https://api.github.com/repos/apache/commons-collections/pulls/742) · [Submitted commit](https://github.com/apache/commons-collections/commit/2c80212fcaede9944a36e9028079d3d2fea1cee1) · [Landed range](https://github.com/apache/commons-collections/compare/a350e2c73bf61230afad1bf6f3dc770b2ddb36ee...237cc935eb769417d2f09bb8e05a77776400f6a0) |
| Classification before claims | Gave `brief_queue.py classify` position 1 with the URL and both full revisions from `comparison.json`. The GitHub tree inventory covered both sides of the only change, `pom.xml`. Its `build-proof` decision equals the comparison-local decision, digest `a9d47c6e4d603c653f79a7c9e20cc0e7923f5a2b4422bcb2d241879748fbad25`. No audit request, blocker, or proposed correction. [Routing](pr-commons-collect-742-22b415755218-brief.routing.json) |
| Pinned source reads | Independently hashed the before and landed POMs as Git blobs (`de4443aa04060e9223657bc3926f3baefbd733fc`, `ed6bc85a1dc73ded58db81531413eb5b67ceb71c`). Their full diff changes only line 70, from 3.20.0 to 3.21.0. Both retain Lang test scope, optional compile-scoped Codec 1.22.1, and the attached test-JAR goal. An older #704 tree suggested test sites. At the landed pin `ListUtilsTest` references the constant `StringUtils.EMPTY`, whereas `CountingPredicateTest` calls `Pair.of`. The latter gives the class lookup a concrete caller. `CollectionUtils.size(Object)` documents collection cardinality. [POM](https://github.com/apache/commons-collections/blob/237cc935eb769417d2f09bb8e05a77776400f6a0/pom.xml) · [ListUtilsTest](https://github.com/apache/commons-collections/blob/237cc935eb769417d2f09bb8e05a77776400f6a0/src/test/java/org/apache/commons/collections4/ListUtilsTest.java#L298) · [CountingPredicateTest](https://github.com/apache/commons-collections/blob/237cc935eb769417d2f09bb8e05a77776400f6a0/src/test/java/org/apache/commons/collections4/bloomfilter/CountingPredicateTest.java#L49-L55) · [CollectionUtils](https://github.com/apache/commons-collections/blob/237cc935eb769417d2f09bb8e05a77776400f6a0/src/main/java/org/apache/commons/collections4/CollectionUtils.java#L1686-L1713) |
| Maven contract | The Maven guide confirms direct dependency mediation and the scope of test and compile dependencies. Dependency Plugin 3.8.1 documents `includeScope=test` as including all project dependencies and `runtime` as including compile and runtime dependencies. [Pinned guide](https://github.com/apache/maven-site/blob/8a9eb412abbcbf3d9d738a070bc7a18b930f68de/content/markdown/guides/introduction/introduction-to-dependency-mechanism.md) · [Versioned goal documentation](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.8.1/build-classpath-mojo.html#includeScope) |
| Earlier evidence | Gave `earlier_work.py` the original URL list and the same ordered pins. The lookup found 15 evidence paths, no shared-fixture proposal and neither #742 pin in its local mirror. #704’s deployment and the fast-follow setup show per-revision JAR hashing on JDK 21. Their JARs belong to other pins. The #742 request lists no tasks, and there is no readiness result for this pair. [Lookup](pr-commons-collect-742-22b415755218-brief.earlier-work.json) |

**Open for verification.** The effective models, actual resolved provider paths and digests, and the main JAR from each pin are outstanding. All four claims are unexecuted. The paired Maven captures and the main-JAR readback are sufficient to answer the registered questions. A live Surefire run and a downstream consumer of the attached tests JAR are outside their scope.

**Final check.** The case accounts for the only submitted URL. Each claim names a public observation, a per-revision prediction, its basis and a falsifier. `project_evidence.registered_plan` accepted all four claims against the frozen decision. Checked both role prerequisites, the positive control, the exact setup path, all local brief links and the word-for-word reuse instruction. No proposal ID needs a disposition.

| Four-rule count | Total |
|---|---|
| Variation rows | 1. CC742.2 changes only the Maven scope argument. |
| Reversals | 0. The changed input selects a scope. |
| Orders left open | 0. Each class lookup predicts the complete empty or singleton provider sequence. |
| Observations needing more than a public call on the shipped API | 3. CC742.1–3 require Maven to resolve the two classpath views per pin. CC742.4 uses public Java calls on the prepared main JAR. |
| Remaining defect rows | 0. |

<details>
<summary>SHA-256 of source files and API responses read on 2026-12-04</summary>

| Input | SHA-256 |
|---|---|
| #742 PR API response | `1f3d7cd586cf99f2ceba5dc5d8107965c9dc9a0558f9c47b11c840ceac97d65b` |
| Submitted commit API response | `2f9e06f5f3a1d4f50d7a582ca09b6b0eb1afa4b088f248cc1d07ffa15f7cccfb` |
| Landed comparison API response | `eadf8fd33610b5865756dffe29fb182b65e3d13fb7addebda068f4a3e176fb0c` |
| Before POM | `c4abc11eb4a6523a18987fa47bb486c9155a80917a178a184de7d233af0531f4` |
| Landed POM | `bda6e90a5f4d189e2b262ded2cdfa590d09b61c5a09bd8e8cbcdc517d39f0b11` |
| Landed ListUtilsTest | `589ef56dbab0853e3d6903184ff76c2027ef0d2a8f903bb5cbd3ccb90918856a` |
| Landed CountingPredicateTest | `50bc6fd5b640a72190272701ef16cafc51f2f7ec2d4317393f5bff56243a3202` |
| Landed CollectionUtils | `0c568e22dd831518b2c8e3e1614d64c0ed164b7f1370599087719d271a984718` |
| Maven guide revision lookup | `7eee4563ce28f151e22cb435bdea368b91739cd9f809549ed434f79e260ba74f` |
| Pinned Maven guide | `99a0e0aaa38c25818f357c384bdaf83b4dc687df6015e34447c35e5fcecae784` |

</details>
