# Rejected slice writes preserve the existing prefix on the landed revision

Starting with `A` in a two-byte block, an overlong write of `bc` threw a bounds exception on both revisions. The parent retained `Ab` (size 2). The landed revision retained `A` (size 1). Appending `Z` after the exception produced `AbZ` and `AZ`, respectively.

| Claim and call | Parent | Landed |
|---|---|---|
| Q1 · Call write(src, 0, 3). | `bounds/2/Ab` | `bounds/1/A` |
| Q2 · Reverse only the source order to cb and repeat Q1. | `bounds/2/Ac` | `bounds/1/A` |
| Q3 · Call write(src, 1, 1). | `ok/2/Ac` | `ok/2/Ac` |
| Q4 · Call the whole-array overload write(src). | `ok/3/Abc` | `ok/3/Abc` |
| Q5 · Repeat Q1. After catching the exception, call write(int) with ASCII Z before readback. | `bounds/3/AbZ` | `bounds/2/AZ` |
| Q6 · Call write(src, 0, -1). | `ok/1/A` | `bounds/1/A` |
| Q7 · Call write(src, 3, 0). | `ok/1/A` | `bounds/1/A` |
| Q8 · Call write(src, 2, 0). | `ok/1/A` | `ok/1/A` |

Each cell gives the designated call outcome, the size before materialization, and the complete ordered content. All 16 readbacks matched their registration. Q3, Q4 and Q8 are the unchanged controls. [Original JVM observations](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json) · [Caller](public/caller/PublicCaller.java)

## What remains open for arbitrary prefixes

The separate predicate varies the prefix across the 256 unsigned byte values while holding the two-byte block, source `bc` and slice `(0, 3)` fixed. Independent JVM calls with prefixes 0, 65, 128 and 255 yielded false on the parent and true on the landed revision. The parent checker found a violation and shrank its witness to 0, one of the independent JVM calls. [Predicate](public/caller/RejectedSlicePreservesPrefix.java) · [Parent first attempt](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/native-parent.json)

The landed checker stopped in JDK 21.0.13 at `jdk.internal.util.Preconditions.checkFromIndexSize:397`, when it reached `outOfBoundsCheckFromIndexSize(BiFunction, int, int, int)`. The strict checker lacks semantics for that operation, which supplies the exception for the invalid range. The all-prefix claim on the landed revision stays open. A checker model for that exceptional path would permit a further attempt. Other block sizes, longer histories and arbitrary source slices also remain outside the measured domain. [Landed first attempt](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/native-fix.json) · [Job execution](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/execution.json)

The public caller class SHA-256 was `fb3b2b0199386d8d8d6c6428c362f3170c815e5cf058ed73959fd7e9c55ed2cf`. The job verified the defining JAR at load time and executed both root JARs at their setup digests. [Executed classpaths](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/runtime.json)

## Revision and build evidence

Both builds use the root module from the [pinned comparison](comparison.json). The first classpath entry defines `tools.jackson.core.util.ByteArrayBuilder` on both sides. The second entry is `fastdoubleparser-2.0.1.jar`. The [registered launch manifest](public/runtime.json) records their order and SHA-256s. The separately compiled public caller uses the parent API. Both roles use Eclipse Adoptium 21.0.13+9-LTS.

