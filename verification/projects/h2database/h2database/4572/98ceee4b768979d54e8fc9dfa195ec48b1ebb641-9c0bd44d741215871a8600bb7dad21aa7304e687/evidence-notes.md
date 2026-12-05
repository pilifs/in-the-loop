# H2 #4572

**Partial.** A new read-only JVM reopened the private MVStore after two committed versions and read the final value and unchanged sentinel on both revisions.

Parent `98ceee4b768979d54e8fc9dfa195ec48b1ebb641` and merge `9c0bd44d741215871a8600bb7dad21aa7304e687`. [Upstream PR](https://github.com/h2database/h2database/pull/4572)

## Registered question

Two committed versions reopen with the final value and an unchanged sentinel.

Domain — single private MVStore file; fresh write process and new read-only JVM.

Preservation control — second unchanged key survives both commits.

Falsifier — separate synthetic write/force overlap timeline can fail despite correct clean readback.

## Evidence

- [Original JVM receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/guided/19/20261205-020000-java-pr-proof-transf-guided-19-7583301c/result.json) — passed.
- [Independent reproduction receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/reproduction/19/20261205-020000-java-pr-proof-transf-reproduction-19-0bf7f10a/result.json) — passed.

Independent execution used the same ordered original archives and JDK.
The driving code has its own source and class identities.

[Independent operator's scope judgment](../../../../../experiments/java-pr-proof-transfer-20/reproduction/review.json)

## Remaining obligation

The original file-channel order and overlap with a particular retired extent remain open. A synthetic force-order check and a clean reopen cannot certify arbitrary power loss, an OS or a storage device.

[Study index](../../../../../experiments/java-pr-proof-transfer-20/results.json) · [Original setup record](../../../../../setups/java-pr-proof-transfer-20/setup-record.json)
