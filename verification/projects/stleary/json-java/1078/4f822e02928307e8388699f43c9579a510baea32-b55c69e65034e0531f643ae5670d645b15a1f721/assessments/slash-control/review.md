# Proof Workflow review

Distinguish the literal ~1 and slash members through one-token public queries on the same object.

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `fragment-roundtrip` · Build p with JSONPointer.builder().append("~1").build(). Read p.toURIFragment(), then doc.query(the returned fragment). Parent returns #/%7E1 → slash. Landing returns #/%7E1 → slash. Both revisions returned `#/%7E1 → slash`. [Claim](#remaining-defect--fragment-roundtrip) · [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json) · candidate [`RC-42acfd78c7`](../../../../../../../review-candidates.md#rc-42acfd78c7)
- `fragment-plus` · doc.query("#/a+b") Parent returns space. Landing returns space. Both revisions returned `space`. [Claim](#remaining-defect--fragment-plus) · [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json) · candidate [`RC-27f240b215`](../../../../../../../review-candidates.md#rc-27f240b215)

[Previous assessment](../recovered-handoff/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Finite public histories on the six-member fixture. Strict checking previously stopped at HashSet(Collection) in JSONObject initialization. No materially different checker route or exact previous qualification archives have been established here.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-json-java-1078-8ffa902bafd5`), 2026-12-11T21:03:51Z: Bind the seven caller histories to the parent-compiled caller and the loaded providers on each revision. Why: Checking both values on the collision fixture requires the registered getter and pointer histories to run on the original classes in the receipt-derived order. Changes: control, observation, prediction. [Record](plan-revisions/1.json)

**Parent `4f822e029283`.** The original JVM observation was `{"return": "slash"}`.

**Landed revision `b55c69e65034`.** The original JVM observation was `{"return": "literal"}`.

[Landed comparison](https://github.com/stleary/json-java/compare/4f822e02928307e8388699f43c9579a510baea32...b55c69e65034e0531f643ae5670d645b15a1f721) · [Submitted PR](https://github.com/stleary/json-java/pull/1078) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · intent

doc.query("/~01") Parent returns slash. Landing returns literal.

doc.query("/~01")

RFC 6901 §4 consumes ~1 before ~0. One decoding pass on ~01 yields the literal key ~1. The parent decodes that key again at lookup.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Decode a stored token again at object lookup.

Distinguishing public observation — doc.query("/~01") Parent returns slash. Landing returns literal.

Independent control — On each revision the keyed reads are literal then slash, and the query returns the String slash. On the unchanged document read doc.getString("~1"), doc.getString("/"), then doc.query("/~1").

Independent control — slash

- **parent** · finite original JVM · matched. {"return": "slash"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "literal"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)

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

- **parent** · finite original JVM · matched. {"return": "slash-zero"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "slash-zero"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)

### Control · ordinary

Both revisions return doc by identity for the empty pointer, then the String ordinary for /stable.

Read doc.query("") and require identity with doc, then compare doc.query("/stable") with doc.getString("stable").

An ordinary key requires no decoding. Its literal getter identifies the same String on each pin.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Return the literal-marker value for every pointer.

Distinguishing public observation — Read doc.query("") and require identity with doc, then compare doc.query("/stable") with doc.getString("stable"). Both pins must satisfy the identity check and return ordinary.

Independent control — On a fresh fixture read the literal ~1 and / getters, then /~1 through query. Expect literal, slash, slash in order on both revisions.

Remaining central question — Does /~01 select literal on the landing and slash on the parent? The intent history distinguishes this separately.

Independent control — slash

- **parent** · finite original JVM · matched. {"return": "ordinary"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "ordinary"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)

### Challenge · representations

Read doc.query("#/~01"), then JSONPointer.builder().append("~1").build().queryFrom(doc), then new JSONPointer(Collections.singletonList("~1")).queryFrom(doc). Parent returns slash / slash / slash. Landing returns literal / literal / literal.

Read doc.query("#/~01"), then JSONPointer.builder().append("~1").build().queryFrom(doc), then new JSONPointer(Collections.singletonList("~1")).queryFrom(doc).

Hold the target fixed across three public constructors. Only the fragment argument carries an encoded token. Read the three Strings in the stated call order and compare each with the literal getter.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Repair only the plain pointer string, or decode builder and list arguments as encoded input.

Distinguishing public observation — Read doc.query("#/~01"), then JSONPointer.builder().append("~1").build().queryFrom(doc), then new JSONPointer(Collections.singletonList("~1")).queryFrom(doc). Parent returns slash / slash / slash. Landing returns literal / literal / literal.

Independent control — On a fresh fixture, doc.query("/stable") and doc.getString("stable") both return the String ordinary.

Independent control — ordinary

- **parent** · finite original JVM · matched. {"return": "slash / slash / slash"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "literal / literal / literal"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)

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

- **parent** · finite original JVM · matched. {"return": "#/%7E1 → slash"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/%7E1 → slash"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)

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

- **parent** · finite original JVM · matched. {"return": "space"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "space"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)

### Control · slash

On each revision the keyed reads are literal then slash, and the query returns the String slash.

On the unchanged document read doc.getString("~1"), doc.getString("/"), then doc.query("/~1").

RFC 6901 section 4 decodes ~1 to a single slash in a member name. The two keyed reads independently identify both colliding values.

Falsifier — Any exception, null, wrong type or deviation from the listed readback on either revision.

Alternative implementation — Special-case the collision by sending both escaped pointers to the literal ~1 member.

Distinguishing public observation — On the unchanged document read doc.getString("~1"), doc.getString("/"), then doc.query("/~1"). Require the ordered String values literal, slash, slash on both pins.

Independent control — On a fresh fixture the empty pointer returns the document by identity and /stable agrees with the literal stable getter.

Remaining central question — Does /~01 select literal on the landing and slash on the parent? The intent history distinguishes this separately.

Independent control — ordinary

- **parent** · finite original JVM · matched. {"return": "literal / slash / slash"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)
- **fix** · finite original JVM · matched. {"return": "literal / slash / slash"} [Evidence](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)

## Preservation and coverage

Registered controls include ordinary, slash.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 95.5 minutes after submission.

[`20261211-193247-pr-json-java-1078-8f-review-be39cbd2` job specification](../../../../../../../jobs/2026/12/11/20261211-193247-pr-json-java-1078-8f-review-be39cbd2.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/fresh-builds.json)

- fix json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
