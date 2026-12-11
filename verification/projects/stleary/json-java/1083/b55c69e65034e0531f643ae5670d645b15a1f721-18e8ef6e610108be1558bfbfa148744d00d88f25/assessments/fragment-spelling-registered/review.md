# Proof Workflow review

Does a builder holding one literal slash emit a fragment spelling that identifies one token?

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `space` · F("a b") returns #/a+b on the parent and #/a+b on the landing. Both revisions returned `#/a+b`. [Claim](#remaining-defect--space) · [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json) · candidate [`RC-a89f1bbbfa`](../../../../../../../review-candidates.md#rc-a89f1bbbfa)
- `plus` · new JSONPointer("#/a+b").toString() returns /a b on the parent and /a b on the landing. Both revisions returned `/a b`. [Claim](#remaining-defect--plus) · [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json) · candidate [`RC-e3880f4d91`](../../../../../../../review-candidates.md#rc-e3880f4d91)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-primitive-method:java.util.List.add(Ljava/lang/Object;)Z (java.util.List.add(java.lang.Object) at org.json.JSONPointer$Builder.append:79). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-json-java-1083-451f3bde3756-brief`), 2026-12-11T23:01:24Z: Bind the seven String observations to their caller, loaded classes and independent change-plan replay. Why: The closed domains and predictions are already frozen. Each observation now checks the actual builder or reader and separately compiled caller against its expected bytes. The strict slash predicate retains its independent ASCII control and both first attempts. Changes: check, control, other, prediction. [Record](plan-revisions/1.json)

## Maintainer input

- Does the isolated predicate receive an independently qualified strict verdict on the exact registered deployment?

**Parent `b55c69e65034`.** The original JVM observation was `{"return": "#/%2F"}`.

**Landed revision `18e8ef6e6101`.** The original JVM observation was `{"return": "#/%7E1"}`.

[Landed comparison](https://github.com/stleary/json-java/compare/b55c69e65034e0531f643ae5670d645b15a1f721...18e8ef6e610108be1558bfbfa148744d00d88f25) · [Submitted PR](https://github.com/stleary/json-java/pull/1083) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · slash

F("/") returns #/%2F on the parent and #/%7E1 on the landing.

F("/")

A literal slash becomes the pointer escape ~1. The shipped UTF-8 form encoder spells its tilde %7E.

Falsifier — An exception or any String differing from the registered spelling on its revision.

Alternative implementation — Encode the slash directly, losing the distinction from a separator.

Distinguishing public observation — F("/") returns #/%2F on the parent and #/%7E1 on the landing.

Independent control — A fresh empty builder serializes the root as # on both.

Independent control — root

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/receipts/1edcd124760a39c3a1bdb13e77bb10ed0ee919958676e62c06e655f0a1ab86d3.json) · [Change plan](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/%2F"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/%7E1"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)

### Variation · single-tilde

F("~") returns #/%7E on the parent and #/%7E0 on the landing.

F("~")

Only the token changes from slash to tilde. The pointer escape for literal tilde is ~0, then the form encoder spells its tilde %7E.

Falsifier — An exception or any String differing from the registered spelling on its revision.

Alternative implementation — Escape slash only and encode the bare tilde.

Distinguishing public observation — F("~") returns #/%7E on the parent and #/%7E0 on the landing.

Independent control — A fresh F("a") returns #/a on both.

Independent control — letter

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/receipts/094e7939ec0d0b1bce024e5aaad785a9ee09d51fc25415e9e07b8ec15e821c12.json) · [Change plan](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/%7E"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/%7E0"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)

### Control · letter

F("a") returns #/a on the parent and #/a on the landing.

F("a")

Both escaping steps preserve ASCII a. The nonempty fragment checks the ordinary-token path independently of slash and root.

Falsifier — An exception or any String differing from the registered spelling on its revision.

Alternative implementation — Apply the slash substitution to every one-character token.

Distinguishing public observation — F("a") returns #/a on the parent and #/a on the landing.

Independent control — A fresh empty builder serializes the root as # on both.

Remaining central question — Does the slash spelling change from #/%2F to #/%7E1?

Independent control — root

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/receipts/aa840bf2879a64f26296f9ea418492316c3c029781d22a45ef7065ed2d73ef81.json) · [Change plan](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/a"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/a"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)

### Control · root

JSONPointer.builder().build().toURIFragment() returns # on the parent and # on the landing.

JSONPointer.builder().build().toURIFragment()

The root pointer has zero tokens and therefore zero separators.

Falsifier — An exception or any String differing from the registered spelling on its revision.

Alternative implementation — Emit an empty token for the root, adding a trailing slash.

Distinguishing public observation — JSONPointer.builder().build().toURIFragment() returns # on the parent and # on the landing.

Independent control — A fresh F("a") returns #/a on both.

Remaining central question — Does the slash spelling change from #/%2F to #/%7E1?

