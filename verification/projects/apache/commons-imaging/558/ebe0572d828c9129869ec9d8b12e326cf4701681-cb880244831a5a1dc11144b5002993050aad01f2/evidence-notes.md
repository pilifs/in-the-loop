# Commons Imaging #558 downstream Maven results

Upgrading Imaging changed the default provider of `StringUtils` from Commons Lang 3.20.0 to 3.21.0. A consumer that managed Lang at 3.20.0 loaded that version on both revisions. Each result below used the original main JAR installed from the indicated commit. [Ordered deployments](original-deployment.json) · [JVM observations](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)

| Claim | Consumer profile | Parent `ebe0572d828c` | Landing `cb880244831a` |
|---|---|---|---|
| 558.1 · Default `StringUtils` | Off | Lang 3.20.0 | Lang 3.21.0 |
| 558.2 · Managed `StringUtils` | `manage-lang` | Lang 3.20.0 | Lang 3.20.0 |
| 558.3 · `IOUtils` control | Off | Commons IO 2.22.0 | Commons IO 2.22.0 |
| 558.4 · `hasImageFileExtension("sample.PnG")` | Off | `true` | `true` |
| 558.5 · `hasImageFileExtension("sample.notpng")` | Off | `true` | `true` |

Each lookup used Maven’s classpath in order in a fresh, platform-parented `URLClassLoader`. The caller enumerated class resources before loading the class without initialization. In 558.1–558.3, the sole resource and the defining class’s code source both identified the SHA-256 of the JAR selected by Maven. For each filename call, the caller also identified `Imaging` in that revision's main JAR and `StringUtils` in the default Lang provider before invoking the static `String` overload. The readback records the actual loader URLs, resource URLs, defining JARs, digests and return for each row on each side. [Provider readbacks](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/provider-readbacks.json)

**The unsupported extension produced a false positive before and after the upgrade.** The final extension in `sample.notpng` is `notpng`. Imaging lowercases the complete filename through Lang and tests whether it ends with the parser's undotted extension, `png`. Both pins contain the same `Imaging.java` blob, `8af199d607329db4b56cc22be888703f92b43e78`. The valid mixed-case filename returned normally on the same deployments. [Landed API and contract](https://github.com/apache/commons-imaging/blob/cb880244831a5a1dc11144b5002993050aad01f2/src/main/java/org/apache/commons/imaging/Imaging.java#L854-L873) · [PNG extension](https://github.com/apache/commons-imaging/blob/cb880244831a5a1dc11144b5002993050aad01f2/src/main/java/org/apache/commons/imaging/ImageFormats.java) · [Pinned comparison](comparison.json)

## Artifact identities and controls

Maven 3.10.0 and Eclipse Temurin 21.0.13+9-LTS packaged and installed each pin into its own local repository under the same `org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT` coordinate. On each side the installed POM matched the pinned POM and the installed JAR matched the packaged JAR byte for byte. The fixed consumer POM declared only Imaging. Its `manage-lang` profile managed a transitive version without adding a direct dependency. The Maven Help Plugin 3.5.1 reported the active profiles. The Dependency Plugin 3.8.1 emitted the resolved tree and the runtime classpath in the order Imaging, IO, Lang. Both package builds and all four consumer resolutions used the prepared dependency bytes behind the closed repository door. [Consumer POM](../../../../../setups/pr-commons-imaging-558-db574b819c7c/consumer/pom.xml) · [Setup record](../../../../../setups/pr-commons-imaging-558-db574b819c7c/setup-record.md) · [Maven graphs, profiles and installed descriptors](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/maven-inputs.json)

| Resolved JAR | SHA-256 |
|---|---|
| Imaging, parent | `1e33ef7b8a0fa5d0be8f0d239f2416a829cfb4a3a39a2fe6851b71f87c8b7c0e` |
| Imaging, landing | `0a48ed91b651ea4880f34cc04b4a0a84bdfe6fa040b92e7b62f1a1691b4321ad` |
| `org.apache.commons:commons-lang3:3.20.0` | `69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4` |
| `org.apache.commons:commons-lang3:3.21.0` | `a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe` |
| `commons-io:commons-io:2.22.0` | `2b9a7b1f726fb86216dbd2c8321eabe0221dbd5b1be81c18e1cb53811b104758` |

