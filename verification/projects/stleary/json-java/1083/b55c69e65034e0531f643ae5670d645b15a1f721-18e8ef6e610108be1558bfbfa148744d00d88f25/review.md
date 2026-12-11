# Proof Workflow review

Preserve ordered literal member names across JSON Pointer fragment serialization and readback.

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `space` · Build the single token "a b", serialize it, then query that emitted fragment with an independent URI reader: use java.net.URI.create(fragment).getFragment(), prefix nothing, and pass that decoded plain pointer to doc.query. Parent: #/a+b → plus. Landing: #/a+b → plus. Both revisions returned `#/a+b → plus`. [Claim](#remaining-defect--space) · [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json) · candidate [`RC-a89f1bbbfa`](../../../../../review-candidates.md#rc-a89f1bbbfa)
- `plus` · Supply the external fragment "#/a+b" directly to doc.query on the same two literal keys. Parent: space. Landing: space. Both revisions returned `space`. [Claim](#remaining-defect--plus) · [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json) · candidate [`RC-e3880f4d91`](../../../../../review-candidates.md#rc-e3880f4d91)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-constructor:java.util.HashSet.<init>(Ljava/util/Collection;)V (java.util.HashSet.<init>(java.util.Collection) at org.json.JSONObject.<clinit>:152). With --gaps assume it assumes instead that java.util.HashSet.<init>(java.util.Collection) constructs the object and does nothing else: it throws nothing and keeps nothing of its arguments, and the verdict names the assumption

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 3** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-json-java-1083-fdd889a05ba3-brief`), 2026-12-11T14:11:28Z: Bind each history to the prepared caller and its loaded JSON classes on the receipt-derived root classpath. Why: Exact class origins and digests distinguish observations on the two original releases. Each history also checks direct member controls. Changes: check, control, observation, prediction. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-json-java-1083-fdd889a05ba3-brief`), 2026-12-11T14:11:40Z: Expand the root classpath of receipt 86c45447e7dd into its parent and fix entries before admission. Why: project-job stopped in ordered_inputs on the receipt key. jobs/classpath.py write resolved the same scope to one original jar per revision. Changes: observation. [Record](plan-revisions/2.json)
- Revision 3, by the domain phase (`pr-json-java-1083-fdd889a05ba3-brief`), 2026-12-11T14:15:20Z: Give the strict forward predicate its own verdict and bind the separate change-plan replays for all six observations. Why: The worker emits a Boolean checker verdict and a String observation for the forward path. The publisher requires one kind per claim and revision. The predicate, caller bytes, domain, control, predictions and bounds stay the same. Changes: check, question. [Record](plan-revisions/3.json)

**Parent `b55c69e65034`.** The original JVM observation was `{"return": "#/%7E1/%7E0 → forward alias"}`.

**Landed revision `18e8ef6e6101`.** The original JVM observation was `{"return": "#/%7E01/%7E00 → forward"}`.

[Landed comparison](https://github.com/stleary/json-java/compare/b55c69e65034e0531f643ae5670d645b15a1f721...18e8ef6e610108be1558bfbfa148744d00d88f25) · [Submitted PR](https://github.com/stleary/json-java/pull/1083) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · intent

Serialize the ordered literal tokens ("~1","~0") and query the resulting fragment. Parent: #/%7E1/%7E0 → forward alias. Landing: #/%7E01/%7E00 → forward.

Serialize the ordered literal tokens ("~1","~0") and query the resulting fragment.

The first key begins with a literal tilde, as does the second. Each tilde needs ~0 before percent encoding. Direct nested member access identifies forward.

Falsifier — An exception, non-String leaf, or any difference from the stated fragment or selected leaf.

Alternative implementation — Percent-encode literal tokens without pointer escaping.

Distinguishing public observation — Serialize the ordered literal tokens ("~1","~0") and query the resulting fragment. Parent: #/%7E1/%7E0 → forward alias. Landing: #/%7E01/%7E00 → forward.

Independent control — On a fresh fixture doc.query("/stable/id") and doc.getJSONObject("stable").getString("id") both return the String control.

Independent control — ordinary

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/receipts/d2ceb7245c25a23028ce849534fe694192fef8ff756da3942e233860945b26ac.json) · [Change plan](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/%7E1/%7E0 → forward alias"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/%7E01/%7E00 → forward"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)

### Variation · reverse

Repeat the intent history changing only token order to ("~0","~1"). Parent: #/%7E0/%7E1 → reverse alias. Landing: #/%7E00/%7E01 → reverse.

Repeat the intent history changing only token order to ("~0","~1").

