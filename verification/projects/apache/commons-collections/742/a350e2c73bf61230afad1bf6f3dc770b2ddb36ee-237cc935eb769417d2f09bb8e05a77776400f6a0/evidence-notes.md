# Commons Collections #742 evidence

On the root module’s resolved test classpath, the single provider of `org.apache.commons.lang3.tuple.Pair` moved from Commons Lang 3.20.0 to 3.21.0. Eight fresh JVM observations, one per claim and revision, matched their predictions. Each of the three application change plans established its finite histories against independent JVM readbacks. [Caller observations](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json) · [Change-plan qualifications](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/change-plans.json)

| Claim | Parent `a350e2c73bf6` | Landed `237cc935eb76` |
|---|---|---|
| CC742.1 · test `Pair` | 1 provider, `org.apache.commons:commons-lang3:3.20.0` | 1 provider, `org.apache.commons:commons-lang3:3.21.0` |
| CC742.2 · runtime `Pair` | 0 resources, `ClassNotFoundException` | 0 resources, `ClassNotFoundException` |
| CC742.3 · runtime `Hex` control | 1 provider, `commons-codec:commons-codec:1.22.1` | 1 provider, same coordinate and SHA-256 |
| CC742.4 · main JAR alone | `CollectionUtils` loaded from the parent JAR, size 1, 0 `Pair` resources, `ClassNotFoundException` | `CollectionUtils` loaded from the landed JAR, size 1, 0 `Pair` resources, `ClassNotFoundException` |

Maven emitted 31 test entries and one runtime entry on each pin. The Lang JAR occupied index 14 (zero-based) on each test path. Resource enumeration and the defining code source identified SHA-256 `69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4` on the parent and `a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe` on the landing. The runtime control identified `78a5d732fbd715e2d10bd7150d2f8030bae57267f8aacc5c88f642cb6c2e5d3f` on both. The origin receipt retains every loader URL, ordered resource URL and defining JAR from the repeated lookups. [Maven inventories and effective dependencies](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/maven-inputs.json) · [Provider URLs and archive hashes](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/provider-urls.json)

The bytecode of the caller used by the change-plan tracer matched the independently run JVM caller on each deployment. The named launches have separate plan receipts for the test lookup, both runtime lookups and the main-JAR challenge. [Test](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/test/change-plan/result.json) · [Runtime](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/runtime/change-plan/result.json) · [Main JAR](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/main-jar/change-plan/result.json)

## First attempt and worker limitation

The first job rebuilt both Maven revisions, then stopped in `project_worker.rebuilt` while opening the landed main JAR for its first digest check. The shared worker looked under `jars/fix/commons-collections4-4.6.1-SNAPSHOT.jar`. The registered setup stages it under `jars/fix/main/` and numbers the files in each Maven scope. The job recorded `FileNotFoundError` before any caller ran. Its collector receipt and zero claim readbacks are preserved. [First execution](runs/20261203-224057-pr-commons-collect-7-review-57e1b001/execution.json) · [Attempt ledger](review.json)

The case adapter read the setup's staged layout, checked both main JARs byte for byte and checked each fresh Maven scope against the setup collector and the offline receipt. The qualified job records what each of the three deployments actually ran. [Case adapter](public/adapter/scope_review.py) · [Qualified execution](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/execution.json)

## Domain and controls

The only changed input is the root POM. The setup packaged each revision with Maven 3.10.0 on Eclipse Temurin 21.0.13+9-LTS, with the POM's Java 8 source and target settings. The Maven Dependency Plugin 3.8.1 emitted the test and runtime dependency paths in separate invocations. The queries used the same settings, profiles and transitive resolution. The output destination was fresh for each query.

The outer JVM loaded `FunctorException` from the revision's original main JAR to identify the project. Each scope lookup then created a fresh `URLClassLoader` with the platform loader as its parent and only Maven's dependency URLs, in order. The package challenge supplied that loader with the main JAR alone. The caller enumerated resources before loading each class without initialization and identified each JAR from the SHA-256 of its bytes. The unchanged `Hex` lookup is the positive control for all four claims. The package challenge also checked `CollectionUtils`'s own origin before calling its public method.

The actual class loader inside a Surefire fork remains unmeasured. The main-JAR observation covers `CollectionUtils.size(Collections.singletonList("x"))` and the lookup of `Pair`. Other API calls and consumers of the attached tests JAR remain open. The source pins were checked by commit and tree ID. Their signing keys were outside the setup's key set.

## Earlier work

Commons Collections #704 supplied the original-JAR inventory method. Its setup ran `verification/setups/java-pr-fast-follow/case_task.sh` from workflow revision `c7f19c25505aa254d91b9ad6e4025c9bdabaf60c` on project revisions `b219ccbe7b95250abd3ba3143edf340b7fad1943` and `6171ecbb1dc89f3e2d3bae659b6364995fbc6027`. All dependency selections, JARs and behavioral observations for #742 come from the current pair. [#704 deployment](../../704/b219ccbe7b95250abd3ba3143edf340b7fad1943-6171ecbb1dc89f3e2d3bae659b6364995fbc6027/original-deployment.json)

The paired checks reuse the application change-plan invocation in `verification/experiments/java-pr-fast-follow/measure.py` and its `UpgradeProbe.java` at workflow revision `8b948a006cae`. Each invocation receives the questions and original launch paths for one named deployment. Its readbacks are checked against the independent JVM observations for that same deployment.
