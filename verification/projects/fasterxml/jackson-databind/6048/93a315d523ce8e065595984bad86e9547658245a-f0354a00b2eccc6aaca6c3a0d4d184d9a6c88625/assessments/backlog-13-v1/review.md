# Proof Workflow review

Apply the content deserializer before the string-list converter

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Both deployments rely on reconstructed tree 72b6a93a166e. The historical snapshots remain unidentified.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 1d54604ffcee (3.1.5-SNAPSHOT), jackson-core at 42c673cd7eae (3.1.5-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 72b6a93a166e (receipt 48e46e53f673). [Setup receipt](../../../../../../../readiness/receipts/9c393dc08c3dad57fd5504635c4cd83a616643aa2283b2bcc84145fb5715a347.json)

**Parent `93a315d523ce`.** The original JVM observation was `{"return": "[AB!, CD!]"}`.

**Landed revision `f0354a00b2ec`.** The original JVM observation was `{"return": "[ab!, cd!]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/93a315d523ce8e065595984bad86e9547658245a...f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6048) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent ["AB!","CD!"] → landed ["ab!","cd!"].

JSON texts array ["ab","cd"]

Uppercase plus punctuation records the first callback and lowercase records the second.

Falsifier — Either revision gives another list, including plain lowercase without the exclamation marks.

Alternative implementation — Either revision gives another list, including plain lowercase without the exclamation marks.

Distinguishing public observation — JSON texts array ["ab","cd"]

Independent control — Both return ["ab","cd"].

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[AB!, CD!]"} [Evidence](runs/20261213-142900-backlog-13-source-6048-1e66ee29/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ab!, cd!]"} [Evidence](runs/20261213-142900-backlog-13-source-6048-1e66ee29/observations.json)

### Variation · q2

Parent ["CD!","AB!"] → landed ["cd!","ab!"].

Reverse only the JSON array order to ["cd","ab"].

A content converter acts independently on each element, without reordering the collection.

Falsifier — The returned list has different values or order.

Alternative implementation — The returned list has different values or order.

Distinguishing public observation — Reverse only the JSON array order to ["cd","ab"].

Independent control — Both return ["ab","cd"].

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[CD!, AB!]"} [Evidence](runs/20261213-142900-backlog-13-source-6048-1e66ee29/observations.json)
- **fix** · finite original JVM · matched. {"return": "[cd!, ab!]"} [Evidence](runs/20261213-142900-backlog-13-source-6048-1e66ee29/observations.json)

### Control · q3

Both return ["ab","cd"].

Remove contentUsing, keeping Lower and the input ["AB","CD"].

The converter alone operates on ordinary strings.

Falsifier — A revision leaves an uppercase element.

Alternative implementation — A revision leaves an uppercase element.

Distinguishing public observation — Remove contentUsing, keeping Lower and the input ["AB","CD"].

Independent control — Both return ["ab","cd"].

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[ab, cd]"} [Evidence](runs/20261213-142900-backlog-13-source-6048-1e66ee29/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ab, cd]"} [Evidence](runs/20261213-142900-backlog-13-source-6048-1e66ee29/observations.json)

### Challenge · q4

Parent records [D(ab),D(cd)]. Landed records [D(ab),C(AB!),D(cd),C(CD!)]. Check both the event order and the returned list.

On the original input give the two callback objects one shared recording sink.

Each list position consumes one scalar, and the converter receives that scalar's deserialized result.

Falsifier — Combined output appears right but a callback is repeated, skipped, or receives the raw value.

Alternative implementation — Combined output appears right but a callback is repeated, skipped, or receives the raw value.

Distinguishing public observation — On the original input give the two callback objects one shared recording sink.

Independent control — Both return ["ab","cd"].

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[AB!, CD!]|[D(ab), D(cd)]"} [Evidence](runs/20261213-142900-backlog-13-source-6048-1e66ee29/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ab!, cd!]|[D(ab), C(AB!), D(cd), C(CD!)]"} [Evidence](runs/20261213-142900-backlog-13-source-6048-1e66ee29/observations.json)

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 11.6 minutes after submission.

[`20261213-142900-backlog-13-source-6048-1e66ee29` job specification](../../../../../../../jobs/2026/12/13/20261213-142900-backlog-13-source-6048-1e66ee29.json)

[Execution record and original classpath](runs/20261213-142900-backlog-13-source-6048-1e66ee29/execution.json)

Repeat the four original questions on full builds with reconstructed 3.1.5-SNAPSHOT inputs. Preserve the distinct q101–q104 projections and the expired-parent failure.

[Job states, qualified conclusions and reproduction details](review.json)