Reversing traversal visits the other nested object. The four distinct leaf labels make order observable.

Falsifier — An exception, non-String leaf, or any difference from the stated fragment or selected leaf.

Alternative implementation — Sort tokens before serialization or always emit the forward path.

Distinguishing public observation — Repeat the intent history changing only token order to ("~0","~1"). Parent: #/%7E0/%7E1 → reverse alias. Landing: #/%7E00/%7E01 → reverse.

Independent control — On a fresh fixture doc.query("/stable/id") and doc.getJSONObject("stable").getString("id") both return the String control.

Independent control — ordinary

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/receipts/ad5eeb374b28bc7c914d20cf1eed4e6a4058672ab96c5502d3948904ee5da2b8.json) · [Change plan](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/%7E0/%7E1 → reverse alias"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/%7E00/%7E01 → reverse"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)

### Control · ordinary

Serialize ("stable","id") and query the fragment. Parent: #/stable/id → control. Landing: #/stable/id → control.

Serialize ("stable","id") and query the fragment.

These ordinary tokens are unchanged by either escape step. Direct nested member access identifies control.

Falsifier — An exception, non-String leaf, or any difference from the stated fragment or selected leaf.

Alternative implementation — Escape a structural separator along with the token characters.

Distinguishing public observation — Serialize ("stable","id") and query the fragment. Parent: #/stable/id → control. Landing: #/stable/id → control.

Independent control — On a fresh object doc.query("") returns the root by identity. Direct member reads independently give control.

Remaining central question — Does the emitted fragment recover the forward literal keys on the landing? See 1083.1.

Independent control — ordinary

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/receipts/ea07b2a31a35a41b8abe71c045816d2264e07f239a2e66ffd33c64049974fcfd.json) · [Change plan](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/stable/id → control"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/stable/id → control"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)

### Challenge · slash

On a fresh object put "slash" at literal key "/" and put a nested object at key "" containing "split" at key "". Serialize the single literal token "/" and query the fragment. Parent: #/%2F → split. Landing: #/%7E1 → slash.

On a fresh object put "slash" at literal key "/" and put a nested object at key "" containing "split" at key "". Serialize the single literal token "/" and query the fragment.

The intended path has one member. Percent-decoding %2F before splitting instead traverses two empty keys. Both paths resolve to distinguishable Strings.

Falsifier — An exception, non-String leaf, or any difference from the stated fragment or selected leaf.

Alternative implementation — Escape tildes only, leaving a literal slash to become a structural delimiter.

Distinguishing public observation — On a fresh object put "slash" at literal key "/" and put a nested object at key "" containing "split" at key "". Serialize the single literal token "/" and query the fragment. Parent: #/%2F → split. Landing: #/%7E1 → slash.

Independent control — On a fresh fixture doc.query("/stable/id") and doc.getJSONObject("stable").getString("id") both return the String control.

Independent control — ordinary

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/receipts/5ee06e94fe469e5acc7e44a8d523133de5ec81cf030343b610514e341b691dd1.json) · [Change plan](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/%2F → split"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/%7E1 → slash"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)

### Remaining defect · space

Build the single token "a b", serialize it, then query that emitted fragment with an independent URI reader: use java.net.URI.create(fragment).getFragment(), prefix nothing, and pass that decoded plain pointer to doc.query. Parent: #/a+b → plus. Landing: #/a+b → plus.

Build the single token "a b", serialize it, then query that emitted fragment with an independent URI reader: use java.net.URI.create(fragment).getFragment(), prefix nothing, and pass that decoded plain pointer to doc.query.

RFC 6901 §6 and RFC 3986 §2.1 require encoding the space as %20. A URI fragment preserves literal +. Both serializers should lack interoperable space encoding.

Falsifier — An exception, non-String leaf, or any difference from the stated fragment or selected leaf.

Alternative implementation — A URI-compatible serializer emits #/a%20b, so the independent reader selects space.

Distinguishing public observation — Build the single token "a b", serialize it, then query that emitted fragment with an independent URI reader: use java.net.URI.create(fragment).getFragment(), prefix nothing, and pass that decoded plain pointer to doc.query. Parent: #/a+b → plus. Landing: #/a+b → plus.

Independent control — On a fresh fixture doc.query("/stable/id") and doc.getJSONObject("stable").getString("id") both return the String control.

Remaining central question — Does the emitted fragment recover the forward literal keys on the landing? See 1083.1.

Independent control — ordinary

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/receipts/5dc30913e7b9d91b874496bf0570b41c573b7ff998a89508a45833e9753d60cd.json) · [Change plan](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/a+b → plus"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/a+b → plus"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)

