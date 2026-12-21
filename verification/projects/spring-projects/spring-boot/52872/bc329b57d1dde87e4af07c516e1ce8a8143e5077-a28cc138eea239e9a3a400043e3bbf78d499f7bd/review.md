# Proof Workflow review

Spring Boot #52872 · Find a message bundle whose filename contains a space

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U12.1 to U12.4 are the brief’s. Rows U12.5 to U12.6 were added by this run and registered with them, before any measurement. The observations are of MessageSourceAutoConfiguration on the two pinned core/spring-boot-autoconfigure archives (4.0.11-SNAPSHOT) with Spring Framework 7.0.11 and Temurin 25.0.5+8. Each context has a class loader of its own, which the condition’s cache is keyed by. User message sources and localized variants are left out, as the brief asks. U12.5 supplies the alias file the brief keeps out of its own rows, on purpose. U12.6 covers the eight ASCII characters Character.isWhitespace accepts other than CR and LF, once and doubled; other Unicode spaces and whitespace at the ends of a name are outside it.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `bc329b57d1dd`.** The original JVM observation was `{"return": "defaultLocale=de_DE / files: test/my messages.properties(8)=66 6F 6F 3D 62 61 72 0A / basename=test/my messages, test/other / messageSource=org.springframework.context.support.DelegatingMessageSource bundleSource=false / foo=String(7)=missing"}`.

