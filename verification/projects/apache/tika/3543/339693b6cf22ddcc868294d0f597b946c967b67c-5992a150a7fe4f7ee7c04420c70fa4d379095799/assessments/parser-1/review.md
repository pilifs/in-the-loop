# Proof Workflow review

Tika’s 3MF container metadata after a direct ZipParser call

[Previous assessment](../packaging-1/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The original parser is called directly with a recording embedded-document extractor. Automatic parser selection, recursive child contents and other archives remain open.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-resource | artifact-check |
| published-test-tooling | artifact-check |
| repository-test | pinned-source |
| shipped-runtime | original-jvm |
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Withheld at admission**

- `advertised-base-types` · checker: needs 17.0.10+7 (exact), prepared 17.0.21+9 from Eclipse Adoptium. [Admission decision](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/execution.json)

**Parent `339693b6cf22`.** The original JVM observation was `{"return": "application/vnd.ms-package.3dmanufacturing-3dmodel+xml|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"}`.

**Landed revision `5992a150a7fe`.** The original JVM observation was `{"return": "model/3mf|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"}`.

[Landed comparison](https://github.com/apache/tika/compare/339693b6cf22ddcc868294d0f597b946c967b67c...5992a150a7fe4f7ee7c04420c70fa4d379095799) · [Submitted PR](https://github.com/apache/tika/pull/3543) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · detected

The detector-to-parser history preserves the former 3MF name on the parent and model/3mf on the landed revision. Both return the three embedded member names from the archive with no container exception.

Pass the media type returned by the original OPC detector to a fresh direct ZipParser. One unmodified test3mf.3mf, one parser invocation in a fresh JVM per revision, and a recording embedded-document extractor.

The project regression expects the 3MF container label on each revision and an embedded 3D/3dmodel.model entry.

Falsifier — A different container type, missing or repeated member, disagreement with the independent ZIP directory, or a recorded container exception.

Independent control — untyped

- **parent** · finite original JVM · matched. {"return": "application/vnd.ms-package.3dmanufacturing-3dmodel+xml|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"} [Evidence](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "model/3mf|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"} [Evidence](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/observations.json)

### Variation · legacy

The parent preserves the former 3MF label and the landed parser writes application/zip. Both return the three embedded member names from the archive with no container exception.

Supply the former 3MF name directly to ZipParser. One unmodified test3mf.3mf, one parser invocation in a fresh JVM per revision, and a recording embedded-document extractor.

The parent lists the former name among ZIP specializations. The landed parser removes it.

Falsifier — A different container type, missing or repeated member, disagreement with the independent ZIP directory, or a recorded container exception.

Independent control — untyped

- **parent** · finite original JVM · matched. {"return": "application/vnd.ms-package.3dmanufacturing-3dmodel+xml|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"} [Evidence](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "application/zip|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"} [Evidence](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/observations.json)

### Variation · canonical

The parent writes application/zip and the landed parser preserves model/3mf. Both return the three embedded member names from the archive with no container exception.

Supply the registered model/3mf name directly to ZipParser. One unmodified test3mf.3mf, one parser invocation in a fresh JVM per revision, and a recording embedded-document extractor.

The landed parser adds model/3mf to its ZIP specializations. The parent omits it.

Falsifier — A different container type, missing or repeated member, disagreement with the independent ZIP directory, or a recorded container exception.

Independent control — untyped

- **parent** · finite original JVM · matched. {"return": "application/zip|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"} [Evidence](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "model/3mf|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"} [Evidence](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/observations.json)

### Control · untyped

Both parsers assign application/zip with no incoming label. Both return the three embedded member names from the archive with no container exception.

Leave the input content type unset before parsing the same original fixture. One unmodified test3mf.3mf, one parser invocation in a fresh JVM per revision, and a recording embedded-document extractor.

Both parsers assign application/zip to this ordinary container when no incoming specialization is present. The Java ZIP directory independently identifies its three file members.

Falsifier — A different container type, missing or repeated member, disagreement with the independent ZIP directory, or a recorded container exception.

Independent control — untyped

- **parent** · finite original JVM · matched. {"return": "application/zip|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"} [Evidence](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "application/zip|3D/3dmodel.model,[Content_Types].xml,_rels/.rels|archiveMatches=true|clean=true"} [Evidence](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/observations.json)

### Formal obligation · advertised-base-types

The parser advertises ZIP and Java archives for the two registered selectors on both revisions.

Original ZipParser.getSupportedTypes, selector 0 for ZIP or 1 for Java archives, strict native checker on Temurin 17.0.10+7, unwind 32 and maximum array length 96.

Both pinned parsers publish the same ZIP and JAR base media types. The untyped parser independently exercises the ZIP container on the original fixture.

Falsifier — A missing type for either selector on a qualified revision, or an independent JVM readback of false.

Independent control — untyped

- **parent** · open · withheld at admission. checker: needs 17.0.10+7 (exact), prepared 17.0.21+9 from Eclipse Adoptium [Admission decision](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/execution.json)
- **fix** · open · withheld at admission. checker: needs 17.0.10+7 (exact), prepared 17.0.21+9 from Eclipse Adoptium [Admission decision](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/execution.json)

## Preservation and coverage

Registered controls include untyped.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 28.9 minutes after submission.

[`20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e` job specification](../../../../../../../jobs/2026/12/02/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e.json)

[Execution record and original classpath](runs/20261202-235838-pr-tika-3543-51f1643-review-b9c70d3e/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
