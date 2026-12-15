# Spring Data Elasticsearch · Query identity, sort paths and document mapping

**All ten primary changes were observed. All 43 requested histories matched on both revisions.** Twenty-nine changed and fourteen stayed stable, including ten unchanged controls. The jobs used the original Spring Data Elasticsearch module at each of the twenty pins. No Elasticsearch cluster was involved.

| What deserves attention | Caller-visible result | Disposition |
|---|---|---|
| [Criteria hash reuse](../../verification/projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/evidence-notes.md) | Equal keys missed in a fresh map after a field rename or a change to a child criterion. | VF-065 entry 35, two reproductions |
| [Saved timestamps](../../verification/projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/evidence-notes.md) | The new nanos reader rejected the exact six-digit value the earlier formatter emitted. | VF-065 entry 36, converter compatibility |
| [Sort subfields](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/evidence-notes.md) | #3074 lost `raw` from `title.raw`. #3082 preserved it. | VF-065 entry 37, historically repaired |
| [An unmapped object](../../verification/projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/evidence-notes.md) | After an unknown segment, the landing still applied a sibling’s Java alias. | Contract question `RC-dbd3250ddb` |
| [A missing script alias](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/assessments/alias-fallback/review.md) | The landing kept the ordinary mapped value. This refuted the extra D10.5 prediction. | Contract question `RC-12311ac8e3` |

**Scope.** Eight comparisons used timestamped Spring Data snapshots available during setup. D04 and D08 used reconstructed parent and Commons inputs after the original builds stopped. Their observations are conditional on those inputs. [Dependency identities, resources and first stops](../../verification/experiments/spring-05-data/inputs.md) · [Input lock](../../verification/setups/spring-05-data/input-lock.json) · [Setup record](../../verification/setups/spring-05-data/setup-record.md)

[Brief](spring-05-data.md) · [Ordered comparisons](../../verification/project-submissions/ce1df8a27fa1d27647a5790c92a54b0c0b33495eaf4937890dc6af64d68c28b2/608122c4bf832c4ec5441796914b2ceaaf94abe5dd8f614f39156e07f6cbfab3.json) · [Observation jobs](../../verification/batches/spring-05-data-observations.json) · [Follow-up jobs](../../verification/batches/spring-05-data-controls.json) · [Finding register](../../verification/findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report)

## Bounded results and counterexamples

Two separate assessments checked the registered predicates on both revisions of each change. The [registrations](../../verification/experiments/spring-05-data/checks/registration.json) fix the guard, source digests, original predicate class bytes, independent control and JVM predictions. Each row below lists the truth values for every admitted integer, in order.

| Predicate | Parent JVM and counterexample | Landing JVM and bounded proof | Independent evidence |
|---|---|---|---|
| D01 · [Field equality and the equal-hash obligation](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/assessments/selector-controls/review.md) | `[false, true]`. Choice 0 uses matching paths and violates the property. | `[true, true]` for choices 0–1 | [Map lookup](../../verification/experiments/spring-05-data/checks/d01/FieldControl.java) · [Receipt](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/assessments/selector-controls/runs/20261215-032603-spring-05-data-contr-d01-5b700b85/selectors.json) |
| D07 · [Stored-name builder contract](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/assessments/selector-controls/review.md) | `[true, false, false]`. The checker found choice 1, the name inc. Both names failed on the JVM. | `[true, true, true]` for choices 0–2 | [Nested ScriptData](../../verification/experiments/spring-05-data/checks/d07/ScriptControl.java) · [Receipt](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/assessments/selector-controls/runs/20261215-032603-spring-05-data-contr-d07-361a8cd6/selectors.json) |

Both landed proofs used the native checker in strict mode on Temurin 21.0.13+9-LTS with unwind 32 and array limit 96. The only symbolic input was the integer choice. The checker assumes successful JDK class initialization. Both landed results had complete bounds and non-vacuous guards. All four deliberately false postconditions yielded admitted counterexamples. Each parent witness also returned false on the original JVM.

