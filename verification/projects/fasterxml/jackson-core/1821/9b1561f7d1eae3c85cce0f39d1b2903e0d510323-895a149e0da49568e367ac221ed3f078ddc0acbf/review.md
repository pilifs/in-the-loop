# Proof Workflow review

Keep non-finite classification attached to its own numeric token

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `9b1561f7d1ea`.** The original JVM observation was `{"return": "[VALUE_NUMBER_FLOAT:false:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:false:Infinity]"}`.

**Landed revision `895a149e0da4`.** The original JVM observation was `{"return": "[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/9b1561f7d1eae3c85cce0f39d1b2903e0d510323...895a149e0da49568e367ac221ed3f078ddc0acbf) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1821) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both emit three VALUE_NUMBER_FLOAT tokens with doubles [NaN,1.5,+∞]. Parent flags [false,false,false] → landed [true,false,true].

Feed [NaN,1.5,Infinity].

Jackson’s classification includes advertised non-standard infinities as well as NaN. Ordinary decimal values must start clean.

Falsifier — A correct double coupled with the wrong flag, or any dropped/reordered token.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/receipts/94e6546ac5c58dd70792de88837a2520ceb2a5e72efb28cc08199fefed1bba3c.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[VALUE_NUMBER_FLOAT:false:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:false:Infinity]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/observations.json)

### Variation · q2

Both return [+∞,1.5,NaN] in that order. Parent flags [false,false,false] → landed [true,false,true].

Reverse only the numeric token sequence to [Infinity,1.5,NaN].

Value reads distinguish endpoint identities even though the endpoints share the same non-finite classification.

Falsifier — A stale double, wrong flags or inherited text after the decimal.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/receipts/3a1745d1a5881830293ab5a0576ef4dac10f53dbf57783b4b2c0c99a209813bf.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[VALUE_NUMBER_FLOAT:false:Infinity, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:false:NaN]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[VALUE_NUMBER_FLOAT:true:Infinity, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:NaN]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/observations.json)

### Control · q3

Both emit VALUE_NUMBER_INT followed by VALUE_NUMBER_FLOAT, with flags [false,false] and numeric values [0,1.5].

With the original parser, feed [0,1.5].

Neither number uses the non-standard conversion path.

Falsifier — A spurious flag or wrong token kind.

Independent control — Independent expected readback: Neither number uses the non-standard conversion path.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/receipts/2c6d101053fca12592bf757ee546d9edb3d1747b687ce4b5bc1ed462e4b8e7e1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[VALUE_NUMBER_INT:false:0.0, VALUE_NUMBER_FLOAT:false:1.5]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[VALUE_NUMBER_INT:false:0.0, VALUE_NUMBER_FLOAT:false:1.5]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/observations.json)

### Challenge · q4

Parent byte-buffer flags [false,false,false] while blocking gives [true,false,true]. Landed agrees on [true,false,true], token kinds and ordered doubles for both.

Repeat the intent via the nonblocking ByteBuffer parser, supplying one byte when more input is requested, then compare with a blocking byte-array parser on the same document.

Chunk boundaries and feeder types change delivery without changing the JSON values.

Falsifier — Correct full-feed results but stale flags across a one-byte boundary, or parity only when getDoubleValue runs first.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/receipts/3ccd1e0b1fa93ba074e118ce4660353229c05d718b05c3ea1ab3b5cada32a563.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[VALUE_NUMBER_FLOAT:false:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:false:Infinity]|[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]|[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/observations.json)

### Formal obligation · general

Keep non-finite classification attached to its own numeric token

All supported public inputs, configurations and operation histories at this entry.

Issue #1817 reports false for async NaN while the blocking reader returns true. AsyncNaNHandlingTest and NumberStateReset1817Test cover both feeder types and mixed number histories. Intentionally distinguish Double.isNaN(NaN) from Jackson’s broader token flag.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 38.6 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-core-1821-c101581f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
