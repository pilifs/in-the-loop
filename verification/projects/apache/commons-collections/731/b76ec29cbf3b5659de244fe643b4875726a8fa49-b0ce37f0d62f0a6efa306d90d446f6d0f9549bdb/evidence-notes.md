# Commons Collections #731

On the landing, `putAll(key, values)` appends duplicates in input order when the value transformer is null. It also dispatches to an overridden `transformValue`. One public composition still gives a different result from scalar insertion. With a null-transforming outer decorator around an inner decorator that prefixes `inner/`, bulk insertion stores raw values and scalar insertion stores prefixed values. Both calls report success. [Original JVM observations](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json) · [Paired qualifications](runs/20261203-224012-pr-commons-collect-7-review-389b922a/change-plans.json)

## What each caller saw

Each list below was read twice, first through the list retained before wrapping and then through `map.get("k")`. Those independent readbacks agreed in every history. The size column in each cell is the separately observed `base.size()`. NPE denotes `java.lang.NullPointerException` thrown by the bulk call. Bracketed booleans are the successive scalar return values. [Five runtime change-plan receipts](runs/20261203-224012-pr-commons-collect-7-review-389b922a/pins/change-plan/result.json)

| History | Parent call | Parent values · size | Landing call | Landing values · size |
|---|---|---|---|---|
| Q1 · bulk `[a,a,b]` | NPE | `[seed]` · 1 | `true` | `[seed,a,a,b]` · 4 |
| Q2 · bulk `[b,a,a]` | NPE | `[seed]` · 1 | `true` | `[seed,b,a,a]` · 4 |
| Q3 · scalar `[a,a,b]` | `[true,true,true]` | `[seed,a,a,b]` · 4 | `[true,true,true]` | `[seed,a,a,b]` · 4 |
| Q4 · hook, null field, bulk | NPE | `[seed]` · 1 | `true` | `[seed,hook/a,hook/b]` · 3 |
| Q4 · hook, configured field, bulk | `true` | `[seed,field/a,field/b]` · 3 | `true` | `[seed,hook/a,hook/b]` · 3 |
| Q4 · hook, null field, scalar | `[true,true]` | `[seed,hook/a,hook/b]` · 3 | `[true,true]` | `[seed,hook/a,hook/b]` · 3 |
| Q4 · hook, configured field, scalar | `[true,true]` | `[seed,hook/a,hook/b]` · 3 | `[true,true]` | `[seed,hook/a,hook/b]` · 3 |
| Q5 · nested, bulk | NPE | `[seed]` · 1 | `true` | `[seed,a,b]` · 3 |
| Q5 · nested, scalar | `[true,true]` | `[seed,inner/a,inner/b]` · 3 | `[true,true]` | `[seed,inner/a,inner/b]` · 3 |

