# Proof Workflow review

Identify the Commons Lang provider on the producer's Maven test classpath and check its runtime visibility and the packaged Collections main JAR at both pins.

**Primary intent — covered.** The test lookup covers the resolved Maven dependency classpath. Class origin inside a forked Surefire JVM remains open. The package check covers one public call on the unclassified main JAR. Consumers of the attached tests JAR remain outside its domain.

| Subject | Registered method |
|---|---|
| ci-build | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `a350e2c73bf6`.** The original JVM observation was `{"return": "providers=[org.apache.commons:commons-lang3:3.20.0],loaded=org.apache.commons:commons-lang3:3.20.0"}`.

**Landed revision `237cc935eb76`.** The original JVM observation was `{"return": "providers=[org.apache.commons:commons-lang3:3.21.0],loaded=org.apache.commons:commons-lang3:3.21.0"}`.

[Landed comparison](https://github.com/apache/commons-collections/compare/a350e2c73bf61230afad1bf6f3dc770b2ddb36ee...237cc935eb769417d2f09bb8e05a77776400f6a0) · [Submitted PR](https://github.com/apache/commons-collections/pull/742) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · CC742.1

The only provider and defining JAR for Pair change from org.apache.commons:commons-lang3:3.20.0 to org.apache.commons:commons-lang3:3.21.0.

Root module, includeScope=test. Look up org.apache.commons.lang3.tuple.Pair.

CountingPredicateTest invokes this class. Maven mediates to the project's direct declaration. Match the actual class code source to the resolved artifact by SHA-256.

Falsifier — An empty or duplicate resource enumeration, a different provider, a loading failure, or a provider digest that differs from the resolved artifact.

Independent control — CC742.3

- **parent** · finite original JVM · matched. {"return": "providers=[org.apache.commons:commons-lang3:3.20.0],loaded=org.apache.commons:commons-lang3:3.20.0"} [Evidence](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json)
- **fix** · finite original JVM · matched. {"return": "providers=[org.apache.commons:commons-lang3:3.21.0],loaded=org.apache.commons:commons-lang3:3.21.0"} [Evidence](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json)

### Variation · CC742.2

Both revisions yield an empty Pair resource enumeration and ClassNotFoundException.

Repeat CC742.1, changing only the includeScope argument from test to runtime. Keep the same lookup and loader construction.

Maven excludes the direct test-scoped edge from runtime. Searching the full resolved path also detects a copy supplied through another dependency.

Falsifier — A Pair resource, a successful load, or any failure other than ClassNotFoundException.

Independent control — CC742.3

- **parent** · finite original JVM · matched. {"return": "providers=[],load=java.lang.ClassNotFoundException"} [Evidence](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json)
- **fix** · finite original JVM · matched. {"return": "providers=[],load=java.lang.ClassNotFoundException"} [Evidence](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json)

### Control · CC742.3

Both revisions expose exactly one Hex provider and load the class from commons-codec:commons-codec:1.22.1.

Use the same root runtime query. Look up org.apache.commons.codec.binary.Hex.

The unchanged direct Codec dependency has default compile scope. Optional dependencies are visible to the declaring project. A positive load distinguishes the intended runtime classpath from an empty one.

Falsifier — Missing or duplicate Hex, failure to load it, or an unexpected code-source artifact or digest.

Independent control — CC742.3

- **parent** · finite original JVM · matched. {"return": "providers=[commons-codec:commons-codec:1.22.1],loaded=commons-codec:commons-codec:1.22.1"} [Evidence](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json)
- **fix** · finite original JVM · matched. {"return": "providers=[commons-codec:commons-codec:1.22.1],loaded=commons-codec:commons-codec:1.22.1"} [Evidence](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json)

### Challenge · CC742.4

On each revision the Collections class loads from the recorded main JAR, size returns 1, the Pair resource enumeration is empty and loading Pair throws ClassNotFoundException.

Use the original commons-collections4-4.6.1-SNAPSHOT.jar from this side alone in an otherwise empty directory and a fresh loader with the platform parent. Call org.apache.commons.collections4.CollectionUtils.size(Collections.singletonList("x")), then look up Pair.

The documented result for a collection is its size. A one-element JDK list has size one. A package-level readback can expose a bundled class that a Maven scope query omits.

Falsifier — Wrong Collections origin, failed call, a size other than 1, a Pair resource, or a different lookup outcome.

Independent control — CC742.3

- **parent** · finite original JVM · matched. {"return": "origin=main-jar,size=1,providers=[],load=java.lang.ClassNotFoundException"} [Evidence](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json)
- **fix** · finite original JVM · matched. {"return": "origin=main-jar,size=1,providers=[],load=java.lang.ClassNotFoundException"} [Evidence](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/observations.json)

## Preservation and coverage

Registered controls include CC742.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 641.9 minutes after submission.

Earlier stop in `20261203-224057-pr-commons-collect-7-review-57e1b001`. [Errno 2] No such file or directory: '/tmp/project-proof-j21z3s46/jars/fix/commons-collections4-4.6.1-SNAPSHOT.jar'

[`20261203-224057-pr-commons-collect-7-review-57e1b001` job specification](../../../../../jobs/2026/12/03/20261203-224057-pr-commons-collect-7-review-57e1b001.json)

[`20261203-224057-pr-commons-collect-7-review-7e003de0` job specification](../../../../../jobs/2026/12/03/20261203-224057-pr-commons-collect-7-review-7e003de0.json)

[Execution record and original classpath](runs/20261203-224057-pr-commons-collect-7-review-7e003de0/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
