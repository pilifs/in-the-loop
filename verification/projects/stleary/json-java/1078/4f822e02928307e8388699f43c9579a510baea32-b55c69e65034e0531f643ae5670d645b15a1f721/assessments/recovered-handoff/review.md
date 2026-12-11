# Proof Workflow review

Select the literal member named by one escaped JSON Pointer token.

**Primary intent — open on both revisions.** The finite readbacks cover six histories on the registered fixture and JVM. Strict qualification from caller entry remains open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 3** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`proof-line-f096b3e50b4d63dd94`), 2026-12-11T12:07:11Z: Bind each history to its original module, loaded classes and separately compiled caller. Why: The getter and query must run on the registered JVM against the same member map. The launch order comes from the caller-runtime receipt. Changes: check, control, observation, prediction. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`proof-line-f096b3e50b4d63dd94`), 2026-12-11T12:07:33Z: Expand the receipt into the two explicit ordered classpaths. Why: project-job stopped at ordered_inputs with KeyError receipt while interpreting the receipt selector as a revision. jobs/classpath.py write expanded the same receipt with no exceptions. Changes: observation. [Record](plan-revisions/2.json)
- Revision 3, by the domain phase (`proof-line-f096b3e50b4d63dd94`), 2026-12-11T12:28:19Z: Give strict qualification of 1078.1 a separate obligation from the observed String. Why: The first fulfilled job emitted a finite readback and an open native row for intent on each pin. The publisher rejected their shared ID. All six caller predictions, controls, source bytes, arguments, JDK and checker bounds are retained. Changes: check, question. **Made after results were collected** for what it registers (`20261211-111305-pr-json-java-1078-bf-review-53599c3c`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/3.json)

**Parent `4f822e029283`.** Open. awaiting a collected job receipt

**Landed revision `b55c69e65034`.** Open. awaiting a collected job receipt

