# Proof Workflow review

A receipt-only timestamp change reuses the earlier output on landed; a changed inspected class member must miss.

[Previous assessment](../../review.md)

**Primary intent — open on both revisions.** A single prepared Gradle distribution and default strict verification. No inference about every build cache or every class change.

| Subject | Registered method |
|---|---|
| ci-build | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `edc867e695aa`.** Open. prepare and run the registered claim on its original deployment

**Landed revision `bf7cd196d2c4`.** Open. prepare and run the registered claim on its original deployment

[Landed comparison](https://github.com/gradle/gradle/compare/edc867e695aa0b086c1444f2d3c2cefbe32fccfb...bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55) · [Submitted PR](https://github.com/gradle/gradle/pull/39630) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · tasks

Both actual Gradle architecture tasks hit cache after timestamp-only variation on landed.

Both architecture-test Japicmp tasks on isolated copies of the pinned checkout. Clear the declared outputs between trials and reuse only the private build cache.

Compare JAR members and record cache key, producer and Gradle task outcome after removing outputs; vary relocation separately.

Falsifier — An UP-TO-DATE result presented as FROM-CACHE, unchanged outputs in place, a failed must-miss or no verified earlier producer.

Alternative implementation — An UP-TO-DATE result presented as FROM-CACHE, unchanged outputs in place, a failed must-miss or no verified earlier producer.

Distinguishing public observation — Read the build cache key and load/store event for the actual task. Compare every inspected archive and the new classpath.

Independent control — Change only the SourceFile attribute in an inspected public class. Require execution with a new key.

Independent control — miss

- **parent** · open · open. prepare and run the registered claim on its original deployment
- **fix** · open · open. prepare and run the registered claim on its original deployment

### Control · miss

Changing an inspected class forces execution and different bytes, after removing outputs.

Both architecture-test Japicmp tasks on isolated copies of the pinned checkout. Clear the declared outputs between trials and reuse only the private build cache.

Compare JAR members and record cache key, producer and Gradle task outcome after removing outputs; vary relocation separately.

Falsifier — An UP-TO-DATE result presented as FROM-CACHE, unchanged outputs in place, a failed must-miss or no verified earlier producer.

Alternative implementation — An UP-TO-DATE result presented as FROM-CACHE, unchanged outputs in place, a failed must-miss or no verified earlier producer.

Distinguishing public observation — Read the build cache key and load/store event for the actual task. Compare every inspected archive and the new classpath.

Independent control — Change only the SourceFile attribute in an inspected public class. Require execution with a new key.

Independent control — miss

- **parent** · open · open. prepare and run the registered claim on its original deployment
- **fix** · open · open. prepare and run the registered claim on its original deployment

### Variation · move

With the original bytes restored, moving the checkout changes the parent key. The landed tasks reuse the earlier output.

Both architecture-test Japicmp tasks on isolated copies of the pinned checkout. Clear the declared outputs between trials and reuse only the private build cache.

A classpath fingerprint omits the checkout root. Other absolute-path inputs could defeat relocation.

Falsifier — A different key, missing load, or different archive set in the relocated build.

Alternative implementation — A different key, missing load, or different archive set in the relocated build.

Distinguishing public observation — Read the build cache key and load/store event for the actual task. Compare every inspected archive and the new classpath.

Independent control — Change only the SourceFile attribute in an inspected public class. Require execution with a new key.

Independent control — miss

- **parent** · open · open. prepare and run the registered claim on its original deployment
- **fix** · open · open. prepare and run the registered claim on its original deployment

## Preservation and coverage

Registered controls include miss.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

The small fixture passed. The restored Ivy nightly now permits measurement of the actual tasks.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
