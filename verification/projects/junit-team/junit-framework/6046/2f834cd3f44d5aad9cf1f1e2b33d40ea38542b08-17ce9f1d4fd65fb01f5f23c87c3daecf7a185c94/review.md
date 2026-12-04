# Proof Workflow review

Single-pass placeholder expansion should preserve the contents and left-to-right order of the output directory selected for a launcher request.

**Primary intent — the property holds on the parent and on the merge.**

**Parent `2f834cd3f44d`.** The original JVM returned `{"return": "left-17/right-29-$literal,true,2"}`.

**Landed revision `17ce9f1d4fd6`.** The original JVM returned `{"return": "left-17/right-29-$literal,true,2"}`.

The additional runtime on both original revisions passed its offline setup operation `1e954b02dc92`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/junit-team/junit-framework/compare/2f834cd3f44d5aad9cf1f1e2b33d40ea38542b08...17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/6046) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both create and return `left-17/right-29-$literal` under the root.

Use the two draws in the order `17,29`.

The first path placeholder consumes the first draw. The second consumes the next. `$literal` belongs to the path.

Falsifier — Both draws appear but in different components, a literal changes, or the returned directory is missing.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/receipts/7e21903313a0ed4159f0f3a8ce106b4257171c532e0e36b8fb0e0f9af48ed7b3.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "left-17/right-29-$literal,true,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)
- **fix** · finite original JVM · matched. {"return": "left-17/right-29-$literal,true,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)

### Variation · q2

Both create and return `left-29/right-17-$literal`.

Reverse only the supplied draw sequence to `29,17`.

Independent left-to-right draws change labels when the input stream reverses.

Falsifier — Only one component changes, or the first draw reaches the second placeholder.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/receipts/0b6087591401e804e3110b6b48c64df6fc67857e6cb84c63bcac44c1c2ef6677.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "left-29/right-17-$literal,true,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)
- **fix** · finite original JVM · matched. {"return": "left-29/right-17-$literal,true,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)

### Control · q3

Both create and return the exact path and consume zero draws for placeholder substitution.

Use literal `left/right-$literal` with the same recording source.

There is no match for the placeholder pattern.

Falsifier — An expansion draw occurs or `$literal` is interpreted.

Independent control — Independent expected readback: There is no match for the placeholder pattern.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/receipts/2c968a92045081d04a5fa51673e1459aaf309260396600246d6edde623265e02.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "left/right-$literal,true,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)
- **fix** · finite original JVM · matched. {"return": "left/right-$literal,true,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)

### Challenge · q4

Both return the identical two-draw path on the second lookup, consume zero additional expansion draws, and see the marker bytes.

Within one built request ask the same creator for its root a second time. Read a marker file created under the first returned path through the second.

One request’s reporting root must remain usable by successive consumers.

Falsifier — A new root, new expansion, or missing marker on the repeated lookup.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/receipts/7c2e29428bb7af0254bdbe39f2ef5e8a9e4df8c7aa78b1b920937f4c651dd016.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "left-17/right-29-$literal,true,2,true,owned fixture,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)
- **fix** · finite original JVM · matched. {"return": "left-17/right-29-$literal,true,2,true,owned fixture,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)

### Remaining defect · q5

Both are predicted to reuse the first directory and expose the old marker in the second. Independent random draws permit collisions despite the placeholder’s advertised uniqueness.

Use two fresh discovery requests with the same one-placeholder template and deliberately repeat the first draw. Leave a marker file in the first returned directory.

No exclusive reservation or collision retry appears in the creator. Reuse of an existing path is directly observable without waiting for a random collision.

Falsifier — The second request picks a distinct directory or refuses the collision.

Independent control — q3

- **parent** · open · open. The independent-request directory-isolation claim is open. The retained fixture verifies expansion and repeated reads by one owning request.
- **fix** · open · open. The independent-request directory-isolation claim is open. The retained fixture verifies expansion and repeated reads by one owning request.

### Narrower obligation · q6

Two requests using distinct fixture draws create separate output roots in this private test directory.

Two fresh launcher requests with successive distinct draws 17 and 29, each expanding one placeholder.

Different decimal components give distinct paths under the same private directory. A marker written only in the first directory must be absent from the second.

Falsifier — The directories coincide, the second directory is absent, either spelling is wrong, or the first marker appears in the second directory.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/receipts/c2a5b94d4ce3341ffbd81d39f0c019c98e37599e4ae329adf9c9b3b82b4575ba.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "owned-17,owned-29,true,true,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)
- **fix** · finite original JVM · matched. {"return": "owned-17,owned-29,true,true,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/observations.json)

### Formal obligation · general

Single-pass placeholder expansion should preserve the contents and left-to-right order of the output directory selected for a launcher request.

All supported inputs and caller histories at this public entry on the two pinned revisions.

`OutputDirTests` validates the real filesystem path and checks two random values are unequal in its sample. Two draws can coincide. The refactor preserves independent expansion. `LauncherConstants` describes a unique number for each run. The collision observation tests whether a second request can reuse an existing root. No speedup for an application is claimed.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 55.0 minutes after submission.

Attempt `20261201-074000-java-pr-fast-follow-junit-framework-6046-7dbee9f6` used an earlier registration. [Original execution](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-7dbee9f6/execution.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-junit-framework-6046-7dbee9f6](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-7dbee9f6/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-junit-framework-6046-7dbee9f6` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-junit-framework-6046-7dbee9f6.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/fresh-builds.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-junit-framework-6046-94646c9f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
