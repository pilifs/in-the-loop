# Proof Workflow review

Strict quoted-printable output for every non-null array of at most two octets.

[Previous assessment](../../review.md)

**Primary intent — the bug reproduced on the parent, and the fix holds on the merge.** The strict caller target used unwind 96 after the earlier attempt at 32. [parent refuted](runs/20261203-125200-verification-intake-commons-codec-455-c6ceb732/receipts/short-strict-parent/20261203T141354Z-bbf41590/result.json) · [fix established](runs/20261203-125200-verification-intake-commons-codec-455-c6ceb732/receipts/short-strict-fix/20261203T141356Z-c17b1a6b/result.json) · [Original plan and scope](plan.json)

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `7ab7a26bde60`.** The registered finite prediction was refuted. The original JVM observation was `{"return": "tried=65793|matched=0|firstMismatch=0"}`.

**Landed revision `1b087286f8b7`.** The registered finite prediction was established. The original JVM observation was `{"return": "tried=65793|matched=65793|firstMismatch=-1"}`.

[Landed comparison](https://github.com/apache/commons-codec/compare/7ab7a26bde60a0de8ab8b67a51844247ad321fed...1b087286f8b755a8c9776670d424f693b2e21e4e) · [Submitted PR](https://github.com/apache/commons-codec/pull/455) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · uniform

Every strict result agrees byte-for-byte with the independent encoder.

Enumerate the empty input, 256 one-byte inputs and 65,536 two-byte inputs exactly once on each original revision.

The public contract and the printable ranges define an independent uppercase hexadecimal encoder. Strict trailing space and tab are escaped.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · unexpected difference. {"return": "tried=65793|matched=0|firstMismatch=0"} [Evidence](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/observations.json)
- **fix** · finite original JVM · matched. {"return": "tried=65793|matched=65793|firstMismatch=-1"} [Evidence](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/observations.json)

### Variation · empty

The empty witness returns null on the parent and an empty array on landed.

Pass an empty non-null byte array to the strict public method with the default printable set.

The public contract and the printable ranges define an independent uppercase hexadecimal encoder. Strict trailing space and tab are escaped.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "null"} [Evidence](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/observations.json)

### Control · control

Lenient trailing space and the three-byte strict path preserve their literal ASCII bytes.

Encode a-space in lenient mode and abc in strict mode.

The public contract and the printable ranges define an independent uppercase hexadecimal encoder. Strict trailing space and tab are escaped.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "[97, 32]|[97, 98, 99]"} [Evidence](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/observations.json)
- **fix** · finite original JVM · matched. {"return": "[97, 32]|[97, 98, 99]"} [Evidence](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/observations.json)

### Formal obligation · formal

The strict checker establishes the same byte-sequence property from original method entry.

Integer input index from 0 through 65,792 bijectively maps to the same arrays as uniform.

The public contract and the printable ranges define an independent uppercase hexadecimal encoder. Strict trailing space and tab are escaped.

Falsifier — An in-domain outcome contrary to the registered statement.

Independent control — control

- **parent** · finite original JVM · refuted by original JVM. 5 direct predicate readbacks. Violating input(s) 0, 10, 62, 25121, 65792. The strict native target is **refuted** under `index >= 0 && index <= 65792` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261203-125200-verification-intake-commons-codec-455-c6ceb732/receipts/short-strict-parent/20261203T141354Z-bbf41590/result.json) The retry used unwind 96 and array bound 96. [Earlier attempt at unwind 32](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/native-parent.json) [Evidence](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 5 direct predicate readbacks. The strict native target is **established** under `index >= 0 && index <= 65792` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261203-125200-verification-intake-commons-codec-455-c6ceb732/receipts/short-strict-fix/20261203T141356Z-c17b1a6b/result.json) The retry used unwind 96 and array bound 96. [Earlier attempt at unwind 32](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/native-fix.json) [Evidence](runs/20261203-125200-verification-intake-commons-codec-455-79c68804/native-fix.json)

## Preservation and coverage

Registered controls include control.

The finite observations recorded 1 unexpected differences.

Direct JVM counterexamples refuted the proposed property formal.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 24.7 minutes after submission.

[`20261203-125200-verification-intake-commons-codec-455-79c68804` job specification](../../../../../../../jobs/2026/12/03/20261203-125200-verification-intake-commons-codec-455-79c68804.json)

[`20261203-125200-verification-intake-commons-codec-455-c6ceb732` job specification](../../../../../../../jobs/2026/12/03/20261203-125200-verification-intake-commons-codec-455-c6ceb732.json)

[Execution record and original classpath](runs/20261203-125200-verification-intake-commons-codec-455-c6ceb732/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
