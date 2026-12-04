# Proof Workflow review

Comparing a name that loses every character during cleaning should produce a phonetic comparison result without indexing an empty string.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both revisions are predicted to return `true` with an empty encoding. This leaves a discrepancy if the domain requires every name cleaned to empty to be unmatchable. Both revisions returned `true||`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json) · candidate [`RC-1672a1ddd2`](../../../../../review-candidates.md#rc-1672a1ddd2)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `98eead1dcb3c`.** The original JVM returned `{"return": "StringIndexOutOfBoundsException"}`.

**Landed revision `38087c0fc523`.** The original JVM returned `{"return": "false"}`.

[Landed comparison](https://github.com/apache/commons-codec/compare/98eead1dcb3c469210f04832cfd309be46f680be...38087c0fc5233120a60c23de5318a4fb12ba648a) · [Submitted PR](https://github.com/apache/commons-codec/pull/448) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent throws `StringIndexOutOfBoundsException`. Merge returns `false`.

Compare `"--"` with `"Smith"`.

Cleaning two hyphens leaves an empty string. The parent’s vowel step takes its first character.

Falsifier — The parent returns normally, or the merge throws or returns `true`.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/receipts/77146392ee77dffe4b06eef86555230bde1907b7851f69e678e506e680621a04.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "StringIndexOutOfBoundsException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)
- **fix** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)

### Variation · q2

Parent throws the same exception on the second cleaned name. Merge returns `false`.

Reverse only the positions of those two names.

An absence of phonetic content cannot become a match by exchanging the two arguments.

Falsifier — An exception survives on the merge or reversal changes the merged answer.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/receipts/2b2a904497e74472dca97d6c06322962a770035e92f7fecfad76b63defe32ed0.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "StringIndexOutOfBoundsException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)
- **fix** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)

### Control · q3

Both return `true`.

Compare `"Smith"` with `"SMITH"`.

The MRA comparison accepts two equal names ignoring case after its trivial-input exclusions.

Falsifier — Either revision rejects this ordinary case.

Independent control — Independent expected readback: The MRA comparison accepts two equal names ignoring case after its trivial-input exclusions.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/receipts/31fb24071e46b92a21ffdb19a442c3d34f24248daa7b9d3977f5ae54b9b01112.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)

### Challenge · q4

Both encoders return the empty string for both names. The comparison throws on the parent and returns `false` on the merge.

Compare `"--"` with `".,"` and independently read `encode` for each.

Two different spellings that both encode to nothing supply no positive match evidence.

Falsifier — The merged comparison returns `true` or fails despite both encodings being empty.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/receipts/77f5c82cc201e35deb8ff6f4a1f870b673a58ed214faa52993dd246e065bb310.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "StringIndexOutOfBoundsException||"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)
- **fix** · finite original JVM · matched. {"return": "false||"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)

### Remaining defect · q5

Both revisions are predicted to return `true` with an empty encoding. This leaves a discrepancy if the domain requires every name cleaned to empty to be unmatchable.

Compare `"--"` with itself. Also read its encoding.

The raw case-insensitive equality shortcut still precedes cleaning. Ordinary raw empty-string comparisons already return `false`.

Falsifier — The merge returns `false` for the identical punctuation pair or its encoding is nonempty.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/receipts/b81776ca1317d034ac32ffaf3751190e3d2a52ef940c6388b8c6303c84ba0944.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true||"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)
- **fix** · finite original JVM · matched. {"return": "true||"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/observations.json)

### Formal obligation · general

Comparing a name that loses every character during cleaning should produce a phonetic comparison result without indexing an empty string.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The CODEC-347 regression asserts both argument positions and differently spelled cleaned-empty pairs. The PR scopes its fix to non-identical names. The identical-punctuation prediction exposes the remaining policy choice separately from that stated scope.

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
The first useful job result arrived 17.4 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-codec-448-4a8f692f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
