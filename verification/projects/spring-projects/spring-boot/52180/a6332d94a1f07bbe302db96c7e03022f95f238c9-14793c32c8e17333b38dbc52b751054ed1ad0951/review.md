# Proof Workflow review

Spring Boot #52180 · Keep an unmatched closing brace literal during message lookup

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U14.1 to U14.4 are the brief’s. Rows U14.5 to U14.6 were added by this run and registered with them, before any measurement. The observations are of the interpolator MessageInterpolatorFactory returns on the two pinned core/spring-boot archives (4.0.10-SNAPSHOT) and Temurin 25.0.5+8, with Hibernate Validator 9.0.2.Final, its logging and type libraries and the expression language of Tomcat 11.0.27 added to the launch as four declared files of the pin’s own test runtime class path. Both builds resolved the Spring Framework 7.0.10 snapshot of 2026-10-16, as setup recorded. The interpolation context is a stub with no constraint attributes. Other providers, expression-language terms and circular codes are outside them. U14.6 covers every template of up to five characters over five symbols, and none longer.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `a6332d94a1f0`.** The original JVM observation was `{"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(6)={top}} / result=threw java.lang.StringIndexOutOfBoundsException cause=null / providerAlone(String(6)=other})=String(6)=other} / resultEqualsProviderAlone=false / afterwards, the same interpolator on {top}: String(5)=other"}`.

