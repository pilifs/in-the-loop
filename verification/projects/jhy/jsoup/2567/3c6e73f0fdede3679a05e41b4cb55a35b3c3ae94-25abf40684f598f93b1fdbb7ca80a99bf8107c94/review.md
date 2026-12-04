# Proof Workflow review

Inserting one node at multiple selected DOM positions should give each target the intended content and preserve observable sibling order.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `3c6e73f0fded`.** The original JVM returned `{"return": "absent"}`.

**Landed revision `25abf40684f5`.** The original JVM returned `{"return": "xaxb,x,true"}`.

[Landed comparison](https://github.com/jhy/jsoup/compare/3c6e73f0fdede3679a05e41b4cb55a35b3c3ae94...25abf40684f598f93b1fdbb7ca80a99bf8107c94) · [Submitted PR](https://github.com/jhy/jsoup/pull/2567) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, the Node overload is absent on Elements. After, main has [i(x),p#a,i(x),p#b]; the i nodes are distinct clones and the original remains under aside.

Call before(source) on the two paragraphs.

A DOM node has one parent. One reference cannot remain under aside and occupy both sibling positions.

Falsifier — The merge moves the original, duplicates at only one position, changes order or shares a clone.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/receipts/3412a3c0c352568c536dc028ec333effd7d0f230d6fc55ff94a1b515b6de6003.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/observations.json)
- **fix** · finite original JVM · matched. {"return": "xaxb,x,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/observations.json)

### Variation · q2

Before, this overload is also absent. After, the order is [p#a,i(x),p#b,i(x)] with the same ownership and distinctness.

Reverse only the relative insertion direction, using after(source) on the same selection in a fresh document.

The insertion direction fixes which side of each target receives its new sibling.

Falsifier — A clone appears before either target or parentage differs from the first observation.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/receipts/b7776ade8a30da3a9166ed60471cadfb298864a472d12262024a2b905808fcc3.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/observations.json)
- **fix** · finite original JVM · matched. {"return": "axbx,x,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/observations.json)

### Control · q3

Both produce [i(x),p#a,i(x),p#b] and leave the aside child untouched.

Use the established before(String) overload with "<i>x</i>" on both paragraphs.

Markup insertion is a rendered-content control for this literal element.

Falsifier — Either revision produces a different sibling sequence.

Independent control — Independent expected readback: Markup insertion is a rendered-content control for this literal element.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/receipts/4d83877c3203cf4694be75e89b22069bdded2893bd670f43f9cb59718f96fc9a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "xaxb,x,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/observations.json)
- **fix** · finite original JVM · matched. {"return": "xaxb,x,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/observations.json)

### Challenge · q4

Before, the Node overload is absent. After, texts in observation order [first clone,second clone,original] are [y,x,x] and all three keep their post-insertion parents.

Change the first clone’s text to y. Verify the second clone and original by identity and child text.

Independent deep copies preserve child ownership as well as top-level element identity.

Falsifier — Mutating one clone changes another text or detaches another node.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/receipts/260acc3f9a6d148ea25cfe04b7c18ed251bcef0d9b7d7d644abf7533548b9d07.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/observations.json)
- **fix** · finite original JVM · matched. {"return": "yaxb,x,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/observations.json)

### Formal obligation · general

Inserting one node at multiple selected DOM positions should give each target the intended content and preserve observable sibling order.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #953 describes the former outerHtml workaround. ElementsTest adds Node-overload cases. Equal serialization alone cannot establish source ownership or independence of the inserted subtrees.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 21.7 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jsoup-2567-702b5ab8/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
