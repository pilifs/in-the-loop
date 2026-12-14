# Proof Workflow review

Spring Boot #52992 · Stack traces keep their final characters at the exact limit

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `dde2debdb098`.** The original JVM observation was `{"return": "15 chars [head\\n\\tat fra...]"}`.

**Landed revision `0274313ccd4e`.** The original JVM observation was `{"return": "15 chars [head\\n\\tat frame\\n]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/dde2debdb0985a0e62e174c9c949cd356c2f8e24...0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52992) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B10.1

The first 12 characters plus `...` → the full 15 characters including LF.

Set `k = 15`, the exact rendered length.

The two output lines occupy 5 and 10 characters. No character needs removal.

Falsifier — The merge adds dots or omits the final LF.

Alternative implementation — The merge adds dots or omits the final LF.

Distinguishing public observation — Set `k = 15`, the exact rendered length. The first 12 characters plus `...` → the full 15 characters including LF.

Independent control — B10.3 — There is even room for a three-character reserve.

Independent control — B10.3

- **parent** · finite original JVM · matched. {"return": "15 chars [head\\n\\tat fra...]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)
- **fix** · finite original JVM · matched. {"return": "15 chars [head\\n\\tat frame\\n]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)

### Variation · B10.2

Both give the first 11 characters plus `...`, total length 14.

Change only the cap to 14.

One character over budget requires the omission marker inside the cap.

Falsifier — Either output exceeds 14, omits the dots or retains the wrong prefix.

Alternative implementation — Either output exceeds 14, omits the dots or retains the wrong prefix.

Distinguishing public observation — Change only the cap to 14. Both give the first 11 characters plus `...`, total length 14.

Independent control — B10.3 — There is even room for a three-character reserve.

Independent control — B10.3

- **parent** · finite original JVM · matched. {"return": "14 chars [head\\n\\tat fr...]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)
- **fix** · finite original JVM · matched. {"return": "14 chars [head\\n\\tat fr...]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)

### Control · B10.3

Both produce the full 15-character string.

Set the cap to 18.

There is even room for a three-character reserve.

Falsifier — Extra dots or a changed frame appear.

Alternative implementation — Extra dots or a changed frame appear.

Distinguishing public observation — Set the cap to 18. Both produce the full 15-character string.

Independent control — There is even room for a three-character reserve.

Independent control — B10.3

- **parent** · finite original JVM · matched. {"return": "15 chars [head\\n\\tat frame\\n]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)
- **fix** · finite original JVM · matched. {"return": "15 chars [head\\n\\tat frame\\n]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)

### Challenge · B10.4

Parent `head\n` → merge `head\n...` through both public entries.

Set `k = 8`, exactly the first line plus three characters. Also print into a fresh `StringBuilder` with `printStackTrace`.

A complete first line can conceal an omitted second one. The marker still fits exactly.

Falsifier — The merged first line survives but missing frames are unmarked, or the two entries differ.

Alternative implementation — Reserving three characters unconditionally can silently omit the entire second line in a trace that ends at the reserve.

Distinguishing public observation — Read the complete output with tabs and final LF visible, compare both public printers at eight characters and separate configuration from printing.

Independent control — B10.3 — There is even room for a three-character reserve.

Independent control — B10.3

- **parent** · finite original JVM · matched. {"return": "string=5 chars [head\\n] / builder=5 chars [head\\n]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)
- **fix** · finite original JVM · matched. {"return": "string=8 chars [head\\n...] / builder=8 chars [head\\n...]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)

### Boundary · B10.5

Parent accepts the cap and prints the empty string → merge throws `IllegalArgumentException` at configuration.

Set `k = 2` and observe construction before printing.

The landed minimum is three characters, as asserted in the regression.

Falsifier — The merge silently emits an empty or abbreviated marker.

Alternative implementation — The small cap might be accepted and emit a partial omission marker only when printing.

Distinguishing public observation — Set `k = 2` and observe construction before printing. Parent accepts the cap and prints the empty string → merge throws `IllegalArgumentException` at configuration.

Independent control — B10.3 — There is even room for a three-character reserve.

Independent control — B10.3

- **parent** · finite original JVM · matched. {"return": "0 chars []"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)
- **fix** · finite original JVM · matched. {"return": "configuration threw java.lang.IllegalArgumentException cause=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json)

## Preservation and coverage

Registered controls include B10.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.9 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b10-e9353a05` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b10-e9353a05.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/execution.json)

Fresh caller. The shared Spring Boot profile at 3aff3aa005fa supplied the conditional build settings. No earlier verdict was reused.

[Job states, qualified conclusions and reproduction details](review.json)
