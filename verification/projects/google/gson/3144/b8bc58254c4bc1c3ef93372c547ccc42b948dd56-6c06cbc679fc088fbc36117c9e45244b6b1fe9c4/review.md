# Proof Workflow review

The URI and URL adapters should distinguish the JSON null token from the four-letter string that spells null.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b8bc58254c4b`.** The original JVM returned `{"return": "absent"}`.

**Landed revision `6c06cbc679fc`.** The original JVM returned `{"return": "false:null"}`.

[Landed comparison](https://github.com/google/gson/compare/b8bc58254c4bc1c3ef93372c547ccc42b948dd56...6c06cbc679fc088fbc36117c9e45244b6b1fe9c4) · [Submitted PR](https://github.com/google/gson/pull/3144) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, expect Java null. After, expect a non-null relative URI whose toString() is null spelled with four letters.

Deserialize the JSON string "null" (including the JSON quotation marks).

new URI("null") is a legal relative reference and serializes as text.

Falsifier — The merge returns null, raises an exception or changes the URI text.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/change-plan/receipts/a720db9f27ae9121e83d547fb7008ce303cd23f4fa0919c1c979a83fd4a3f15c.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "false:null"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/observations.json)

### Variation · q2

Both return Java null.

Change only JSON token kind from that string to bare null.

JSON null denotes absence. It has a different token kind from a four-letter JSON string.

Falsifier — The bare token becomes a URI on either revision.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/change-plan/receipts/245030ef2aac3ba4831a479647b4154d62e48af6088343d29031aec43227fe36.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/observations.json)

### Control · q3

Both return a non-null relative URI whose text is other.

Deserialize the JSON string "other" as URI.

The JDK accepts that relative path and it has no special sentinel spelling.

Falsifier — A null value or a change to the spelling.

Independent control — Independent expected readback: The JDK accepts that relative path and it has no special sentinel spelling.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3144-7e2f789c/change-plan/receipts/3388bf3dc52ebb4bb95cb81fae2c1dfe2d297f6b50223935981d6a9d2d2023ad.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3144-7e2f789c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false:other"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "false:other"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/observations.json)

### Challenge · q4

Before, expect Java null. After, expect JsonSyntaxException for the invalid URL and no return value.

Keep the JSON string "null" but select URL.class, which requires an absolute URL with a protocol.

The JDK URL syntax requires a protocol here, independently of Gson’s valid relative-URI behavior.

Falsifier — The merge silently returns null or accepts it as a URL.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3144-7e2f789c/change-plan/receipts/fa1de7f683e91d492dce9272c97af92d304589232fa39dc90172adb91a52540a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3144-7e2f789c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "JsonSyntaxException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/observations.json)

### Formal obligation · general

The URI and URL adapters should distinguish the JSON null token from the four-letter string that spells null.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports the URI round-trip loss and the hidden URL syntax error. DefaultTypeAdaptersTest exercises both adapters. Checking only the unquoted null token cannot reveal either change.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 21.2 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-gson-3144-7e2f789c` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-gson-3144-7e2f789c/change-plan/receipts/69600be7d2359c46b68cbd6a79150c97178669455fc6987a8747ad4d61caafd2.json)

[`20261201-074000-java-pr-fast-follow-gson-3144-7e2f789c` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-gson-3144-7e2f789c.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-gson-3144-c0de1eaf/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
