# Proof Workflow review

HTML parsing should apply the foreign-name casing rules inside SVG and MathML while preserving the surrounding HTML behavior.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `093e2f58492c`.** The original JVM returned `{"return": "lineargradient,radialgradient,viewbox"}`.

**Landed revision `37aea4990297`.** The original JVM returned `{"return": "linearGradient,radialGradient,viewBox"}`.

[Landed comparison](https://github.com/jhy/jsoup/compare/093e2f58492c531667e551e8793513a41b22443e...37aea49902972cec9a53dc2c65023729f1c3715b) · [Submitted PR](https://github.com/jhy/jsoup/pull/2630) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, expect [lineargradient,radialgradient] and key viewbox. After, expect [linearGradient,radialGradient] and key viewBox on the first child.

Parse the two SVG child elements in the stated order.

The HTML parser’s SVG tag-name and attribute adjustment tables specify these spellings. DOM child order follows source order.

Falsifier — Names are merely found by a case-insensitive selector, remain lowercase or occupy the wrong positions.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/receipts/c83d068a3dbf4f1c1f3bc7885351f359c990fd0406aef48d7ca34c85935aa3cf.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "lineargradient,radialgradient,viewbox"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/observations.json)
- **fix** · finite original JVM · matched. {"return": "linearGradient,radialGradient,viewBox"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/observations.json)

### Variation · q2

Before, [radialgradient,lineargradient], key viewbox on the second child. After, [radialGradient,linearGradient], key viewBox on the second.

Reverse only the two complete sibling elements, leaving the attribute on lineargradient.

Sibling reordering must not change which element owns the attribute or which foreign table applies.

Falsifier — The slot changes but the key remains on the first node, or casing changes with position.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/receipts/a9a80f8d75978bc097ad3d8d0049b3e5da835f4265312015ab9d8417c7e8a29a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "radialgradient,lineargradient,viewbox"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/observations.json)
- **fix** · finite original JVM · matched. {"return": "radialGradient,linearGradient,viewBox"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/observations.json)

### Control · q3

Both preserve lower-case HTML names and key viewbox.

Use an HTML div instead of the SVG containing element, keeping the child source spelling and attributes.

The adjustment rules are namespace-specific.

Falsifier — Foreign-name casing leaks into HTML.

Independent control — Independent expected readback: The adjustment rules are namespace-specific.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/receipts/68e1a3088ce2c621164a0f728fa9bde4fe2e0eb0ab0c84b2d1d7fb242872e5c4.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "lineargradient,radialgradient,viewbox"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/observations.json)
- **fix** · finite original JVM · matched. {"return": "lineargradient,radialgradient,viewbox"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/observations.json)

### Challenge · q4

Before, expect definitionurl on both reads. After, expect definitionURL on both, with identical value.

Parse a MathML math element with an mi child bearing the lower-case definitionurl attribute. Read the stored key, serialize, then reparse with the HTML parser.

The MathML attribute adjustment table has this explicit spelling and serialized output must preserve the DOM meaning across a second parse.

Falsifier — The key is lowercase on the merge or the serialized form reparses differently.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/receipts/d9580d6a28884f3d12181dd29a954fa1118a080b0a1456f13fa7b45152fc58db.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "definitionurl=u,definitionurl=u"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/observations.json)
- **fix** · finite original JVM · matched. {"return": "definitionURL=u,definitionURL=u"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/observations.json)

### Formal obligation · general

HTML parsing should apply the foreign-name casing rules inside SVG and MathML while preserving the surrounding HTML behavior.

All supported inputs and caller histories at this public entry on the two pinned revisions.

HtmlParserTest and PositionTest cover foreign content. A non-null attribute read alone may succeed under case-insensitive lookup. Inspect exact stored names and child positions. The WHATWG tables cited by the PR are the independent spelling oracle.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.5 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jsoup-2630-0638e64c/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