The [original D01](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/evidence-notes.md) and [original D07](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/evidence-notes.md) assessments retain their first native attempts as open for independent target qualification. The fresh JARs differed in packaging from setup. The separate selector assessments checked the pinned predicate class bytes, the complete project archive contents, ordered dependencies, JVM origins and actual checker build. They use the repository’s finite-selector qualifier and [grades](../../verification/experiments/spring-05-data/selector-grades.json). The original rollup still counts zero paired numbered-target proofs. The two bounded results do not extend to arbitrary field names, map operations, script parameters or server behavior.

## Reading the comparisons

The tables identify the original histories by number. **Extra** marks a supplemental prediction registered before its own job. The plans give each domain, independent basis, control and falsifier. Each pair used identical external dependencies on both sides. The [setup](../../verification/setups/spring-05-data) comes from `7c86cd3e`. The earlier-work lookup found no earlier project verdict or caller to reuse. The original fixtures were registered together at `a24b4abf16cb`. Each case compiled its own copy.

## D01 · [#2859](https://github.com/spring-projects/spring-data-elasticsearch/pull/2859) Equivalent fields replace an existing value

`7a8a9a15f12a` → `205d74b6dbdf` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/runtime.json) · [Evidence notes](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/evidence-notes.md)

| History | Parent | Landing |
|---|---|---|
| .1 · name, Keyword, authors | Unequal both ways | Equal both ways, equal hashes |
| .2 · second path editors | Unequal both ways | Unequal both ways |
| .3 · self and null, each instance | true then false | true then false |
| .4 · get through second, put 9, read size and first | null, 2, 7 | 7, 1, 9 |

The caller finished setting both keys before insertion. No particular hash value or collision rate is asserted. Fresh [field factory](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/public/caller/Fields.java) for EW-4.

## D02 · [#3002](https://github.com/spring-projects/spring-data-elasticsearch/pull/3002) The decimal separator no longer changes the number of coordinates

`61176940cbb3` → `7f5bfffc3487` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/3002/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85-7f5bfffc348786a80444e9e16247a9dc657693f0/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/3002/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85-7f5bfffc348786a80444e9e16247a9dc657693f0/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3002/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85-7f5bfffc348786a80444e9e16247a9dc657693f0/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/3002/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85-7f5bfffc348786a80444e9e16247a9dc657693f0/runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/3002/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85-7f5bfffc348786a80444e9e16247a9dc657693f0/runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/runtime.json)

| History | Parent | Landing |
|---|---|---|
| .1 · German z | `45,000000,135,000000` | `45.000000,135.000000` |
| .2 · German b | `45,000000,-180,000000` | `45.000000,-180.000000` |
| .3 · US z | `45.000000,135.000000` | Same |
| .4 · German z consumer | Rejected four tokens before parsing | Parsed two tokens equal to the ordered point [45,135] |

The consumer restored the FORMAT locale in every history. The latitude and longitude bins independently give these lower edges. Fresh fixture. Other geohash lengths and locales were unexamined.

## D03 · [#3088](https://github.com/spring-projects/spring-data-elasticsearch/pull/3088) Distinct alternatives survive in insertion order

`95059b328228` → `0e5af905818c` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/3088/95059b328228c6887f934aa4f1b2bf1e9b50fdb8-0e5af905818ca852c377c0aa576e56516b713dac/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/3088/95059b328228c6887f934aa4f1b2bf1e9b50fdb8-0e5af905818ca852c377c0aa576e56516b713dac/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3088/95059b328228c6887f934aa4f1b2bf1e9b50fdb8-0e5af905818ca852c377c0aa576e56516b713dac/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/3088/95059b328228c6887f934aa4f1b2bf1e9b50fdb8-0e5af905818ca852c377c0aa576e56516b713dac/runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/3088/95059b328228c6887f934aa4f1b2bf1e9b50fdb8-0e5af905818ca852c377c0aa576e56516b713dac/runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/runtime.json)