**Landed revision `a28cc138eea2`.** The original JVM observation was `{"return": "defaultLocale=de_DE / files: test/my messages.properties(8)=66 6F 6F 3D 62 61 72 0A / basename=test/my messages, test/other / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / foo=String(3)=bar"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/bc329b57d1dde87e4af07c516e1ce8a8143e5077...a28cc138eea239e9a3a400043e3bbf78d499f7bd) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52872) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U12.1

`(false, missing)` → `(true, bar)`

Only the spaced file exists, first in the list.

The resource path matches the first token literally. Removing the space targets a nonexistent file.

Falsifier — The merge falls back to `missing` or never activates the bundle source.

Alternative implementation — The merge falls back to `missing` or never activates the bundle source.

Distinguishing public observation — Only the spaced file exists, first in the list. `(false, missing)` → `(true, bar)`

Independent control — U12.3 — An ordinary basename and its physical file agree under either whitespace rule.

Independent control — U12.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/my messages.properties(8)=66 6F 6F 3D 62 61 72 0A / basename=test/my messages, test/other / messageSource=org.springframework.context.support.DelegatingMessageSource bundleSource=false / foo=String(7)=missing"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/my messages.properties(8)=66 6F 6F 3D 62 61 72 0A / basename=test/my messages, test/other / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / foo=String(3)=bar"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)

### Variation · U12.2

`(false, missing)` → `(true, bar)`

Reverse only the basename order to `test/other, test/my messages`.

The missing first choice supplies no value. The second token still names the same file.

Falsifier — The merge finds the bundle only when listed first.

Alternative implementation — The merge finds the bundle only when listed first.

Distinguishing public observation — Reverse only the basename order to `test/other, test/my messages`. `(false, missing)` → `(true, bar)`

Independent control — U12.3 — An ordinary basename and its physical file agree under either whitespace rule.

Independent control — U12.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/my messages.properties(8)=66 6F 6F 3D 62 61 72 0A / basename=test/other, test/my messages / messageSource=org.springframework.context.support.DelegatingMessageSource bundleSource=false / foo=String(7)=missing"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/my messages.properties(8)=66 6F 6F 3D 62 61 72 0A / basename=test/other, test/my messages / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / foo=String(3)=bar"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)

### Control · U12.3

Both return `(true, bar)`.

Use the single basename `test/plain` with `test/plain.properties` containing `foo=bar`.

An ordinary basename and its physical file agree under either whitespace rule.

Falsifier — Either context uses the default message.

Alternative implementation — Either context uses the default message.

Distinguishing public observation — Use the single basename `test/plain` with `test/plain.properties` containing `foo=bar`. Both return `(true, bar)`.

Independent control — An ordinary basename and its physical file agree under either whitespace rule.

Independent control — U12.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/plain.properties(8)=66 6F 6F 3D 62 61 72 0A / basename=test/plain / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / foo=String(3)=bar"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/plain.properties(8)=66 6F 6F 3D 62 61 72 0A / basename=test/plain / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / foo=String(3)=bar"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)

### Challenge · U12.4

Both activate the bundle source and return `[bar, second]` in that order.

Keep the original list and add `test/other.properties` containing `foo=other` and `extra=second`. Read `foo`, then `extra` with the same fallback.

The plain file suffices to activate either revision. Bundle lookup prefers the first matching key and continues for a key absent there.

Falsifier — `foo` resolves to `other`, or `extra` is lost.

Alternative implementation — With both files present the plain one activates the source on either revision. A source that then read its bundles in another order, or stopped at the first, would give other or lose extra: activation alone would not show it.

Distinguishing public observation — Record the class of the bean named messageSource and whether it is a ResourceBundleMessageSource, then read each code in order through the context with the fallback text missing and Locale.UK.

Independent control — U12.3 — An ordinary basename and its physical file agree under either whitespace rule.

Independent control — U12.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/my messages.properties(8)=66 6F 6F 3D 62 61 72 0A; test/other.properties(23)=66 6F 6F 3D 6F 74 68 65 72 0A 65 78 74 72 61 3D 73 65 63 6F 6E 64 0A / basename=test/my messages, test/other / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / foo=String(3)=bar / extra=String(6)=second"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/my messages.properties(8)=66 6F 6F 3D 62 61 72 0A; test/other.properties(23)=66 6F 6F 3D 6F 74 68 65 72 0A 65 78 74 72 61 3D 73 65 63 6F 6E 64 0A / basename=test/my messages, test/other / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / foo=String(3)=bar / extra=String(6)=second"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)

### Challenge · U12.5

`(true, missing)` → `(false, missing)`.

Keep the original list and supply only `test/mymessages.properties`, the name without its space, containing `foo=alias`.

The parent’s condition looks for the name with its space removed and finds this file, while the source it then creates asks for the name as written. After the merge both use the name as written, and no file has it.

Falsifier — Either revision returns `alias`, or the merge still activates the bundle source.

Alternative implementation — On the parent the condition and the source could have agreed on the name without the space: the alias file would then answer `alias`, and the defect would be one misnamed lookup and not two readings of one property.

Distinguishing public observation — Keep the original list and supply only `test/mymessages.properties`, the name without its space, containing `foo=alias`. `(true, missing)` → `(false, missing)`.

Independent control — U12.3 — An ordinary basename and its physical file agree under either whitespace rule.

Independent control — U12.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/mymessages.properties(10)=66 6F 6F 3D 61 6C 69 61 73 0A / basename=test/my messages, test/other / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / foo=String(7)=missing"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: test/mymessages.properties(10)=66 6F 6F 3D 61 6C 69 61 73 0A / basename=test/my messages, test/other / messageSource=org.springframework.context.support.DelegatingMessageSource bundleSource=false / foo=String(7)=missing"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)

### Challenge · U12.6

Parent: none of the 16 activates the bundle source, and all 16 return `missing`. Merge: all 16 activate it and return `bar`.

For each of the eight ASCII characters other than CR and LF that `Character.isWhitespace` accepts, once and doubled, put it inside the name in place of the space: 16 names, each with its own file, class loader and context.

The parent removed every whitespace character before it looked. The merge splits at commas and trims the ends of each name alone.

Falsifier — A count differs: a character the merge still removes or collapses, or one the parent keeps.

Alternative implementation — The repair could keep a single U+0020 and still normalise other whitespace, or a run of it: a name with a tab or two spaces would pass the landed test and miss its file.

Distinguishing public observation — For each of the eight ASCII characters other than CR and LF that `Character.isWhitespace` accepts, once and doubled, put it inside the name in place of the space: 16 names, each with its own file, class loader and context. Parent: none of the 16 activates the bundle source, and all 16 return `missing`. Merge: all 16 activate it and return `bar`.

Independent control — U12.3 — An ordinary basename and its physical file agree under either whitespace rule.

Independent control — U12.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / characters=U+0009 U+000B U+000C U+001C U+001D U+001E U+001F U+0020 separators=16 / activated=0 bar=0 missing=16 other=0 / firstNotRead=U+0009"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / characters=U+0009 U+000B U+000C U+001C U+001D U+001E U+001F U+0020 separators=16 / activated=16 bar=16 missing=0 other=0 / firstNotRead=none"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json)

## Preservation and coverage

Registered controls include U12.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 37.3 minutes after submission.

[`20261221-135850-boot-u11-u15-message-u12-6629738d` job specification](../../../../../jobs/2026/12/21/20261221-135850-boot-u11-u15-message-u12-6629738d.json)

[Execution record and original classpath](runs/20261221-135850-boot-u11-u15-message-u12-6629738d/execution.json)

The class loader over a resource root of its own in examples/601-boot-isolated-message-loaders/caller/PublicCaller.java (as of 6b3d80f838e6) is kept, with its check of the bundle source beside the value. A space inside a name and two bundles in varying order are new (EW-1 and EW-3). No observation or verdict of that example is reused. Recorder.java is new in this registration and byte-identical in U11 to U15 (EW-1 to EW-3 of the brief); each pair compiles its own copy. MessageContexts.java, the auto-configuration harness, is new and byte-identical in U11 and U12 (EW-1). The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
