# Proof Workflow review

Does the default overload preserve the recorded window and the length of a literal match?

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `exterior-reads` · The default CharSequence adapter reads outside the caller’s active window. With z@x! at position 2 in [1,3), both revisions return zero and call charAt outside [1,3) before the no-read matcher returns. Both revisions returned `0 / exterior charAt=true`. [Claim](#remaining-defect--exterior-reads) · [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json) · candidate [`RC-4feff91ad0`](../../../../../../../review-candidates.md#rc-4feff91ad0)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The strict caller target used unwind 32 after the earlier attempt at 32. [parent refuted](runs/20261211-193136-pr-commons-text-768-review-f6661295/receipts/recorded-window-parent/20261211T210846Z-d26603f7/result.json) · [fix established](runs/20261211-193136-pr-commons-text-768-review-f6661295/receipts/recorded-window-fix/20261211T210848Z-dda0d830/result.json) · [Original plan and scope](plan.json)

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-commons-text-768-634bebf69569-brief`), 2026-12-11T20:54:00Z: Pin both ordered deployments and compile the observer against each revision. Why: The matcher and archive consumer reach different original classes. Bind each loaded provider and caller digest to the appropriate build and deployment. Changes: observation. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-commons-text-768-634bebf69569-brief`), 2026-12-11T20:57:16Z: Bind the observed caller and main or classifier member on each claim. Why: The publisher compares measured class digests to the claim as well as the executable question. Its public-provider check accepts the project's produced archives. Keep Commons Lang as an ordered, receipt-backed dependency in the target. Changes: control, observation, prediction. [Record](plan-revisions/2.json)

## Maintainer input

- Does the active-window access rule in StringMatcher.isMatch(CharSequence, int, int, int) cover reads by the default adapter itself, or only reads by the matcher after conversion?

**Parent `a6cbba814422`.** The original JVM observation was `{"return": "(0,5,5)"}`.

**Landed revision `81de4f7a7c7d`.** The original JVM observation was `{"return": "(1,1,5)"}`.