| Revision | Defining archive | Prepared archive SHA-256 | ByteArrayBuilder.class SHA-256 |
|---|---|---|---|
| parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e` | `jackson-core-3.3.0-SNAPSHOT.jar` | `2116a53417cf7f4d954e11d28992b96062ecdd5ff6353ab1811412ab8c24de15` | `29bc9fe49f3cc65253f62dbde87f26b4986eb098f10739b08ed4f7e9ac40de6c` |
| fix `7dafcba852a8d331cb9dc51dd644a05189fb06da` | `jackson-core-3.3.0-SNAPSHOT.jar` | `e3331ec48caee74f9589cbaa60bdc201f6e4a8d699bd1cffe52f548c924bd3f1` | `e0ffee55fd0ae659202e45c575cb534687599b89903e7895d2d7fcba19e7782d` |

[Caller-runtime preparation receipt for both pins](../../../../../readiness/receipts/42a687ba234e88312c23d0286d9c0d67fe8f59b19a48313651d6a53f8b9e9ce0.json). [Input lock](../../../../../setups/pr-jackson-core-1772-bce355eb3961/input-lock.json).

The setup built both sides for this comparison. Jackson Core #1775 supplied the local mirror and snapshot-parent preparation precedent in `verification/setups/pr-jackson-core-1775-0c856beed399/setup-record.json` at upstream revisions `df87d1349465a6da36d6e4c8865188436e8010b3` and `4841eca40fcce70900cd67a87c33d103183a894c`. This comparison reused no caller, proof result or compiled project artifact from #1775. Both root JARs depend on the same reconstructed Jackson BOM and jackson-base POMs from `204a5f43292dd0405aaad0955fbc8be80ef6dfe3`. These observations apply to builds using that reconstruction. [Setup record](../../../../../setups/pr-jackson-core-1772-bce355eb3961/setup-record.json).

| Preparation | Job and cost record | Wall seconds | CPU seconds | Peak MiB |
|---|---|---:|---:|---:|
| Pin revisions and tools | [20261211-074556-pr-jackson-core-1772-pin-d7787c2c](../../../../../results/2026/12/11/20261211-074556-pr-jackson-core-1772-pin-d7787c2c/result.json) | 1.4 | 0.7 | 174.8 |
| rebuilt-inputs resolution | [20261211-082237-resolve-dab9ccad2008-pr-1772-rebuild-its](../../../../../results/2026/12/11/20261211-082237-resolve-dab9ccad2008-pr-1772-rebuild-its/result.json) | 42.5 | 36.2 | 928.4 |
| rebuilt-inputs | [20261211-074556-pr-jackson-core-1772-pr-1772-rebuilt-inpu-64983fb7](../../../../../results/2026/12/11/20261211-074556-pr-jackson-core-1772-pr-1772-rebuilt-inpu-64983fb7/result.json) | 20.1 | 15.7 | 307.5 |
| caller-runtime resolution | [20261211-084417-resolve-42a687ba234e-pr-1772-the-plan-s](../../../../../results/2026/12/11/20261211-084417-resolve-42a687ba234e-pr-1772-the-plan-s/result.json) | 183.6 | 126.3 | 1584.4 |
| caller-runtime | [20261211-074556-pr-jackson-core-1772-pr-1772-caller-runti-36a4967c](../../../../../results/2026/12/11/20261211-074556-pr-jackson-core-1772-pr-1772-caller-runti-36a4967c/result.json) | 156.7 | 75.4 | 742.2 |
| landed-tests resolution | [20261211-084417-resolve-a610eaca6311-pr-1772-build-the-j](../../../../../results/2026/12/11/20261211-084417-resolve-a610eaca6311-pr-1772-build-the-j/result.json) | 184.1 | 130.4 | 1521.9 |
| landed-tests | [20261211-074556-pr-jackson-core-1772-pr-1772-landed-tests-4eb29130](../../../../../results/2026/12/11/20261211-074556-pr-jackson-core-1772-pr-1772-landed-tests-4eb29130/result.json) | 224.4 | 109.2 | 745.0 |

## Upstream test and release note

The parent passes its six ByteArrayBuilder tests. The landed suite passes all seven, including `writeInvalidBounds`. Running the landed suite against the parent produces one failure. The negative-length call at line 164 returns normally. That test begins with an empty builder. Q1 and Q5 observe the nonempty prefix and the subsequent write independently. [Transplanted regression result](../../../../../results/2026/12/11/20261211-074556-pr-jackson-core-1772-pr-1772-landed-tests-4eb29130/logs/3-transplant.log). [Upstream test receipt](../../../../../readiness/receipts/a610eaca6311d4996f73fea41c3485317bd6274eba4bbacd5c37cb1a634da508.json).

The landed VERSION entry identifies #1771. Both the release-note change and the changed test oracle are covered by their pinned source blobs in the [routing record](routing.json).
