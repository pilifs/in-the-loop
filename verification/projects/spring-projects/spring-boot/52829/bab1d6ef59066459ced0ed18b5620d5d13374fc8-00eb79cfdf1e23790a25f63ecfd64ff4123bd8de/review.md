# Proof Workflow review

Spring Boot #52829 · Decode common messages with the selected charset

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `U13.5` · `[old, missing]` → `[old, old]` predicted. Reconfiguration may leave a stale key. The parent `bab1d6ef5906` returned `encoding=UTF-8 / resource(5)=6B 3D 6F 6C 64 / first: k[en_GB]=String(3)=old codePoints=U+006F U+006C U+0064 / commonMessages=null, same source configured again / second: k[en_GB]=String(7)=missing codePoints=U+006D U+0069 U+0073 U+0073 U+00…`. The merge `00eb79cfdf1e` returned `encoding=UTF-8 / resource(5)=6B 3D 6F 6C 64 / first: k[en_GB]=String(3)=old codePoints=U+006F U+006C U+0064 / commonMessages=null, same source configured again / second: k[en_GB]=String(3)=old codePoints=U+006F U+006C U+0064`. [Claim](#remaining-defect--u135) · [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json) · candidate [`RC-1962e6ae62`](../../../../../review-candidates.md#rc-1962e6ae62)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U13.1 to U13.5 are the brief’s. Rows U13.6 to U13.7 were added by this run and registered with them, before any measurement. The observations are of ResourceBasedMessageSourceConfigurer on the two pinned core/spring-boot-autoconfigure archives (4.2.1-SNAPSHOT) with Spring Framework 7.1.0 and Temurin 25.0.5+8, called directly with no application context and no basenames. XML common messages, bundle files and their own decoding are outside them. U13.7 covers every charset of this JDK that carries its probe unchanged (165 of 173), with one character for each.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `bab1d6ef5906`.** The original JVM observation was `{"return": "encoding=UTF-8 / A(4)=6B 3D C3 A9 / B(4)=6B 3D C3 B6 / order=[A, B] / k[en_GB]=String(2)=\\u00C3\\u00B6 codePoints=U+00C3 U+00B6"}`.

**Landed revision `00eb79cfdf1e`.** The original JVM observation was `{"return": "encoding=UTF-8 / A(4)=6B 3D C3 A9 / B(4)=6B 3D C3 B6 / order=[A, B] / k[en_GB]=String(1)=\\u00F6 codePoints=U+00F6"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/bab1d6ef59066459ced0ed18b5620d5d13374fc8...00eb79cfdf1e23790a25f63ecfd64ff4123bd8de) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52829) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U13.1

`U+00C3 U+00B6` → `ö`

Configure `[A, B]` and read `k`.

B overwrites A. Decoding B’s UTF-8 value as Latin-1 yields two characters, while UTF-8 yields one.

Falsifier — The merge returns two characters, `é` or a fallback.

Alternative implementation — The merge returns two characters, `é` or a fallback.

Distinguishing public observation — Configure `[A, B]` and read `k`. `U+00C3 U+00B6` → `ö`

Independent control — U13.3 — The explicit charset agrees with the legacy properties reader.

Independent control — U13.3

- **parent** · finite original JVM · matched. {"return": "encoding=UTF-8 / A(4)=6B 3D C3 A9 / B(4)=6B 3D C3 B6 / order=[A, B] / k[en_GB]=String(2)=\\u00C3\\u00B6 codePoints=U+00C3 U+00B6"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)
- **fix** · finite original JVM · matched. {"return": "encoding=UTF-8 / A(4)=6B 3D C3 A9 / B(4)=6B 3D C3 B6 / order=[A, B] / k[en_GB]=String(1)=\\u00F6 codePoints=U+00F6"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)

### Variation · U13.2

`U+00C3 U+00A9` → `é`

Reverse only the common file order to `[B, A]`.

A now supplies the last definition. The expected character is the string used to encode A.

Falsifier — The last file loses or the merged text is garbled.

Alternative implementation — The last file loses or the merged text is garbled.

Distinguishing public observation — Reverse only the common file order to `[B, A]`. `U+00C3 U+00A9` → `é`

Independent control — U13.3 — The explicit charset agrees with the legacy properties reader.

Independent control — U13.3

- **parent** · finite original JVM · matched. {"return": "encoding=UTF-8 / B(4)=6B 3D C3 B6 / A(4)=6B 3D C3 A9 / order=[B, A] / k[en_GB]=String(2)=\\u00C3\\u00A9 codePoints=U+00C3 U+00A9"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)
- **fix** · finite original JVM · matched. {"return": "encoding=UTF-8 / B(4)=6B 3D C3 B6 / A(4)=6B 3D C3 A9 / order=[B, A] / k[en_GB]=String(1)=\\u00E9 codePoints=U+00E9"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)

### Control · U13.3

Both return `ö`.

Configure ISO-8859-1 and supply a single resource encoded in ISO-8859-1 with `k=ö`.

The explicit charset agrees with the legacy properties reader.

Falsifier — Either revision returns a replacement character or fails to load.

Alternative implementation — Either revision returns a replacement character or fails to load.

Distinguishing public observation — Configure ISO-8859-1 and supply a single resource encoded in ISO-8859-1 with `k=ö`. Both return `ö`.

Independent control — The explicit charset agrees with the legacy properties reader.

Independent control — U13.3

- **parent** · finite original JVM · matched. {"return": "encoding=ISO-8859-1 / resource(3)=6B 3D F6 / k[en_GB]=String(1)=\\u00F6 codePoints=U+00F6"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)
- **fix** · finite original JVM · matched. {"return": "encoding=ISO-8859-1 / resource(3)=6B 3D F6 / k[en_GB]=String(1)=\\u00F6 codePoints=U+00F6"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)

### Challenge · U13.4

Before, each returns `U+0080`. After, each returns `€`.

Set `windows-1252`, supply `k=€` encoded in that charset, then read `k` for `Locale.UK` and `Locale.JAPAN`.

The Windows code page decodes the euro sign differently from Latin-1 and UTF-8. Common messages are independent of locale.

Falsifier — The merge assumes UTF-8 for every charset or changes the answer with locale.

Alternative implementation — The merge could read every common message as UTF-8 whatever charset was selected: the byte 80 is not valid UTF-8 and would come back as U+FFFD. Or the answer could depend on the locale asked.

Distinguishing public observation — Record the bytes of every resource, the configured charset and the order, then read k with the fallback text missing and compare the returned UTF-16 units and code points.

Independent control — U13.3 — The explicit charset agrees with the legacy properties reader.

Independent control — U13.3

- **parent** · finite original JVM · matched. {"return": "encoding=windows-1252 / resource(3)=6B 3D 80 / k[en_GB]=String(1)=\\u0080 codePoints=U+0080 / k[ja_JP]=String(1)=\\u0080 codePoints=U+0080"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)
- **fix** · finite original JVM · matched. {"return": "encoding=windows-1252 / resource(3)=6B 3D 80 / k[en_GB]=String(1)=\\u20AC codePoints=U+20AC / k[ja_JP]=String(1)=\\u20AC codePoints=U+20AC"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)

### Remaining defect · U13.5

`[old, missing]` → `[old, old]` predicted. Reconfiguration may leave a stale key.

Configure a single ASCII `k=old` resource, read `k`, then call `setCommonMessages(null)` and configure the same source again. Read `k` a second time.

The parent explicitly applies the cleared value. The merged [property mapper](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot/src/main/java/org/springframework/boot/context/properties/PropertyMapper.java) skips nulls. A fresh source with no resources has no such key.

Falsifier — The second merged read falls back to `missing`, or the parent also retains `old`.

Alternative implementation — The mapper could pass a null list on as a value, and the source would be cleared as the parent cleared it: the second read would then fall back to `missing` on both revisions.

Distinguishing public observation — Configure a single ASCII `k=old` resource, read `k`, then call `setCommonMessages(null)` and configure the same source again. Read `k` a second time. `[old, missing]` → `[old, old]` predicted. Reconfiguration may leave a stale key.

Independent control — U13.6 — An empty list is a value. The parent maps it to no properties, and the merge loads no file into an empty set. Either way the earlier key is gone.

Independent control — U13.6

- **parent** · finite original JVM · matched. {"return": "encoding=UTF-8 / resource(5)=6B 3D 6F 6C 64 / first: k[en_GB]=String(3)=old codePoints=U+006F U+006C U+0064 / commonMessages=null, same source configured again / second: k[en_GB]=String(7)=missing codePoints=U+006D U+0069 U+0073 U+0073 U+0069 U+006E U+0067"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)
- **fix** · finite original JVM · matched. {"return": "encoding=UTF-8 / resource(5)=6B 3D 6F 6C 64 / first: k[en_GB]=String(3)=old codePoints=U+006F U+006C U+0064 / commonMessages=null, same source configured again / second: k[en_GB]=String(3)=old codePoints=U+006F U+006C U+0064"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)

### Control · U13.6

Both return `[old, missing]`.

Repeat the reconfiguration history of U13.5 with `setCommonMessages(List.of())` in place of `null`.

An empty list is a value. The parent maps it to no properties, and the merge loads no file into an empty set. Either way the earlier key is gone.

Falsifier — Either revision still returns `old` on the second read: the stale key of U13.5 would then come from configuring twice, and not from the null.

Alternative implementation — Either revision still returns `old` on the second read: the stale key of U13.5 would then come from configuring twice, and not from the null.

Distinguishing public observation — Repeat the reconfiguration history of U13.5 with `setCommonMessages(List.of())` in place of `null`. Both return `[old, missing]`.

Independent control — U13.3 — The explicit charset agrees with the legacy properties reader.

Independent control — U13.3

- **parent** · finite original JVM · matched. {"return": "encoding=UTF-8 / resource(5)=6B 3D 6F 6C 64 / first: k[en_GB]=String(3)=old codePoints=U+006F U+006C U+0064 / commonMessages=empty list, same source configured again / second: k[en_GB]=String(7)=missing codePoints=U+006D U+0069 U+0073 U+0073 U+0069 U+006E U+0067"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)
- **fix** · finite original JVM · matched. {"return": "encoding=UTF-8 / resource(5)=6B 3D 6F 6C 64 / first: k[en_GB]=String(3)=old codePoints=U+006F U+006C U+0064 / commonMessages=empty list, same source configured again / second: k[en_GB]=String(7)=missing codePoints=U+006D U+0069 U+0073 U+0073 U+0069 U+006E U+0067"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)

### Challenge · U13.7

Of 173 charsets, 165 are swept. Parent: 28 return the probe, and all 165 return what `Properties.load` reads from the same bytes as ISO-8859-1. Merge: all 165 return the probe.

For every charset of the JDK that has an encoder and carries `k=` and one probe character unchanged, configure that charset with a single resource encoded in it and read `k`. The probe is the first of é, €, ж, あ, 中, א, ก, 가 and A that the charset carries.

The JDK’s own decoder for the selected charset gives the probe for all 165. For 28 of them the bytes of this line are the same as in ISO-8859-1.

Falsifier — A count differs: a charset the merge reads with another decoder, or one the parent already honoured.

Alternative implementation — The merge could honour UTF-8 and some single-byte charsets only. UTF-16, EBCDIC or a stateful Japanese encoding would then still come back garbled, and three examples would not show it.

Distinguishing public observation — For every charset of the JDK that has an encoder and carries `k=` and one probe character unchanged, configure that charset with a single resource encoded in it and read `k`. The probe is the first of é, €, ж, あ, 中, א, ก, 가 and A that the charset carries. Of 173 charsets, 165 are swept. Parent: 28 return the probe, and all 165 return what `Properties.load` reads from the same bytes as ISO-8859-1. Merge: all 165 return the probe.

Independent control — U13.3 — The explicit charset agrees with the legacy properties reader.

Independent control — U13.3

- **parent** · finite original JVM · matched. {"return": "charsets=173 cannotEncode=2 noProbe=6 swept=165 / readAsSelectedCharset=28 readAsLatin1=165 neither=0 / firstNotSelected=Big5"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)
- **fix** · finite original JVM · matched. {"return": "charsets=173 cannotEncode=2 noProbe=6 swept=165 / readAsSelectedCharset=165 readAsLatin1=28 neither=0 / firstNotSelected=none"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json)

## Preservation and coverage

Registered controls include U13.3, U13.6.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 37.3 minutes after submission.

[`20261221-135850-boot-u11-u15-message-u13-bfd1e090` job specification](../../../../../jobs/2026/12/21/20261221-135850-boot-u11-u15-message-u13-bfd1e090.json)

[Execution record and original classpath](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/execution.json)

The ordered property resources of examples/595-boot-indexed-message-bundles/caller/PublicCaller.java (as of 6b3d80f838e6) are the model for A and B; here they are ByteArrayResources given to the public configurer, with an explicit charset and one source across a reconfiguration (EW-2 and EW-3). No observation or verdict of that example is reused. Recorder.java is new in this registration and byte-identical in U11 to U15 (EW-1 to EW-3 of the brief); each pair compiles its own copy. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
