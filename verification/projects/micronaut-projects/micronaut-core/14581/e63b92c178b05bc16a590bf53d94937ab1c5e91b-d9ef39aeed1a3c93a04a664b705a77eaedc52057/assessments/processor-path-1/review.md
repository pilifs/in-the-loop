# Proof Workflow review

Compare the exact generated Micronaut metadata and schema bytes across two source permutations.

[Previous assessment](../../review.md)

**Primary intent — `metadata`: the merge behaves as predicted; the parent did not behave as predicted; `schema`: the change was observed as predicted, on the parent and on the merge.** Two configurations, one schema and two permutations. Other orders, processors and JDKs remain open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `e63b92c178b0`.** The registered finite prediction was refuted. The original JVM observation was `{"return": "equal=true|left={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|right={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|bytes1=eyJncm91cHMiOlt7Im5hbWUiOiJ6ZXRhLioiLCJ0eXBlIjoic2FtcGxlLlpldGEifSx7Im5hbWUiOiJhbHBoYSIsInR5cGUiOiJzYW1wbGUuQWxwaGEifV0sInByb3BlcnRpZXMiOlt7Im5hbWUiOiJ6ZXRhLioucG9ydCIsInR5cGUiOiJpbnQiLCJzb3VyY2VUeXBlIjoic2FtcGxlLlpldGEifSx7Im5hbWUiOiJ6ZXRhLiouaG9zdCIsInR5cGUiOiJqYXZhLmxhbmcuU3RyaW5nIiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn0seyJuYW1lIjoiYWxwaGEucG9ydCIsInR5cGUiOiJpbnQiLCJzb3VyY2VUeXBlIjoic2FtcGxlLkFscGhhIn1dfQ==|bytes2=eyJncm91cHMiOlt7Im5hbWUiOiJ6ZXRhLioiLCJ0eXBlIjoic2FtcGxlLlpldGEifSx7Im5hbWUiOiJhbHBoYSIsInR5cGUiOiJzYW1wbGUuQWxwaGEifV0sInByb3BlcnRpZXMiOlt7Im5hbWUiOiJ6ZXRhLioucG9ydCIsInR5cGUiOiJpbnQiLCJzb3VyY2VUeXBlIjoic2FtcGxlLlpldGEifSx7Im5hbWUiOiJ6ZXRhLiouaG9zdCIsInR5cGUiOiJqYXZhLmxhbmcuU3RyaW5nIiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn0seyJuYW1lIjoiYWxwaGEucG9ydCIsInR5cGUiOiJpbnQiLCJzb3VyY2VUeXBlIjoic2FtcGxlLkFscGhhIn1dfQ=="}`.

**Landed revision `d9ef39aeed1a`.** The registered finite prediction was established. The original JVM observation was `{"return": "equal=true|left={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|right={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|bytes1=eyJncm91cHMiOlt7Im5hbWUiOiJhbHBoYSIsInR5cGUiOiJzYW1wbGUuQWxwaGEifSx7Im5hbWUiOiJ6ZXRhLioiLCJ0eXBlIjoic2FtcGxlLlpldGEifV0sInByb3BlcnRpZXMiOlt7Im5hbWUiOiJhbHBoYS5wb3J0IiwidHlwZSI6ImludCIsInNvdXJjZVR5cGUiOiJzYW1wbGUuQWxwaGEifSx7Im5hbWUiOiJ6ZXRhLiouaG9zdCIsInR5cGUiOiJqYXZhLmxhbmcuU3RyaW5nIiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn0seyJuYW1lIjoiemV0YS4qLnBvcnQiLCJ0eXBlIjoiaW50Iiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn1dfQ==|bytes2=eyJncm91cHMiOlt7Im5hbWUiOiJhbHBoYSIsInR5cGUiOiJzYW1wbGUuQWxwaGEifSx7Im5hbWUiOiJ6ZXRhLioiLCJ0eXBlIjoic2FtcGxlLlpldGEifV0sInByb3BlcnRpZXMiOlt7Im5hbWUiOiJhbHBoYS5wb3J0IiwidHlwZSI6ImludCIsInNvdXJjZVR5cGUiOiJzYW1wbGUuQWxwaGEifSx7Im5hbWUiOiJ6ZXRhLiouaG9zdCIsInR5cGUiOiJqYXZhLmxhbmcuU3RyaW5nIiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn0seyJuYW1lIjoiemV0YS4qLnBvcnQiLCJ0eXBlIjoiaW50Iiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn1dfQ=="}`.