| History | Parent | Landing |
|---|---|---|
| .1 · ciao then hi | [ciao] | [ciao, hi] |
| .2 · hi then ciao | [hi] | [hi, ciao] |
| .3 · two copies of ciao | One ciao, equal hashes | Same |
| .4 · contains fresh hi, then fresh ciao | [true, true] | [false, true] |

Every retained branch had fields [third, fourth], one EXISTS and one EQUALS. EW-1 built each branch with the Criteria overload of `and`. The group was read before serialization. Fresh fixture.

## D04 · [#3172](https://github.com/spring-projects/spring-data-elasticsearch/pull/3172) The cache saves work but misses edits through retained references

`9aa65560cc9e` → `c0dd082f4e28` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/runtime.json) · [Evidence notes](../../verification/projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/evidence-notes.md)

| History | Parent | Landing |
|---|---|---|
| .1 · two reads | Two field hashes | Zero field hashes |
| .2 · five reads | Five field hashes | Zero field hashes |
| .3 · a, fresh a, b | Equal pair, equal hashes, distinct b | Same |
| .4 · negated then plain lookup | [7, null] | [7, null] |
| .5 · rename the retained field before insertion | Equal keys, equal hashes, hit 7 | Equal keys, different hashes, miss |
| .6 · **Extra** negate a child after attachment | Equal keys, equal hashes, hit 7 | Equal keys, different hashes, miss |
| .7 · **Extra control** negate before attachment | Equal keys, equal hashes, hit 7 | Same |

The receiver hash stayed stable on repeated reads. No map key changed during residency. D04.5 and D04.6 are `RC-a327f59881` and `RC-8b3cb068e7`. Both sides used rebuilt Spring Data 4.0.0-SNAPSHOT. EW-4 reused [D01 Fields.java](../../verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/public/caller/Fields.java) at `a24b4abf16cb`. The counter and child histories are new.

## D05 · [#3074](https://github.com/spring-projects/spring-data-elasticsearch/pull/3074) Nested names translate and flags survive

`35e7b45f1a98` → `42383624eadc` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/runtime.json) · [Evidence notes](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/evidence-notes.md)

| History | Parent | Landing |
|---|---|---|
| .1 · nested ASC, title DESC | sortAuthor.sortName, title | sort_author.sort_name, title |
| .2 · reverse precedence | title, sortAuthor.sortName | title, sort_author.sort_name |
| .3 · title DESC | title DESC | Same |
| .4 · update twice | Same order as .1 on both calls | Same order as landed .1 on both calls |
| .5 · title.raw ASC | title.raw ASC | title ASC |

Each direction stayed with its property. In .4 only the first order had ignore-case and NULLS_LAST. A repeated update can use the query’s converted flag. D05.5 records `RC-5e04555af4`. Fresh EW-2 and EW-3 [converter initializer](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller/MappingFixture.java) and Book/Author model.

## D06 · [#3082](https://github.com/spring-projects/spring-data-elasticsearch/pull/3082) A scalar suffix survives, but an unknown object is different

`2366f67bba24` → `1ae6301c2f7a` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/runtime.json) · [Evidence notes](../../verification/projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/evidence-notes.md)

| History | Parent | Landing |
|---|---|---|
| .1 · nested raw ASC, title DESC | sort_author.sort_name, title | sort_author.sort_name.raw, title |
| .2 · reverse precedence | title, sort_author.sort_name | title, sort_author.sort_name.raw |
| .3 · omit raw | sort_author.sort_name, title | Same |
| .4 · folded DESC, raw ASC | Both keys collapse to sort_author.sort_name | Distinct .folded and .raw under the mapped leaf |
| .5 · **Extra** title.raw ASC | title ASC | title.raw ASC |
| .6 · **Extra** sortAuthor.variant.sortName ASC | sort_author.variant ASC | sort_author.variant.sort_name ASC |

