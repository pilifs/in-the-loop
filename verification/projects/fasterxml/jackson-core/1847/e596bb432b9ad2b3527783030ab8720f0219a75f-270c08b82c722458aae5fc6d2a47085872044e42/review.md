# Proof Workflow review

Does the selected integer retain its field name after an excluded sibling?

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · On both revisions the filtered field name reads as b from getText(), but getText(Writer) writes the scalar text 2 and returns 1. Both revisions returned `START_OBJECT, FIELD_NAME(b,text=b,written=2,count=1), VALUE_NUMBER_INT(2), END_OBJECT, EOF`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json) · candidate [`RC-65f293b4b9`](../../../../../review-candidates.md#rc-65f293b4b9)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The change-plan verdict covers these in-memory String histories. Arbitrary object shapes, parser backends, filters, inclusion policies and match limits remain open.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at a85d157eb179 (2.24.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 8039c2b0acaa (receipt 36b52fca6af3). [Setup receipt](../../../../../readiness/receipts/303ac0ad33b581ce6581441191e293a7cf399655dce6dc1156e7dd40d8486ca5.json)

**Plan in force: revision 3** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the setup phase (`pr-jackson-core-1847-d9781829fdf3-brief-setup`), 2026-12-10T17:50:14Z: Pin the observation and compile roles to the JDK the setup prepared: exact 21.0.13+9-LTS, Eclipse Adoptium, tree 254e8d049c51 Why: The frozen plan's environments named the task caller-runtime but no JDK (match, version), and the handoff check at the setup's landing stopped on it (setup-stop.json, firstBlocker 'match'). The brief asks setup to bind the compile and observation JDKs; caller-runtime and landed-tests were built and run on this one locked JDK (input lock tool:jdk-21.0.13-9-LTS), as #1693 and #1698 pin it Changes: environment. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-jackson-core-1847-d9781829fdf3-brief`), 2026-12-10T18:01:53Z: Expand token shorthand, bind the receipt and roles, and register buffered field-text access and its direct reader control. Why: Compare literal token histories on the original 2.x runtime. The writer overload delegates past the buffered name. The setup receipt answers the prior environment question. Changes: check, control, observation, other, prediction, question. [Record](plan-revisions/2.json)
- Revision 3, by the domain phase (`pr-jackson-core-1847-d9781829fdf3-brief`), 2026-12-10T18:02:07Z: Pin the expanded receipt classpaths in launch order. Why: The first project-job preflight stopped at ordered_inputs with KeyError 'receipt' while reading the receipt selector. classpath.py write supplies the explicit order for each side from the same receipt. Changes: observation. [Record](plan-revisions/3.json)

**Parent `e596bb432b9a`.** The original JVM observation was `{"return": "START_OBJECT, VALUE_NUMBER_INT(2), END_OBJECT, EOF"}`.

**Landed revision `270c08b82c72`.** The original JVM observation was `{"return": "START_OBJECT, FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/e596bb432b9ad2b3527783030ab8720f0219a75f...270c08b82c722458aae5fc6d2a47085872044e42) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1847) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

After skipping a, the parent emits integer 2 with no field name. The merge exposes FIELD_NAME(b) immediately before integer 2.

Filter the original document, skipping a before selecting b.

Removing a leaves one named member. An integer in an object requires a preceding field name.

Falsifier — The parent supplies the name, or the fix drops, duplicates or mislabels any token.

Alternative implementation — Return the selected integer and silently omit its field name.

Distinguishing public observation — Filter the original document, skipping a before selecting b. Check every ordered event and payload. Parent: M. Fix: B.

Independent control — Unfiltered traversal of the literal input yields AB on both pins. For the raw-reader control independently project the literal by hand and compare the reversed filtered history with B.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "START_OBJECT, VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)

### Variation · q2

With b first, both revisions emit only the named integer b=2 through EOF.

Reverse only the input member order to {"b":2,"a":1}.

The first field matches on the ordinary token path on both pins. Skipping a later sibling should preserve the emitted pair.

Falsifier — Either revision loses b or emits the trailing sibling.

Alternative implementation — Emit b again when scanning past the excluded trailing member.

Distinguishing public observation — Reverse only the input member order to {"b":2,"a":1}. Check every ordered event and payload. Parent: B. Fix: B.

Independent control — Unfiltered traversal of the literal input yields AB on both pins. For the raw-reader control independently project the literal by hand and compare the reversed filtered history with B.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)

### Control · q3

Both unfiltered parsers retain a=1 and b=2 in encounter order through EOF.

Traverse the original document directly with the factory parser.

The literal input fixes both field names, integer values and their encounter order.

Falsifier — Either revision omits a member or changes a name, value, position or termination.

Alternative implementation — Apply the projection even to the unwrapped reader.

Distinguishing public observation — Traverse the original document directly with the factory parser. Check every ordered event and payload. Parent: AB. Fix: AB.

Independent control — Unfiltered traversal of the literal input yields AB on both pins. For the raw-reader control independently project the literal by hand and compare the reversed filtered history with B.

Independent control — q6

- **parent** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(a), VALUE_NUMBER_INT(1), FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(a), VALUE_NUMBER_INT(1), FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)

### Challenge · q4

The parent generator rejects integer 2 in the open object while expecting a field name. After the merge, the completed generator output reparses to the single member b=2.

Repeat the intent history with a fresh delegate. For each nextToken() call returning a token, copyCurrentEvent(parser) to a JsonGenerator over a StringWriter. Close the generator and reparse completed output with a fresh factory parser.

The generator enforces object grammar. Reparse identifies the surviving member independently of output spacing.

Falsifier — The parent copies successfully or the fix rejects the stream or reparses to anything except B.

Alternative implementation — Supply a syntactically valid field with the excluded sibling’s name.

Distinguishing public observation — Repeat the intent history with a fresh delegate. For each nextToken() call returning a token, copyCurrentEvent(parser) to a JsonGenerator over a StringWriter. Close the generator and reparse completed output with a fresh factory parser. Check every ordered event and payload. Parent: Writer rejects integer 2 inside the object while expecting a field name.. Fix: B on independent reparse.

Independent control — Unfiltered traversal of the literal input yields AB on both pins. For the raw-reader control independently project the literal by hand and compare the reversed filtered history with B.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "copyCurrentEvent rejected VALUE_NUMBER_INT(2) in object expecting field name"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)

### Remaining defect · q5

On both revisions the filtered field name reads as b from getText(), but getText(Writer) writes the scalar text 2 and returns 1.

Select b on the reversed document. At FIELD_NAME(b) read currentName(), getText() and getText(StringWriter), then finish the token history.

The JsonParser writer overload promises the same token text. Buffered name handling overrides getText(); the inherited writer overload delegates to the underlying parser positioned at integer 2.

Falsifier — The writer receives b, or the observed count, token history or either text differs from the prediction.

Alternative implementation — Both overloads report the buffered field name.

Distinguishing public observation — On both revisions the filtered field name reads as b from getText(), but getText(Writer) writes the scalar text 2 and returns 1.

Independent control — The unfiltered reversed literal gives b to both accessors; q3 independently checks both original member/value pairs.

Independent control — q6

- **parent** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(b,text=b,written=2,count=1), VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(b,text=b,written=2,count=1), VALUE_NUMBER_INT(2), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)

### Control · q6

On both revisions the unfiltered parser reports b from both overloads and writes one character; a=1 follows b=2.

Traverse the reversed document directly. At FIELD_NAME(b) compare both text accessors and the returned character count; continue to EOF.

The first key in the literal is the one-character string b. The raw reader has consumed only that field name.

Falsifier — A different name, count, value, order, or EOF on either revision.

Alternative implementation — The overload mismatch also occurs without the filter.

Distinguishing public observation — On both revisions the unfiltered parser reports b from both overloads and writes one character; a=1 follows b=2.

Independent control — The unfiltered reversed literal gives b to both accessors; q3 independently checks both original member/value pairs.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(b,text=b,written=b,count=1), VALUE_NUMBER_INT(2), FIELD_NAME(a), VALUE_NUMBER_INT(1), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_OBJECT, FIELD_NAME(b,text=b,written=b,count=1), VALUE_NUMBER_INT(2), FIELD_NAME(a), VALUE_NUMBER_INT(1), END_OBJECT, EOF"} [Evidence](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/observations.json)

## Preservation and coverage

Registered controls include q3, q6.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 438.9 minutes after submission.

[`20261210-104930-pr-jackson-core-1847-review-dbec09b5` job specification](../../../../../jobs/2026/12/10/20261210-104930-pr-jackson-core-1847-review-dbec09b5.json)

[Execution record and original classpath](runs/20261210-104930-pr-jackson-core-1847-review-dbec09b5/execution.json)

EW-1 adapts the two member orders, selector, and generator/reparse challenge from [the 3.1 plan](../../1846/2c6141a9916040d9013e0490d0d7859b63c11f76-7083c4c1f292bd285a083f493739ee3f4e42a006/plan.json) for upstream 2c6141a99160 → 7083c4c1f292. This 2.x caller uses com.fasterxml.jackson.core and introduces direct parser controls and field-text overload readbacks. Each revision has a fresh build and its own observations.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