[Landed comparison](https://github.com/micronaut-projects/micronaut-core/compare/e63b92c178b05bc16a590bf53d94937ab1c5e91b...d9ef39aeed1a3c93a04a664b705a77eaedc52057) · [Submitted PR](https://github.com/micronaut-projects/micronaut-core/pull/14581) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · metadata

Generated metadata is stable on the landed processor. Both results retain both configurations' properties.

The same Alpha and Zeta configurations are compiled in opposite discovery orders, with the same declaration bytes.

Compare javac's raw emitted bytes before parsing. An independent JSON parser checks names and types against the source declarations.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · unexpected difference. {"return": "equal=true|left={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|right={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|bytes1=eyJncm91cHMiOlt7Im5hbWUiOiJ6ZXRhLioiLCJ0eXBlIjoic2FtcGxlLlpldGEifSx7Im5hbWUiOiJhbHBoYSIsInR5cGUiOiJzYW1wbGUuQWxwaGEifV0sInByb3BlcnRpZXMiOlt7Im5hbWUiOiJ6ZXRhLioucG9ydCIsInR5cGUiOiJpbnQiLCJzb3VyY2VUeXBlIjoic2FtcGxlLlpldGEifSx7Im5hbWUiOiJ6ZXRhLiouaG9zdCIsInR5cGUiOiJqYXZhLmxhbmcuU3RyaW5nIiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn0seyJuYW1lIjoiYWxwaGEucG9ydCIsInR5cGUiOiJpbnQiLCJzb3VyY2VUeXBlIjoic2FtcGxlLkFscGhhIn1dfQ==|bytes2=eyJncm91cHMiOlt7Im5hbWUiOiJ6ZXRhLioiLCJ0eXBlIjoic2FtcGxlLlpldGEifSx7Im5hbWUiOiJhbHBoYSIsInR5cGUiOiJzYW1wbGUuQWxwaGEifV0sInByb3BlcnRpZXMiOlt7Im5hbWUiOiJ6ZXRhLioucG9ydCIsInR5cGUiOiJpbnQiLCJzb3VyY2VUeXBlIjoic2FtcGxlLlpldGEifSx7Im5hbWUiOiJ6ZXRhLiouaG9zdCIsInR5cGUiOiJqYXZhLmxhbmcuU3RyaW5nIiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn0seyJuYW1lIjoiYWxwaGEucG9ydCIsInR5cGUiOiJpbnQiLCJzb3VyY2VUeXBlIjoic2FtcGxlLkFscGhhIn1dfQ=="} [Evidence](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json)
- **fix** · finite original JVM · matched. {"return": "equal=true|left={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|right={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|bytes1=eyJncm91cHMiOlt7Im5hbWUiOiJhbHBoYSIsInR5cGUiOiJzYW1wbGUuQWxwaGEifSx7Im5hbWUiOiJ6ZXRhLioiLCJ0eXBlIjoic2FtcGxlLlpldGEifV0sInByb3BlcnRpZXMiOlt7Im5hbWUiOiJhbHBoYS5wb3J0IiwidHlwZSI6ImludCIsInNvdXJjZVR5cGUiOiJzYW1wbGUuQWxwaGEifSx7Im5hbWUiOiJ6ZXRhLiouaG9zdCIsInR5cGUiOiJqYXZhLmxhbmcuU3RyaW5nIiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn0seyJuYW1lIjoiemV0YS4qLnBvcnQiLCJ0eXBlIjoiaW50Iiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn1dfQ==|bytes2=eyJncm91cHMiOlt7Im5hbWUiOiJhbHBoYSIsInR5cGUiOiJzYW1wbGUuQWxwaGEifSx7Im5hbWUiOiJ6ZXRhLioiLCJ0eXBlIjoic2FtcGxlLlpldGEifV0sInByb3BlcnRpZXMiOlt7Im5hbWUiOiJhbHBoYS5wb3J0IiwidHlwZSI6ImludCIsInNvdXJjZVR5cGUiOiJzYW1wbGUuQWxwaGEifSx7Im5hbWUiOiJ6ZXRhLiouaG9zdCIsInR5cGUiOiJqYXZhLmxhbmcuU3RyaW5nIiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn0seyJuYW1lIjoiemV0YS4qLnBvcnQiLCJ0eXBlIjoiaW50Iiwic291cmNlVHlwZSI6InNhbXBsZS5aZXRhIn1dfQ=="} [Evidence](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json)

### Intent · schema

Landed schema bytes agree across declaration order and the schema still describes host and port.

Compile @EachProperty with host and port declared in opposite order, keeping source discovery fixed.

Compare javac's raw emitted bytes before parsing. An independent JSON parser checks names and types against the source declarations.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "equal=false|left={host=string, port=integer}|right={host=string, port=integer}|bytes1=eyIkc2NoZW1hIjoiaHR0cHM6Ly9qc29uLXNjaGVtYS5vcmcvZHJhZnQvMjAyMC0xMi9zY2hlbWEiLCIkaWQiOiJ1cm46bWljcm9uYXV0OmNvbmZpZzpzYW1wbGUuWmV0YSIsInRpdGxlIjoic2FtcGxlLlpldGEiLCJ4LW1pY3JvbmF1dCI6eyJwcmVmaXgiOiJ6ZXRhIiwidHlwZSI6InNhbXBsZS5aZXRhIiwia2luZCI6ImVhY2gtcHJvcGVydHkiLCJjb250YWluZXIiOiJtYXAifSwidHlwZSI6Im9iamVjdCIsIm1pblByb3BlcnRpZXMiOjEsImFkZGl0aW9uYWxQcm9wZXJ0aWVzIjp7IiRyZWYiOiIjLyRkZWZzL0VudHJ5In0sIiRkZWZzIjp7IkVudHJ5Ijp7InR5cGUiOiJvYmplY3QiLCJwcm9wZXJ0aWVzIjp7InBvcnQiOnsidHlwZSI6ImludGVnZXIiLCJ4LW1pY3JvbmF1dC1qYXZhVHlwZSI6ImludCIsIngtbWljcm9uYXV0LXNvdXJjZVR5cGUiOiJzYW1wbGUuWmV0YSIsIngtbWljcm9uYXV0LXBhdGgiOiJ6ZXRhLioucG9ydCJ9LCJob3N0Ijp7InR5cGUiOiJzdHJpbmciLCJ4LW1pY3JvbmF1dC1qYXZhVHlwZSI6ImphdmEubGFuZy5TdHJpbmciLCJ4LW1pY3JvbmF1dC1zb3VyY2VUeXBlIjoic2FtcGxlLlpldGEiLCJ4LW1pY3JvbmF1dC1wYXRoIjoiemV0YS4qLmhvc3QifX19fX0=|bytes2=eyIkc2NoZW1hIjoiaHR0cHM6Ly9qc29uLXNjaGVtYS5vcmcvZHJhZnQvMjAyMC0xMi9zY2hlbWEiLCIkaWQiOiJ1cm46bWljcm9uYXV0OmNvbmZpZzpzYW1wbGUuWmV0YSIsInRpdGxlIjoic2FtcGxlLlpldGEiLCJ4LW1pY3JvbmF1dCI6eyJwcmVmaXgiOiJ6ZXRhIiwidHlwZSI6InNhbXBsZS5aZXRhIiwia2luZCI6ImVhY2gtcHJvcGVydHkiLCJjb250YWluZXIiOiJtYXAifSwidHlwZSI6Im9iamVjdCIsIm1pblByb3BlcnRpZXMiOjEsImFkZGl0aW9uYWxQcm9wZXJ0aWVzIjp7IiRyZWYiOiIjLyRkZWZzL0VudHJ5In0sIiRkZWZzIjp7IkVudHJ5Ijp7InR5cGUiOiJvYmplY3QiLCJwcm9wZXJ0aWVzIjp7Imhvc3QiOnsidHlwZSI6InN0cmluZyIsIngtbWljcm9uYXV0LWphdmFUeXBlIjoiamF2YS5sYW5nLlN0cmluZyIsIngtbWljcm9uYXV0LXNvdXJjZVR5cGUiOiJzYW1wbGUuWmV0YSIsIngtbWljcm9uYXV0LXBhdGgiOiJ6ZXRhLiouaG9zdCJ9LCJwb3J0Ijp7InR5cGUiOiJpbnRlZ2VyIiwieC1taWNyb25hdXQtamF2YVR5cGUiOiJpbnQiLCJ4LW1pY3JvbmF1dC1zb3VyY2VUeXBlIjoic2FtcGxlLlpldGEiLCJ4LW1pY3JvbmF1dC1wYXRoIjoiemV0YS4qLnBvcnQifX19fX0="} [Evidence](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json)
- **fix** · finite original JVM · matched. {"return": "equal=true|left={host=string, port=integer}|right={host=string, port=integer}|bytes1=eyIkc2NoZW1hIjoiaHR0cHM6Ly9qc29uLXNjaGVtYS5vcmcvZHJhZnQvMjAyMC0xMi9zY2hlbWEiLCIkaWQiOiJ1cm46bWljcm9uYXV0OmNvbmZpZzpzYW1wbGUuWmV0YSIsInRpdGxlIjoic2FtcGxlLlpldGEiLCJ4LW1pY3JvbmF1dCI6eyJwcmVmaXgiOiJ6ZXRhIiwidHlwZSI6InNhbXBsZS5aZXRhIiwia2luZCI6ImVhY2gtcHJvcGVydHkiLCJjb250YWluZXIiOiJtYXAifSwidHlwZSI6Im9iamVjdCIsIm1pblByb3BlcnRpZXMiOjEsImFkZGl0aW9uYWxQcm9wZXJ0aWVzIjp7IiRyZWYiOiIjLyRkZWZzL0VudHJ5In0sIiRkZWZzIjp7IkVudHJ5Ijp7InR5cGUiOiJvYmplY3QiLCJwcm9wZXJ0aWVzIjp7Imhvc3QiOnsidHlwZSI6InN0cmluZyIsIngtbWljcm9uYXV0LWphdmFUeXBlIjoiamF2YS5sYW5nLlN0cmluZyIsIngtbWljcm9uYXV0LXNvdXJjZVR5cGUiOiJzYW1wbGUuWmV0YSIsIngtbWljcm9uYXV0LXBhdGgiOiJ6ZXRhLiouaG9zdCJ9LCJwb3J0Ijp7InR5cGUiOiJpbnRlZ2VyIiwieC1taWNyb25hdXQtamF2YVR5cGUiOiJpbnQiLCJ4LW1pY3JvbmF1dC1zb3VyY2VUeXBlIjoic2FtcGxlLlpldGEiLCJ4LW1pY3JvbmF1dC1wYXRoIjoiemV0YS4qLnBvcnQifX19fX0=|bytes2=eyIkc2NoZW1hIjoiaHR0cHM6Ly9qc29uLXNjaGVtYS5vcmcvZHJhZnQvMjAyMC0xMi9zY2hlbWEiLCIkaWQiOiJ1cm46bWljcm9uYXV0OmNvbmZpZzpzYW1wbGUuWmV0YSIsInRpdGxlIjoic2FtcGxlLlpldGEiLCJ4LW1pY3JvbmF1dCI6eyJwcmVmaXgiOiJ6ZXRhIiwidHlwZSI6InNhbXBsZS5aZXRhIiwia2luZCI6ImVhY2gtcHJvcGVydHkiLCJjb250YWluZXIiOiJtYXAifSwidHlwZSI6Im9iamVjdCIsIm1pblByb3BlcnRpZXMiOjEsImFkZGl0aW9uYWxQcm9wZXJ0aWVzIjp7IiRyZWYiOiIjLyRkZWZzL0VudHJ5In0sIiRkZWZzIjp7IkVudHJ5Ijp7InR5cGUiOiJvYmplY3QiLCJwcm9wZXJ0aWVzIjp7Imhvc3QiOnsidHlwZSI6InN0cmluZyIsIngtbWljcm9uYXV0LWphdmFUeXBlIjoiamF2YS5sYW5nLlN0cmluZyIsIngtbWljcm9uYXV0LXNvdXJjZVR5cGUiOiJzYW1wbGUuWmV0YSIsIngtbWljcm9uYXV0LXBhdGgiOiJ6ZXRhLiouaG9zdCJ9LCJwb3J0Ijp7InR5cGUiOiJpbnRlZ2VyIiwieC1taWNyb25hdXQtamF2YVR5cGUiOiJpbnQiLCJ4LW1pY3JvbmF1dC1zb3VyY2VUeXBlIjoic2FtcGxlLlpldGEiLCJ4LW1pY3JvbmF1dC1wYXRoIjoiemV0YS4qLnBvcnQifX19fX0="} [Evidence](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json)

### Control · control

Both discovery orders preserve exactly the three registered names and types.

Parse both generated metadata files with a separate JSON library and compare property names and Java types against the fixture.

Compare javac's raw emitted bytes before parsing. An independent JSON parser checks names and types against the source declarations.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "{alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|{alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}"} [Evidence](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json)
- **fix** · finite original JVM · matched. {"return": "{alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|{alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}"} [Evidence](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json)

### Admission control · missing-annotation

Removing the pinned JSpecify annotation dependency prevents the same compiler control from generating its output.

The original failed processor path, using the identical control invocation on both revisions.

Both pinned core build scripts declare JSpecify on the API. The first execution and its unchanged control both threw before comparing bytes.

Falsifier — The original incomplete path produces the control result or a different exception chain.

Independent control — control

- **parent** · finite original JVM · matched. {"throws": "java.lang.RuntimeException", "causes": ["java.lang.RuntimeException", "java.lang.NoClassDefFoundError", "java.lang.ClassNotFoundException"]} [Evidence](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json)
- **fix** · finite original JVM · matched. {"throws": "java.lang.RuntimeException", "causes": ["java.lang.RuntimeException", "java.lang.NoClassDefFoundError", "java.lang.ClassNotFoundException"]} [Evidence](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/observations.json)

## Preservation and coverage

Registered controls include control.

The finite observations recorded 1 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.8 minutes after submission.

[`20261203-125200-verification-intake-micronaut-core-14581-377dee78` job specification](../../../../../../../jobs/2026/12/03/20261203-125200-verification-intake-micronaut-core-14581-377dee78.json)

[Execution record and original classpath](runs/20261203-125200-verification-intake-micronaut-core-14581-377dee78/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