**Landed revision `14793c32c8e1`.** The original JVM observation was `{"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(6)={top}} / result=String(6)=other} / providerAlone(String(6)=other})=String(6)=other} / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=other"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/a6332d94a1f07bbe302db96c7e03022f95f238c9...14793c32c8e17333b38dbc52b751054ed1ad0951) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52180) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U14.1

`StringIndexOutOfBoundsException` → `other}`.

Interpolate `{top}}`.

Only `{top}` is delimited. Its replacement is plain text and the final brace remains literal.

Falsifier — The merged call throws, drops the closing brace or expands `other` again.

Alternative implementation — The merged call throws, drops the closing brace or expands `other` again.

Distinguishing public observation — Interpolate `{top}}`. `StringIndexOutOfBoundsException` → `other}`.

Independent control — U14.3 — The replacement contains no parameter delimiters.

Independent control — U14.3

- **parent** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(6)={top}} / result=threw java.lang.StringIndexOutOfBoundsException cause=null / providerAlone(String(6)=other})=String(6)=other} / resultEqualsProviderAlone=false / afterwards, the same interpolator on {top}: String(5)=other"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)
- **fix** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(6)={top}} / result=String(6)=other} / providerAlone(String(6)=other})=String(6)=other} / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=other"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)

### Variation · U14.2

Both return `plain}`.

Change only the registered value of `top` to `plain`, a code with no entry.

The same balanced parameter resolves and the trailing character still has no opener.

Falsifier — Either call removes the brace or fails despite the absence of a second matching code.

Alternative implementation — Either call removes the brace or fails despite the absence of a second matching code.

Distinguishing public observation — Change only the registered value of `top` to `plain`, a code with no entry. Both return `plain}`.

Independent control — U14.3 — The replacement contains no parameter delimiters.

Independent control — U14.3

- **parent** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=plain other=otherValue / template=String(6)={top}} / result=String(6)=plain} / providerAlone(String(6)=plain})=String(6)=plain} / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=plain"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)
- **fix** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=plain other=otherValue / template=String(6)={top}} / result=String(6)=plain} / providerAlone(String(6)=plain})=String(6)=plain} / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=plain"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)

### Control · U14.3

Both return `other`.

Use the original source with the balanced template `{top}`.

The replacement contains no parameter delimiters.

Falsifier — Either call turns the bare result into `otherValue`.

Alternative implementation — Either call turns the bare result into `otherValue`.

Distinguishing public observation — Use the original source with the balanced template `{top}`. Both return `other`.

Independent control — The replacement contains no parameter delimiters.

Independent control — U14.3

- **parent** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(5)={top} / result=String(5)=other / providerAlone(String(5)=other)=String(5)=other / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=other"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)
- **fix** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(5)={top} / result=String(5)=other / providerAlone(String(5)=other)=String(5)=other / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=other"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)

### Challenge · U14.4

`StringIndexOutOfBoundsException` → the exact literal `other}`.

Pass `other}` directly to the original interpolator, with no first replacement.

The direct input is what the first legitimate replacement produces. Its bare registered name has no opening delimiter.

Falsifier — The merge handles the original template but throws on the direct text or resolves the bare name.

Alternative implementation — The repair could cover only a brace left behind by a replacement, and still take a bare registered name before a closing brace for a parameter.

Distinguishing public observation — Record the exact text the factory’s interpolator returns for the template, or the thrown type, beside what the provider’s default interpolator alone returns for the expected literal text, and then ask the same interpolator for the balanced template again.

Independent control — U14.3 — The replacement contains no parameter delimiters.

Independent control — U14.3

- **parent** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(6)=other} / result=threw java.lang.StringIndexOutOfBoundsException cause=null / providerAlone(String(6)=other})=String(6)=other} / resultEqualsProviderAlone=false / afterwards, the same interpolator on {top}: String(5)=other"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)
- **fix** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(6)=other} / result=String(6)=other} / providerAlone(String(6)=other})=String(6)=other} / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=other"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)

### Variation · U14.5

Both return `other}`.

Interpolate `{top}\}` with the original messages: the closing brace after the parameter is escaped with a backslash.

An escaped brace is never a delimiter on either revision. Boot skips it, and the provider removes the backslash.

Falsifier — Either call throws, keeps the backslash or expands `other`.

Alternative implementation — The parent’s failure could have come from any closing brace after a replacement, escaped or not: the supported spelling of a literal brace would then have failed too.

Distinguishing public observation — Interpolate `{top}\}` with the original messages: the closing brace after the parameter is escaped with a backslash. Both return `other}`.

Independent control — U14.3 — The replacement contains no parameter delimiters.

Independent control — U14.3

- **parent** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(7)={top}\\\\} / result=String(6)=other} / providerAlone(String(6)=other})=String(6)=other} / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=other"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)
- **fix** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: top=other other=otherValue / template=String(7)={top}\\\\} / result=String(6)=other} / providerAlone(String(6)=other})=String(6)=other} / resultEqualsProviderAlone=true / afterwards, the same interpolator on {top}: String(5)=other"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)

### Challenge · U14.6

Parent: 318 throw `StringIndexOutOfBoundsException`, the first being `t}`, and 3,587 return. Of the 1,364 with no opening brace, 170 throw and 1,194 equal the provider alone. Merge: none throws, and all 1,364 equal the provider alone.

With `t` → `o` and `o` → `v` registered, interpolate every template of one to five characters over `{`, `}`, a backslash, `t` and `o`: 3,905 templates. Ask the provider alone as well for the 1,364 that have no opening brace.

A transliteration of the pinned method gives the counts. A template with no opening brace has no parameter, so Boot hands it to the provider unchanged.

Falsifier — A count differs, or another exception type appears on either revision.

Alternative implementation — The two templates of the regression tests could be the only shapes repaired: a stray brace after nested parameters, after an escape or after several replacements would still throw.

Distinguishing public observation — With `t` → `o` and `o` → `v` registered, interpolate every template of one to five characters over `{`, `}`, a backslash, `t` and `o`: 3,905 templates. Ask the provider alone as well for the 1,364 that have no opening brace. Parent: 318 throw `StringIndexOutOfBoundsException`, the first being `t}`, and 3,587 return. Of the 1,364 with no opening brace, 170 throw and 1,194 equal the provider alone. Merge: none throws, and all 1,364 equal the provider alone.

Independent control — U14.3 — The replacement contains no parameter delimiters.

Independent control — U14.3

- **parent** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: t=o o=v / templates=3905 returned=3587 outOfBounds=318 otherThrown=0 / withoutOpeningBrace=1364 threw=170 equalsProviderAlone=1194 / firstOutOfBounds=String(2)=t}"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)
- **fix** · finite original JVM · matched. {"return": "interpolator=org.springframework.boot.validation.MessageSourceMessageInterpolator provider=org.hibernate.validator.messageinterpolation.ResourceBundleMessageInterpolator / messages: t=o o=v / templates=3905 returned=3905 outOfBounds=0 otherThrown=0 / withoutOpeningBrace=1364 threw=0 equalsProviderAlone=1364 / firstOutOfBounds=none"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json)

## Preservation and coverage

Registered controls include U14.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 37.6 minutes after submission.

[`20261221-135850-boot-u11-u15-message-u14-3887b16d` job specification](../../../../../jobs/2026/12/21/20261221-135850-boot-u11-u15-message-u14-3887b16d.json)

[Execution record and original classpath](runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/execution.json)

The explicit locale and key of examples/595-boot-indexed-message-bundles/caller/PublicCaller.java (as of 6b3d80f838e6) are kept, as a StaticMessageSource with English entries read with Locale.ENGLISH. The interpolator, the comparison with the provider alone and the fixed interpolation context are new. No observation or verdict of that example is reused. Recorder.java is new in this registration and byte-identical in U11 to U15 (EW-1 to EW-3 of the brief); each pair compiles its own copy. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
