# Proof Workflow review

In an HTML attribute, a hyphen or underscore after a legacy named reference should remain literal punctuation following the decoded character.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `444c5a5d9ebf`.** The original JVM returned `{"return": "&copy-"}`.

**Landed revision `cd22c55b4628`.** The original JVM returned `{"return": "©-"}`.

[Landed comparison](https://github.com/jhy/jsoup/compare/444c5a5d9ebf958aa5e834841455bf74384b9297...cd22c55b4628e5bc4d02d46973df7cc57cd2493d) · [Submitted PR](https://github.com/jhy/jsoup/pull/2596) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns the literal `&copy-`. Landed returns `©-`.

Pass `"&copy-"`.

HTML’s historical attribute exception for a missing semicolon applies before an ASCII alphanumeric or equals sign. A hyphen satisfies neither condition.

Falsifier — The reference remains spelled out on the merge or the hyphen disappears.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/receipts/a8824def80d95c1f5319123c11ccf0d01e19c55dbf7c93955170626fc657bdcd.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "&copy-"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/observations.json)
- **fix** · finite original JVM · matched. {"return": "©-"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/observations.json)

### Variation · q2

Parent returns `&copy_`. Landed returns `©_`.

Replace only the following hyphen with underscore.

Underscore is likewise outside the attribute exception.

Falsifier — The two punctuation cases disagree about decoding.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/receipts/aba5324a2f497f24c3a4f7b1da2c55eb32dcd2cdf36c14510e17bdebaa6bd1eb.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "&copy_"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/observations.json)
- **fix** · finite original JVM · matched. {"return": "©_"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/observations.json)

### Control · q3

Both preserve the literal `&copy=`.

Use `"&copy="` as the full attribute value.

Equals triggers the semicolonless attribute exception.

Falsifier — Either call yields a copyright sign.

Independent control — Independent expected readback: Equals triggers the semicolonless attribute exception.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/receipts/9ec5dcc93c026895e114464b24731ccc95434831c95ea894ade49b7176cef51d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "&copy="} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/observations.json)
- **fix** · finite original JVM · matched. {"return": "&copy="} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/observations.json)

### Challenge · q4

Parent gives [`&copy-`, `©-`]. Landed gives [`©-`, `©-`].

Parse `<a title="&copy-">&copy-</a>` with Jsoup.parse, then read attr("title") and text() in that order.

Text context has no attribute exception. Reading the parsed DOM checks tokenizer state and both consumers.

Falsifier — Decoding only works through the standalone unescaper or damages the text node.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/receipts/a67b6727a39ccab92b46216092c0be5c6d604f43b4e32016453c2a6ffccc0b13.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "&copy-|©-"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/observations.json)
- **fix** · finite original JVM · matched. {"return": "©-|©-"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/observations.json)

### Formal obligation · general

In an HTML attribute, a hyphen or underscore after a legacy named reference should remain literal punctuation following the decoded character.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #2588 and the pinned ParserTest and HtmlParserTest cover punctuation and equals in the two contexts. A semicolon-terminated entity is accepted by both revisions and would miss this change.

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
The first useful job result arrived 26.7 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jsoup-2596-54568199](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jsoup-2596-54568199` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jsoup-2596-54568199/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
