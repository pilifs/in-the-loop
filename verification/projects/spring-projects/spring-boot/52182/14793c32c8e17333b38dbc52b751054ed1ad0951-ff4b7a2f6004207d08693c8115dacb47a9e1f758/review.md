# Proof Workflow review

Spring Boot #52182 · Keep quoted braces separate from JSON structure

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `U07.5` · Both are predicted to give `u007b` then `baz`, losing equivalence to the literal-brace spelling. Both revisions returned `inputLength=16 slashIndex=2 / size=2 / [0]=String(5)=u007b / [1]=String(3)=baz / firstIsBrace=false`. [Claim](#remaining-defect--u075) · [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json) · candidate [`RC-ce6290b337`](../../../../../review-candidates.md#rc-ce6290b337)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U07.1 to U07.5 are the brief’s. Row U07.6 was added by this run and registered with them, before any measurement. The observations are of the explicitly constructed BasicJsonParser on the two pinned core/spring-boot archives and Temurin 25.0.5+8. Brackets inside strings, deeper nesting and other escapes than the two asked are outside them. U07.5 records what both revisions do with a Unicode escape; whether a later revision decodes it is outside this comparison. Both builds resolved the Spring Framework 7.0.10 snapshot of 2026-10-16, as setup recorded.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `14793c32c8e1`.** The original JVM observation was `{"return": "size=1 / [0]=String(7)={\",\"baz"}`.

**Landed revision `ff4b7a2f6004`.** The original JVM observation was `{"return": "size=2 / [0]=String(1)={ / [1]=String(3)=baz"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/14793c32c8e17333b38dbc52b751054ed1ad0951...ff4b7a2f6004207d08693c8115dacb47a9e1f758) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52182) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U07.1

One string containing `{","baz` → two strings `{` then `baz`.

Parse `["{","baz"]`.

Both quotation pairs are closed. The intervening comma separates two top-level array members.

Falsifier — The merged list has one combined string or loses the brace.

Alternative implementation — The merged list has one combined string or loses the brace.

Distinguishing public observation — Parse `["{","baz"]`. One string containing `{","baz` → two strings `{` then `baz`.

Independent control — U07.3 — Plain quoted values occupy two unambiguous slots.

Independent control — U07.3

- **parent** · finite original JVM · matched. {"return": "size=1 / [0]=String(7)={\",\"baz"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 / [0]=String(1)={ / [1]=String(3)=baz"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)

### Variation · U07.2

Both return two strings, `baz` then `{`.

Reverse only the two elements to `["baz","{"]`.

The separator now precedes the brace and the quoted brace remains data.

Falsifier — Either parser joins the strings or drops the final literal.

Alternative implementation — Either parser joins the strings or drops the final literal.

Distinguishing public observation — Reverse only the two elements to `["baz","{"]`. Both return two strings, `baz` then `{`.

Independent control — U07.3 — Plain quoted values occupy two unambiguous slots.

Independent control — U07.3

- **parent** · finite original JVM · matched. {"return": "size=2 / [0]=String(3)=baz / [1]=String(1)={"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 / [0]=String(3)=baz / [1]=String(1)={"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)

### Control · U07.3

Both return `x` followed by `baz`.

Substitute the ordinary letter `x` for the original brace in `["x","baz"]`.

Plain quoted values occupy two unambiguous slots.

Falsifier — Either result changes order, length or text.

Alternative implementation — Either result changes order, length or text.

Distinguishing public observation — Substitute the ordinary letter `x` for the original brace in `["x","baz"]`. Both return `x` followed by `baz`.

Independent control — Plain quoted values occupy two unambiguous slots.

Independent control — U07.3

- **parent** · finite original JVM · matched. {"return": "size=2 / [0]=String(1)=x / [1]=String(3)=baz"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 / [0]=String(1)=x / [1]=String(3)=baz"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)

### Challenge · U07.4

Outer keys `a,b,e` and only `c` under `b` → outer keys `a,b` with `a` equal to `}` and `b` containing `c=d` then `e=f`.

Call `parseMap` with `{"a":"}","b":{"c":"d","e":"f"}}`.

The real braces surrounding the nested object enclose both fields. A quoted closing brace cannot end that object.

Falsifier — On the merge `e` occurs at the top level or `b.e` is missing despite the outer string being intact.

Alternative implementation — The parser could keep the outer string whole and still count the quoted closing brace as structure: e would then leave b, and a count of outer values or a lookup of a alone would not show it.

Distinguishing public observation — Read the list’s size and every element’s class, length and exact text in order. For the map read the outer names in order, then follow b into its own map before looking for e in either place.

Independent control — U07.3 — Plain quoted values occupy two unambiguous slots.

Independent control — U07.3

- **parent** · finite original JVM · matched. {"return": "outer=[a, b, e] / a=String(1)=} / b=Map[c] / b.c=String(1)=d / b.e=absent / outer.e=String(3)=f\"}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "outer=[a, b] / a=String(1)=} / b=Map[c, e] / b.c=String(1)=d / b.e=String(1)=f / outer.e=absent"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)

### Remaining defect · U07.5

Both are predicted to give `u007b` then `baz`, losing equivalence to the literal-brace spelling.

Replace the original literal opening brace by its JSON escape in `["\u007b","baz"]`. Pass a literal backslash followed by `u007b` to the parser.

JSON decodes this escape to `{`. Both tokenizers appear to consume the slash and copy the following text without converting the four hex digits.

Falsifier — Either revision returns the decoded brace followed by `baz` for the escaped form.

Alternative implementation — The merge reworked how quotes are tracked. It could have started to decode Unicode escapes on the way, and the escaped spelling would then give the brace.

Distinguishing public observation — Replace the original literal opening brace by its JSON escape in `["\u007b","baz"]`. Pass a literal backslash followed by `u007b` to the parser. Both are predicted to give `u007b` then `baz`, losing equivalence to the literal-brace spelling.

Independent control — U07.3 — Plain quoted values occupy two unambiguous slots.

Independent control — U07.3

- **parent** · finite original JVM · matched. {"return": "inputLength=16 slashIndex=2 / size=2 / [0]=String(5)=u007b / [1]=String(3)=baz / firstIsBrace=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "inputLength=16 slashIndex=2 / size=2 / [0]=String(5)=u007b / [1]=String(3)=baz / firstIsBrace=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)

### Challenge · U07.6

Parent: one string of nine characters, `a"{","baz`. Landing: two strings, `a"{` then `baz`.

Parse `["a\"{","baz"]`: an escaped quote inside the first string, then a brace. The one backslash is made at run time.

An escaped quote does not end a JSON string. The brace after it is still data, and the comma after the closing quote separates two members.

Falsifier — The landing joins the two members, or loses the quote or the brace from the first.

Alternative implementation — The new quote tracking could flip on every quote character, escaped or not: a brace after an escaped quote would then count as structure again.

Distinguishing public observation — Parse `["a\"{","baz"]`: an escaped quote inside the first string, then a brace. The one backslash is made at run time. Parent: one string of nine characters, `a"{","baz`. Landing: two strings, `a"{` then `baz`.

Independent control — U07.3 — Plain quoted values occupy two unambiguous slots.

Independent control — U07.3

- **parent** · finite original JVM · matched. {"return": "inputLength=14 slashIndex=3 / size=1 / [0]=String(9)=a\"{\",\"baz / firstIsBrace=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "inputLength=14 slashIndex=3 / size=2 / [0]=String(3)=a\"{ / [1]=String(3)=baz / firstIsBrace=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json)

## Preservation and coverage

Registered controls include U07.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 20.1 minutes after submission.

[`20261221-120827-boot-u06-u10-json-co-u07-9a1003c9` job specification](../../../../../jobs/2026/12/21/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9.json)

[Execution record and original classpath](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/execution.json)

The caller follows the shape of verification/projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/public/caller/PublicCaller.java (case B06 of spring-03-boot, registered at 4f823df0b5d5): an explicit BasicJsonParser and a backslash made at run time. No observation of it is reused. Its parent holds the same BasicJsonParser.java blob as this landing (f9a809d50e7f) at a later revision, which the brief rules out as evidence here. Recorder.java is new in this registration and byte-identical in U06, U07, U08 and U09 (EW-1 and EW-2 of the brief); each pair compiles its own copy. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
