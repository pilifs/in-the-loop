# Maven #12237

**Covered.** Each deployment starts a fresh JVM. An API-visible provider is selected on the merge and fails at XmlService.read on the parent. Both revisions select the context-only provider and both fail with neither provider.

Parent `3f908024ad180d128df3e3c81db12dc535819776` and merge `123b43ad1a52783a6a8f825ee62ced6ed31486f5`. [Upstream PR](https://github.com/apache/maven/pull/12237)

## Registered question

Trusted provider discovery on a cold XmlService deployment follows the registered loader visibility.

Domain — fresh JVM for API-only/context-only/neither; same root configuration, actual original providers.

Preservation control — context-only resolves on both, neither reports missing provider.

Falsifier — changing topology invalidates prior deployment identity even for identical parsed output.

## Evidence

- [Original JVM receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/guided/17/20261205-020000-java-pr-proof-transf-guided-17-45957197/result.json) — passed.
- [Independent reproduction receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/reproduction/17/20261205-020000-java-pr-proof-transf-reproduction-17-a1d18841/result.json) — passed.

The changed topology refused 12 receipt transfers across the two revisions. A receipt for the same topology matched its own deployment.

Independent execution used the same ordered original archives and JDK.
The driving code has its own source and class identities.

[Independent operator's scope judgment](../../../../../experiments/java-pr-proof-transfer-20/reproduction/review.json)

## Remaining obligation

The receipt applies to the selected trusted provider, caller, descriptor, loader graph and cold startup. Other providers and arbitrary plugin or module-layer deployments remain open.

[Study index](../../../../../experiments/java-pr-proof-transfer-20/results.json) · [Original setup record](../../../../../setups/java-pr-proof-transfer-20/setup-record.json)
