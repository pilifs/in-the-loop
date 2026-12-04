# Proof Workflow review

Filename-free Tika detection with the registry loaded from each original core JAR.

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-resource | artifact-check |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `716b9b683229`.** The original JVM observation was `{"return": "application/x-sh|org/apache/tika/mime/tika-mimetypes.xml|5c31e5366a848709766c59286d70dfa2c97f9f3deb19a3a9a6aeda810adf77f1"}`.

**Landed revision `2c68426fc910`.** The original JVM observation was `{"return": "text/x-python|org/apache/tika/mime/tika-mimetypes.xml|b68edbf69b652d0c380de0f46187a0db63d0ae79fead62510d4b6090fe807959"}`.

[Landed comparison](https://github.com/apache/tika/compare/716b9b6832296cf608b9b777c5d1e0b89811b8e4...2c68426fc910d6461de6f8b31621a060b5165ec6) · [Submitted PR](https://github.com/apache/tika/pull/3473) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · python

The Python sample moves from the generic shell media type to Python.

An in-memory env python3 first line followed by one ASCII print statement. No filename.

The original MIME rule and generic shell signature have different priorities. The defining loader must select the unique registry whose bytes match the setup inventory.

Falsifier — A different registered return field on either revision or failure of the independently observed bash control.

Independent control — bash

- **parent** · finite original JVM · matched. {"return": "application/x-sh|org/apache/tika/mime/tika-mimetypes.xml|5c31e5366a848709766c59286d70dfa2c97f9f3deb19a3a9a6aeda810adf77f1"} [Evidence](runs/20261203-121500-verification-intake-tika-3473-c815df59/observations.json)
- **fix** · finite original JVM · matched. {"return": "text/x-python|org/apache/tika/mime/tika-mimetypes.xml|b68edbf69b652d0c380de0f46187a0db63d0ae79fead62510d4b6090fe807959"} [Evidence](runs/20261203-121500-verification-intake-tika-3473-c815df59/observations.json)

### Variation · offset

Moving the signature away from byte zero yields plain text.

The same Python sample has a leading newline, with no filename.

The original MIME rule and generic shell signature have different priorities. The defining loader must select the unique registry whose bytes match the setup inventory.

Falsifier — A different registered return field on either revision or failure of the independently observed bash control.

Independent control — bash

- **parent** · finite original JVM · matched. {"return": "text/plain|org/apache/tika/mime/tika-mimetypes.xml|5c31e5366a848709766c59286d70dfa2c97f9f3deb19a3a9a6aeda810adf77f1"} [Evidence](runs/20261203-121500-verification-intake-tika-3473-c815df59/observations.json)
- **fix** · finite original JVM · matched. {"return": "text/plain|org/apache/tika/mime/tika-mimetypes.xml|b68edbf69b652d0c380de0f46187a0db63d0ae79fead62510d4b6090fe807959"} [Evidence](runs/20261203-121500-verification-intake-tika-3473-c815df59/observations.json)

### Control · bash

The independent shell control keeps its shell media type and reads the original registry.

An in-memory env bash first line and an echo statement, with no filename.

The original MIME rule and generic shell signature have different priorities. The defining loader must select the unique registry whose bytes match the setup inventory.

Falsifier — A different registered return field on either revision or failure of the independently observed bash control.

Independent control — bash

- **parent** · finite original JVM · matched. {"return": "application/x-sh|org/apache/tika/mime/tika-mimetypes.xml|5c31e5366a848709766c59286d70dfa2c97f9f3deb19a3a9a6aeda810adf77f1"} [Evidence](runs/20261203-121500-verification-intake-tika-3473-c815df59/observations.json)
- **fix** · finite original JVM · matched. {"return": "application/x-sh|org/apache/tika/mime/tika-mimetypes.xml|b68edbf69b652d0c380de0f46187a0db63d0ae79fead62510d4b6090fe807959"} [Evidence](runs/20261203-121500-verification-intake-tika-3473-c815df59/observations.json)

## Preservation and coverage

Registered controls include bash.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 55.7 minutes after submission.

[`20261203-121500-verification-intake-tika-3473-c815df59` job specification](../../../../../jobs/2026/12/03/20261203-121500-verification-intake-tika-3473-c815df59.json)

[Execution record and original classpath](runs/20261203-121500-verification-intake-tika-3473-c815df59/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
