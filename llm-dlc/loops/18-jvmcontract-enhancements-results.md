# Brief 18 · Native checker and JVM tooling

## Starting point

On 13 December 2026 the clean workspace parent and `develop@origin` both resolved to `4e333a9f69f6b33429c35b7e7f4a3ef8ac96d838` (library tree `cd805408db234130961a2767dd555a3c7a784371`). Both copies of the [brief](18-jvmcontract-enhancements.md) had SHA-256 `4b6594b2691042b1b81002b634c998d24069697505c4848a9ac4671a52a458d4`.

The starting tree already recognizes legacy bootstrap archives for selected constructors. Its general JDK predicate checks only a modular image. Some bounds, character and fill overloads have bytecode routes. Summarized array copies still stop. Both proof drivers eagerly stage JBMC support. The SAT wrapper counts learned clauses, an input to probe and path budgets. Simply discarding that counter would change those limits. The brief's batch and migration commands are absent. The earlier ArrayList, Duration, reference-array VarHandle, canonical-name, bootstrap miss and loop diagnostic changes are in the base.

Before editing the checker, five separate invocations of the existing test-fast binary (`358390ce220be0bf41e5f4a63e64c20019788ee0a9d58d655935f9cbd3387df9`) each asked class-bindings for eight empty application paths with the same ArrayList.add lookup. Median elapsed time was 226.24 ms on Temurin 8u512 and 11.48 ms on Temurin 21.0.13. These are driver timings for eight refused application lookups. They carry no proof credit.

## Jobs

- `20261213-075226-jvmcontract-18-three-pin-d2d271f8` checks the two Example 310 commits missing from the shallow mirror and pins the compiler. [Request](../../verification/setups/jvmcontract-18-threeten/request.json)

[Baseline manifest](../../verification/experiments/jvmcontract-18/before.manifest.json) · [Measured command](../../verification/experiments/jvmcontract-18/measure.py)

- 345 `20261213-075628-jvmcontract-18-basel-345-e024480e`
- 337 `20261213-075628-jvmcontract-18-basel-337-bd359591`
- 346 `20261213-075628-jvmcontract-18-basel-346-05228c21`
- 354 `20261213-075628-jvmcontract-18-basel-354-f559e333`
- 359 `20261213-075628-jvmcontract-18-basel-359-cd999807`
- 355 `20261213-075628-jvmcontract-18-basel-355-80383730`
- 360 `20261213-075628-jvmcontract-18-basel-360-cc48a310`
- guava `20261213-075628-jvmcontract-18-basel-guava-b4f4a3e2`
- 341 `20261213-075628-jvmcontract-18-basel-341-12f8288a`

- Readiness `20261213-080548-resolve-c70c6da8c239-read-the-original-c` supplied the pinned benchmark inputs offline.
- `20261213-075226-jvmcontract-18-three-threeten-310-source-566878ef` checks the source tree. The [input lock](../../verification/setups/jvmcontract-18-threeten/input-lock.json) records both pins and the compiler.
- `20261213-080924-jvmcontract-18-basel-310-b6e73d70` measures ThreeTen on that tree and the common benchmark inputs.

- `20261213-081615-resolve-2bf8e5b101a7-threeten-310-source` completed with a readable source. [Setup record](../../verification/setups/jvmcontract-18-threeten/setup-record.md)

## Timing observations

The baseline used the unchanged library tree in `1586421e619b35b5a4885b386c1d210340e05029` and `7d83acaacfd2b832453856d61273cc73055f0f69`. The runner collected the receipts in the integration workspace. For observed initialization the second invocation shares a helper cache directory with the first. Each has a private checker work directory. Case 341 restricts the original stream claim to the first eight selectors. Case 345 includes the JVM controls and all four fix-fix tasks, with 312 admitted rows including reuse.

Example 346 stopped at the original 120-second checker deadline. This run preserves that outcome and leaves the unmodified checker there. A different circuit implementation on identical inputs justifies a separate after measurement.

## Stopping point

Open. The four implementation slices, matched measurements and watcher landing are outstanding. Each unsuccessful proof retains its first stop and the condition for a later attempt.
