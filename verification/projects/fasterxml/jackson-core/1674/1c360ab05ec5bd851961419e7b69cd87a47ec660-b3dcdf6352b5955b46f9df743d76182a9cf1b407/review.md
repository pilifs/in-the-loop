# Proof Workflow review

Preserve Base64 text, padding and separator position at a line boundary

**Primary intent — the property holds on the parent and on the merge.**

**Parent `1c360ab05ec5`.** The original JVM observation was `{"return": "\"AQID~\""}`.

**Landed revision `b3dcdf6352b5`.** The original JVM observation was `{"return": "\"AQID~\""}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/1c360ab05ec5bd851961419e7b69cd87a47ec660...b3dcdf6352b5955b46f9df743d76182a9cf1b407) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1674) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return the characters `"AQID~"` including the two quotation marks and the trailing tilde.

01 02 03, maximum four characters per line

One complete 24-bit group consumes four sextets and completes exactly one line before the closing quote.

Falsifier — Missing final separator, different sextets, or wrong quote position.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/receipts/965db347911130836a14eba39561517b75e43121f71ebcdec4895c7310af739f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "\"AQID~\""} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "\"AQID~\""} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/observations.json)

### Variation · q2

Both produce `"AwIB~"`.

Reverse only the input bytes to 03 02 01

The same 24 bits in reverse byte order have sextets 0,48,8,1.

Falsifier — Reversed bytes are treated as the original sequence or change padding.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/receipts/2301a9f5179c5bb0fe9f5d0def743ac0f251ec57e90ed30f035be650cb9373b2.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "\"AwIB~\""} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "\"AwIB~\""} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/observations.json)

### Control · q3

Both produce `"AQI="`.

Use just 01 02 with the same settings

A two-byte tail needs one padding character and the partial-chunk path emits no separator.

Falsifier — Spurious separator or incorrect padding.

Independent control — Independent expected readback: A two-byte tail needs one padding character and the partial-chunk path emits no separator.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/receipts/52dcec7027067ce136050a85b8da69a290c63184e3c516e9aa7c25888e25891d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "\"AQI=\""} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "\"AQI=\""} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/observations.json)

### Challenge · q4

Both yield AQID followed by literal backslash and n. Decoding AQID yields 01 02 03.

Use the intent bytes with the default two-argument encode(input,false) on the same variant and decode the resulting sextets after removing the final two-character backslash-n separator

The two-argument API's wire separator and the decoder provide a second public boundary.

Falsifier — Wrong separator representation or different decoded bytes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/receipts/ebd3de8f4b6a94d14b9658d26ebae50ffd7bb4bdd8c1f0d63fad2290ffecf048.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "AQID\\n|[1, 2, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "AQID\\n|[1, 2, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/observations.json)

### Formal obligation · general

Preserve Base64 text, padding and separator position at a line boundary

All supported public inputs, configurations and operation histories at this entry.

The PR describes an allocation change and promises identical text, including trailing separators. The pinned codec test supplies boundary examples. Output equality cannot establish allocation counts or the benchmark's speed. The PR description's general preservation claim has one explicit exception. The parent returns the empty string for empty input, no quotes and a null separator. The landed overload explicitly rejects null with NullPointerException before encoding. Its Javadoc and test document this compatibility change.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.9 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-core-1674-6f431fd2/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
