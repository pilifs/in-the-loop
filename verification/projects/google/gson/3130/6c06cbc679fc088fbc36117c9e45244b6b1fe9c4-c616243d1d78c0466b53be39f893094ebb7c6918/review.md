# Proof Workflow review

A stream failure while reading a registered tree deserializer’s input should reach the adapter caller as the original checked IOException.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `6c06cbc679fc`.** The original JVM returned `{"return": "JsonIOException/sentinel,0"}`.

**Landed revision `c616243d1d78`.** The original JVM returned `{"return": "sentinel,0"}`.

[Landed comparison](https://github.com/google/gson/compare/6c06cbc679fc088fbc36117c9e45244b6b1fe9c4...c616243d1d78c0466b53be39f893094ebb7c6918) · [Submitted PR](https://github.com/google/gson/pull/3130) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent throws JsonIOException whose cause is the sentinel. Landed throws the identical checked sentinel. The deserializer receives no tree on either.

Use the incomplete prefix `{"value":` and then the sentinel.

The failure occurs while reading the tree. The Reader and public adapter both declare IOException.

Falsifier — Any replacement exception, dropped cause, or invocation of the deserializer on incomplete input.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/receipts/2f8beb3b8a8fdd713db4806689b4fe13cb4a8654d003c73e778e0cb7df8f1b69.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "JsonIOException/sentinel,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/observations.json)
- **fix** · finite original JVM · matched. {"return": "sentinel,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/observations.json)

### Variation · q2

Parent wraps the same sentinel. Landed throws it directly, with zero deserializer calls on both.

Change only the prefix to the empty string, keeping the throwing Reader.

A read failure before the first token is still an I/O failure. It is distinct from a successful EOF read.

Falsifier — The merge returns null as if the Reader had reached normal EOF.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/receipts/922e49468f94dd5e1b525ad06c9ddf0db97e4e25db3c0be24928b50df50c5c41.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "JsonIOException/sentinel,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/observations.json)
- **fix** · finite original JVM · matched. {"return": "sentinel,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/observations.json)

### Control · q3

Both throw JsonSyntaxException with an EOFException cause while reading the unfinished array.

Use an ordinary StringReader containing only `[`, ending normally.

Truncated syntax is classified separately from the stream’s sentinel failure.

Falsifier — Either returns a tree, or the merged adapter leaks the raw EOFException here.

Independent control — Independent expected readback: Truncated syntax is classified separately from the stream’s sentinel failure.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/receipts/9ec4cc9c4a43d31f66f5c7fa3c4759542661288edbca7f4dc755d5c561563041.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "JsonSyntaxException/EOFException,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/observations.json)
- **fix** · finite original JVM · matched. {"return": "JsonSyntaxException/EOFException,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/observations.json)

### Challenge · q4

Both propagate the identical application-created JsonIOException, after exactly one callback.

Supply valid input `1`; let the registered deserializer throw its own JsonIOException wrapping an IOException.

The operation that failed is the user callback, after tree reading completed.

Falsifier — The merge unwraps or replaces this exception as well.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/receipts/a7b99583102df9afe0053158dce1087aef796d23a1756318a5ebf58868d4f605.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "callback,1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/observations.json)
- **fix** · finite original JVM · matched. {"return": "callback,1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/observations.json)

### Formal obligation · general

A stream failure while reading a registered tree deserializer’s input should reach the adapter caller as the original checked IOException.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #1907 identifies the checked exception expected at the adapter boundary. TreeTypeAdaptersTest records empty and partial prefixes, syntax EOF, and a callback failure. A catch-all checking only that a read failed cannot classify these outcomes.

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
The first useful job result arrived 21.1 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-gson-3130-9b812e6a` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-gson-3130-9b812e6a/change-plan/receipts/8c42cea86ba6ea5053b157c6a42fe8f9c921e1427c925b7e095c3886799b2a55.json)

[`20261201-074000-java-pr-fast-follow-gson-3130-9b812e6a` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-gson-3130-9b812e6a.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-gson-3130-c4519dc3/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
