# Proof Workflow review

A generator using a custom quote delimiter should request the underlying text from a pre-serialized name or value so it can apply that delimiter.

**Parent.** The original JVM returned `{"return": "'green'|true|none,quoted"}`.

**Submitted revision.** The original JVM returned `{"return": "'green'|true|none,raw"}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/d5111cba1d2869cd1add583da3ddee1c83617d0c...2d37cb842e1dd2d02c76b8ed2f2266874891d1fb) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1838) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both produce the single-quoted scalar green. Before, the generator requests the quoted character representation; after, it obtains getValue() and does not request pre-quoted data.

Write the recording value once, then close the generator.

The public SerializableString API offers raw and pre-quoted forms. Only the generator knows which delimiter this factory selected.

Falsifier — The merge uses the pre-quoted form for this custom delimiter or differs from its String overload.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/receipts/3d2a81fd5ce1e594e08a7b571033254f9ab53bf33c3bb0da04b33274ddd7cf04.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "'green'|true|none,quoted"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/observations.json)
- **fix** · finite original JVM · matched. {"return": "'green'|true|none,raw"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/observations.json)

### Variation · q2

Both emit the ordinary double-quoted scalar and use the pre-quoted character path.

Change only the factory delimiter to the ordinary double quote.

The cached representation is designed for the ordinary JSON convention.

Falsifier — The ordinary writer loses the fast path or either output differs from the String overload.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/receipts/2473db8499a392810e950302a1df09f749ad60e6292e9a7ca028f9f4ba619781.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "\"green\"|true|none,quoted"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/observations.json)
- **fix** · finite original JVM · matched. {"return": "\"green\"|true|none,quoted"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/observations.json)

### Control · q3

Both emit the same five letters enclosed in the configured delimiters.

Keep the custom delimiter and write the ordinary Java String overload without the recording wrapper.

The value contains no characters needing escapes and supplies an independent byte-for-character oracle.

Falsifier — Letters, delimiters or resulting length differ.

Independent control — Independent expected readback: The value contains no characters needing escapes and supplies an independent byte-for-character oracle.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/receipts/8dac42ebe78d571506046b26baa1f5cd99cb064a4e80b56b0cff77bab3e01bee.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "'green'|true|none,none"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/observations.json)
- **fix** · finite original JVM · matched. {"return": "'green'|true|none,none"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/observations.json)

### Challenge · q4

Before, expect both wrappers to receive pre-quoted UTF-8 requests. After, both supply getValue() with no pre-quoted request. On both, decoded output equals the equivalent ordinary String name/value object, in that order.

Keep the same benign text and custom delimiter. In a ByteArrayOutputStream generator, write an object with separate recording wrappers for the name green and value green. Compare to both ordinary String overloads and decode as UTF-8.

A byte destination selects the shipped UTF8JsonGenerator instead of WriterBasedJsonGenerator; both public slots use the factory delimiter.

Falsifier — Only one slot honors the raw-text route after the fix, the field/value pair changes, or the encoded object differs from its ordinary-string control.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — qualify both original JVM readbacks. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/receipts/9dcac204f687ab99608bdfde4142a0ed69da59f35207fc290c8a5af5b0b98f2c.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"return": "{'green':'green'}|true|both,quoted"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/observations.json)
- **fix** · finite original JVM · matched. {"return": "{'green':'green'}|true|raw,raw"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/observations.json)

### Formal obligation · general

A generator using a custom quote delimiter should request the underlying text from a pre-serialized name or value so it can apply that delimiter.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The landed CustomQuoteCharTest covers both generator backends. A simple-output equality test on these benign values would miss the change in which representation the caller supplies. Callback choice is a source prediction for these implementations.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 1 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 25.9 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8` first stopped at qualify both original JVM readbacks. [Original receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/change-plan/receipts/9dcac204f687ab99608bdfde4142a0ed69da59f35207fc290c8a5af5b0b98f2c.json)

[`20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jackson-core-1838-4a8d0de8/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
