# Proof Workflow review

Spring Framework #36919 · Render method parameters from versioned class metadata

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `34ed7a5e2262`.** The original JVM observation was `{"return": "count=1 text=public java.lang.String demo.Probe.sample(.String[],.int) return=java.lang.String reflection=(java.lang.String[],int) agrees=false factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=aa9fa7c40d611659ab43da5e8ab41a0de23e4e6ac4b1550dbc91c5b60946ab71 tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"}`.

**Landed revision `6316c06a9772`.** The original JVM observation was `{"return": "count=1 text=public java.lang.String demo.Probe.sample(java.lang.String[],int) return=java.lang.String reflection=(java.lang.String[],int) agrees=true factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=aa9fa7c40d611659ab43da5e8ab41a0de23e4e6ac4b1550dbc91c5b60946ab71 tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/34ed7a5e2262a0999b41215aa8f805c32780245b...6316c06a9772a88001e73f04b595eb10ee42f4cb) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/36919) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C09.1

`(.String[],.int)` → `(java.lang.String[],int)`.

Read the declared `String[], int` signature.

The reflective parameter classes give the qualified component and primitive names in declaration order.

Falsifier — Either parameter is missing or wrongly qualified on the merge.

Alternative implementation — Either parameter is missing or wrongly qualified on the merge.

Distinguishing public observation — Read the declared `String[], int` signature. `(.String[],.int)` → `(java.lang.String[],int)`.

Independent control — C09.3 — A non-array reference already exposes a package directly.

Independent control — C09.3

- **parent** · finite original JVM · matched. {"return": "count=1 text=public java.lang.String demo.Probe.sample(.String[],.int) return=java.lang.String reflection=(java.lang.String[],int) agrees=false factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=aa9fa7c40d611659ab43da5e8ab41a0de23e4e6ac4b1550dbc91c5b60946ab71 tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"} [Evidence](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json)
- **fix** · finite original JVM · matched. {"return": "count=1 text=public java.lang.String demo.Probe.sample(java.lang.String[],int) return=java.lang.String reflection=(java.lang.String[],int) agrees=true factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=aa9fa7c40d611659ab43da5e8ab41a0de23e4e6ac4b1550dbc91c5b60946ab71 tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"} [Evidence](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json)

### Variation · C09.2

`(.int,.String[])` → `(int,java.lang.String[])`.

Reverse only the two parameters. Compile in a fresh fixture directory with the same class name.

The descriptor records the reversed parameter sequence.

Falsifier — The result reuses the original order or retains a leading dot.

Alternative implementation — The result reuses the original order or retains a leading dot.

Distinguishing public observation — Reverse only the two parameters. Compile in a fresh fixture directory with the same class name. `(.int,.String[])` → `(int,java.lang.String[])`.

Independent control — C09.3 — A non-array reference already exposes a package directly.

Independent control — C09.3

- **parent** · finite original JVM · matched. {"return": "count=1 text=public java.lang.String demo.Probe.sample(.int,.String[]) return=java.lang.String reflection=(int,java.lang.String[]) agrees=false factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=aa2e06512ccb2aac0212e05308cff052ae5c4b91f89722177d7836b64b296a56 tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"} [Evidence](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json)
- **fix** · finite original JVM · matched. {"return": "count=1 text=public java.lang.String demo.Probe.sample(int,java.lang.String[]) return=java.lang.String reflection=(int,java.lang.String[]) agrees=true factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=aa2e06512ccb2aac0212e05308cff052ae5c4b91f89722177d7836b64b296a56 tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"} [Evidence](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json)

### Control · C09.3

Both render `(java.lang.String)` with the same prefix and return name.

Use one ordinary reference parameter `String`.

A non-array reference already exposes a package directly.

Falsifier — Package, return type or modifiers change.

Alternative implementation — Package, return type or modifiers change.

Distinguishing public observation — Use one ordinary reference parameter `String`. Both render `(java.lang.String)` with the same prefix and return name.

Independent control — A non-array reference already exposes a package directly.

Independent control — C09.3

- **parent** · finite original JVM · matched. {"return": "count=1 text=public java.lang.String demo.Probe.sample(java.lang.String) return=java.lang.String reflection=(java.lang.String) agrees=true factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=490c5f779118261c5078a9ce30dfb38f763aaaccbf2d460fc03c51b2e5437ef8 tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"} [Evidence](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json)
- **fix** · finite original JVM · matched. {"return": "count=1 text=public java.lang.String demo.Probe.sample(java.lang.String) return=java.lang.String reflection=(java.lang.String) agrees=true factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=490c5f779118261c5078a9ce30dfb38f763aaaccbf2d460fc03c51b2e5437ef8 tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"} [Evidence](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json)

### Challenge · C09.4

`(.String[][],.int)` → `(java.lang.String[][],int)`. Only the merge should match the independent joined list.

Change the array to `String[][]` and obtain the same method through reflection. Join `Class.getTypeName()` values with commas.

The array rank comes from its descriptor and its package from the innermost component.

Falsifier — The merge loses a dimension or diverges from reflection.

Alternative implementation — Only direct reference names are qualified, the dimensions are erased or the reader silently uses ASM.

Distinguishing public observation — Check the complete signature against the reflected list and identify the actual factory, method implementation and versioned entries.

Independent control — C09.3 — A non-array reference already exposes a package directly.

Independent control — C09.3

- **parent** · finite original JVM · matched. {"return": "count=1 text=public java.lang.String demo.Probe.sample(.String[][],.int) return=java.lang.String reflection=(java.lang.String[][],int) agrees=false factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=d79def598fef9488ff2396201d6e79e9b8738c2cf1631a36de158c337ca5bf1e tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"} [Evidence](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json)
- **fix** · finite original JVM · matched. {"return": "count=1 text=public java.lang.String demo.Probe.sample(java.lang.String[][],int) return=java.lang.String reflection=(java.lang.String[][],int) agrees=true factory=ClassFileMetadataReaderFactory method=ClassFileMethodMetadata delegate=META-INF/versions/24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.class provider=META-INF/versions/24/org/springframework/core/type/classreading/ClassFileMethodMetadata.class probeSha256=d79def598fef9488ff2396201d6e79e9b8738c2cf1631a36de158c337ca5bf1e tagSha256=21b6216d3e018f0459349db368882c7fceb25d49f3ee4bba79cd65234e0548d6"} [Evidence](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json)

## Preservation and coverage

Registered controls include C09.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 28.8 minutes after submission.

[`20261214-130541-spring-01-core-obser-c09-0adfe3c6` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c09-0adfe3c6.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/execution.json)

Fresh demo fixtures per signature. No earlier caller or verdict reused. The original setup attempt retained no multi-release JAR. The corrected C09 receipt supplies both original JARs.

[Job states, qualified conclusions and reproduction details](review.json)
