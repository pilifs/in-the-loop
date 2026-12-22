# Proof Workflow review

Spring Boot #53002 · Report missing JSON property names at proxy invocation

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `U44.5` · On both revisions none of the three calls returns a value: each ends in an error of the JVM. `getName()` then returns `Ada`. Both revisions returned `projection created as a proxy: true; toString() does not return: throws java.lang.NoClassDefFoundError, root cause java.lang.StackOverflowError; hashCode() does not return: throws java.lang.NoClassDefFoundError, root cause java.lang.StackOv…`. [Claim](#remaining-defect--u445) · [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json) · candidate [`RC-6c3e89a91f`](../../../../../review-candidates.md#rc-6c3e89a91f)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U44.1 to U44.4 are the brief’s. Rows U44.5 to U44.6 were added by this run and registered with them, before any measurement. The observations are of `MappedObject` and its invocation handler in the two pinned buildpack/spring-boot-buildpack-platform archives (4.0.11-SNAPSHOT) with Jackson 3.1.9 and Spring Framework 7.0.11 on Temurin 25.0.5+8. The class path is the module’s runtime scope as setup recorded it. The caller’s subclass is in the unnamed package and uses the protected constructor, `of` and `valueAt` alone; nothing reaches the handler by reflection. The text of the parent’s `StringIndexOutOfBoundsException` is written by the JDK and is the one Temurin 25 gives for an empty `StringBuilder`. U44.5 is predicted in part: that none of the three calls returns a value, and the read that follows. Which error the JVM reports for a call that recurses without end depends on what it had loaded before, so the types in that answer are recorded and not predicted. Each of those calls runs on a thread of its own with a 256 KB stack. Boot’s own projections, a method with parameters and a default method are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `d93dbb17cbff`.** The original JVM observation was `{"return": "projection created as a proxy: true; get() throws java.lang.StringIndexOutOfBoundsException(Index 0 out of bounds for length 0), no cause"}`.

**Landed revision `e27cc0d10a1d`.** The original JVM observation was `{"return": "projection created as a proxy: true; get() throws java.lang.IllegalStateException(Missing name), no cause"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd...e27cc0d10a1d2ae929429e8c0b690a74c4229078) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/53002) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U44.1

Parent throws `StringIndexOutOfBoundsException` → merge throws `IllegalStateException` with message `Missing name`.

Invoke `get()` on a fresh projection.

Removing the accessor prefix leaves no property. The upstream contract check identifies that invalid state and its diagnostic.

Falsifier — The merge returns null, throws an indexing exception or fails at projection creation.

Alternative implementation — The merge returns null, throws an indexing exception or fails at projection creation.

Distinguishing public observation — Invoke `get()` on a fresh projection. Parent throws `StringIndexOutOfBoundsException` → merge throws `IllegalStateException` with message `Missing name`.

Independent control — U44.3 — The input explicitly supplies the key `name` at the chosen JSON pointer.

Independent control — U44.3

- **parent** · finite original JVM · matched. {"return": "projection created as a proxy: true; get() throws java.lang.StringIndexOutOfBoundsException(Index 0 out of bounds for length 0), no cause"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)
- **fix** · finite original JVM · matched. {"return": "projection created as a proxy: true; get() throws java.lang.IllegalStateException(Missing name), no cause"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)

### Variation · U44.2

Parent throws `StringIndexOutOfBoundsException` → merge throws `IllegalStateException` with `Missing name`.

Change only the invoked method to `is()`.

The second supported prefix also consumes the entire method name. The projection and return type are unchanged.

Falsifier — The second prefix leaks the indexing failure or produces a different diagnostic on the merge.

Alternative implementation — The second prefix leaks the indexing failure or produces a different diagnostic on the merge.

Distinguishing public observation — Change only the invoked method to `is()`. Parent throws `StringIndexOutOfBoundsException` → merge throws `IllegalStateException` with `Missing name`.

Independent control — U44.3 — The input explicitly supplies the key `name` at the chosen JSON pointer.

Independent control — U44.3

- **parent** · finite original JVM · matched. {"return": "projection created as a proxy: true; is() throws java.lang.StringIndexOutOfBoundsException(Index 0 out of bounds for length 0), no cause"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)
- **fix** · finite original JVM · matched. {"return": "projection created as a proxy: true; is() throws java.lang.IllegalStateException(Missing name), no cause"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)

### Control · U44.3

Both return the string `Ada`.

Call `getName()` first on an unused projection.

The input explicitly supplies the key `name` at the chosen JSON pointer.

Falsifier — A valid accessor fails, returns null or reads a different property.

Alternative implementation — A valid accessor fails, returns null or reads a different property.

Distinguishing public observation — Call `getName()` first on an unused projection. Both return the string `Ada`.

Independent control — The input explicitly supplies the key `name` at the chosen JSON pointer.

Independent control — U44.3

- **parent** · finite original JVM · matched. {"return": "projection created as a proxy: true; getName() returns String(3)=Ada"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)
- **fix** · finite original JVM · matched. {"return": "projection created as a proxy: true; getName() returns String(3)=Ada"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)

### Challenge · U44.4

Both reads return `Ada` on each revision, after the revision-specific exception.

Catch the exception from `get()` and call `getName()` twice on that same proxy.

A malformed accessor cannot change the selected JSON object. Compare with the same field read from an independent parse.

Falsifier — A later read fails or differs from the original name.

Alternative implementation — The failed call could leave the projection unusable, or the merge could have moved the check to where the projection is created. A valid read after the failure, on the same proxy, tells these apart.

Distinguishing public observation — Call `get()` on a new projection and keep what it throws, then call `getName()` twice on the same projection and compare both answers with the name that a separate Jackson mapper reads from the same text.

Independent control — U44.3 — The input explicitly supplies the key `name` at the chosen JSON pointer.

Independent control — U44.3

- **parent** · finite original JVM · matched. {"return": "projection created as a proxy: true; get() throws java.lang.StringIndexOutOfBoundsException(Index 0 out of bounds for length 0), no cause; getName() returns String(3)=Ada; getName() again returns String(3)=Ada; an independent parse reads String(3)=Ada"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)
- **fix** · finite original JVM · matched. {"return": "projection created as a proxy: true; get() throws java.lang.IllegalStateException(Missing name), no cause; getName() returns String(3)=Ada; getName() again returns String(3)=Ada; an independent parse reads String(3)=Ada"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)

### Remaining defect · U44.5

On both revisions none of the three calls returns a value: each ends in an error of the JVM. `getName()` then returns `Ada`.

On a new projection call `toString()`, `hashCode()` and `equals` with the projection itself, each on a thread of its own with a small stack, and then call `getName()`.

The handler answers a method that `Object` declares by invoking that method on the proxy again, which comes back to the handler. The pull request changes the name check and leaves this branch as it is.

Falsifier — One of the three calls returns a value on either revision.

Alternative implementation — A projection could be an ordinary object for the methods every object has, so that it can be logged, compared or used as a key. On both revisions those calls recurse until the stack is exhausted.

Distinguishing public observation — On a new projection call `toString()`, `hashCode()` and `equals` with the projection itself, each on a thread of its own with a small stack, and then call `getName()`. On both revisions none of the three calls returns a value: each ends in an error of the JVM. `getName()` then returns `Ada`.

Independent control — U44.3 — The input explicitly supplies the key `name` at the chosen JSON pointer.

Independent control — U44.3

- **parent** · finite original JVM · matched. {"return": "projection created as a proxy: true; toString() does not return: throws java.lang.NoClassDefFoundError, root cause java.lang.StackOverflowError; hashCode() does not return: throws java.lang.NoClassDefFoundError, root cause java.lang.StackOverflowError; equals(itself) does not return: throws java.lang.NoClassDefFoundError, root cause java.lang.StackOverflowError; then getName() returns String(3)=Ada"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)
- **fix** · finite original JVM · matched. {"return": "projection created as a proxy: true; toString() does not return: throws java.lang.NoClassDefFoundError, root cause java.lang.StackOverflowError; hashCode() does not return: throws java.lang.NoClassDefFoundError, root cause java.lang.StackOverflowError; equals(itself) does not return: throws java.lang.NoClassDefFoundError, root cause java.lang.StackOverflowError; then getName() returns String(3)=Ada"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)

### Variation · U44.6

Both return `true`.

Add `"active":true` to the person and call `isActive()` on a projection of an interface that declares `boolean isActive()`.

The second prefix is followed by a name here, and the input supplies the key `active`. The row is to `is()` what U44.3 is to `get()`.

Falsifier — A valid accessor with the second prefix fails or returns false.

Alternative implementation — The second prefix could never have worked, or the merge could refuse every method that starts with `is`. The failure of `is()` in U44.2 would then say nothing about the name check.

Distinguishing public observation — Add `"active":true` to the person and call `isActive()` on a projection of an interface that declares `boolean isActive()`. Both return `true`.

Independent control — U44.3 — The input explicitly supplies the key `name` at the chosen JSON pointer.

Independent control — U44.3

- **parent** · finite original JVM · matched. {"return": "projection created as a proxy: true; isActive() returns java.lang.Boolean(true)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)
- **fix** · finite original JVM · matched. {"return": "projection created as a proxy: true; isActive() returns java.lang.Boolean(true)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json)

## Preservation and coverage

Registered controls include U44.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.1 minutes after submission.

[`20261222-101238-boot-u41-u45-resourc-u44-466b6a9e` job specification](../../../../../jobs/2026/12/22/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e.json)

[Execution record and original classpath](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/execution.json)

examples/647-boot-buildpack-cache-selection (as of c998f984f008), the fixture the brief names, holds the record of a comparison of the buildpack builder and no caller source of its own. What is taken from it is the wiring: the buildpack platform module on the class path with its own Jackson and Spring Core. The projection interfaces and the `MappedObject` subclass are this caller’s. No file, observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and bytes as hex. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
