# Proof Workflow review

Copying a file onto itself should return zero without truncating the source, including when the two paths name the same file.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `ef3426f03306`.** The original JVM returned `{"return": "0,[],[]"}`.

**Landed revision `797dd5bcd6d3`.** The original JVM returned `{"return": "0,[65, 0, 66],[65, 0, 66]"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/ef3426f033060917e38d519c43dc47f30c036774...797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37718) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return 0. The parent leaves `src` empty. The merge preserves all three original bytes.

Set destination to `src` itself.

An output stream opened on the input truncates the underlying file. The landed Javadoc defines self-copy as doing no work.

Falsifier — Either return differs from 0, or the parent retains or the merge loses any original byte.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/receipts/d75aef8ab554674fe2fa57ecaaeb07ff0861e995904f24733e2eeefcfd6eeed8.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,[],[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,[65, 0, 66],[65, 0, 66]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/observations.json)

### Variation · q2

Parent returns 0 and empties the file. Merge returns 0 and both spellings still read `41 00 42`.

Change only the destination spelling to `sub/../src`, with `sub` already present.

Traversing an existing directory then its parent resolves to the original file.

Falsifier — The result or final bytes depend on the alias on the merge.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/receipts/563d003172cb65206f3beec1b236d085b7db1a14424e2446b0da6907e09e8218.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,[],[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,[65, 0, 66],[65, 0, 66]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/observations.json)

### Control · q3

Both return 3 and both paths read `41 00 42`.

Set destination to a distinct, initially absent `dst`.

A normal copy transfers exactly the independently known three-byte payload.

Falsifier — Either destination is absent or different, the source changes, or the count is wrong.

Independent control — Independent expected readback: A normal copy transfers exactly the independently known three-byte payload.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/receipts/137e824774a50a75901d0748fb7aa3da82bd2556a49f728a95bae47a01766e6d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "3,[65, 0, 66],[65, 0, 66]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/observations.json)
- **fix** · finite original JVM · matched. {"return": "3,[65, 0, 66],[65, 0, 66]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/observations.json)

### Challenge · q4

Parent returns 0 and both names become empty. Merge returns 0 and both retain the original bytes.

Set destination to a separate hard link to `src` in the same temporary filesystem. Verify identity with `Files.isSameFile` before calling.

The two names identify one underlying file even though normalizing their paths leaves two different strings.

Falsifier — On a filesystem supporting hard links, the merge changes either name’s contents.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/receipts/329cfe6daf6a5b13a6ab8ba001c443de2306537b858c701c5db3c8794ce12812.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,[],[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,[65, 0, 66],[65, 0, 66]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/observations.json)

### Formal obligation · general

Copying a file onto itself should return zero without truncating the source, including when the two paths name the same file.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports a 17-byte file truncated to zero. The landed `FileCopyUtilsTests` asserts both count and content for the identical and `sub/../src` paths. A count of zero alone fits both the bug and its fix. The hard-link outcome is a prediction.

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
The first useful job result arrived 33.6 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-df47d13d/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
