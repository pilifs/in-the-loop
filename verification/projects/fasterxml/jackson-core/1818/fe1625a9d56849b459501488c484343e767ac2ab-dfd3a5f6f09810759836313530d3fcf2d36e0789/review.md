# Proof Workflow review

Reading a decimal token as a float should leave the original precision available to a later double getter.

## What this review found

**Changed by the merge, and registered as a defect — 2.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q6` · Both decimal getters preserve the literal. Parent then yields 9007199254740993L. Predict the merge yields 9007199254740992L. The parent `fe1625a9d568` returned `true,9007199254740993`. The merge `dfd3a5f6f098` returned `true,9007199254740992`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json) · candidate [`RC-f640fc9808`](../../../../../review-candidates.md#rc-f640fc9808)
- `q7` · Parent should signal numeric overflow. Predict the merge returns Long.MAX_VALUE after binary64 comparison and narrowing. The parent `fe1625a9d568` returned `true,overflow`. The merge `dfd3a5f6f098` returned `true,9223372036854775807`. [Claim](#remaining-defect--q7) · [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json) · candidate [`RC-ec0cc6d6f6`](../../../../../review-candidates.md#rc-ec0cc6d6f6)

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Predict NumberFormatException on direct conversion, versus int 0 followed by BigInteger.ZERO on both revisions. Both revisions returned `NumberFormatException,0,0`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json) · candidate [`RC-9dafe4c4e9`](../../../../../review-candidates.md#rc-9dafe4c4e9)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `fe1625a9d568`.** The original JVM returned `{"return": "true,3fb99999a0000000"}`.

**Landed revision `dfd3a5f6f098`.** The original JVM returned `{"return": "true,3fb999999999999a"}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/fe1625a9d56849b459501488c484343e767ac2ab...dfd3a5f6f09810759836313530d3fcf2d36e0789) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1818) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both give 0.1f first. Parent then returns 0.10000000149011612, the widened float. Landed returns the correctly rounded double, 0.1.

Call getFloatValue(), then getDoubleValue().

The decimal lies between binary floats. Rounding to binary32 and then widening differs from rounding the original text to binary64.

Falsifier — The merged double has the widened-float bits, or the first getter disagrees with the JDK float parser.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/receipts/096b7c3d01feee90bbfcc690f117888157848071026c3e9483e01aae9e7eb690.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,3fb99999a0000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,3fb999999999999a"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)

### Variation · q2

Both return binary64 0.1 first, then binary32 0.1f.

Reverse only the two getter calls.

A fresh parser has the original characters available for the first conversion. For this decimal the expected float is the same in either access order.

Falsifier — A different double or float bit pattern on either revision.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/receipts/52d76bca67733e35ad92e6f0d261386af0af3d1f5d180049701e66c4a4729624.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,3fb999999999999a"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,3fb999999999999a"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)

### Control · q3

Expect BIG_INTEGER, the JDK BigInteger.doubleValue() approximation, then the exact original BigInteger on both pins.

Use the integer literal 123456789012345678901234567890. Call getNumberType(), getDoubleValue(), then getBigIntegerValue().

The pinned parent already protects the character buffer for a deferred BigInteger. Issue #1814 describes an earlier failure on this history.

Falsifier — A missing-state exception or changed integer digits on either pin.

Independent control — Independent expected readback: The pinned parent already protects the character buffer for a deferred BigInteger. Issue #1814 describes an earlier failure on this history.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/receipts/3277808193306f0a6cba424e1d6ae5d4ddac7ecfa0e78123e8f208e68aa90206.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "BIG_INTEGER,true,123456789012345678901234567890"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)
- **fix** · finite original JVM · matched. {"return": "BIG_INTEGER,true,123456789012345678901234567890"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)

### Challenge · q4

First-token results follow the intent row. Both pins must return negative zero at both precisions on the second token, then END_ARRAY.

Parse [0.1,-0.0]. Use the intent getter order on the first token. Advance, repeat on the second token and read END_ARRAY.

The second token supplies its own sign and numeric text. The sign bits distinguish it from the first token and positive zero.

Falsifier — A stale approximation, positive-zero sign bit, or incorrect token transition.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/receipts/526cccc8ca9f2da9774e8c9bbac989291bb0bc4700d31ebfd7c8f0024d0cb15e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,3fb99999a0000000,80000000,8000000000000000,END_ARRAY"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,3fb999999999999a,80000000,8000000000000000,END_ARRAY"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)

### Remaining defect · q5

Predict NumberFormatException on direct conversion, versus int 0 followed by BigInteger.ZERO on both revisions.

Enable JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS for NaN. Compare fresh parsers calling getBigIntegerValue() directly or after getIntValue().

The PR explicitly leaves this order dependence open. NaN has no integral value; an earlier getter cannot change the token.

Falsifier — The two histories give the same conversion result or exception on the merge.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/receipts/b6bd69fd09b40f9f08f12c5f4d2f4d8118abfe10c9cb6c8119b07a9114be1aa3.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NumberFormatException,0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)
- **fix** · finite original JVM · matched. {"return": "NumberFormatException,0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)

### Remaining defect · q6

Both decimal getters preserve the literal. Parent then yields 9007199254740993L. Predict the merge yields 9007199254740992L.

Parse 9007199254740993.0. Force the exact decimal with getDecimalValue() before getLongValue().

The parent compares and converts the cached decimal. The merge’s floating-token path parses the text as a double first, which cannot represent 2⁵³+1.

Falsifier — The landed long equals the exact cached decimal’s longValueExact(), or the parent also rounds it.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/receipts/7a529793182d87a8e94dea6b167f873789d80efbdafe8ed8699505f5d07032b9.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,9007199254740993"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,9007199254740992"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)

### Remaining defect · q7

Parent should signal numeric overflow. Predict the merge returns Long.MAX_VALUE after binary64 comparison and narrowing.

Repeat that decimal-first history with 9223372036854775808.0, exactly 2⁶³.

The exact decimal exceeds Long.MAX_VALUE by one. The double upper bound rounds to 2⁶³, so the greater-than test can miss equality there.

Falsifier — The merge rejects the out-of-range token when the decimal has been read first.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/receipts/f45f7d1b73268623ff062aa35e164a3f229e2e6a2ec631d5c9f5eb856bf0b09e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,overflow"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,9223372036854775807"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/observations.json)

### Formal obligation · general

Reading a decimal token as a float should leave the original precision available to a later double getter.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #1814 predates this parent’s BigInteger safeguard. Its original history is a preservation control. The submitted PR documents the 0.1 widening and the unresolved NaN case. NumberDeferredAccess1814Test exercises accessor permutations on blocking and async parsers. The two exact-decimal boundary outcomes are independent predictions from both pinned conversion paths.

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
The first useful job result arrived 21.4 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jackson-core-1818-2e09993a/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