### Remaining defect · plus

Supply the external fragment "#/a+b" directly to doc.query on the same two literal keys. Parent: space. Landing: space.

Supply the external fragment "#/a+b" directly to doc.query on the same two literal keys.

A plus is permitted as a literal fragment character under RFC 3986. The form decoder treats it as a space. Both readers should lack literal-plus selection.

Falsifier — An exception, non-String leaf, or any difference from the stated selected leaf.

Alternative implementation — A URI-compatible reader preserves + and returns plus.

Distinguishing public observation — Supply the external fragment "#/a+b" directly to doc.query on the same two literal keys. Parent: space. Landing: space.

Independent control — On a fresh fixture doc.query("/stable/id") and doc.getJSONObject("stable").getString("id") both return the String control.

Remaining central question — Does the emitted fragment recover the forward literal keys on the landing? See 1083.1.

Independent control — ordinary

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/receipts/ce2f14fe89db13e44fc761130aa4a3f931eb2f0778c606492b870b265d363598.json) · [Change plan](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "space"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)
- **fix** · finite original JVM · matched. {"return": "space"} [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json)

### Formal obligation · forward-property

For history 0 the emitted fragment spells #/%7E01/%7E00 and queries the literal nested member (~1, ~0). The parent should violate this property and the landed revision should satisfy it.

PublicCaller.roundTripsForward(history), history == 0, original root artifact on JDK 8, strict unwind 32 and maximum array length 96.

The first key begins with a literal tilde, as does the second. Each tilde needs ~0 before percent encoding. Direct nested member access identifies forward.

Falsifier — Parent returns true, landing returns false, or either JVM replay throws. A checker stop leaves formal qualification open.

Alternative implementation — Percent-encode literal tokens without pointer escaping.

Distinguishing public observation — Serialize the ordered literal tokens ("~1","~0") and query the resulting fragment. Parent: #/%7E1/%7E0 → forward alias. Landing: #/%7E01/%7E00 → forward.

Independent control — On a fresh fixture doc.query("/stable/id") and doc.getJSONObject("stable").getString("id") both return the String control.

Independent control — ordinary

- **parent** · finite original JVM · refuted by original JVM. 1 direct predicate readbacks. Violating input(s) 0. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-constructor:java.util.HashSet.<init>(Ljava/util/Collection;)V (java.util.HashSet.<init>(java.util.Collection) at org.json.JSONObject.<clinit>:152). With --gaps assume it assumes instead that java.util.HashSet.<init>(java.util.Collection) constructs the object and does nothing else: it throws nothing and keeps nothing of its arguments, and the verdict names the assumption`. [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 1 direct predicate readbacks. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-constructor:java.util.HashSet.<init>(Ljava/util/Collection;)V (java.util.HashSet.<init>(java.util.Collection) at org.json.JSONObject.<clinit>:152). With --gaps assume it assumes instead that java.util.HashSet.<init>(java.util.Collection) constructs the object and does nothing else: it throws nothing and keeps nothing of its arguments, and the verdict names the assumption`. [Evidence](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/native-fix.json)

## Preservation and coverage

Registered controls include ordinary.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property forward-property.

The changed-method denominator is unknown.

## Execution

4 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 399.8 minutes after submission.

Attempt `20261211-111230-pr-json-java-1083-fd-review-e69a7ddc` used an earlier registration. [Original execution](runs/20261211-111230-pr-json-java-1083-fd-review-e69a7ddc/execution.json)

Attempt `20261211-111230-pr-json-java-1083-fd-review-e69a7ddc` ran under revision 2 of the plan, and is graded against it: none of its 12 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261211-111230-pr-json-java-1083-fd-review-e69a7ddc` job specification](../../../../../jobs/2026/12/11/20261211-111230-pr-json-java-1083-fd-review-e69a7ddc.json)

Earlier stop in `20261211-111230-pr-json-java-1083-fd-review-deca08a1`. the project worker command differs from its registered directory or work key

[`20261211-111230-pr-json-java-1083-fd-review-521e1882` job specification](../../../../../jobs/2026/12/11/20261211-111230-pr-json-java-1083-fd-review-521e1882.json)

[Change-plan attempt 20261211-111230-pr-json-java-1083-fd-review-a3744841](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/result.json)

[`20261211-111230-pr-json-java-1083-fd-review-a3744841` job specification](../../../../../jobs/2026/12/11/20261211-111230-pr-json-java-1083-fd-review-a3744841.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261211-111230-pr-json-java-1083-fd-review-521e1882/fresh-builds.json)

- fix json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/fresh-builds.json)

- fix json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
