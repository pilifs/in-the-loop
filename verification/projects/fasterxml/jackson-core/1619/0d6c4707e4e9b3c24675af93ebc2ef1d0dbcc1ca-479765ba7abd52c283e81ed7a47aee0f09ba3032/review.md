# Proof Workflow review

Route tree and typed reads through every parser in a sequence

**Parent `0d6c4707e4e9`.** Open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

**Landed revision `479765ba7abd`.** Open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca...479765ba7abd52c283e81ed7a47aee0f09ba3032) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1619) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-project-depth/setup-record.json)

## Caller claims

### Intent · q1

Parent callback reads [1,2]. Landed callback reads [1,2,3].

Sequence [A,B]

The supplied consumer explicitly drains its argument to EOF. A sequence presents both token streams in construction order.

Falsifier — A trailing value disappears on the landed pin, or the callback sees a different order.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Variation · q2

Parent [3] → landed [3,1,2].

Reverse only the component parser order.

Token order inside each parser remains fixed.

Falsifier — The new implementation emits [1,2,3] after reversal or truncates at 3.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Control · q3

Both give [1,2,3], then null.

Drive [A,B] by calling nextToken on the sequence directly.

The nextToken implementation switches delegates at EOF on both revisions.

Falsifier — Either revision loses the second stream.

Independent control — Independent expected readback: The nextToken implementation switches delegates at EOF on both revisions.

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Challenge · q4

Parent [1,2] → landed [1,2,3].

Have the context's readValue(JsonParser,Class) callback record the same integers, and call readValueAs(Object.class) on [A,B].

Typed binding reaches the parser through a distinct public entry.

Falsifier — Only the tree overload sees the complete sequence.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Remaining defect · q5

Both pins are predicted to report [1,2] followed by premature null from nextValue, and expose value 3 on the subsequent nextToken.

Drive a fresh [A,B] by public nextValue() until it returns null. Then call nextToken() once.

JsonParserDelegate forwards nextValue directly and JsonParserSequence does not override it. The sequence has another value to offer at that apparent EOF.

Falsifier — nextValue itself traverses B before signaling exhaustion.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Formal obligation · general

Route tree and typed reads through every parser in a sequence

All supported public inputs, configurations and operation histories at this entry.

The landed regression's custom context counts tokens. Recording integer values also excludes duplicates or reordering. This verifies the public handoff to a read context, independently of any application's databinding configuration.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

- [First setup stop and release matches](setup-stop.json)
- [fetch absent](../../../../../results/2026/12/01/20261201-102337-resolve-b4f90595d171-jackson-core-1619-f/result.json)

Complete classpath build from this exact Jackson Core revision, its original resources and version template, and the FastDoubleParser 2.0.1 dependency named in its own POM. The original setup stop and its receipts are retained below. Every executed product class in this deployment is compiled from the pinned project sources.

[Job states, qualified conclusions and reproduction details](review.json)
