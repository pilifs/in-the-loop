# Proof Workflow review

Spring Boot #52989 · Escaped key spaces distinguish adjacent properties

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| unresolved | unknown |

[Pinned source and consumers](routing.json)

**Parent `0274313ccd4e`.** The original JVM observation was `{"return": "sources=1 / plain=second space=null / JDK plain=first space=second / testResourceVisible=false"}`.

**Landed revision `a5a20ef7269b`.** The original JVM observation was `{"return": "sources=1 / plain=first space=second / JDK plain=first space=second / testResourceVisible=false"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b...a5a20ef7269b31a92eac23ff946ac61460006bb1) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52989) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B03.1

`(second, null)` → `(first, second)`.

Load the lines in the stated order.

`java.util.Properties.load` treats escaped whitespace as key data, so the two assignments name distinct keys.

Falsifier — Either merged lookup misses its value or returns the other value.

Alternative implementation — Either merged lookup misses its value or returns the other value.

Distinguishing public observation — Load the lines in the stated order. `(second, null)` → `(first, second)`.

Independent control — B03.3 — Unescaped separator whitespace ends the key and the last assignment wins.

Independent control — B03.3

- **parent** · finite original JVM · matched. {"return": "sources=1 / plain=second space=null / JDK plain=first space=second / testResourceVisible=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json)
- **fix** · finite original JVM · matched. {"return": "sources=1 / plain=first space=second / JDK plain=first space=second / testResourceVisible=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json)

### Variation · B03.2

`(first, null)` → `(first, second)`.

Reverse only the two physical lines.

A collision depends on the last assignment. Distinct keys do not.

Falsifier — Reversal changes either merged lookup.

Alternative implementation — Reversal changes either merged lookup.

Distinguishing public observation — Reverse only the two physical lines. `(first, null)` → `(first, second)`.

Independent control — B03.3 — Unescaped separator whitespace ends the key and the last assignment wins.

Independent control — B03.3

- **parent** · finite original JVM · matched. {"return": "sources=1 / plain=first space=null / JDK plain=first space=second / testResourceVisible=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json)
- **fix** · finite original JVM · matched. {"return": "sources=1 / plain=first space=second / JDK plain=first space=second / testResourceVisible=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json)

### Control · B03.3

Both give `(second, null)`.

Remove only the backslash from the second line of the original fixture.

Unescaped separator whitespace ends the key and the last assignment wins.

Falsifier — The loader treats padding as a second key.

Alternative implementation — The loader treats padding as a second key.

Distinguishing public observation — Remove only the backslash from the second line of the original fixture. Both give `(second, null)`.

Independent control — Unescaped separator whitespace ends the key and the last assignment wins.

Independent control — B03.3

- **parent** · finite original JVM · matched. {"return": "sources=1 / plain=second space=null / JDK plain=second space=null / testResourceVisible=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json)
- **fix** · finite original JVM · matched. {"return": "sources=1 / plain=second space=null / JDK plain=second space=null / testResourceVisible=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json)

### Challenge · B03.4

`(second, null)` → `(first, second)`, with merged results equal to the JDK reader.

Spell the escaped space as the literal six characters `\u0020` in the original input. Compare the same two lookups with `Properties.load`.

Equivalent escape spellings should yield the same decoded key.

Falsifier — The merge handles a backslash-space but collapses its Unicode equivalent.

Alternative implementation — Trimming after escape decoding would still coalesce the Unicode spelling and let the final assignment win.

Distinguishing public observation — Compare the plain and space-suffixed keys in order against Java Properties on the same byte array. Check visibility of the separate upstream test resource.

Independent control — B03.3 — Unescaped separator whitespace ends the key and the last assignment wins.

Independent control — B03.3

- **parent** · finite original JVM · matched. {"return": "sources=1 / plain=second space=null / JDK plain=first space=second / testResourceVisible=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json)
- **fix** · finite original JVM · matched. {"return": "sources=1 / plain=first space=second / JDK plain=first space=second / testResourceVisible=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json)

## Preservation and coverage

Registered controls include B03.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.8 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b03-4a7552da` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b03-4a7552da.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/execution.json)

EW-1 shares the PropertyFixture.java source with B04 in this batch. Each pair compiles it separately. The loader source is identical at the B04 landing and B03 parent. No measurement is shared.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
