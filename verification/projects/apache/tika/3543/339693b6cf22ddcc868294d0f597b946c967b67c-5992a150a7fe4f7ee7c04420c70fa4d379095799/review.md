# Proof Workflow review

Tika's packaged 3MF name, ZIP subtype and detector result on its original fixture

**Primary intent — open.** ZipParser was built. This caller exercises OPCPackageDetector directly. Parser metadata and service discovery remain open.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-resource | artifact-check |
| repository-test | pinned-source |
| repository-test | pinned-source |
| shipped-runtime | original-jvm |
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `339693b6cf22`.** The original JVM observation was `{"throws": "java.lang.NoClassDefFoundError"}`.

**Landed revision `5992a150a7fe`.** The original JVM observation was `{"throws": "java.lang.NoClassDefFoundError"}`.

[Landed comparison](https://github.com/apache/tika/compare/339693b6cf22ddcc868294d0f597b946c967b67c...5992a150a7fe4f7ee7c04420c70fa4d379095799) · [Submitted PR](https://github.com/apache/tika/pull/3543) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · registry

Resolve the former 3MF name and read the resolved type's supertype.

the previous registered name passed to the packaged registry

The old registry declares its own type with the ZIP parent. The new registry declares model/3mf and the original name as its alias.

Falsifier — A different returned type, ZIP parent, original registry digest or fixture reading.

Independent control — control

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.NoClassDefFoundError"} [Evidence](runs/20261202-204738-pr-tika-3543-5accb43-review-3814dfd2/observations.json)
- **fix** · finite original JVM · unexpected difference. {"throws": "java.lang.NoClassDefFoundError"} [Evidence](runs/20261202-204738-pr-tika-3543-5accb43-review-3814dfd2/observations.json)

### Intent · detector

Read the media type returned by the project's container detector.

one direct OPCPackageDetector invocation on the unchanged upstream 3MF fixture

The project's 3MF file carries a 3D-model relationship. The public detector owns the container classification.

Falsifier — A different returned type, ZIP parent, original registry digest or fixture reading.

Independent control — control

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.NoClassDefFoundError"} [Evidence](runs/20261202-204738-pr-tika-3543-5accb43-review-3814dfd2/observations.json)
- **fix** · finite original JVM · unexpected difference. {"throws": "java.lang.NoClassDefFoundError"} [Evidence](runs/20261202-204738-pr-tika-3543-5accb43-review-3814dfd2/observations.json)

### Control · control

Resolve application/zip and independently check that the fixture contains a 3D model part.

the same packaged registry and same fixture

ZIP type registration and the fixture's model member are independent of the renamed media type.

Falsifier — A different returned type, ZIP parent, original registry digest or fixture reading.

Independent control — control

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.NoClassDefFoundError"} [Evidence](runs/20261202-204738-pr-tika-3543-5accb43-review-3814dfd2/observations.json)
- **fix** · finite original JVM · unexpected difference. {"throws": "java.lang.NoClassDefFoundError"} [Evidence](runs/20261202-204738-pr-tika-3543-5accb43-review-3814dfd2/observations.json)

## Preservation and coverage

Registered controls include control.

The finite observations recorded 3 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 12.3 minutes after submission.

[`20261202-204738-pr-tika-3543-5accb43-review-3814dfd2` job specification](../../../../../jobs/2026/12/02/20261202-204738-pr-tika-3543-5accb43-review-3814dfd2.json)

[Execution record and original classpath](runs/20261202-204738-pr-tika-3543-5accb43-review-3814dfd2/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
