# Proof Workflow review

Preserve the complete unsigned ordering of clustered document IDs

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both are predicted to produce [−1, 0], contrary to the advertised unsigned ordering [0, −1]. Both revisions returned `[-1, 0]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json) · candidate [`RC-e1eb6be1ba`](../../../../../review-candidates.md#rc-e1eb6be1ba)

**Primary intent — the property holds on the parent and on the merge.**

**Parent `1a59f96fc6de`.** The original JVM observation was `{"return": "[1000000, 1000001, 1000002, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018, 1000019, 1000020, 1000021, 1000022, 1000023, 1000024, 1000025, 1000026, 1000027, 1000028, 1000029, 1000030, 1000031, 1000032, 1000033, 1000034, 1000035, 1000036, 1000037, 1000038, 1000039, 1000040, 1000041, 1000042, 1000043, 1000044, 1000045, 1000046, 1000047, 1000048, 1000049, 1000050, 1000051, 1000052, 1000053, 1000054, 1000055, 1000056, 1000057, 1000058, 1000059, 1000060, 1000061, 1000062, 1000063, 1000064, 17]"}`.

**Landed revision `b5a4546a5964`.** The original JVM observation was `{"return": "[1000000, 1000001, 1000002, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018, 1000019, 1000020, 1000021, 1000022, 1000023, 1000024, 1000025, 1000026, 1000027, 1000028, 1000029, 1000030, 1000031, 1000032, 1000033, 1000034, 1000035, 1000036, 1000037, 1000038, 1000039, 1000040, 1000041, 1000042, 1000043, 1000044, 1000045, 1000046, 1000047, 1000048, 1000049, 1000050, 1000051, 1000052, 1000053, 1000054, 1000055, 1000056, 1000057, 1000058, 1000059, 1000060, 1000061, 1000062, 1000063, 1000064, 17]"}`.

[Landed comparison](https://github.com/apache/lucene/compare/1a59f96fc6de143c32ac0a8c610f3d470f62d407...b5a4546a59645cf1d4280f84d58d4845e668c458) · [Submitted PR](https://github.com/apache/lucene/pull/17045) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

On both, the mutated array contains exactly 1,000,000 through 1,000,064 ascending in the first 65 slots, with 17 still last.

Sort the descending prefix, leaving the sentinel outside the requested length.

Each ID needs up to 20 bits, but the inclusive cluster spans 64. Subtracting and restoring its minimum must preserve every value.

Falsifier — An inversion, a shifted or missing ID, or a changed sentinel.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/receipts/b6ed127b5b5a33cf9e017742731e247aa308a55dd45ccc53e5a847575bb30bc0.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[1000000, 1000001, 1000002, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018, 1000019, 1000020, 1000021, 1000022, 1000023, 1000024, 1000025, 1000026, 1000027, 1000028, 1000029, 1000030, 1000031, 1000032, 1000033, 1000034, 1000035, 1000036, 1000037, 1000038, 1000039, 1000040, 1000041, 1000042, 1000043, 1000044, 1000045, 1000046, 1000047, 1000048, 1000049, 1000050, 1000051, 1000052, 1000053, 1000054, 1000055, 1000056, 1000057, 1000058, 1000059, 1000060, 1000061, 1000062, 1000063, 1000064, 17]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1000000, 1000001, 1000002, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018, 1000019, 1000020, 1000021, 1000022, 1000023, 1000024, 1000025, 1000026, 1000027, 1000028, 1000029, 1000030, 1000031, 1000032, 1000033, 1000034, 1000035, 1000036, 1000037, 1000038, 1000039, 1000040, 1000041, 1000042, 1000043, 1000044, 1000045, 1000046, 1000047, 1000048, 1000049, 1000050, 1000051, 1000052, 1000053, 1000054, 1000055, 1000056, 1000057, 1000058, 1000059, 1000060, 1000061, 1000062, 1000063, 1000064, 17]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)

### Variation · q2

Both retain the complete ascending prefix and trailing 17.

Reverse only the order of the same 65 inputs.

The two arrays are permutations of the identical cluster.

Falsifier — A different slot on either revision after the two sorts.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/receipts/4ae80c738315c2ef12d9567438124e5e3fac4935f9f8341d13983cb44b956335.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[1000000, 1000001, 1000002, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018, 1000019, 1000020, 1000021, 1000022, 1000023, 1000024, 1000025, 1000026, 1000027, 1000028, 1000029, 1000030, 1000031, 1000032, 1000033, 1000034, 1000035, 1000036, 1000037, 1000038, 1000039, 1000040, 1000041, 1000042, 1000043, 1000044, 1000045, 1000046, 1000047, 1000048, 1000049, 1000050, 1000051, 1000052, 1000053, 1000054, 1000055, 1000056, 1000057, 1000058, 1000059, 1000060, 1000061, 1000062, 1000063, 1000064, 17]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1000000, 1000001, 1000002, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018, 1000019, 1000020, 1000021, 1000022, 1000023, 1000024, 1000025, 1000026, 1000027, 1000028, 1000029, 1000030, 1000031, 1000032, 1000033, 1000034, 1000035, 1000036, 1000037, 1000038, 1000039, 1000040, 1000041, 1000042, 1000043, 1000044, 1000045, 1000046, 1000047, 1000048, 1000049, 1000050, 1000051, 1000052, 1000053, 1000054, 1000055, 1000056, 1000057, 1000058, 1000059, 1000060, 1000061, 1000062, 1000063, 1000064, 17]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)

### Control · q3

Both produce sixteen zeros followed by sixteen −1 values.

Give the sorter 32 values alternating between 0 and −1 and pass 32 bits.

In unsigned order the all-ones pattern follows zero. The prefix is long enough for the full-width radix path.

Falsifier — A different ordered sequence or multiplicity.

Independent control — Independent expected readback: In unsigned order the all-ones pattern follows zero. The prefix is long enough for the full-width radix path.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/receipts/407d0f3a4125e63d3f8db77f85b624f91da8570f9ba84d33a26ece539174bb5c.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)

### Challenge · q4

Both calls on both pins yield identical full arrays, including the sentinel.

On fresh identical arrays, change only the allowed bit count from the known 20 to the documented unknown value 32.

Supplying a conservative bit count can change which pass is taken while preserving the integer permutation.

Falsifier — Either result differs from the other or from the exact ascending prefix.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/receipts/2b54dbe7256e2b7b9dddda84e977fe299cac5dfc9cb70911d51b243ee5704fdb.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[1000000, 1000001, 1000002, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018, 1000019, 1000020, 1000021, 1000022, 1000023, 1000024, 1000025, 1000026, 1000027, 1000028, 1000029, 1000030, 1000031, 1000032, 1000033, 1000034, 1000035, 1000036, 1000037, 1000038, 1000039, 1000040, 1000041, 1000042, 1000043, 1000044, 1000045, 1000046, 1000047, 1000048, 1000049, 1000050, 1000051, 1000052, 1000053, 1000054, 1000055, 1000056, 1000057, 1000058, 1000059, 1000060, 1000061, 1000062, 1000063, 1000064, 17]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1000000, 1000001, 1000002, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018, 1000019, 1000020, 1000021, 1000022, 1000023, 1000024, 1000025, 1000026, 1000027, 1000028, 1000029, 1000030, 1000031, 1000032, 1000033, 1000034, 1000035, 1000036, 1000037, 1000038, 1000039, 1000040, 1000041, 1000042, 1000043, 1000044, 1000045, 1000046, 1000047, 1000048, 1000049, 1000050, 1000051, 1000052, 1000053, 1000054, 1000055, 1000056, 1000057, 1000058, 1000059, 1000060, 1000061, 1000062, 1000063, 1000064, 17]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)

### Remaining defect · q5

Both are predicted to produce [−1, 0], contrary to the advertised unsigned ordering [0, −1].

Give `sort(32, new int[]{0, -1}, 2)` a named array and inspect it afterwards.

The short-prefix branch compares with signed `>`; −1 represents the largest unsigned int.

Falsifier — Either pin yields [0, −1].

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/receipts/81754af9ee5c032b57b9e5a96a535cf89f8a7435ed01a2b618dd8256a0a9d8de.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[-1, 0]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)
- **fix** · finite original JVM · matched. {"return": "[-1, 0]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/observations.json)

### Formal obligation · general

Preserve the complete unsigned ordering of clustered document IDs

All supported public inputs, configurations and operation histories at this entry.

The added tests compare clustered data against reference sorts and exercise the sparse document-ID builder. The PR reports timings on its own JMH fixture. Checking that the prefix is merely nondecreasing would miss uniformly displaced values and writes past the requested length. The short full-width prediction comes from reading the two insertion-sort implementations.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.3 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-17045-7883fd88](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-17045-7883fd88` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-17045-7883fd88/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
