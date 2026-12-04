# Proof Workflow review

Tika's packaged 3MF name, ZIP subtype and detector result on its original fixture

**Primary outcome — the change was observed as predicted, on the parent and on the merge.** This consumer observes test membership and annotations on locally built original archives. ZipParser metadata, service discovery and installation in an external artifact repository remain unmeasured.

| Subject | Consumer | Selected method |
|---|---|---|
| documentation | API readers | pinned-source |
| shipped-resource | consumers of the packaged resource | artifact-check |
| published-test-tooling | downstream consumers of the attached test JAR | artifact-check |
| repository-test | upstream test authors | pinned-source |
| shipped-runtime | callers of the shipped API | original-jvm |
| shipped-runtime | callers of the shipped API | original-jvm |

**Packaged test oracle — established.** A downstream JVM can discover the new annotated 3MF registry test in the landed tika-core tests JAR. The parent test archive lacks that method.

A fresh JVM on each prepared revision loads MimeTypesReaderTest from the attached tests JAR and inspects the two named zero-argument methods. The main artifact is independently checked for absence of that tester.

Independent control — The independent existing testReadComment method is present with its Jupiter Test annotation in the same attached artifact on both pins.

[Registered question](bytecode-question.json) · [Class-file result](inspections/20261202-223200-pr-intake-routing-ti-registry-test-consum-b526006f/result.json)

An earlier delivery stopped here. [Errno 2] No such file or directory: '/home/filip/code/in-the-loop/verification/projects/apache/tika/3543/339693b6cf22ddcc868294d0f597b946c967b67c-5992a150a7fe4f7ee7c04420c70fa4d379095799/plan.json' [First stop](first-publication-stop.json)

Resolve the former 3MF name and read the resolved type's supertype.

- parent · `{"return": "application/vnd.ms-package.3dmanufacturing-3dmodel+xml|application/zip|0ec6a2a3b94dc1572b2f4062ef0a459292a473c894484444d309e6b2e3153e86"}`. [Original observation](../../runs/20261202-204738-pr-tika-3543-5accb43-review-9eebe503/observations.json)
- fix · `{"return": "model/3mf|application/zip|a5ad2740ce5f41f2e5fffcdabbe02d540da2e50ada496565d83f96ceadc0c1d2"}`. [Original observation](../../runs/20261202-204738-pr-tika-3543-5accb43-review-9eebe503/observations.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| new · registry | packaged resource check | established | — |
| new · detector | finite original JVM | established | — |
| new · control | packaged resource check | established | — |

This assessment reopened 3 original job receipts. The parent is `339693b6cf22ddcc868294d0f597b946c967b67c` and the landed revision is `5992a150a7fe4f7ee7c04420c70fa4d379095799`.
