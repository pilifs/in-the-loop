# Proof Workflow review

Does the CharSequence matcher preserve both active bounds, and can an attached-test consumer execute the new regression?

**Primary intent — open on both revisions.** awaiting a collected job receipt

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`proof-line-616a0b34171eb356ba`), 2026-12-11T14:08:58Z: Register the original matcher and packaged regression deployments, independent controls, exterior-read history and strict predicate. Why: Both main inventories agree by digest. The classifier task supplies both side-specific archives and the complete test path. The default adapter converts the full sequence before delegation, so a caller can detect exterior charAt calls independently of the matcher's window. The Boolean checker and tuple readback require separate result records. Changes: check, control, observation, question, task. [Record](plan-revisions/1.json)

## Maintainer input

- Does the active-window access rule in StringMatcher.isMatch(CharSequence, int, int, int) cover reads by the default adapter itself, or only reads by the matcher after conversion?

**Parent `a6cbba814422`.** Open. awaiting a collected job receipt

**Landed revision `81de4f7a7c7d`.** Open. awaiting a collected job receipt

[Landed comparison](https://github.com/apache/commons-text/compare/a6cbba814422a06a0366468b2346f52aaacf8f3d...81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81) · [Submitted PR](https://github.com/apache/commons-text/pull/768) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · match

Parent 0 / (2,3,3). Landing 1 / (2,1,3).

Call m.isMatch((CharSequence)"z@x!", 2, 1, 3). Read the length and callback tuple.

Index 1 is active and contains @. Index 2 contains x. The Javadoc permits lookbehind inside the active window.

Falsifier — An exception outside the specified outcome or any readback different from 0 / (2,3,3) on the parent or 1 / (2,1,3) on the landing.

Alternative implementation — Forward the exclusive end in both bound slots.

Distinguishing public observation — Call m.isMatch((CharSequence)"z@x!", 2, 1, 3). Read the length and callback tuple. Parent 0 / (2,3,3). Landing 1 / (2,1,3).

Independent control — A fresh matcher called with "z@x!".toCharArray(), 2, 1, 3 returns 1 and receives (2,1,3) on both.

Independent control — array

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Variation · lower-bound

Parent 0 / (2,3,3). Landing 0 / (2,2,3).

Repeat 768.1 with only bufferStart changed from 1 to 2.

The match position remains valid. The preceding @ now lies outside the active window.

Falsifier — An exception outside the specified outcome or any readback different from 0 / (2,3,3) on the parent or 0 / (2,2,3) on the landing.

Alternative implementation — Always forward zero as the lower bound, admitting the excluded @.

Distinguishing public observation — Repeat 768.1 with only bufferStart changed from 1 to 2. Parent 0 / (2,3,3). Landing 0 / (2,2,3).

Independent control — A fresh matcher called with "z@x!".toCharArray(), 2, 1, 3 returns 1 and receives (2,1,3) on both.

Independent control — array

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Control · array

Parent 1 / (2,1,3). Landing 1 / (2,1,3).

Call m.isMatch("z@x!".toCharArray(), 2, 1, 3) directly.

The direct call supplies the window to the same implementation and independently checks the fixture.

Falsifier — An exception outside the specified outcome or any readback different from 1 / (2,1,3) on the parent or 1 / (2,1,3) on the landing.

Alternative implementation — Read the character at pos as its own predecessor.

Distinguishing public observation — Call m.isMatch("z@x!".toCharArray(), 2, 1, 3) directly. Parent 1 / (2,1,3). Landing 1 / (2,1,3).

Independent control — Call the same array overload on "z!x!" at (2,1,3). It returns 0 on both.

Remaining central question — Does the CharSequence entry preserve both bounds for this same matcher?

Independent control — other-predecessor

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Challenge · substitution

Parent a ${key} b. Landing a value b.

Construct StringSubstitutor with the singleton mapping key to value. Install a fresh literal "${" prefix matcher. Call replace("a ${key} b").

The active prefix opens key, whose mapped value replaces exactly the delimited expression. StringSubstitutor dispatches through a TextStringBuilder.

Falsifier — An exception outside the specified outcome or any readback different from a ${key} b on the parent or a value b on the landing.

Alternative implementation — Repair calls on String only, leaving the builder path with an empty window.

Distinguishing public observation — Construct StringSubstitutor with the singleton mapping key to value. Install a fresh literal "${" prefix matcher. Call replace("a ${key} b"). Parent a ${key} b. Landing a value b.

Independent control — With the same custom prefix and map, replace("a key b") returns "a key b" on both.

Independent control — no-prefix

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Artifact intent · archive

Parent ClassNotFoundException. Landing normal void return.

With only the selected tests JAR providing test classes, load org.apache.commons.text.matcher.StringMatcherTest by name. Construct it and invoke testIsMatchCharSequencePassesBufferStartThrough() by its public name if present.

The test class and public method are added on the landing. The test executes assertions and uses its packaged nested matcher.

Falsifier — An exception outside the specified outcome or any readback different from ClassNotFoundException on the parent or normal void return on the landing.

Alternative implementation — Package only the outer class and omit the nested matcher.

Distinguishing public observation — With only the selected tests JAR providing test classes, load org.apache.commons.text.matcher.StringMatcherTest by name. Construct it and invoke testIsMatchCharSequencePassesBufferStartThrough() by its public name if present. Parent ClassNotFoundException. Landing normal void return.

Independent control — In the same archive JarFile.getJarEntry finds the unchanged StringMatcherFactoryTest.class member on both.

Independent control — archive-control

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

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

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Control · other-predecessor

Both revisions return 0 / (2,1,3).

Call the array overload on z!x! at (2,1,3).

The preceding ! differs from @.

Falsifier — A different return value or exception on either revision.

Alternative implementation — Match x independently of its predecessor.

Distinguishing public observation — Call the array overload on z!x! at (2,1,3). Read 0 / (2,1,3) on each revision.

Independent control — Changing ! back to @ gives one character on both.

Independent control — array

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Control · no-prefix

Both revisions return a key b.

Replace a key b with the registered literal prefix and singleton map.

The text contains a bare key and no delimiter.

Falsifier — A different return value or exception on either revision.

Alternative implementation — Expand a bare key.

Distinguishing public observation — Replace a key b with the registered literal prefix and singleton map. Read a key b on each revision.

Independent control — The direct array match confirms that caller-defined array matchers can return a positive length on both.

Independent control — array

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Control · other-member

Both revisions return org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class.

Look up the unchanged StringMatcherOnCharArrayTest member in the selected tests JAR.

Both pinned test archives list the second class.

Falsifier — A different return value or exception on either revision.

Alternative implementation — Return the factory member for any lookup.

Distinguishing public observation — Look up the unchanged StringMatcherOnCharArrayTest member in the selected tests JAR. Read org/apache/commons/text/matcher/StringMatcherOnCharArrayTest.class on each revision.

Independent control — The factory test lookup returns its own name on both.

Independent control — archive-control

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Control · whole-window

Both revisions return 0 / exterior charAt=false.

Pass the charAt-recording z@x! sequence at position 2 with the full [0,4) window to a matcher that returns zero.

Every valid character index lies inside this window.

Falsifier — A different return value or exception on either revision.

Alternative implementation — The source records an exterior read on every match.

Distinguishing public observation — Pass the charAt-recording z@x! sequence at position 2 with the full [0,4) window to a matcher that returns zero. Read 0 / exterior charAt=false on each revision.

Independent control — The direct array history independently checks positive matching on both revisions.

Independent control — array

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Remaining defect · exterior-reads

The default CharSequence adapter reads outside the caller’s active window. With z@x! at position 2 in [1,3), both revisions return zero and call charAt outside [1,3) before the no-read matcher returns.

Call isMatch on a charAt-recording CharSequence containing z@x!, at position 2 in [1,3), using an array matcher that only returns zero.

On both revisions the default converts the entire CharSequence before invoking the array matcher. Its Javadoc restricts buffer access to the active indices.

Falsifier — A different return value or exception on either revision.

Alternative implementation — Convert only characters inside the active window.

Distinguishing public observation — Call isMatch on a charAt-recording CharSequence containing z@x!, at position 2 in [1,3), using an array matcher that only returns zero. Read 0 / exterior charAt=true on each revision.

Independent control — The same caller with [0,4) records zero and no exterior charAt on both.

Independent control — whole-window

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

### Formal obligation · active-predecessor-predicate

For selector zero the positive match and callback tuple predicate fails on the parent and holds on the landing.

PublicCaller.activePredecessor(0) calls the CharSequence overload on z@x! at (2,1,3) and requires length 1 and tuple (2,1,3). Unwind 32 and array bound 96.

Index 1 is active and contains @. Index 2 contains x. The Javadoc permits lookbehind inside the active window.

Falsifier — A true parent or false landed JVM replay, or a qualified checker verdict contradicting it.

Independent control — array

- **parent** · open · open. awaiting a collected job receipt
- **fix** · open · open. awaiting a collected job receipt

## Preservation and coverage

Registered controls include array, archive-control, other-predecessor, no-prefix, other-member, whole-window.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)

Earlier stop in `20261211-111155-pr-commons-text-768-review-9a231c50`. awaiting a collected job receipt

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