[Landed comparison](https://github.com/apache/commons-text/compare/a6cbba814422a06a0366468b2346f52aaacf8f3d...81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81) · [Submitted PR](https://github.com/apache/commons-text/pull/768) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · recorded-window

Parent (0,5,5). Landing (1,1,5).

Call m.isMatch((CharSequence)"abcdef", 2, 1, 5).

Index 2 holds c inside [1,5). Forwarding 5 as the start excludes it.

Falsifier — An exception or a different ordered triple on either revision.

Alternative implementation — Forward the end twice.

Distinguishing public observation — Call m.isMatch((CharSequence)"abcdef", 2, 1, 5). Parent (0,5,5). Landing (1,1,5).

Independent control — Direct char[] call with the same pattern, text and (2,1,5) gives (1,1,5) on both.

Independent control — array-c

- **parent** · finite original JVM · matched. {"return": "(0,5,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "(1,1,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Variation · moved-position

Parent (0,5,5). Landing (0,1,5).

Repeat the intent call changing only position from 2 to 3.

Index 3 holds d. A zero length alone conceals the wrong lower bound.

Falsifier — An exception or a different ordered triple on either revision.

Alternative implementation — Correct the bounds only for positive matches.

Distinguishing public observation — Repeat the intent call changing only position from 2 to 3. Parent (0,5,5). Landing (0,1,5).

Independent control — Direct char[] call at position 3 gives (0,1,5) on both.

Independent control — array-d

- **parent** · finite original JVM · matched. {"return": "(0,5,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "(0,1,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Control · array-c

Parent (1,1,5). Landing (1,1,5).

Call m.isMatch("abcdef".toCharArray(), 2, 1, 5).

The array entry receives the supplied bounds directly and c matches.

Falsifier — An exception or a different ordered triple on either revision.

Alternative implementation — Return zero for every literal.

Distinguishing public observation — Call m.isMatch("abcdef".toCharArray(), 2, 1, 5). Parent (1,1,5). Landing (1,1,5).

Independent control — Direct char[] call at position 3 gives (0,1,5) on both.

Remaining central question — Does the CharSequence adapter convey the same active window and length?

Independent control — array-d

- **parent** · finite original JVM · matched. {"return": "(1,1,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "(1,1,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Challenge · builder

Parent (0,5,5). Landing (1,1,5).

Call m.isMatch((CharSequence)new StringBuilder("abcdef"), 2, 1, 5).

StringBuilder supplies the same six characters through another implementation of CharSequence.

Falsifier — An exception or a different ordered triple on either revision.

Alternative implementation — Repair delegation only for String.

Distinguishing public observation — Call m.isMatch((CharSequence)new StringBuilder("abcdef"), 2, 1, 5). Parent (0,5,5). Landing (1,1,5).

Independent control — Direct char[] call with the same pattern, text and (2,1,5) gives (1,1,5) on both.

Independent control — array-c

- **parent** · finite original JVM · matched. {"return": "(0,5,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "(1,1,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Control · array-d

Parent (0,1,5). Landing (0,1,5).

Call m.isMatch("abcdef".toCharArray(), 3, 1, 5).

The literal c differs from d at position 3.

Falsifier — An exception or a different ordered triple on either revision.

Alternative implementation — Return one for any active character.

Distinguishing public observation — Call m.isMatch("abcdef".toCharArray(), 3, 1, 5). Parent (0,1,5). Landing (0,1,5).

Independent control — Direct char[] call with the same pattern, text and (2,1,5) gives (1,1,5) on both.

Remaining central question — Does the CharSequence adapter convey the same active window and length?

Independent control — array-c

- **parent** · finite original JVM · matched. {"return": "(0,1,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "(0,1,5)"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Remaining defect · exterior-reads

The default CharSequence adapter reads outside the caller’s active window. With z@x! at position 2 in [1,3), both revisions return zero and call charAt outside [1,3) before the no-read matcher returns.

Call isMatch on a charAt-recording CharSequence containing z@x!, at position 2 in [1,3), using an array matcher that only returns zero.

On both revisions the default converts the entire CharSequence before invoking the array matcher. Its Javadoc restricts buffer access to the active indices.

Falsifier — No exterior charAt call, a nonzero length, or an exception on either pin.

Alternative implementation — Convert only characters inside the active window.

Distinguishing public observation — Call isMatch on a charAt-recording CharSequence containing z@x!, at position 2 in [1,3), using an array matcher that only returns zero. Read 0 / exterior charAt=true on each revision.

Independent control — The same caller with [0,4) records zero and no exterior charAt on both.

Independent control — whole-window

- **parent** · finite original JVM · matched. {"return": "0 / exterior charAt=true"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "0 / exterior charAt=true"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Control · whole-window

Both revisions return 0 / exterior charAt=false.

Pass the charAt-recording z@x! sequence at position 2 with the full [0,4) window to a matcher that returns zero.

Every valid character index lies inside this window.

Falsifier — An exterior read, a nonzero length, or an exception on either pin.

Alternative implementation — The source records an exterior read on every match.

Distinguishing public observation — Pass the charAt-recording z@x! sequence at position 2 with the full [0,4) window to a matcher that returns zero. Read 0 / exterior charAt=false on each revision.

Independent control — Direct char[] call with the same pattern, text and (2,1,5) gives (1,1,5) on both.

Remaining central question — Does narrowing the window expose an exterior read?

Independent control — array-c

- **parent** · finite original JVM · matched. {"return": "0 / exterior charAt=false"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "0 / exterior charAt=false"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Artifact intent · archive

Parent ClassNotFoundException. Landing normal void return.

With only the selected tests JAR providing test classes, load org.apache.commons.text.matcher.StringMatcherTest by name. Construct it and invoke testIsMatchCharSequencePassesBufferStartThrough() by its public name if present.

The test class and public method are added on the landing. The test executes assertions and uses its packaged nested matcher.

Falsifier — An exception outside the specified outcome or any readback different from ClassNotFoundException on the parent or normal void return on the landing.

Alternative implementation — Package only the outer class and omit the nested matcher.

Distinguishing public observation — With only the selected tests JAR providing test classes, load org.apache.commons.text.matcher.StringMatcherTest by name. Construct it and invoke testIsMatchCharSequencePassesBufferStartThrough() by its public name if present. Parent ClassNotFoundException. Landing normal void return.

Independent control — In the same archive JarFile.getJarEntry finds the unchanged StringMatcherFactoryTest.class member on both.

Independent control — archive-control

- **parent** · finite original JVM · matched. {"throws": "java.lang.ClassNotFoundException"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "normal void return"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Control · archive-control

Parent org/apache/commons/text/matcher/StringMatcherFactoryTest.class. Landing org/apache/commons/text/matcher/StringMatcherFactoryTest.class.

Call JarFile.getJarEntry for org/apache/commons/text/matcher/StringMatcherFactoryTest.class in each tests JAR and read the entry name.

Both source trees contain this test in the package attached by the same POM.

Falsifier — An exception outside the specified outcome or any readback different from org/apache/commons/text/matcher/StringMatcherFactoryTest.class on the parent or org/apache/commons/text/matcher/StringMatcherFactoryTest.class on the landing.

Alternative implementation — Use the main artifact in place of the tests archive.

Distinguishing public observation — Call JarFile.getJarEntry for org/apache/commons/text/matcher/StringMatcherFactoryTest.class in each tests JAR and read the entry name. Parent org/apache/commons/text/matcher/StringMatcherFactoryTest.class. Landing org/apache/commons/text/matcher/StringMatcherFactoryTest.class.

Independent control — Independently look up org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class in the same JarFile on both pins and require its exact name.

Remaining central question — Can a downstream consumer actually execute the newly packaged matcher regression?

Independent control — other-member

- **parent** · finite original JVM · matched. {"return": "org/apache/commons/text/matcher/StringMatcherFactoryTest.class"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "org/apache/commons/text/matcher/StringMatcherFactoryTest.class"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Control · other-member

Both revisions return org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class.

Look up the unchanged StringMatcherOnCharArrayTest member in the selected tests JAR.

Both pinned test archives list the second class.

Falsifier — A different return value or exception on either revision.

Alternative implementation — Return the factory member for any lookup.

Distinguishing public observation — Look up the unchanged StringMatcherOnCharArrayTest member in the selected tests JAR. Read org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class on each revision.

Independent control — The factory test lookup returns its own name on both.

Remaining central question — Can the consumer execute the new packaged regression?

Independent control — archive-control

- **parent** · finite original JVM · matched. {"return": "org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)
- **fix** · finite original JVM · matched. {"return": "org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class"} [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/observations.json)

### Formal obligation · recorded-window-predicate

The predicate requiring the ordered readback (1,1,5) is false on the parent and true on the landing.

PublicCaller.recordedWindow(0) on the intent fixture. Guard selector == 0, unwind 32, maximum array length 96.

Index 2 holds c inside [1,5). Forwarding 5 as the start excludes it.

Falsifier — A true parent or false landed JVM replay, or a qualified checker verdict contradicting it.

Alternative implementation — Accept any nonnegative return, disregarding both callback bounds.

Distinguishing public observation — Compare the Boolean replay to an independent JVM oracle requiring all three recorded values on the same input.

Independent control — Direct char[] call with the same pattern, text and (2,1,5) gives (1,1,5) on both.

Independent control — array-c

- **parent** · finite original JVM · refuted by original JVM. 1 direct predicate readbacks. Violating input(s) 0. The strict native target is **refuted** under `selector == 0` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261211-193136-pr-commons-text-768-review-f6661295/receipts/recorded-window-parent/20261211T210846Z-d26603f7/result.json) The retry used unwind 32 and array bound 96. [Earlier attempt at unwind 32](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/native-parent.json) [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 1 direct predicate readbacks. The strict native target is **established** under `selector == 0` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261211-193136-pr-commons-text-768-review-f6661295/receipts/recorded-window-fix/20261211T210848Z-dda0d830/result.json) The retry used unwind 32 and array bound 96. [Earlier attempt at unwind 32](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/native-fix.json) [Evidence](runs/20261211-193136-pr-commons-text-768-review-fa1b3235/native-fix.json)

## Preservation and coverage

Registered controls include array-c, array-d, whole-window, archive-control, other-member.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property recorded-window-predicate.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 90.0 minutes after submission.

Attempt `20261211-193136-pr-commons-text-768-review-c35d4614` used an earlier registration. [Original execution](runs/20261211-193136-pr-commons-text-768-review-c35d4614/execution.json)

Attempt `20261211-193136-pr-commons-text-768-review-c35d4614` ran under revision 1 of the plan, and is graded against it: `recorded-window` at the parent: open (observed {"return": "(0,5,5)"}); `moved-position` at the parent: open (observed {"return": "(0,5,5)"}); `array-c` at the parent: open (observed {"return": "(1,1,5)"}); `builder` at the parent: open (observed {"return": "(0,5,5)"}); `array-d` at the parent: open (observed {"return": "(0,1,5)"}); `exterior-reads` at the parent: open (observed {"return": "0 / exterior charAt=true"}); `whole-window` at the parent: open (observed {"return": "0 / exterior charAt=false"}); `recorded-window` at the fix: open (observed {"return": "(1,1,5)"}); `moved-position` at the fix: open (observed {"return": "(0,1,5)"}); `array-c` at the fix: open (observed {"return": "(1,1,5)"}); `builder` at the fix: open (observed {"return": "(1,1,5)"}); `array-d` at the fix: open (observed {"return": "(0,1,5)"}); `exterior-reads` at the fix: open (observed {"return": "0 / exterior charAt=true"}); `whole-window` at the fix: open (observed {"return": "0 / exterior charAt=false"}); `archive` at the parent: open (observed {"throws": "java.lang.ClassNotFoundException"}); `archive-control` at the parent: open (observed {"return": "org/apache/commons/text/matcher/StringMatcherFactoryTest.class"}); `other-member` at the parent: open (observed {"return": "org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class"}); `archive` at the fix: open (observed {"return": "normal void return"}); `archive-control` at the fix: open (observed {"return": "org/apache/commons/text/matcher/StringMatcherFactoryTest.class"}); `other-member` at the fix: open (observed {"return": "org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class"}); the other 0 of its 20 finite observation(s) do not contradict that plan. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261211-193136-pr-commons-text-768-review-c35d4614` job specification](../../../../../../../jobs/2026/12/11/20261211-193136-pr-commons-text-768-review-c35d4614.json)

[`20261211-193136-pr-commons-text-768-review-fa1b3235` job specification](../../../../../../../jobs/2026/12/11/20261211-193136-pr-commons-text-768-review-fa1b3235.json)

[`20261211-193136-pr-commons-text-768-review-f6661295` job specification](../../../../../../../jobs/2026/12/11/20261211-193136-pr-commons-text-768-review-f6661295.json)

[Execution record and original classpath](runs/20261211-193136-pr-commons-text-768-review-f6661295/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