The title input in D06.5 exactly repeats D05.5. The two independent comparisons establish the loss and subsequent repair on their own pins. In D06.6 the index alone defines variant and its literal leaf sortName. The landing can apply an unrelated Author alias after the unknown segment (`RC-17e5939e0e`). Whether that path is in scope needs a contract decision. EW-2 and EW-3 reused [D05’s caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller/PublicCaller.java) and [initializer](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller/MappingFixture.java) at `a24b4abf16cb`.

## D07 · [#3206](https://github.com/spring-projects/spring-data-elasticsearch/pull/3206) A stored name is sufficient to build an update

`e31b66768bcd` → `69746441e134` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/runs/20261215-023957-spring-05-data-obser-d07-05c30e63/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/runs/20261215-023957-spring-05-data-obser-d07-05c30e63/runtime.json) · [Evidence notes](../../verification/projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/evidence-notes.md)

| History | Parent | Landing |
|---|---|---|
| .1 · inc | Rejected | [doc-7, inc, null, null] |
| .2 · decrement | Rejected | [doc-7, decrement, null, null] |
| .3 · id only | Rejected | Rejected |
| .4 · inc and step=2 | Rejected | Same as .1, nested name inc, exactly one Integer step=2 |

Each rejection occurred in `build()` with IllegalArgumentException and no cause. The tuples give the id, stored name, inline script and document in that order. The builder used a fresh fixture independent of field identity.

## D08 · [#3337](https://github.com/spring-projects/spring-data-elasticsearch/pull/3337) The new width preserves a one-nanosecond interval

`cc7bd2b729ef` → `cd1bd5246635` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/runs/20261215-023957-spring-05-data-obser-d08-af0b657a/runtime.json) · [Evidence notes](../../verification/projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/evidence-notes.md)

All timestamps below start with `2026-08-28T02:58:45` in UTC. Every successful parse returned epoch second 1787885925.

| History | Parent | Landing |
|---|---|---|
| .1 · 643933764 ns | .643933Z, 643933000 ns | .643933764Z, 643933764 ns |
| .2 · add one nanosecond | .643933Z, 643933000 ns | .643933765Z, 643933765 ns |
| .3 · sibling millisecond format | .643Z, 643000000 ns | Same |
| .4 · independent Instant.parse interval | 0 ns | 1 ns |
| .5 · literal .643933Z | 643933000 ns | DateTimeParseException |
| .6 · **Extra** literal .643933764Z | DateTimeParseException | 643933764 ns |

D08.5 (`RC-53fe4f09ad`) uses the exact saved text from the parent. Failures had no cause. Subsequent formatting still followed each local width. Fresh UTC fixture on rebuilt Spring Data 4.2.0-SNAPSHOT. Entity converters and other fallback formats remain open.

## D09 · [#2975](https://github.com/spring-projects/spring-data-elasticsearch/pull/2975) Excluding the source alias keeps both searchable types

`81eb16798156` → `555b5702467a` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/2975/81eb1679815648a5f69016c4c831bb090b976bfb-555b5702467a904ecd40bac486d3ba4bdb71a744/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/2975/81eb1679815648a5f69016c4c831bb090b976bfb-555b5702467a904ecd40bac486d3ba4bdb71a744/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/2975/81eb1679815648a5f69016c4c831bb090b976bfb-555b5702467a904ecd40bac486d3ba4bdb71a744/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/2975/81eb1679815648a5f69016c4c831bb090b976bfb-555b5702467a904ecd40bac486d3ba4bdb71a744/runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/2975/81eb1679815648a5f69016c4c831bb090b976bfb-555b5702467a904ecd40bac486d3ba4bdb71a744/runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/runtime.json)

