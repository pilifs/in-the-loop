# Proof Workflow review

Spring Boot #52528 · JSON string escapes decode once at the scalar boundary

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `B06.5` · The escaped colon is part of the key. Expect the parent to return au003Ab instead of a:b and the landing to throw JsonParseException caused by IllegalStateException. Neither supplies the requested value. The parent `26538599508a` returned `keys=[au003Ab] / size=1 / a:b=null / au003Ab=String(1)=v`. The merge `a8113be3b9b1` threw `org.springframework.boot.json.JsonParseException`. [Claim](#remaining-defect--b065) · [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json) · candidate [`RC-6faa6ff922`](../../../../../review-candidates.md#rc-6faa6ff922)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `26538599508a`.** The original JVM observation was `{"return": "keys=[a] / a=String(7)=xu0026y"}`.

**Landed revision `a8113be3b9b1`.** The original JVM observation was `{"return": "keys=[a] / a=String(3)=x&y"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/26538599508a0a95c00c41298f8f2356a5a0436b...a8113be3b9b1263fbebafcf50c6c17d9341c68e6) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52528) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B06.1

String `xu0026y` → string `x&y` at `a`.

Parse `{"a":"x\u0026y"}`.

Hexadecimal 0026 denotes the ampersand.

Falsifier — The merge returns the hex digits, a literal escape or a non-string.

Alternative implementation — The merge returns the hex digits, a literal escape or a non-string.

Distinguishing public observation — Parse `{"a":"x\u0026y"}`. String `xu0026y` → string `x&y` at `a`.

Independent control — B06.3 — The literal character needs no decoding.

Independent control — B06.3

- **parent** · finite original JVM · matched. {"return": "keys=[a] / a=String(7)=xu0026y"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)
- **fix** · finite original JVM · matched. {"return": "keys=[a] / a=String(3)=x&y"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)

### Variation · B06.2

String `xny` → `x`, one LF, `y` in a three-character string.

Change only the escape to `\n` in `{"a":"x\ny"}`.

The JSON newline escape denotes U+000A.

Falsifier — The merge retains the letter n, emits two characters for the escape or drops it.

Alternative implementation — The merge retains the letter n, emits two characters for the escape or drops it.

Distinguishing public observation — Change only the escape to `\n` in `{"a":"x\ny"}`. String `xny` → `x`, one LF, `y` in a three-character string.

Independent control — B06.3 — The literal character needs no decoding.

Independent control — B06.3

- **parent** · finite original JVM · matched. {"return": "keys=[a] / a=String(3)=xny"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)
- **fix** · finite original JVM · matched. {"return": "keys=[a] / a=String(3)=x\\ny"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)

### Control · B06.3

Both return the string `x&y`.

Parse `{"a":"x&y"}`.

The literal character needs no decoding.

Falsifier — Either reader modifies already decoded text.

Alternative implementation — Either reader modifies already decoded text.

Distinguishing public observation — Parse `{"a":"x&y"}`. Both return the string `x&y`.

Independent control — The literal character needs no decoding.

Independent control — B06.3

- **parent** · finite original JVM · matched. {"return": "keys=[a] / a=String(3)=x&y"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)
- **fix** · finite original JVM · matched. {"return": "keys=[a] / a=String(3)=x&y"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)

### Challenge · B06.4

String `xu005Cny` → the four characters x, backslash, n, y.

Parse `{"outer":{"a":"x\u005Cny"}}` and read `outer.a`.

U+005C supplies a backslash as data. A second decoding pass would turn the following n into a line break.

Falsifier — The merged nested result has a newline, residual hex digits or no backslash.

Alternative implementation — A second pass could turn the newly decoded backslash and n into one line break.

Distinguishing public observation — Read the exact keys and string lengths with visible escapes. Use a nested backslash followed by n and a colon inside an escaped property name.

Independent control — B06.3 — The literal character needs no decoding.

Independent control — B06.3

- **parent** · finite original JVM · matched. {"return": "keys=[outer] / outer.keys=[a] / outer.a=String(8)=xu005Cny"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)
- **fix** · finite original JVM · matched. {"return": "keys=[outer] / outer.keys=[a] / outer.a=String(4)=x\\\\ny"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)

### Remaining defect · B06.5

The escaped colon is part of the key. Expect the parent to return au003Ab instead of a:b and the landing to throw JsonParseException caused by IllegalStateException. Neither supplies the requested value.

Parse `{"a\u003Ab":"v"}`. Require one key `a:b` with value `v`.

U+003A in a quoted name is data. Token decoding precedes splitting at the first colon, so the decoded key can be split prematurely.

Falsifier — The expected key and value are recovered, or either revision differs from the predicted failure mode.

Alternative implementation — Decoding the colon before choosing a separator could split the quoted key and fail before any map is returned.

Distinguishing public observation — Parse `{"a\u003Ab":"v"}`. Require one key `a:b` with value `v`. Parent is predicted to use `au003Ab` as the key. Merge is predicted to throw `JsonParseException`. Both lack the requested lookup.

Independent control — B06.3 — The literal character needs no decoding.

Independent control — B06.3

- **parent** · finite original JVM · matched. {"return": "keys=[au003Ab] / size=1 / a:b=null / au003Ab=String(1)=v"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)
- **fix** · finite original JVM · matched. {"throws": "org.springframework.boot.json.JsonParseException", "causes": ["org.springframework.boot.json.JsonParseException", "java.lang.IllegalStateException"]} [Evidence](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json)

## Preservation and coverage

Registered controls include B06.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.9 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b06-2e0bd02b` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b06-2e0bd02b.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/execution.json)

Fresh caller. The shared Spring Boot profile at 3aff3aa005fa supplied the conditional build settings. No earlier verdict was reused.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
