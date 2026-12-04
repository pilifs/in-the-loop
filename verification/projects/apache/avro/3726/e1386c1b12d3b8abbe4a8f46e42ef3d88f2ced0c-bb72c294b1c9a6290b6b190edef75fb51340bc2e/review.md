# Proof Workflow review

Distinguish invalid schema metadata from an I/O failure while reading a valid container

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `e1386c1b12d3`.** The original JVM observation was `{"return": "SchemaParseException"}`.

**Landed revision `bb72c294b1c9`.** The original JVM observation was `{"return": "IOException|Invalid schema in metadata: avro.schema|SchemaParseException"}`.

[Landed comparison](https://github.com/apache/avro/compare/e1386c1b12d3b8abbe4a8f46e42ef3d88f2ced0c...bb72c294b1c9a6290b6b190edef75fb51340bc2e) · [Submitted PR](https://github.com/apache/avro/pull/3726) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent propagates a SchemaParseException from enum validation. Landed throws IOException with message "Invalid schema in metadata: avro.schema" and that SchemaParseException as cause.

For the schema view return a JSON enum named E with duplicate symbols X,X.

Enum symbols must be unique. The change moves a normal schema validation error into the reader's checked I/O contract and preserves the cause.

Falsifier — Landed swallows the schema error, leaks its unchecked class, or loses the cause.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/receipts/a892c81f5d676530efb431348764d6083319af2ae6817d61b8a0e3a1cb3029ba.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "SchemaParseException"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)
- **fix** · finite original JVM · matched. {"return": "IOException|Invalid schema in metadata: avro.schema|SchemaParseException"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)

### Variation · q2

Both readers construct, expose Schema.Type.INT, decode [4,9] in append order and reach EOF.

Change only the schema view to the valid JSON schema string "int" (including JSON quotes).

The same valid header and payload describe those two integers.

Falsifier — A reader now rejects valid schema metadata or consumes data out of order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/receipts/d4050320238046a09bcd0a4ec2c14f8acfa0b0b153c9ef466808ce3e1b4bf3b2.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "INT|[4, 9]|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)
- **fix** · finite original JVM · matched. {"return": "INT|[4, 9]|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)

### Control · q3

Both expose the same INT schema and return [4,9] then hasNext=false.

Use the ordinary DataFileStream on the original bytes.

This removes only the metadata-view seam.

Falsifier — The ordinary reader cannot decode the writer's output.

Independent control — Independent expected readback: This removes only the metadata-view seam.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/receipts/3423c25cf8e3eebd30eca28710956e196f12c55795360ec708bb4e19b50b8af0.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "INT|[4, 9]|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)
- **fix** · finite original JVM · matched. {"return": "INT|[4, 9]|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)

### Challenge · q4

Upstream reports a parent NullPointerException. Landed should throw IOException with message "Missing required metadata: avro.schema" and no parse cause.

Apply the missing-value case in the landed reader's metadata view. Compare the reported diagnostic to the historical parent result in AVRO-4242.

Absence precedes parsing and differs from an existing but invalid schema in both message and cause.

Falsifier — The landed error has the invalid-schema message, a parse cause, or a different class.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['4'] with the registered prediction. Expected {'return': 'NullPointerException'}, observed {'return': 'SchemaParseException'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/receipts/6a1f73c877faee200984332740cb4c0f29c2e85490c6e452b14af904426134d8.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"return": "SchemaParseException"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)
- **fix** · finite original JVM · matched. {"return": "IOException|Missing required metadata: avro.schema|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)

### Narrower obligation · q5

The parent exposes an unchecked failure. The landing reports the missing-metadata IOException, with no parse cause.

The valid two-record container with only the schema metadata view returning null. Classify checked I/O versus unchecked failures and inspect the landed diagnostic and cause.

The explicit absent-value branch is before parsing in the landed reader. The paired forecast of a specific parent exception remains separate.

Falsifier — The parent accepts the missing value, or the landed checked message or immediate cause differs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/receipts/660c5c71d826c7155c1994a9caa8f47687e21f370c8cad31e4077deab4785704.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "unchecked"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)
- **fix** · finite original JVM · matched. {"return": "checked|Missing required metadata: avro.schema|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/observations.json)

### Formal obligation · general

Distinguish invalid schema metadata from an I/O failure while reading a valid container

All supported public inputs, configurations and operation histories at this entry.

AVRO-4242 reports the earlier missing-value exception. The landed DataFileReader tests assert a checked diagnostic for current and vintage formats. The getMetaString call is virtual in each public DataFileStream constructor path. The semantic-view comparisons leave the container bytes intact and add checks on the cause chain.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 1 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.2 minutes after submission.

Attempt `20261201-142000-java-pr-project-dept-avro-3726-64de4f9d` used an earlier registration. [Original execution](runs/20261201-142000-java-pr-project-dept-avro-3726-64de4f9d/execution.json)

The change-plan attempt `20261201-142000-java-pr-project-dept-avro-3726-64de4f9d` first stopped at Compare the parent readback for ['4'] with the registered prediction. Expected {'return': 'NullPointerException'}, observed {'return': 'SchemaParseException'}. [Original receipt](runs/20261201-142000-java-pr-project-dept-avro-3726-64de4f9d/change-plan/receipts/44c20ed2e825d3f666b70d0b32dd5585a79c795cb52bbb68aca6fba435122ada.json)

[`20261201-142000-java-pr-project-dept-avro-3726-64de4f9d` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-avro-3726-64de4f9d.json)

The change-plan attempt `20261201-142000-java-pr-project-dept-avro-3726-4218840f` first stopped at Compare the parent readback for ['4'] with the registered prediction. Expected {'return': 'NullPointerException'}, observed {'return': 'SchemaParseException'}. [Original receipt](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/change-plan/receipts/6a1f73c877faee200984332740cb4c0f29c2e85490c6e452b14af904426134d8.json)

[`20261201-142000-java-pr-project-dept-avro-3726-4218840f` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-avro-3726-4218840f.json)

## Paired-check limitation

The change plan requires the original parent to satisfy its frozen prediction before it can qualify the change. The independent caller confirmed the differing parent result in this attempt. [First operation and receipt](runs/20261201-142000-java-pr-project-dept-avro-3726-64de4f9d/change-plan/receipts/44c20ed2e825d3f666b70d0b32dd5585a79c795cb52bbb68aca6fba435122ada.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-avro-3726-4218840f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
