# Proof Workflow review

Spring Framework #37857 · Select a form writer for an Object declaration

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `b87492c8cc05`.** The original JVM observation was `{"return": "form=false multipart=false"}`.

**Landed revision `3e21b82fabde`.** The original JVM observation was `{"return": "form=true multipart=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/b87492c8cc057ea3028d1a1db4a33a52e8805422...3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37857) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W01.1

`[false,false]` → `[true,true]`.

`target = ResolvableType.forClass(Object.class)`.

The smart writer API identifies `valueClass` as the class to write. Both writers accept this concrete map.

Falsifier — Either writer refuses the actual value on the merge.

Alternative implementation — Either writer refuses the actual value on the merge.

Distinguishing public observation — `target = ResolvableType.forClass(Object.class)`. `[false,false]` → `[true,true]`.

Independent control — W01.3 — This fully specified body already fits both converters.

Independent control — W01.3

- **parent** · finite original JVM · matched. {"return": "form=false multipart=false"} [Evidence](runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json)
- **fix** · finite original JVM · matched. {"return": "form=true multipart=true"} [Evidence](runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json)

### Variation · W01.2

`[false,false]` → `[true,true]`.

Change only `target` to `ResolvableType.NONE`.

Omitting generic metadata changes neither the runtime value nor its encodings.

Falsifier — A missing declaration still prevents selection.

Alternative implementation — A missing declaration still prevents selection.

Distinguishing public observation — Change only `target` to `ResolvableType.NONE`. `[false,false]` → `[true,true]`.

Independent control — W01.3 — This fully specified body already fits both converters.

Independent control — W01.3

- **parent** · finite original JVM · matched. {"return": "form=false multipart=false"} [Evidence](runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json)
- **fix** · finite original JVM · matched. {"return": "form=true multipart=true"} [Evidence](runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json)

### Control · W01.3

Both return `[true,true]`.

Declare `LinkedMultiValueMap.class` via `ResolvableType.forClass`.

This fully specified body already fits both converters.

Falsifier — Either explicit map declaration loses a writer.

Alternative implementation — Either explicit map declaration loses a writer.

Distinguishing public observation — Declare `LinkedMultiValueMap.class` via `ResolvableType.forClass`. Both return `[true,true]`.

Independent control — This fully specified body already fits both converters.

Independent control — W01.3

- **parent** · finite original JVM · matched. {"return": "form=true multipart=true"} [Evidence](runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json)
- **fix** · finite original JVM · matched. {"return": "form=true multipart=true"} [Evidence](runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json)

### Challenge · W01.4

`[false,false]` with no write → `[true,false]` with `field=value`.

Keep `Object`. Substitute a plain `LinkedHashMap<String,String>` containing the same pair. For an affirmative form decision, call `write` into a fresh in-memory HTTP output message and read the UTF-8 body.

Ordinary maps support URL encoding. The multipart writer requires a `MultiValueMap`. One field has a unique literal encoding here.

Falsifier — Both accept the plain map, both reject it, or the selected form writer emits different text.

Alternative implementation — Both writers could accept any map, or the form writer might select a value it cannot encode.

Distinguishing public observation — Read both decisions in order and the UTF-8 bytes after an affirmative plain-map form decision.

Independent control — W01.3 — This fully specified body already fits both converters.

Independent control — W01.3

- **parent** · finite original JVM · matched. {"return": "form=false multipart=false write=skipped"} [Evidence](runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json)
- **fix** · finite original JVM · matched. {"return": "form=true multipart=false body=field=value"} [Evidence](runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json)

## Preservation and coverage

Registered controls include W01.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 10.6 minutes after submission.

[`20261214-155830-spring-02-web-observ-w01-871093e2` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w01-871093e2.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w01-871093e2/execution.json)

EW-2. The readers in examples 487 and 490 are scope references. This caller uses a new byte-array output message and no previous verdict.

[Job states, qualified conclusions and reproduction details](review.json)
