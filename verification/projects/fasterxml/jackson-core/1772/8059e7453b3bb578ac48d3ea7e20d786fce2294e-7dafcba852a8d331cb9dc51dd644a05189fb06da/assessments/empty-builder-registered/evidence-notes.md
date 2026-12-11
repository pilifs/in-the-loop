# A negative first write leaves an empty builder usable

On a fresh two-byte builder, a first slice write with length −1 returned normally on the parent and threw `IndexOutOfBoundsException` on the landing. Both receivers had size zero and materialized an empty array. In a separate history, writing the valid second byte immediately after either exit produced exactly `c`, at size one. The table gives the designated call’s exit, then the size and complete contents after any follow-up. [Measured JVM histories and loaded classes](runs/20261211-221134-pr-jackson-core-1772-review-f2546d70/observations.json)

| First write and follow-up | Parent | Landing |
|---|---|---|
| Q1 · `bc`, offset 0, length −1 | `ok/0/` | `bounds/0/` |
| Q2 · `cb`, offset 0, length −1 | `ok/0/` | `bounds/0/` |
| Q3 · Second byte of `bc` | `ok/1/c` | `ok/1/c` |
| Q4 · Whole array `bc` | `ok/2/bc` | `ok/2/bc` |
| Q5 · Q1 followed by a valid write of the second byte | `ok/1/c` | `bounds/1/c` |
| Q6 · Second of decimal markers 17 and 34, read in hexadecimal | `ok/1/22` | `ok/1/22` |

The first job bound the measured class hashes to its public caller manifest. Publication also required them on the corresponding plan claims, so it left those six claims open. Plan revision 1 copied the same pre-run hashes, and the second job independently reproduced all twelve tuples on the same archives. Both attempts are retained. [Plan revision](plan-revisions/1.json) · [Qualified JVM observations](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)

## Rejection at both admitted offsets

The separately compiled predicate requires all three observations on the same receiver. The call must throw a bounds exception, the size before materialization must be zero, and the complete array must have length zero. On Temurin 21.0.13+9-LTS, both offsets 0 and 1 returned false on the parent and true on the landing. These are all the values admitted by the guard. The valid second-byte control returned `ok/1/c` on both revisions. Different capacities, offsets, lengths, source contents and longer histories remain outside this predicate. [Predicate](public/caller/EmptyBuilderRejectsNegativeLength.java) · [Parent first attempt and JVM replays](runs/20261211-221134-pr-jackson-core-1772-review-f2546d70/native-parent.json) · [Landing first attempt and JVM replays](runs/20261211-221134-pr-jackson-core-1772-review-f2546d70/native-fix.json)

The first strict parent attempt found offset 0 as a counterexample. The first landed attempt reached `jdk.internal.util.Preconditions.checkFromIndexSize`, line 397, and stopped at `outOfBoundsCheckFromIndexSize(BiFunction, int, int, int)`. The native checker lacks strict semantics for that exception-producing helper on this JDK. The landed strict proof remains open at unwind 32 and maximum array length 96. [First checker operations](runs/20261211-221134-pr-jackson-core-1772-review-f2546d70/execution.json)

The follow-up target replayed the parent counterexample at offset 0 on the JVM. Its independent driver also ran the designated call directly at both offsets and checked the unchanged valid slice on fresh receivers. Both parent calls returned normally with zero size and zero bytes. Both landed calls threw with zero size and zero bytes. The driver agreed with the separately compiled predicate in all four cases. The target used the original guard, caller class files, classpath and bounds. The landing stopped at the same exception helper. [Parent counterexample and replay](runs/20261211-221134-pr-jackson-core-1772-review-74e877db/receipts/reject-negative-length-parent/20261211T232406Z-d6505a67/result.json) · [Landed target receipt](runs/20261211-221134-pr-jackson-core-1772-review-74e877db/receipts/reject-negative-length-fix/20261211T232408Z-bf54e67b/result.json) · [Independent control and oracle registration](caller-target.json)

## Which bytes the caller used

The assessment reused the original comparison’s `caller-runtime` task, produced by `20261211-074556-pr-jackson-core-1772-pr-1772-caller-runti-36a4967c`. The assessment handoff carries both collector-verified inventories. Their SHA-256s are `702ff164a261122dd8986f2f3de355717904f4dd74472f7898032c26c495223d` (parent) and `04b5e6b1a660d6299b1a2cfddb15526d5582b764598eccf3bcee39eaee6a6671` (landing). [Producer inventories](handoff.json) · [Setup receipt](../../../../../../../readiness/receipts/42a687ba234e88312c23d0286d9c0d67fe8f59b19a48313651d6a53f8b9e9ce0.json)

Each build used Jackson Core’s root POM at its own pinned revision, the pinned Maven 3.9.11 wrapper distribution on Temurin 21.0.13+9-LTS, and the same reconstructed Jackson BOM and base POMs from commit `204a5f43292dd0405aaad0955fbc8be80ef6dfe3`. The public-comparison worker rebuilds the root JAR on each revision inside the offline readiness environment before launching the caller. The earlier archives were available in the setup’s retained work area. This route supplies its own build outputs to the JVM and checks them against the producer. The setup pins the three signed commits by ID and records that the signing key was unavailable. [Input lock](../../../../../../../setups/pr-jackson-core-1772-bce355eb3961/input-lock.json) · [Build conditions](member-setup.md)

| Revision | Root JAR SHA-256 | Loaded ByteArrayBuilder.class SHA-256 |
|---|---|---|
| Parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e` | `2116a53417cf7f4d954e11d28992b96062ecdd5ff6353ab1811412ab8c24de15` | `29bc9fe49f3cc65253f62dbde87f26b4986eb098f10739b08ed4f7e9ac40de6c` |
| Landing `7dafcba852a8d331cb9dc51dd644a05189fb06da` | `e3331ec48caee74f9589cbaa60bdc201f6e4a8d699bd1cffe52f548c924bd3f1` | `e0ffee55fd0ae659202e45c575cb534687599b89903e7895d2d7fcba19e7782d` |

The independently compiled caller precedes the two project classpath entries. On each side, `jackson-core-3.3.0-SNAPSHOT.jar` supplies the builder, followed by `fastdoubleparser-2.0.1.jar` at SHA-256 `4242e2335299026524d331355a6cd75abdc38c8fed4402f25b5c7ce9d7668cc1`. Each finite history checks the caller and builder digests against the provider actually reported by the JVM class-load log. [Registered classpath](public/runtime.json) · [Caller](public/caller/PublicCaller.java)

## Earlier evidence and source scope

On these same two revisions the original assessment tested an existing prefix. Its public caller supplied the exit/size/ordered-bytes convention and its evidence notes identified the producer. The sibling empty-builder plan supplied the first-write histories and predicate. This assessment added the separately compiled callers and measured each history from an empty receiver, including the decimal-marker control. [Prior caller and source revision](../../public/caller/PublicCaller.java) · [Same-pin evidence](../../evidence-notes.md) · [Predecessor plan](../empty-builder/plan.json)

The pinned release note adds issue #1771. The landed upstream regression checks invalid writes in sequence, then verifies a valid empty slice, a valid nonempty slice and whole-array order. The setup ran six tests on the parent and seven on the landing. Transplanting the landed regression onto the parent stopped when the negative-length write returned normally. Those tests supplied independent context for the isolated public histories here. [Release-note and test blob identities](routing.json) · [Test receipt](../../../../../../../readiness/receipts/a610eaca6311d4996f73fea41c3485317bd6274eba4bbacd5c37cb1a634da508.json)