[Landed comparison](https://github.com/stleary/json-java/compare/4f822e02928307e8388699f43c9579a510baea32...b55c69e65034e0531f643ae5670d645b15a1f721) · [Submitted PR](https://github.com/stleary/json-java/pull/1078) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · intent

doc.query("/~01") Parent returns slash. Landing returns literal.

doc.query("/~01")

RFC 6901 §4 consumes ~1 before ~0. One decoding pass on ~01 yields the literal key ~1. The parent decodes that key again at lookup.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Decode a stored token again at object lookup.

Distinguishing public observation — doc.query("/~01") Parent returns slash. Landing returns literal.

Independent control — On a fresh fixture, doc.query("/stable") and doc.getString("stable") both return the String ordinary.

Independent control — ordinary

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Variation · reverse

doc.query("/~10") Parent returns slash-zero. Landing returns slash-zero.

doc.query("/~10")

Reverse only the digits in the pointer argument, keeping the tilde, receiver and members fixed. The leading ~1 becomes slash before the trailing 0, yielding the key /0. The parent’s extra pass leaves it intact.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Treat the digits in either order as the escape for literal ~1.

Distinguishing public observation — doc.query("/~10") Parent returns slash-zero. Landing returns slash-zero.

Independent control — On a fresh fixture, doc.query("/stable") and doc.getString("stable") both return the String ordinary.

Remaining central question — Does /~01 select literal on the landing and slash on the parent? The intent history distinguishes this separately.

Independent control — ordinary

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Control · ordinary

doc.query("/stable") Parent returns ordinary. Landing returns ordinary.

doc.query("/stable")

An ordinary key requires no decoding. Its literal getter identifies the same String on each pin.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Return the literal-marker value for every pointer.

Distinguishing public observation — doc.query("/stable") Parent returns ordinary. Landing returns ordinary.

Independent control — On a fresh object, doc.query("") returns doc by identity and doc.getString("stable") returns ordinary.

Remaining central question — Does /~01 select literal on the landing and slash on the parent? The intent history distinguishes this separately.

Independent control — ordinary

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Challenge · representations

Read doc.query("#/~01"), then JSONPointer.builder().append("~1").build().queryFrom(doc), then new JSONPointer(Collections.singletonList("~1")).queryFrom(doc). Parent returns slash / slash / slash. Landing returns literal / literal / literal.

Read doc.query("#/~01"), then JSONPointer.builder().append("~1").build().queryFrom(doc), then new JSONPointer(Collections.singletonList("~1")).queryFrom(doc).

Hold the target fixed across three public constructors. Only the fragment argument carries an encoded token. Read the three Strings in the stated call order and compare each with the literal getter.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Repair only the plain pointer string, or decode builder and list arguments as encoded input.

Distinguishing public observation — Read doc.query("#/~01"), then JSONPointer.builder().append("~1").build().queryFrom(doc), then new JSONPointer(Collections.singletonList("~1")).queryFrom(doc). Parent returns slash / slash / slash. Landing returns literal / literal / literal.

Independent control — On a fresh fixture, doc.query("/stable") and doc.getString("stable") both return the String ordinary.

Independent control — ordinary

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Remaining defect · fragment-roundtrip

Build p with JSONPointer.builder().append("~1").build(). Read p.toURIFragment(), then doc.query(the returned fragment). Parent returns #/%7E1 → slash. Landing returns #/%7E1 → slash.

Build p with JSONPointer.builder().append("~1").build(). Read p.toURIFragment(), then doc.query(the returned fragment).

RFC 6901 §6 requires a fragment to represent the pointer to the same member. Both emitters form-encode the raw token. After percent decoding, ~1 selects /, losing the literal target on both pins.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Escape the literal token before percent encoding and recover literal on fragment readback.

Distinguishing public observation — Build p with JSONPointer.builder().append("~1").build(). Read p.toURIFragment(), then doc.query(the returned fragment). Parent returns #/%7E1 → slash. Landing returns #/%7E1 → slash.

Independent control — On a fresh fixture, doc.query("/stable") and doc.getString("stable") both return the String ordinary.

Remaining central question — Does /~01 select literal on the landing and slash on the parent? The intent history distinguishes this separately.

Independent control — ordinary

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Remaining defect · fragment-plus

doc.query("#/a+b") Parent returns space. Landing returns space.

doc.query("#/a+b")

A plus in the fragment denotes a literal plus under RFC 6901 §6. Form decoding turns it into a space on both pins, so both lack literal-plus selection.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Preserve the literal plus during fragment decoding and select plus.

Distinguishing public observation — doc.query("#/a+b") Parent returns space. Landing returns space.

Independent control — On a fresh fixture, doc.query("/stable") and doc.getString("stable") both return the String ordinary.

Remaining central question — Does /~01 select literal on the landing and slash on the parent? The intent history distinguishes this separately.

Independent control — ordinary

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Formal obligation · strict-literal-selection

The query selects the literal ~1 member. At history zero the public predicate returns false on the parent and true on the landing.

PublicCaller.selectsLiteral(0) on the six-member fixture, from method entry including JSONObject initialization. Unwind 32, maximum array length 96.

RFC 6901 §4 consumes ~1 before ~0. One decoding pass on ~01 yields the literal key ~1. The parent decodes that key again at lookup.

Falsifier — A true predicate on the parent or a false predicate on the landing falsifies the paired prediction. An unsupported operation leaves strict qualification open.

Alternative implementation — Reinterpret the already-decoded member token during object lookup.

Distinguishing public observation — At history zero compare the result to getString("~1") on the same object.

Independent control — On a fresh fixture, doc.query("/stable") and doc.getString("stable") both return the String ordinary.

Remaining central question — Can the strict checker establish literal selection from public caller entry on the landing and replay the counterexample on the parent?

Independent control — ordinary

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

## Preservation and coverage

Registered controls include ordinary.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 64.9 minutes after submission.

Attempt `20261211-111305-pr-json-java-1078-bf-review-53599c3c` used an earlier registration. [Original execution](runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/execution.json)

Attempt `20261211-111305-pr-json-java-1078-bf-review-53599c3c` ran under revision 2 of the plan, and is graded against it: none of its 12 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261211-111305-pr-json-java-1078-bf-review-53599c3c` job specification](../../../../../../../jobs/2026/12/11/20261211-111305-pr-json-java-1078-bf-review-53599c3c.json)

Earlier stop in `20261211-111305-pr-json-java-1078-bf-review-8c6bf9e1`. awaiting a collected job receipt

Earlier stop in `20261211-111305-pr-json-java-1078-bf-review-ed73b085`. awaiting a collected job receipt

[Execution record and original classpath](runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
