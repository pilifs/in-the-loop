# Proof Workflow review

Configuring a JCache listener should allow either boolean flag to be omitted while honoring each supplied value.

**Primary intent — open on both revisions.**

**Parent `6d66c47b7d86`.** Open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).

**Landed revision `b9e876532a61`.** Open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).

[Landed comparison](https://github.com/ben-manes/caffeine/compare/6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5...b9e876532a618690936c933f593911d0e3a9ce63) · [Submitted PR](https://github.com/ben-manes/caffeine/pull/2028) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-fast-follow/setup-record.json)

## Caller claims

### Intent · q1

Parent throws CacheException caused by ConfigException.Missing on the old-value setting. Merge returns one listener with flags `(false,false)`.

Omit both booleans from the listener definition.

Reference defaults demonstrate an asynchronous listener without old values. A missing setting contributes no opt-in.

Falsifier — The merge rejects the definition, loses the listener, or enables either flag.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).

### Variation · q2

Parent still throws for missing `old-value-required`. Merge yields `(false,true)`.

Change only `synchronous` from absent to true.

Each boolean controls its own JCache property.

Falsifier — The supplied true is ignored, or the other flag is enabled.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).

### Control · q3

Both yield `(true,true)` for the one listener.

Set both booleans explicitly to true.

The configured values determine the listener contract on both revisions.

Falsifier — Either getter is false or configuration construction fails.

Independent control — Independent expected readback: The configured values determine the listener contract on both revisions.

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).

### Challenge · q4

Both throw CacheException caused by ConfigException.WrongType for the present list.

Set `old-value-required=true` and `synchronous=[1]`; call the same public factory.

Defaulting an absent setting must preserve HOCON validation of a present one.

Falsifier — Either factory returns a listener for the malformed configuration.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).

### Remaining defect · q5

Parent predicts a CacheException wrapping ConfigException.Null. The merge treats the explicit null like an omission and returns (false,true).

Supply an explicit HOCON null for old-value-required, with synchronous=true. First confirm the parsed config has the path via hasPathOrNull and reports its value as null.

Config.hasPath excludes null. This changes acceptance of an explicitly present, non-boolean value. It is a validation regression if only absence was intended to select the default.

Falsifier — The merge rejects this configuration, or the project specifies null as a supported spelling of the default.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).

### Formal obligation · general

Configuring a JCache listener should allow either boolean flag to be omitted while honoring each supplied value.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports a wrapping CacheException through CacheManager.getCache and a CREATED event after the fix. The public configurator itself catches ConfigException and wraps it in CacheException. Counting configured caches alone cannot detect wrong flags.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable). The public-input obligation remains open.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable). The public-input obligation remains open.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. Matching the landed TypesafeConfigurator to released JCache also stopped at no-match (3.3.2 and 3.3.3 unavailable).

- [Input lock](../../../../../setups/java-pr-fast-follow/input-lock.json)
- [Setup decisions and withheld inputs](../../../../../setups/java-pr-fast-follow/setup-record.json)
- [Original release-match failure](../../../../../results/2026/12/01/20261201-043000-java-pr-fast-follow-released-caffeine-20-faf22d08/result.json)

[Job states, qualified conclusions and reproduction details](review.json)