The landing changed the conversion applied by the outer decorator. Its bulk path still adds through the collection returned by the inner decorator's `get`. That view delegates to the backing map. Repeated scalar `put` calls enter the inner decorator's insertion method and apply its prefix. Q5 therefore refutes bulk/scalar equivalence for this stack even though Q1–Q4 matched their predictions. [Landed insertion methods](https://github.com/apache/commons-collections/blob/b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb/src/main/java/org/apache/commons/collections4/multimap/TransformedMultiValuedMap.java#L125-L138) · [Delegated get](https://github.com/apache/commons-collections/blob/b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb/src/main/java/org/apache/commons/collections4/multimap/AbstractMultiValuedMapDecorator.java#L104-L111)

## What the attached test JAR exported

| Zero-argument method on `TransformedMultiValuedMapTest` | Parent | Landing |
|---|---|---|
| Q6 · `testPutAllIterableWithNullTransformers` | Absent | Jupiter `@Test` |
| Q6 · `testPutAllIterableAppliesTransformValueOverride` | Absent | Jupiter `@Test` |
| Q7 · `testKeyTransformedMap` | Jupiter `@Test` | Jupiter `@Test` |

The consumer loaded `org/apache/commons/collections4/multimap/TransformedMultiValuedMapTest.class` from each pin's `commons-collections4-4.6.1-SNAPSHOT-tests.jar`. The parent classifier SHA-256 was `6fb457f2016c127b336e3f098668f6ed0d354644b13512282e92b123029f29d4` and the landed classifier SHA-256 was `f759738ddf11640266e2c1c3bf9dbcf6c6d9241b35cdd90867d6cea0316b40c6`. The consumer checked the class entry, called `getDeclaredMethod` and tested for the Jupiter annotation. Both parent absences were `NoSuchMethodException` on the identified class. Each of the six lookups has its defining code-source URL, archive digest and class-member digest in the receipt. [Method and code-source readbacks](runs/20261203-224012-pr-commons-collect-7-review-389b922a/archive-lookups.json) · [Classifier change plan](runs/20261203-224012-pr-commons-collect-7-review-389b922a/attached-tests/change-plan/result.json)

## First failed operation

After packaging the two pins, the shared worker tried to open `jars/fix/commons-collections4-4.6.1-SNAPSHOT.jar` to compute its digest. It received `FileNotFoundError`. The classifier setup had staged that same archive under `jars/fix/main/`. In the same job, the case adapter opened the files in the layout declared by the setup step and verified every archive and dependency against the registered SHA-256 before launching either caller. The failed operation is retained alongside the successful execution. [First attempt receipt](runs/20261203-224012-pr-commons-collect-7-review-389b922a/first-stop.json) · [Case adapter](public/adapter/review.py) · [Execution](runs/20261203-224012-pr-commons-collect-7-review-389b922a/execution.json)

## Domains and original inputs

For Q1–Q5 the caller seeds a fresh list-valued map, retains its live list and inserts through the public `MultiValuedMap` interface. It copies the retained list and the decorator's view separately after the call, including after an exception, then reads the backing map's total size. Q3 exercises scalar insertion on both revisions. Q4 also has fresh scalar controls for each transformer field setting, and Q5 has a scalar control for the same pair of nested decorators. [Caller](public/caller/PublicCaller.java) · [Registered histories and falsifiers](public/comparison.json)

The observation JDK is Eclipse Temurin 21.0.13+9-LTS. Maven 3.10.0 built each revision from its own source tree at the POM's Java 8 source and target settings. Both Git commit and tree IDs were checked. The setup had neither signing key. [Input lock](../../../../../../verification/setups/pr-commons-collect-731-1393bc51f5f3/input-lock.json) · [Setup record](../../../../../../verification/setups/pr-commons-collect-731-1393bc51f5f3/setup-record.md)

The runtime receipt orders the main Collections JAR first and Commons Codec 1.22.1 second. The classifier deployment orders the original tests JAR and its matching main JAR before the 31 test dependencies in Maven's emitted order. The setup narrative warned about different main JAR digests between tasks. The collector inventories give the same SHA-256 on each pin in both tasks, `5d27ac7c702de19fb80a7316ddc4fc11db59d5c6b08372c1ee313e961db558d6` on the parent and `61c095767bc591b819f8a6c500b5b02ee9ac4d33785ded7e04205f2b9413456a` on the landing. That byte identity lets the classifier build supply the binaries for both deployments. Q1–Q5 still use the path from `caller-runtime`. Q6–Q7 use the classified artifact and dependency path from `attached-test-jar`. [Collector inventories](handoff.json) · [Ordered deployments](original-deployment.json)

The upstream test job reported 145 cases on the parent and 147 on the landing, with three skipped on each and zero failures or errors. With the landing's test class transplanted onto the parent, exactly the two new tests errored with `NullPointerException`. The archive consumer uses each revision's own packaged test tree. [Upstream job](../../../../../../verification/results/2026/12/03/20261203-224012-pr-commons-collect-7-pr-731-landed-tests-8e6fb247/result.json) · [Transplant output](../../../../../../verification/results/2026/12/03/20261203-224012-pr-commons-collect-7-pr-731-landed-tests-8e6fb247/logs/3-transplant.log)

## Earlier evidence and fixtures

- Example 539 supplied the pattern of reading a caller-owned backing collection after a rejected addition. Its caller at workflow revision `98893b3bc020` tested Commons Collections #688, from `dad2ff61e516` to `ca83f8699e10`. Q1–Q5 adapt that readback to a retained live list and a second read through the decorator. [Example 539 caller](../../../../../../examples/539-indexed-collection-rejection/caller/PublicCaller.java)
- Q2 borrows the input reversal used by the #696 caller at workflow revision `0d44e62f9bd2`. That comparison ran from `970c4da2ad02` to `95283b08ea1e`. All receiver instances and values for #731 are created by the caller in this comparison. [#696 caller](../../696/970c4da2ad02562d82a6047088e1828e13413ca0-95283b08ea1ec83b09b4bb8ae0c8004da5476b8d/public/caller/PublicCaller.java)
- The two-deployment qualification follows #742's per-deployment check at workflow revision `80ee5214f268`. It invokes the existing application change-plan tracer and `UpgradeProbe` from this workspace's base `db8510d8`. Their input digests are frozen in the plan. Q6–Q7 use a new reflection caller. No earlier map observations, test JARs or method lookups supply a result here. [#742 adapter](../../742/a350e2c73bf61230afad1bf6f3dc770b2ddb36ee-237cc935eb769417d2f09bb8e05a77776400f6a0/public/adapter/scope_review.py) · [Tracer](../../../../../../verification/experiments/java-pr-fast-follow/measure.py) · [Plan](plan.json)

## Stopping point

All seven registered finite predictions were established on parent `b76ec29cbf3b5659de244fe643b4875726a8fa49` and landing `b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`. Each change plan used the same caller bytecode as the independent JVM observations for its deployment. Q3 and Q7 held on both revisions. A general account of how arbitrary iterables, backing maps and transformer implementations behave remains open. The classifier evidence covers the three named methods. [Qualification receipts](runs/20261203-224012-pr-commons-collect-7-review-389b922a/change-plans.json) · [Independent observations](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)
