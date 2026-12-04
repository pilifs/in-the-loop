# Proof Workflow review

Bind the StackLocator caller frame to the actual base and Java 9 members of the packaged Log4j archives.

**Primary intent — the property holds on the parent and on the merge.** The core JAR is checked at the member level; its corresponding runtime callers remain unmeasured.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| ci-build | artifact-check |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |
| unresolved | unknown |
| unresolved | unknown |
| shipped-runtime | original-jvm |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |
| repository-test | pinned-source |
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `d1f6587018db`.** The original JVM observation was `{"return": "frame=true|entry=META-INF/versions/9/org/apache/logging/log4j/util/StackLocator.class|sha256=3476f2b56ede0a80d4ea39f2768b557ad3b67c6f7ffa58c3303acc4501f9423c"}`.

**Landed revision `c23805af3a14`.** The original JVM observation was `{"return": "frame=true|entry=META-INF/versions/9/org/apache/logging/log4j/util/StackLocator.class|sha256=3476f2b56ede0a80d4ea39f2768b557ad3b67c6f7ffa58c3303acc4501f9423c"}`.

[Landed comparison](https://github.com/apache/logging-log4j2/compare/d1f6587018dbd8af2fd257af25aafdd98005cbf2...c23805af3a14c5cadd95f71353c6b2c074260261) · [Submitted PR](https://github.com/apache/logging-log4j2/pull/4260) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · versioned

The versioned bytes and expected original caller frame are both selected.

One direct StackLocator.getCallerClass(1) from a fixed Java 21 frame on each packaged API.

The selected resource URL identifies the member and its bytes; an independent caller compares class identity with its lexical frame. The older JDK is a negative control for a versioned origin.

Falsifier — A different registered return field on either revision or failure of the independently observed layout control.

Independent control — layout

- **parent** · finite original JVM · matched. {"return": "frame=true|entry=META-INF/versions/9/org/apache/logging/log4j/util/StackLocator.class|sha256=3476f2b56ede0a80d4ea39f2768b557ad3b67c6f7ffa58c3303acc4501f9423c"} [Evidence](runs/20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81/observations.json)
- **fix** · finite original JVM · matched. {"return": "frame=true|entry=META-INF/versions/9/org/apache/logging/log4j/util/StackLocator.class|sha256=3476f2b56ede0a80d4ea39f2768b557ad3b67c6f7ffa58c3303acc4501f9423c"} [Evidence](runs/20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81/observations.json)

### Variation · base

JDK 8 selects the base bytes and identifies the fixed base caller.

Compile the fixed base caller with the setup-locked JDK 8 and invoke it on the original API JAR.

The selected resource URL identifies the member and its bytes; an independent caller compares class identity with its lexical frame. The older JDK is a negative control for a versioned origin.

Falsifier — A different registered return field on either revision or failure of the independently observed layout control.

Independent control — layout

- **parent** · finite original JVM · matched. {"return": "1.8.0_512|org/apache/logging/log4j/util/StackLocator.class|true|baseSha256=bf93f670bcb8934f668673c59cc233f2705ec851b7b239f3e44fbfb1e1422695"} [Evidence](runs/20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81/observations.json)
- **fix** · finite original JVM · matched. {"return": "1.8.0_512|org/apache/logging/log4j/util/StackLocator.class|true|baseSha256=bf93f670bcb8934f668673c59cc233f2705ec851b7b239f3e44fbfb1e1422695"} [Evidence](runs/20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81/observations.json)

### Control · layout

API variants have distinct bytes, both manifests select multi-release semantics, and five core class pairs exist.

Read both original JAR manifests and the base and Java 9 members from their ZIP directories.

The selected resource URL identifies the member and its bytes; an independent caller compares class identity with its lexical frame. The older JDK is a negative control for a versioned origin.

Falsifier — A different registered return field on either revision or failure of the independently observed layout control.

Independent control — layout

- **parent** · finite original JVM · matched. {"return": "multi=true|distinct=true|coreMulti=true|corePairs=5"} [Evidence](runs/20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81/observations.json)
- **fix** · finite original JVM · matched. {"return": "multi=true|distinct=true|coreMulti=true|corePairs=5"} [Evidence](runs/20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81/observations.json)

### General obligation · core-behavior

Core variants preserve caller-visible behavior.

All callers using core Java 9 variants.

The selected resource URL identifies the member and its bytes; an independent caller compares class identity with its lexical frame. The older JDK is a negative control for a versioned origin.

Falsifier — An in-domain outcome contrary to the registered statement.

Independent control — layout

- **parent** · open · open. The core JAR is checked at the member level; its corresponding runtime callers remain unmeasured.
- **fix** · open · open. The core JAR is checked at the member level; its corresponding runtime callers remain unmeasured.

## Preservation and coverage

Registered controls include layout.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 43.4 minutes after submission.

[`20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81` job specification](../../../../../jobs/2026/12/03/20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81.json)

[Execution record and original classpath](runs/20261203-121500-verification-intake-logging-log4j2-4260-de1a5d81/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