The compile, observation and checker roles used the locked JDK and original artifact digests. All five claims retained the frozen build subject, the `artifact-check` method, their falsifiers and the independent IO control. Separate application change plans checked the baseline and managed launches against fresh JVM observations from identical caller bytecode. [Registration](plan.json) · [Baseline change plan](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/baseline/change-plan/result.json) · [Managed change plan](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/managed/change-plan/result.json) · [Per-claim receipts](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/change-plans.json)

## First attempts and product limitations

The first job admitted all five questions and rebuilt the Maven projects. Its first failed operation was opening the landed main JAR for a digest check in `project_worker.rebuilt`. The worker looked under `jars/fix/`. Setup staged the JAR under `jars/fix/main/` and numbered the files on each consumer classpath. The resulting `FileNotFoundError` preceded every caller observation. The case adapter used the staged paths, checked the installations and both classpaths against the same receipts, and ran the two change plans. [First execution](runs/20261203-224538-pr-commons-imaging-5-review-56f79a12/execution.json) · [Case adapter](public/adapter/consumer_review.py) · [Qualified execution](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/execution.json) · [Attempt ledger](review.json)

The second job produced all ten independent JVM observations. With Lang selected as the upgraded artifact on the baseline, the change-plan tracer qualified the default Lang lookup and both filename calls. It stopped on the parent IO control while checking whether any class had loaded from the upgraded artifact. That history only looks up `IOUtils`. The trace recorded `old did not load any class from the upgraded artifact` and left that Lang-specific qualification open. The managed-view change plan passed. [First JVM observations](runs/20261203-224538-pr-commons-imaging-5-review-b62a3b63/observations.json) · [First change plans](runs/20261203-224538-pr-commons-imaging-5-review-b62a3b63/change-plans.json) · [IO tracer stop and receipt](runs/20261203-224538-pr-commons-imaging-5-review-b62a3b63/baseline/change-plan/receipts/faa3b315f8a5685e6ea3d440bd89e66389a36b2fd889a493df137fadd432c31c.json)

The final job selected the consumer's sole direct dependency, Imaging, as the upgraded artifact on both deployments. Every history loads Imaging from its pin's installed main JAR. The IO history still asks only for the IO provider in its isolated consumer loader. The two attempts used identical caller bytecode, Maven selections and JAR digests. This qualifies delivery of the IO control across the Imaging upgrade. The earlier requirement for the IO control to load a Lang class remains open in its own receipt. [Final paired receipts](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/change-plans.json)

## Earlier work

All five histories reuse the ordered class-resource enumeration and defining-JAR hash technique from the Commons Collections #742 caller at workflow revision `31272a35f8a7d78a6735b73ab06fe0899c4dc0f6`. Its Maven staging and per-deployment qualification adapter at `80ee5214f26856a384bd08103384b20c14474039` supplied the layout pattern. The application change-plan driver and probe were read at `ff9fda142e6f1f2c0773e17b570ddbf829dbe174`. All Maven inputs, graph selections and behavioral measurements for this review came from Imaging #558. [Collections caller](../../../commons-collections/742/a350e2c73bf61230afad1bf6f3dc770b2ddb36ee-237cc935eb769417d2f09bb8e05a77776400f6a0/public/caller/PublicCaller.java) · [Earlier adapter](../../../commons-collections/742/a350e2c73bf61230afad1bf6f3dc770b2ddb36ee-237cc935eb769417d2f09bb8e05a77776400f6a0/public/adapter/scope_review.py) · [Change-plan driver](../../../../../experiments/java-pr-fast-follow/measure.py) · [Probe](../../../../../experiments/java-pr-fast-follow/UpgradeProbe.java)

## Stopping point

The five registered histories have results on each exact revision. Compatibility for other Imaging APIs, consumer dependency graphs and JVMs remains open. The two filenames establish a supported case and a counterexample to rejecting every unsupported extension. The full set of affected filenames remains unmeasured. The setup verified the source commit and tree IDs. Its key set did not cover either commit signature. [Input lock](../../../../../setups/pr-commons-imaging-558-db574b819c7c/input-lock.json)