Independent control — letter

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/receipts/9d8b87a1963bff2df7a0b6faafd05cdeb3cb2c09273ab80b1216505f97d5a1cc.json) · [Change plan](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "#"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)

### Challenge · tilde

new JSONPointer(F("~1")).toString() returns /~1 on the parent and /~01 on the landing.

new JSONPointer(F("~1")).toString()

A literal tilde must be escaped before the digit. Parsing the external spelling and rendering a plain pointer distinguishes literal ~1 from literal slash.

Falsifier — An exception or any String differing from the registered spelling on its revision.

Alternative implementation — Special-case the slash but leave an existing tilde-digit pair untouched.

Distinguishing public observation — new JSONPointer(F("~1")).toString() returns /~1 on the parent and /~01 on the landing.

Independent control — A fresh empty builder serializes the root as # on both.

Independent control — root

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/receipts/cc226e2577e91e4763f228c5232e2a44592e8a94dabc0a6ebb67c720a847262a.json) · [Change plan](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "/~1"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "/~01"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)

### Remaining defect · space

F("a b") returns #/a+b on the parent and #/a+b on the landing.

F("a b")

Both lack URI-compatible space spelling. RFC 3986 requires the space to be percent-encoded as %20.

Falsifier — An exception or any String differing from the registered spelling on its revision.

Alternative implementation — A URI-compatible writer emits #/a%20b.

Distinguishing public observation — F("a b") returns #/a+b on the parent and #/a+b on the landing.

Independent control — A fresh empty builder serializes the root as # on both.

Remaining central question — Does the slash spelling change from #/%2F to #/%7E1?

Independent control — root

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/receipts/d571195bab4d2d1f9d753b1abf75f0d43fc6c20bb48f476d5b2c763f63fe6c49.json) · [Change plan](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "#/a+b"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "#/a+b"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)

### Remaining defect · plus

new JSONPointer("#/a+b").toString() returns /a b on the parent and /a b on the landing.

new JSONPointer("#/a+b").toString()

Both lack literal-plus preservation on external fragment input. The URI fragment contains a literal plus.

Falsifier — An exception or any String differing from the registered spelling on its revision.

Alternative implementation — A URI-compatible reader returns the plain pointer /a+b.

Distinguishing public observation — new JSONPointer("#/a+b").toString() returns /a b on the parent and /a b on the landing.

Independent control — A fresh empty builder serializes the root as # on both.

Remaining central question — Does the slash spelling change from #/%2F to #/%7E1?

Independent control — root

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/receipts/1c5e786b64c3199b03cb1988e3345766c8b65c0059e3ed3a2db02e93fabf059f.json) · [Change plan](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "/a b"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "/a b"} [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json)

### Formal obligation · slash-spelling

Return "#/%7E1".equals(F("/")). Parent false, fix true.

PublicCaller#slashSpelling(int), selector == 0. Unwind 32, maximum array length 96.

A literal slash becomes the pointer escape ~1. The shipped UTF-8 form encoder spells its tilde %7E.

Falsifier — Parent true, fix false, or an exception on either original JVM.

Alternative implementation — Encode the slash directly, losing the distinction from a separator.

Distinguishing public observation — Read the literal slash fragment and replay its exact equality predicate on each pin.

Independent control — F("a") returns #/a on both pins.

Independent control — letter

- **parent** · finite original JVM · refuted by original JVM. 1 direct predicate readbacks. Violating input(s) 0. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-primitive-method:java.util.List.add(Ljava/lang/Object;)Z (java.util.List.add(java.lang.Object) at org.json.JSONPointer$Builder.append:79). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)`. [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 1 direct predicate readbacks. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-primitive-method:java.util.List.add(Ljava/lang/Object;)Z (java.util.List.add(java.lang.Object) at org.json.JSONPointer$Builder.append:79). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)`. [Evidence](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/native-fix.json)

## Preservation and coverage

Registered controls include letter, root.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property slash-spelling.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 52.7 minutes after submission.

[`20261211-221329-pr-json-java-1083-45-review-3e37ffda` job specification](../../../../../../../jobs/2026/12/11/20261211-221329-pr-json-java-1083-45-review-3e37ffda.json)

[Change-plan attempt 20261211-221329-pr-json-java-1083-45-review-4c51ca1f](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json)

[`20261211-221329-pr-json-java-1083-45-review-4c51ca1f` job specification](../../../../../../../jobs/2026/12/11/20261211-221329-pr-json-java-1083-45-review-4c51ca1f.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261211-221329-pr-json-java-1083-45-review-3e37ffda/fresh-builds.json)

- fix json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/fresh-builds.json)

- fix json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent json-20260814.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/execution.json)

The new String-only caller uses the two original #1083 pins and the caller-runtime producer from the [setup handoff](handoff.json). The earlier compound lookup at these same pins remains open at JSONObject initialization on both sides. [Earlier compound property and first receipts](../../evidence-notes.md#strict-forward-round-trip-on-history-zero)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
