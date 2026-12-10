# Proof Workflow review

Two committed versions reopen with the final value and an unchanged sentinel

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**Observer sensitivity — distinguished.** Swapping a write and force preserves the final clean read and sentinel.

Public discriminator — which value had been written when force occurred. Independent control — unchanged sentinel.

Original implementation question — Qualify ordering only after instrumenting writes and forces on the original store. Crash durability also needs a defined crash model.

**fresh-reopen** · A fresh read-only JVM reopens the store after two clean commits and reads the final value.

A force preceding the final write can produce the same clean readback. The retained independent sentinel and synthetic event permutations distinguish these questions.

- Parent — R19 read freshVm=true phase=two sentinel=orchard-451 temporary=absent keys=3
- Fix — R19 read freshVm=true phase=two sentinel=orchard-451 temporary=absent keys=3

Remaining scope — Original write/force order and crash durability require a new original implementation observation.

[Collector for 20261205-020000-java-pr-proof-transf-reproduction-19-0bf7f10a](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-reproduction-19-0bf7f10a/result.json)

[Previous assessment](../../review.md)

**Primary intent — open on both revisions.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `98ceee4b7689`.** Open. The registered readback measures preservation alone.

**Landed revision `9c0bd44d7412`.** Open. The registered readback measures preservation alone.

[Landed comparison](https://github.com/h2database/h2database/compare/98ceee4b768979d54e8fc9dfa195ec48b1ebb641...9c0bd44d741215871a8600bb7dad21aa7304e687) · [Submitted PR](https://github.com/h2database/h2database/pull/4572) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · central

Two committed versions reopen with the final value and an unchanged sentinel

The original change question.

Original independent Transfer-20 question.

Falsifier — An observation of the actual policy or ordering on the original deployment.

Independent control — unchanged-sentinel

- **parent** · open · open. The registered readback measures preservation alone.
- **fix** · open · open. The registered readback measures preservation alone.

### Preservation · fresh-reopen

A fresh read-only JVM reopens the store after two clean commits and reads the final value.

Falsifier — A force preceding the final write can produce the same clean readback. The retained independent sentinel and synthetic event permutations distinguish these questions.

Independent control — unchanged-sentinel

- **parent** · clean-reopen/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-reproduction-19-0bf7f10a/result.json)
- **fix** · clean-reopen/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-reproduction-19-0bf7f10a/result.json)

### Control · unchanged-sentinel

The separately registered control agrees with the original observations on both revisions.

A fresh read-only JVM reopens the store after two clean commits and reads the final value.

Falsifier — A force preceding the final write can produce the same clean readback. The retained independent sentinel and synthetic event permutations distinguish these questions.

Independent control — unchanged-sentinel

- **parent** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-reproduction-19-0bf7f10a/result.json)
- **fix** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-reproduction-19-0bf7f10a/result.json)

## Preservation and coverage

Registered controls include unchanged-sentinel.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