| History | Parent | Landing |
|---|---|---|
| .1 · excluded multi-field | No excludes path | [display] |
| .2 · false flag | No excludes path | No excludes path |
| .3 · excluded plain field | [display] | [display] |
| .4 · main type and child type in the same tree | [text, keyword], no excludes path | [text, keyword], [display] |

The caller used JSON pointers, distinguishing the stored alias from the properties tree and from the Java name label. Fresh model with the [D05 initializer](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller/MappingFixture.java) from `a24b4abf16cb`.

## D10 · [#3023](https://github.com/spring-projects/spring-data-elasticsearch/pull/3023) The script alias wins when present

`5f297f1dc3da` → `944e7e81ddf0` · [Review](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/review.md) · [Plan](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/plan.json) · [Caller](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/public/caller/PublicCaller.java) · [Observations](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/runs/20261215-023957-spring-05-data-obser-d10-2714da52/runtime.json) · [Evidence notes](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/evidence-notes.md)

| History | Parent score | Landing score |
|---|---|---|
| .1 · gold | Empty string | gold |
| .2 · silver | Empty string | silver |
| .3 · no alias | Empty string | Empty string |
| .4 · gold plus Java-name bronze | gold | gold |
| .5 · **Extra** Java-name bronze alone | null | **bronze**, predicted empty string |

Plain remained ok throughout. The failed prediction `RC-f31935a20c` remains in the first review. The [five follow-up histories](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/assessments/alias-fallback/review.md) compared the adapter, an ordinary bean and an annotated bean on separate documents. The adapter’s `containsKey` reported false for the empty source while `get` returned the field list. Both ordinary and landed scripted values followed a change from bronze to copper. A source score of silver won over bronze, and the explicit alias still won when supplied. Whether the fallback is intended remains open.

D10 reused the [D05 initializer](../../verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller/MappingFixture.java) from `a24b4abf16cb` with a new adapter and fields map. The follow-up reused [that initializer](../../verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/public/caller/MappingFixture.java) and the original handoff. Its observations were registered separately at `66f4ffbe372a`.

## Verification and limits

The [first manifest](../../verification/experiments/spring-05-data/observations.manifest.json) was frozen at `a24b4abf16cb`. All 10 jobs passed. The 49 finite histories include 43 requested and six extra. Of 98 side observations, 97 matched and the D10.5 landing disagreed. The [three follow-up jobs](../../verification/experiments/spring-05-data/controls.manifest.json) passed. Their ten additional document observations all matched. The two predicate sweeps are separate from the history counts.

The original review audit rechecked 44 collected outputs, 10 measurement keys, 334 provider requirements and 786 classpath positions. All ten first reviews reproduced byte for byte. Every damaged payload stopped publication and every one-sided execution substitution disagreed with the saved readback. Substituting a control reopened its dependents in all 22 checks. All 74 substitutions on matched non-control histories refuted the prediction. D10.5 kept its original prediction and both observed values. The three additional reviews also reproduced. For each bounded assessment, a changed control driver, source identity, receipt, launch order, guard or captured payload prevented full qualification. [Input audit](../../verification/experiments/spring-05-data/inputs.md)

Reopen the original rollup with the following command. It records the first ten assessments only.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/ce1df8a27fa1d27647a5790c92a54b0c0b33495eaf4937890dc6af64d68c28b2/608122c4bf832c4ec5441796914b2ceaaf94abe5dd8f614f39156e07f6cbfab3.json
```

## Stopping point

Reached for all ten comparisons and all 43 requested rows. The original rollup shows 48 established finite predictions, one refuted extra prediction and two open first-attempt proof obligations. The separate selector assessments supply two bounded landing proofs and two independently replayed parent counterexamples on their stated guards. The missing historical inputs, two maintainer decisions, other values and later releases remain open. These callers examine query and document objects in memory. No cluster, transport, script execution or performance bound was tested.
