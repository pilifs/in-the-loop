# Proof Workflow review

Does a fresh Base16 reader recover the byte named by an independently supplied pair of symbols in a custom 16-byte alphabet?

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `B16.10` · Distinct one-byte values lack a lossless String representation through this codec on both revisions for the binary symbols in T. Both revisions returned `65533,65533/65533,65533/IAE`. [Claim](#remaining-defect--b1610) · [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json) · candidate [`RC-c7fd1b8a57`](../../../../../../../review-candidates.md#rc-c7fd1b8a57)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-commons-codec-434-99cdfaf1f632-brief`), 2026-12-10T05:22:48Z: Bind the ten frozen histories to the compiled caller, three loaded provider classes, compile and observation roles, and their paired change-plan qualification. Why: Before either revision runs, fix the byte identity and argument order of every observation, the same-deployment controls, the independent population replay and the exact qualification tools. All original predictions, controls and the maintainer question carry forward. Changes: check, control, environment, observation, other, prediction. [Record](plan-revisions/1.json)

## Maintainer input

- Should the String API state that a custom table with non-UTF-8 wire symbols can lose information even when the byte API is invertible?

**Parent `143dd5228c02`.** The original JVM observation was `{"return": "16"}`.

**Landed revision `f890da3cb532`.** The original JVM observation was `{"return": "1"}`.

[Landed comparison](https://github.com/apache/commons-codec/compare/143dd5228c02e8ea5db8414aedd9efdb4f9d19ee...f890da3cb5320745009160065ffe95aeb23b91a1) · [Submitted PR](https://github.com/apache/commons-codec/pull/434) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B16.1

A fresh reader decodes literal 10 under T to unsigned 1. The parent lacks this property.

Base16.builder().setEncodeTable(T).get().decode(ASCII("10")), one returned byte.

In T, the wire character 1 has digit value 0 and the wire character 0 has digit value 1. The first symbol supplies the high nibble.

Falsifier — The parent reads 1, the landing reads anything except 1, or either departs from its exact one-byte prediction.

Alternative implementation — The encoder changes but the decoder still interprets standard uppercase hex.

Distinguishing public observation — Read the length and unsigned value of the byte returned for the independently supplied wire pair.

Independent control — B16.3: a fresh default codec spells unsigned 47 as 2F and reads the separate literal 2F as 47.

Independent control — B16.3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/fd5bce62b4d8b24d3f7308f7342c6109b5da634a266ebe6efc84248782eb99ee.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "16"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Variation · B16.2

With the wire order reversed, T assigns literal 01 to unsigned 16. The parent lacks this property.

Repeat B16.1 with exactly the wire pair order changed to ASCII("01").

The digit at the first position is multiplied by 16. T maps the two symbols to 1 and 0 in this order.

Falsifier — Anything other than a one-byte 1 on the parent and a one-byte 16 on the landing.

Alternative implementation — Only the reported pair 10 is given a special case.

Distinguishing public observation — Decode 01 on the same configuration and compare the one-byte result with 16.

Independent control — B16.3: a fresh default codec spells unsigned 47 as 2F and reads the separate literal 2F as 47.

Independent control — B16.3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/01f403023bea0ab243cdc18af15dd9c53cda5c1d6e341f00a7efa3787b7abeea.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "16"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Control · B16.3

Default uppercase Base16 preserves the wire spelling and decoded value of unsigned 47.

new Base16().encodeToString(single byte 47), then decode the independent String literal 2F on that codec.

Standard base 16 represents 47 with digits 2 and 15, in that order.

Falsifier — Either side spells the wire differently, throws or returns anything other than one byte 47.

Alternative implementation — The custom table or lowercase mode becomes the default.

Distinguishing public observation — Check the exact case-sensitive text and the length and unsigned value read from 2F.

Independent control — B16.7: an explicitly supplied standard lower-case table spells unsigned 175 as af and decodes a separately supplied af as 175.

Remaining central question — Does a separately configured binary alphabet decode external wire pairs by its own digit positions?

Independent control — B16.7

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/0515dc2b6b7a757f9f676daef438e476426d870bad5eb1bc690fcaaf86946723.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2F/47"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "2F/47"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Challenge · B16.4

T assigns the specified wire and unique byte to each of its 256 ordered digit pairs. The parent lacks this property.

All integers u from 0 through 255 inclusive, ascending. Encode one source byte u. Independently construct the pair T[u/16], T[u%16] (integer division) and decode it.

Quotient and remainder give the wire symbols. The parent reads the two interchanged standard digits at their original values and excludes both high-bit symbols.

Falsifier — Any count or transcript digest differs, a result has the wrong length or an unexpected exception occurs.

Alternative implementation — A partial repair recognizes the upstream ASCII permutation but drops high-bit symbols or decodes one untested pair incorrectly.

Distinguishing public observation — Return exact/other/IAE counts and the SHA-256 of the ordered per-input public results using the registered population below.

Independent control — B16.3: a fresh default codec spells unsigned 47 as 2F and reads the separate literal 2F as 47.

Independent control — B16.3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/72221d791ff1ed547f5f18af70f80210d1d61ebf220d27b4adeee26d396899a3.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "144/52/60/59b8a82437ddec57cd7c3c2632e7f3ce443af60b04c96be50c5ae68a3a9754be"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "256/0/0/3f8ee17a28eaf6adc917f223df0517cafb7207055a979d1f04c0f96f0f00d70a"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Challenge · B16.5

Membership on T includes new binary symbols and excludes displaced uppercase digits.

Call isInAlphabet(byte) for unsigned values 255, 254, ASCII F, 239 in that order on a fresh codec configured with T.

The first two occur at indices 15 and 14. F and 239 occur nowhere in T.

Falsifier — Either four-boolean sequence differs in any position.

Alternative implementation — Decoding is repaired while public membership still consults the old table or treats high bytes as signed.

Distinguishing public observation — Read four booleans from the public single-byte overload including the displaced F and an unassigned interior value.

Independent control — B16.3: a fresh default codec spells unsigned 47 as 2F and reads the separate literal 2F as 47.

Independent control — B16.3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/67d3cc9ac46aa260d0b5b741020532c6ee2aba8663827bb179f4855eb27d9614.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false,false,true,false"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,true,false,false"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Intent · B16.6

The lower-case shortcut configures a decoder that reads the lowercase output. The parent shortcut lacks this property.

Fresh Base16.builder().setLowerCase(true).get().encodeToString(one byte 175), then decode the independent String literal af.

Digits 10 and 15 of the lower-case table are a and f. Upstream tests the shortcut with ab.

Falsifier — The parent decodes af to 175, the fix rejects it, or the spelling or result departs from the registered pair.

Alternative implementation — The shortcut selects only the forward alphabet.

Distinguishing public observation — Record the emitted spelling and separately read literal af. Distinguish the exception at decode from a failure at setup.

Independent control — B16.7: an explicitly supplied standard lower-case table spells unsigned 175 as af and decodes a separately supplied af as 175.

Independent control — B16.7

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/2cc0078c859e8ec763ce59031fcae819ea7ff383dd728ad24a57abb988f64f06.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "af/IAE"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "af/175"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Control · B16.7

Explicitly supplying the standard lower-case table preserves lowercase encoding and decoding.

Install ASCII 0123456789abcdef with setEncodeTable, build, encodeToString(one byte 175) and separately decode literal af.

The parent already recognizes this exact standard lower-case table by its contents.

Falsifier — Either side returns another spelling, fails or decodes anything but a single byte 175.

Alternative implementation — Explicit lowercase table selection loses its existing decoder when builder shortcuts change.

Distinguishing public observation — Read the case-sensitive spelling and the independently decoded byte on each pin.

Independent control — B16.3: a fresh default codec spells unsigned 47 as 2F and reads the separate literal 2F as 47.

Remaining central question — Do the shortcut and a genuinely nonstandard table also derive the correct inverse?

Independent control — B16.3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/2fa25156b108ed67558a12af586de543f81b6569f5c4ccd4682f8da689dc6f55.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "af/175"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "af/175"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Intent · B16.8

Each invalid table is rejected at the setter, after which the builder still yields a codec that reads 10 as unsigned 1. The parent accepts all three candidates.

From a fresh builder configured with T on each trial, install in order of trials: the 15-entry prefix of T, T with ASCII F appended, or T with its last entry replaced by T[14]. After return or IllegalArgumentException, call get().decode(ASCII("10")).

The setter requires 16 unique bytes. The landed derivation checks length and duplicate values before assigning either table.

Falsifier — Any of the three setter/readback pairs differs in outcome, stage or decoded value.

Alternative implementation — The setter checks length alone, delays validation until get(), or loses the swapped 0 and 1 mapping when rejection occurs.

Distinguishing public observation — Record normal return or exact setter exception, then the independent one-byte decode from the same builder for each candidate.

Independent control — B16.3: a fresh default codec spells unsigned 47 as 2F and reads the separate literal 2F as 47.

Independent control — B16.3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/6bfee16096bcabb6bee79b8ab5d921e823c0dca1080d7ebd3dbfd470680e49d0.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "accepted/16,accepted/16,accepted/16"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "IAE/1,IAE/1,IAE/1"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Intent · B16.9

Passing a null encode table restores the default uppercase codec. The parent cannot finish building it.

On a builder with T installed, call setEncodeTable((byte[]) null), then get(), encodeToString(one byte 255) and decode literal FF if get succeeds.

The inherited setter documents a default reset. Parent passes a null default to its superclass and construction requires a non-null encode table. The landed override selects the uppercase table for null.

Falsifier — The parent constructs a codec, the exception occurs at a different stage, or the fix fails to give FF and one byte 255.

Alternative implementation — Null selects the old forward alphabet, leaves T as the inverse, or keeps a missing encoder until construction.

Distinguishing public observation — Record the failing call or read both the uppercase spelling and its independently supplied public decode.

Independent control — B16.3: a fresh default codec spells unsigned 47 as 2F and reads the separate literal 2F as 47.

Independent control — B16.3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/db0beff4a573a6795d4f52ea4662128b9821e68bbbe9462b18566e53f8a773ac.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "get/NullPointerException"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "FF/255"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

### Remaining defect · B16.10

Distinct one-byte values lack a lossless String representation through this codec on both revisions for the binary symbols in T.

Call encodeToString first on one byte 238 and then on one byte 255. Record both strings as Unicode code points, then decode the second String.

T[14] and T[15] are 254 and 255. Each is an invalid UTF-8 leading byte. The String methods convert through UTF-8; replacement re-encodes with initial byte 239, outside both decoding alphabets here.

Falsifier — Either text differs from the predicted two replacement characters, the texts differ from one another, or decode returns normally or throws a different exception.

Alternative implementation — The String API preserves distinct binary spellings through a reversible byte-to-character mapping.

Distinguishing public observation — Compare the actual two code-point sequences and the independent outcome of decoding the second text. B16.3 exercises an ASCII text round trip on both pins.

Independent control — B16.3: a fresh default codec spells unsigned 47 as 2F and reads the separate literal 2F as 47.

Independent control — B16.3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/receipts/0bd3b26bbf8a064a0423a6aea8caaf4ae8e08340de880b1d6be1557b4310802b.json) · [Change plan](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "65533,65533/65533,65533/IAE"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)
- **fix** · finite original JVM · matched. {"return": "65533,65533/65533,65533/IAE"} [Evidence](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/observations.json)

## Preservation and coverage

Registered controls include B16.3, B16.7.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 58.1 minutes after submission.

[`20261210-043106-pr-commons-codec-434-review-baef9914` job specification](../../../../../../../jobs/2026/12/10/20261210-043106-pr-commons-codec-434-review-baef9914.json)

[Change-plan attempt 20261210-043106-pr-commons-codec-434-review-15b9b88e](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

[`20261210-043106-pr-commons-codec-434-review-15b9b88e` job specification](../../../../../../../jobs/2026/12/10/20261210-043106-pr-commons-codec-434-review-15b9b88e.json)

[Execution record and original classpath](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/execution.json)

lookup: llm-dlc/loops/pr-commons-codec-434-99cdfaf1f632-brief.earlier-work.json. inputs: verification/experiments/first-attempt-evidence-hardening/inputs/codec-434.json. basis: Pinned upstream sources, the public issue and original-artifact inventories. Example 552 offers a literal-wire method from a different codec. The first-attempt transfer instructions supply the evidence requirements. No earlier answer for this pair or result of transplanting its tests informed the plan. domainContribution: The generated brief supplied every property, population, oracle, control, prediction and maintainer question. The domain worker implemented the public histories and a separate per-input check, bound compiled and loaded class identities, and registered the two job steps. The study transfer, the neutral Codec input card, the setup inventories, pinned source and ordinary workflow tooling informed the implementation. No earlier Codec #434 review, transplanted-test result or evaluator answer informed it.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
