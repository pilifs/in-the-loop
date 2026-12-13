# Proof Workflow review

Configuring a JCache listener should allow either boolean flag to be omitted while honoring each supplied value.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent predicts a CacheException wrapping ConfigException.Null. The merge treats the explicit null like an omission and returns (false,true). The parent `6d66c47b7d86` returned `explicit null | javax.cache.CacheException <- com.typesafe.config.ConfigException$Null String: 3: Configuration key 'old-value-required' is set to null but expected BOOLEAN`. The merge `b9e876532a61` returned `explicit null | false,true`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json) · candidate [`RC-b05543fb80`](../../../../../../../review-candidates.md#rc-b05543fb80)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Finite histories only. The general claim stays open. An explicit null observation cannot decide maintainer intent.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `6d66c47b7d86`.** The original JVM observation was `{"return": "javax.cache.CacheException <- com.typesafe.config.ConfigException$Missing String: 2: No configuration setting found for key 'old-value-required'"}`.

**Landed revision `b9e876532a61`.** The original JVM observation was `{"return": "false,false"}`.

[Landed comparison](https://github.com/ben-manes/caffeine/compare/6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5...b9e876532a618690936c933f593911d0e3a9ce63) · [Submitted PR](https://github.com/ben-manes/caffeine/pull/2028) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent throws CacheException caused by ConfigException.Missing on the old-value setting. Merge returns one listener with flags `(false,false)`.

Omit both booleans from the listener definition.

Reference defaults demonstrate an asynchronous listener without old values. A missing setting contributes no opt-in.

Falsifier — The merge rejects the definition, loses the listener, or enables either flag.

Alternative implementation — The merge rejects the definition, loses the listener, or enables either flag.

Distinguishing public observation — Omit both booleans from the listener definition.

Independent control — Both yield `(true,true)` for the one listener.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "javax.cache.CacheException <- com.typesafe.config.ConfigException$Missing String: 2: No configuration setting found for key 'old-value-required'"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,false"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)

### Variation · q2

Parent still throws for missing `old-value-required`. Merge yields `(false,true)`.

Change only `synchronous` from absent to true.

Each boolean controls its own JCache property.

Falsifier — The supplied true is ignored, or the other flag is enabled.

Alternative implementation — The supplied true is ignored, or the other flag is enabled.

Distinguishing public observation — Change only `synchronous` from absent to true.

Independent control — Both yield `(true,true)` for the one listener.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "javax.cache.CacheException <- com.typesafe.config.ConfigException$Missing String: 2: No configuration setting found for key 'old-value-required'"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,true"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)

### Control · q3

Both yield `(true,true)` for the one listener.

Set both booleans explicitly to true.

The configured values determine the listener contract on both revisions.

Falsifier — Either getter is false or configuration construction fails.

Alternative implementation — Either getter is false or configuration construction fails.

Distinguishing public observation — Set both booleans explicitly to true.

Independent control — Both yield `(true,true)` for the one listener.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "true,true"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,true"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)

### Challenge · q4

Both throw CacheException caused by ConfigException.WrongType for the present list.

Set `old-value-required=true` and `synchronous=[1]`; call the same public factory.

Defaulting an absent setting must preserve HOCON validation of a present one.

Falsifier — Either factory returns a listener for the malformed configuration.

Alternative implementation — Either factory returns a listener for the malformed configuration.

Distinguishing public observation — Set `old-value-required=true` and `synchronous=[1]`; call the same public factory.

Independent control — Both yield `(true,true)` for the one listener.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "javax.cache.CacheException <- com.typesafe.config.ConfigException$WrongType String: 3: synchronous has type LIST rather than BOOLEAN"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)
- **fix** · finite original JVM · matched. {"return": "javax.cache.CacheException <- com.typesafe.config.ConfigException$WrongType String: 3: synchronous has type LIST rather than BOOLEAN"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)

### Remaining defect · q5

Parent predicts a CacheException wrapping ConfigException.Null. The merge treats the explicit null like an omission and returns (false,true).

Supply an explicit HOCON null for old-value-required, with synchronous=true. First confirm the parsed config has the path via hasPathOrNull and reports its value as null.

Config.hasPath excludes null. This changes acceptance of an explicitly present, non-boolean value. It is a validation regression if only absence was intended to select the default.

Falsifier — The merge rejects this configuration, or the project specifies null as a supported spelling of the default.

Alternative implementation — The merge rejects this configuration, or the project specifies null as a supported spelling of the default.

Distinguishing public observation — Supply an explicit HOCON null for old-value-required, with synchronous=true. First confirm the parsed config has the path via hasPathOrNull and reports its value as null.

Independent control — Both yield `(true,true)` for the one listener.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "explicit null | javax.cache.CacheException <- com.typesafe.config.ConfigException$Null String: 3: Configuration key 'old-value-required' is set to null but expected BOOLEAN"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)
- **fix** · finite original JVM · matched. {"return": "explicit null | false,true"} [Evidence](runs/20261213-142900-backlog-13-source-2028-d51f13ac/observations.json)

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.1 minutes after submission.

[`20261213-142900-backlog-13-source-2028-d51f13ac` job specification](../../../../../../../jobs/2026/12/13/20261213-142900-backlog-13-source-2028-d51f13ac.json)

[Execution record and original classpath](runs/20261213-142900-backlog-13-source-2028-d51f13ac/execution.json)

The original comparison stopped at toolchain setup. The successor has both source modules, the prepared Error Prone input and their ordered runtime dependencies.

[Job states, qualified conclusions and reproduction details](review.json)
