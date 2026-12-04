# Proof Workflow review

Check the charge and cause that a generic-array caller receives, the old fixed allowance at a small list boundary, the documented limit setting and the two test-JAR member lookups.

**Primary intent — covered.** The observations cover the registered counts, widths, properties and two archive entries. Allocation behavior across all counts and widths, actual JVM heap footprint, and the intended list overhead policy remain open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

## Maintainer input

- Should the list budget include the parent's fixed 24-byte allowance, or only the per-slot charge? At capacity three the answer determines whether the change in admission is a regression.

**Parent `a85663ccd025`.** The original JVM observation was `{"return": "E(32,1705032704,none) calls=[]"}`.

**Landed revision `ff516035f24a`.** The original JVM observation was `{"return": "E(32,6000000000,ArithmeticException) calls=[]"}`.

[Landed comparison](https://github.com/apache/commons-imaging/compare/a85663ccd025ffaf487f1e651a6429568eb46d0a...ff516035f24a8b791fd612c11e8f7ac613d3e665) · [Submitted PR](https://github.com/apache/commons-imaging/pull/551) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both reject before the factory. Parent E(32,1705032704,none) → landing E(32,6000000000,ArithmeticException).

Call array(3, factory, 2_000_000_000) with the recording factory. The width is accounting data. The actual array has three slots.

The exact product is 6,000,000,000. Subtracting 2³² gives 1,705,032,704, still above 32. Both paths therefore reject this fixture, for distinguishable reasons.

Falsifier — Either factory runs, the call returns, or the exception type, limit, request or cause differs.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "E(32,1705032704,none) calls=[]"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "E(32,6000000000,ArithmeticException) calls=[]"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Variation · q2

Both call the factory once with 3 and return its identical three-slot array.

Repeat 551.1 changing only the declared width from 2,000,000,000 to 8. Keep count, limit, factory behavior and observations fixed.

Three slots at eight declared bytes cost 24, within the 32-byte limit.

Falsifier — Either pin rejects, passes another count, invokes the factory twice or returns a different array.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "return=same length=3 calls=[3]"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "return=same length=3 calls=[3]"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Control · q3

Both return eight zeroes, then raise E(32,9,none).

Call the unchanged intArray(8), then intArray(9). Record the first array and the second outcome.

Eight Java ints cost 32 bytes and nine cost 36. The limit is inclusive. Java zero-initializes a new int array, and the existing two-argument guard records the element count on ordinary over-limit rejection.

Falsifier — Different length or contents, rejection at equality, acceptance above it, or different exception fields.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "int[8] allZero=true / E(32,9,none)"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "int[8] allZero=true / E(32,9,none)"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Challenge · q4

Parent gives 551.1’s parent exception, then 551.1’s landed exception. Landing gives the latter twice. Both factory histories are empty.

Regroup 551.1’s same 6,000,000,000 declared bytes as four slots of 1,500,000,000. Call array with a four-slot recording factory, catch the outcome, then call public check(4, 1_500_000_000).

Regrouping preserves the exact charge. check(int,int) supplies a second public boundary, and integer arithmetic fixes the expected value even if the two APIs agree on the wrong one.

Falsifier — A callback, either guard returning normally, or a request, cause or limit that differs from the ordered pair.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "E(32,1705032704,none) calls=[] / E(32,6000000000,ArithmeticException)"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "E(32,6000000000,ArithmeticException) calls=[] / E(32,6000000000,ArithmeticException)"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Remaining defect · q5

Parent E(32,36,none) → landing returns an empty list, add returns true, get(0) is "x" and size is 1.

Call Allocator.<String>arrayList(3). If it returns, read its initial size, append "x", then read index 0 and the final size.

The parent’s estimate is 24 + 3 × 4 = 36. The landing charges 12. This predicts loss of the old fixed allowance if the limit is meant to cover it. Neither number measures actual JVM object size.

Falsifier — A landed refusal at this boundary refutes the predicted admission. A different parent outcome or list readback also fails the witness.

Independent control — q6

- **parent** · finite original JVM · matched. {"return": "E(32,36,none)"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=0 add=true get(0)=x size=1"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Control · q6

Both return an initially empty, mutable list, with the same true append, "x" at index 0 and final size 1.

Repeat 551.5’s list history with capacity 2.

The parent’s estimate is exactly 32 and the landing’s is 8. Initial capacity contributes no elements to ArrayList.size().

Falsifier — Either pin rejects, starts with elements, or fails the append and readback.

Independent control — q6

- **parent** · finite original JVM · matched. {"return": "size=0 add=true get(0)=x size=1"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=0 add=true get(0)=x size=1"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Remaining defect · q7

Both reject without a callback. Parent E(32,36,none) → landing E(32,3,none). The landed diagnostic reports a request numerically below the limit it exceeded.

Call array(3, factory, 12). Read the exception’s request and limit in the same units as 551.1.

Three slots cost 36 bytes. 551.1’s exact-overflow diagnostic uses bytes. A caller comparing these getters as byte counts receives inconsistent units in this ordinary rejection.

Falsifier — A landed request of 36 would refute the predicted unit discrepancy. Any different exception tuple or callback changes the observation.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "E(32,36,none) calls=[]"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "E(32,3,none) calls=[]"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Remaining defect · q8

Both return a byte array of length 33. The documented override predicts a rejection.

In a fresh initialization set only the property named by the check Javadoc, org.apache.commons.imaging.common.mylzw.AllocationChecker, to 32. Leave the canonical allocator property unset. Call byteArray(33).

Both revisions read the canonical class-name property once. With only the documented key set, 33 is inside the compiled default. This also explains why the choice of property matters to 551.1–551.7.

Falsifier — Rejection with getLimit()==32 on the landing would refute the predicted documentation mismatch.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "byte[33]"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "byte[33]"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Intent · q9

Absent on the parent → present as a file on the landing.

Open each pin’s attached tests JAR and look up org/apache/commons/imaging/common/AllocatorTest.class by exact member name.

The complete change adds the test class, and the root POM binds test-jar. A lookup inside the packaged classifier observes what its consumer receives.

Falsifier — The parent contains the member or the landed archive lacks the member as a file.

Independent control — q10

- **parent** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "present"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

### Control · q10

Present as a file on both pins.

In the same identified archives look up org/apache/commons/imaging/common/RationalNumberTest.class.

This independent test class already exists in the same package and is unchanged across the complete difference.

Falsifier — Either identified test JAR lacks the control member as a file.

Independent control — q10

- **parent** · finite original JVM · matched. {"return": "present"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)
- **fix** · finite original JVM · matched. {"return": "present"} [Evidence](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/observations.json)

## Preservation and coverage

Registered controls include q3, q6, q10.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 921.3 minutes after submission.

[First failed operation](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/first-stop.json)

[`20261203-224444-pr-commons-imaging-5-review-35063f26` job specification](../../../../../jobs/2026/12/03/20261203-224444-pr-commons-imaging-5-review-35063f26.json)

[Execution record and original classpath](runs/20261203-224444-pr-commons-imaging-5-review-35063f26/execution.json)

The allocator histories and JarFile lookups are new for this pair. The case uses the two setup inventories and the existing application change-plan tracer. See the [evidence notes](evidence-notes.md) for revisions and receipts.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
