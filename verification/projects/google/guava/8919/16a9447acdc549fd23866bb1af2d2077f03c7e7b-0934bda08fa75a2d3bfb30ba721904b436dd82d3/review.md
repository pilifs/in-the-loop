# Proof Workflow review

Detect an ordered map that moves surviving entries after removal

**Parent `16a9447acdc5`.** Open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

**Landed revision `0934bda08fa7`.** Open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

[Landed comparison](https://github.com/google/guava/compare/16a9447acdc549fd23866bb1af2d2077f03c7e7b...0934bda08fa75a2d3bfb30ba721904b436dd82d3) · [Submitted PR](https://github.com/google/guava/pull/8919) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent yields `[pass, absent, absent, absent]`. Landed yields `[pass, pass, assertion failure, pass]`. Middle removal returns b and leaves keys `[A,C]` against expected `[C,A]`.

Samples `[C,B,A]`, diagnostic map

Removing B from the generator’s order preserves the relative positions of C and A. Size, values and membership all remain correct.

Falsifier — Missing landed methods, a passing middle check, an error in place of its assertion, or a first/last failure.

Independent control — q3

- **parent** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 
- **fix** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

### Variation · q2

Parent gives the same four outcomes as above. Landed gives four passes. The same faulty middle removal now leaves the expected `[A,C]`.

Reverse only the three used sample entries to `[A,B,C]`

Sorting the two survivors happens to preserve their insertion order in this direction.

Falsifier — The landed middle check still fails, or any parent order-test leaf appears.

Independent control — q3

- **parent** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 
- **fix** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

### Control · q3

Parent gives `[pass, absent, absent, absent]`. All four landed checks pass. First, middle and last removal leave `[B,A]`, `[C,A]` and `[C,B]`, respectively.

Original samples, ordinary `LinkedHashMap` with no sorting on removal

Removing one key from an insertion-ordered map preserves the relative order of the other two.

Falsifier — Any order failure on the conforming map or an incorrect survivor sequence.

Independent control — Independent expected readback: Removing one key from an insertion-ordered map preserves the relative order of the other two.

- **parent** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 
- **fix** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

### Challenge · q4

Parent gives `[pass, absent, absent, absent]`. Landed gives four passes. The three order tests remove A, B and C respectively, leaving `[B,C]`, `[A,C]`, `[A,B]`.

Original input order, but a `TreeMap` generator that declares ascending key order in `order`

Both generation and removal expectations follow the sorted map’s contract even though its input arrives as C, B, A.

Falsifier — A landed failure or removal of C as the first ordered entry.

Independent control — q3

- **parent** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 
- **fix** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

### Control · q5

Both pins return b and retain the ordered entries C=c, A=a.

Remove B from a fresh ordinary LinkedHashMap made by the public test generator with C, B, A in insertion order.

Deleting the middle mapping from an insertion-ordered map preserves the relative position and values of the survivors.

Falsifier — A different returned value, survivor value or entry order.

Independent control — The independently known deletion of B from C,B,A.

- **parent** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 
- **fix** · open · open. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

### Formal obligation · general

Detect an ordered map that moves surviving entries after removal

All supported public inputs, configurations and operation histories at this entry.

Issue #2097 describes the missing test-suite coverage. The earlier contribution #8914 reports running meta-tests against several map implementations. The landed patch here changes only the two copies of `MapRemoveTester`. Its old `testRemove_present` checked value, size and absence, allowing both orders of the survivors to escape detection. The deliberately faulty map and its two input directions are predictions for the public suite.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3, q5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)

Earlier stop in `20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8`. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

[First failed operation](runs/20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8/first-stop.json)

[`20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8.json)

[Job states, qualified conclusions and reproduction details](review.json)
