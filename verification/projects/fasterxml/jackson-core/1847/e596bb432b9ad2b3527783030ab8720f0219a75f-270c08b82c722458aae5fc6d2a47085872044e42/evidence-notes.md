# Jackson Core 2.x field-name readbacks

## Build and observation

The compile and observation roles use Eclipse Adoptium JDK 21.0.13+9-LTS. The caller loads `com.fasterxml.jackson.core.filter.FilteringParserDelegate` from the first JAR on each classpath, `jackson-core-2.24.0-SNAPSHOT.jar`. The second JAR is `fastdoubleparser-2.0.1.jar`. Both builds use the same reconstructed snapshot of the Maven base and BOM at `a85d157eb179`. The readiness record supplies the order and the setup inventories identify the provider class by its uncompressed SHA-256. [Deployment](original-deployment.json) · [Task inventories and JDK](handoff.json) · [Runtime receipt](../../../../../readiness/receipts/78d4a7e4dadd723def7cf646a320a3875034e0d6ce34a6546d7ddc19d345646d.json)

| Upstream revision | FilteringParserDelegate.class SHA-256 |
| --- | --- |
| Parent `e596bb432b9a` | `0afb9957f91e9ec21b01f704fc4c3a71a740446b400bbec45034c2800d872b1e` |
| Landed `270c08b82c72` | `4380e91e84de38f953e166b3a302960d53aaa8ea7dce762c1bd9c8546181cc77` |

The first setup handoff stopped while qualifying the observation environment. Setup revision 1 bound the exact JDK. The first domain job preflight then stopped in `project_evidence.ordered_inputs` with `KeyError: 'receipt'` when it tried to use a receipt selector as a revision name. This happened before job creation. Revision 3 records the stop and uses the explicit parent and landed classpaths produced by `jobs/classpath.py write` for the same receipt. [Setup stop](setup-stop.json) · [Setup revision](plan-revisions/1.json) · [Domain preflight record](plan-revisions/3.json)

## Supporting upstream evidence

The offline setup ran 46 tests from BasicParserFilteringTest at the parent and 49 at the merge. Three landed methods exercise copying the projected object, reading each named integer event, and skipping a nested object before two selected members. The direct token test exempts DataInput from its EOF check. The credits and version notes attribute the missing-name fix to #1846. [Frozen source inventory](routing.json) · [Test receipt](../../../../../readiness/receipts/303ac0ad33b581ce6581441191e293a7cf399655dce6dc1156e7dd40d8486ca5.json)

## Scope

The independently registered histories use a blocking String parser and two integer-valued members. The property for arbitrary inputs, parser backends, inclusion modes and match limits remains open. The lookup for #1846 supplied the fixture, member reversal and generator/reparse history. Its 3.1 caller used the tools.jackson namespace and a path-inclusion control. The 2.x caller uses direct unfiltered controls and the 2.x API on its own builds. [Earlier review and observations](../../1846/2c6141a9916040d9013e0490d0d7859b63c11f76-7083c4c1f292bd285a083f493739ee3f4e42a006/review.md) · [Earlier-work lookup](../../../../../../llm-dlc/loops/pr-jackson-core-1847-d9781829fdf3-brief.earlier-work.json)
