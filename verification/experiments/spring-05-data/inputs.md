# Inputs to the Spring Data Elasticsearch caller comparisons

These are the inputs behind the [ten reviews](../../../llm-dlc/loops/spring-05-data-results.md). All histories use the full root module at the listed Git object IDs. Each pair shares an ordered dependency list. Setup resolves the same snapshot *version* on each side. Historical CI could have used different bytes.

[Input lock](../../setups/spring-05-data/input-lock.json) · [Setup record](../../setups/spring-05-data/setup-record.md) · [Judgments](../../../llm-dlc/loops/spring-05-data-setup.md) · [Job specifications](observations.manifest.json)

## Source and runtime identities

The source mirror confirmed all 20 trees and ten sole-parent relationships. Eighteen Git signatures verified. The D02 and D04 parents have unverified signatures because the setup keyring lacks those signing keys. They are pinned by Git object ID. No submitted PR head or later project revision enters either side.

The compiler and observation JVM are Eclipse Adoptium Temurin 21.0.13+9-LTS. The input lock records JDK tree `254e8d049c5183ee5e7c2c32a550e3d5dd65000f3a977bad7bababeedc8b7867`. The runtime pins release file `f83f6dcc966043c93cd498ac8e7ee7c310852074970d62c702e4ad2710002898`. Each public history starts its own JVM, with UTC, UTF-8 and a fresh working directory. The ordinary caller is compiled once against the landing. The two additional native checks independently compile their callers against the parent and share those classes across their two sides.

The order link gives both launch lists, with position zero occupied by the project JAR. The inventory link includes the hashes of classes and resources. The resolution link identifies the offline operation and verified metadata. Each source link opens the comparison and both exact revisions.

| Case | Parent | Landing | Maven | Client | Order per side | Offline receipt |
|---|---|---|---|---|---:|---|
| [D01](../../projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/comparison.json) | `7a8a9a15f12a` | `205d74b6dbdf` | 3.9.6 | 8.12.2 | [37 entries](../../projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/handoff.json) | [`2129c0796118`](../../readiness/receipts/2129c07961180caaff7a017ff7d7458bbc5fa44f39470a028c2b3b8f7b61eddf.json) |
| [D02](../../projects/spring-projects/spring-data-elasticsearch/3002/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85-7f5bfffc348786a80444e9e16247a9dc657693f0/comparison.json) | `61176940cbb3` | `7f5bfffc3487` | 3.9.9 | 8.15.3 | [37 entries](../../projects/spring-projects/spring-data-elasticsearch/3002/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85-7f5bfffc348786a80444e9e16247a9dc657693f0/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/3002/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85-7f5bfffc348786a80444e9e16247a9dc657693f0/handoff.json) | [`3ec7efccd615`](../../readiness/receipts/3ec7efccd615b1608cd02bbf23fa0eb5e11784d58a0ffff19879a420fc3456a6.json) |
| [D03](../../projects/spring-projects/spring-data-elasticsearch/3088/95059b328228c6887f934aa4f1b2bf1e9b50fdb8-0e5af905818ca852c377c0aa576e56516b713dac/comparison.json) | `95059b328228` | `0e5af905818c` | 3.9.9 | 8.17.4 | [37 entries](../../projects/spring-projects/spring-data-elasticsearch/3088/95059b328228c6887f934aa4f1b2bf1e9b50fdb8-0e5af905818ca852c377c0aa576e56516b713dac/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/3088/95059b328228c6887f934aa4f1b2bf1e9b50fdb8-0e5af905818ca852c377c0aa576e56516b713dac/handoff.json) | [`002f936aa5fe`](../../readiness/receipts/002f936aa5fea1a11e4ab230d02b8039ee21fa05b959c34974857ff8f5e6c7a0.json) |
| [D04](../../projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/comparison.json) | `9aa65560cc9e` | `c0dd082f4e28` | 3.9.11 | 9.1.4 | [44 entries](../../projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/handoff.json) | [`34e04c0cfb5f`](../../readiness/receipts/34e04c0cfb5f24f1f09685cb544fef61d52fd85d1cd55fa5fec744ae37a084da.json) |
| [D05](../../projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/comparison.json) | `35e7b45f1a98` | `42383624eadc` | 3.9.9 | 8.17.2 | [37 entries](../../projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/handoff.json) | [`e4a9536c96d9`](../../readiness/receipts/e4a9536c96d9875f0103d1e4a72e30a151b29998876983893fac028629a2b742.json) |
| [D06](../../projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/comparison.json) | `2366f67bba24` | `1ae6301c2f7a` | 3.9.9 | 8.17.2 | [37 entries](../../projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/handoff.json) | [`b757d6487270`](../../readiness/receipts/b757d6487270bef3057047d5a43123b5c6e0fa725ef2b0acd92f33c70aa72c68.json) |
| [D07](../../projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/comparison.json) | `e31b66768bcd` | `69746441e134` | 3.9.11 | 9.2.1 | [44 entries](../../projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/3206/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f-69746441e1341434d0a795b568ff205c25f652f1/handoff.json) | [`c256ac187dfe`](../../readiness/receipts/c256ac187dfed9625cbc1c59b1f7c48ff936efb9f4b3ea57780d2aa026d93f35.json) |
| [D08](../../projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/comparison.json) | `cc7bd2b729ef` | `cd1bd5246635` | 3.9.16 | 9.5.2 | [46 entries](../../projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/handoff.json) | [`066e27bc0141`](../../readiness/receipts/066e27bc0141376f1428924ecba1fe86231e059824b827b90496a89018913aeb.json) |
| [D09](../../projects/spring-projects/spring-data-elasticsearch/2975/81eb1679815648a5f69016c4c831bb090b976bfb-555b5702467a904ecd40bac486d3ba4bdb71a744/comparison.json) | `81eb16798156` | `555b5702467a` | 3.9.8 | 8.15.0 | [37 entries](../../projects/spring-projects/spring-data-elasticsearch/2975/81eb1679815648a5f69016c4c831bb090b976bfb-555b5702467a904ecd40bac486d3ba4bdb71a744/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/2975/81eb1679815648a5f69016c4c831bb090b976bfb-555b5702467a904ecd40bac486d3ba4bdb71a744/handoff.json) | [`5655c28e9cdd`](../../readiness/receipts/5655c28e9cddb6cc2c3f2610fa7f288cc4da66d855ddd9274b80dada64e98443.json) |
| [D10](../../projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/comparison.json) | `5f297f1dc3da` | `944e7e81ddf0` | 3.9.9 | 8.16.1 | [37 entries](../../projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/original-deployment.json) · [inventory](../../projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/handoff.json) | [`4bde3ec916a0`](../../readiness/receipts/4bde3ec916a071d02a66e677bfff5281d4d1b14c7c011d6df0cdd9a48cd312b2.json) |

## Exact Spring Data dependencies

The eight downloaded pairs use timestamped builds still available at setup, between one and six months after the corresponding change. The POM and JAR below were checked against the prepared bundle. D04 and D08 used reconstructed trees, verified by their offline receipts. Each SHA-256 identifies the file bytes.

| Cases | File | SHA-256 |
|---|---|---|
| D01 | `spring-data-parent-3.3.0-20240516.230943-227.pom` | `23430ce2fe009942e0f8bfee480395ea7aa3c4cd661c4f9e641897a511f70bbc` |
| D01 | `spring-data-commons-3.3.0-20240516.231221-283.jar` | `299e1f84211b0262dbf41baab329c19608ddd5ad672a1a97b8476fccf43b3f7c` |
| D02, D09 | `spring-data-parent-3.4.0-20241115.073116-229.pom` | `dff2ddb511096e9e26e57cf686120fc02c489faca50f4dafe93289e832850ffa` |
| D02, D09 | `spring-data-commons-3.4.0-20241115.090322-277.jar` | `158ae338506ce1f135a86ba8b01f6ac1f7156dbdfb89ee35077e5cfd5b1d36db` |
| D03, D05, D06, D10 | `spring-data-parent-3.5.0-20250515.231458-225.pom` | `cc72daf7f26444bff9c7132443c1da483c5527fee2bae74bc3fb56b13dbdbf2e` |
| D03, D05, D06, D10 | `spring-data-commons-3.5.0-20250516.105206-276.jar` | `5f7760693fb1927f6e350c38de47fc9d729b3bcd62fe23b7a29963d2f802cf51` |
| D04 | `spring-data-parent-4.0.0-SNAPSHOT.pom` | `b24fa6064f2e5579c78b6ca0ca2f4fb643a410c9fef33837266f5d8522984c6b` |
| D04 | `spring-data-commons-4.0.0-SNAPSHOT.jar` | `f5bcaf3f857897937ec90fb1b532d2d432c79928e3df95173a147fb6d506be18` |
| D07 | `spring-data-parent-4.1.0-20260609.084929-172.pom` | `d2dd1c88fa77fddd82f0e1a7805f650c2ddc33bf343ac00a7fbfe053e1d64641` |
| D07 | `spring-data-commons-4.1.0-20260609.081930-180.jar` | `32c027b69f0ec7f64b2fe54b871053bbf3810d6e7c17d147185f1cfabb820803` |
| D08 | `spring-data-parent-4.2.0-SNAPSHOT.pom` | `ce8494441d6268f99151c46b61858132c7b91657b3f88d173e5399f1a657ba2a` |
| D08 | `spring-data-commons-4.2.0-SNAPSHOT.jar` | `dfb307884e6a5369a7b4a67b9aacd5e9a6155a8ed8e4adaa621e9b5470a37db0` |

### Where the original snapshot requests stopped

**D04.** Both revisions lost required types on the served 4.0.0-SNAPSHOT dependencies. Compilation failed before any tests ran. [First consumer failure](../../results/2026/12/15/20261215-010323-resolve-18f5cac7bc84-d04-build-the-jars/outputs/verification/readiness/receipts/18f5cac7bc84f602b8add297692d9c7923a51e3572177a00d982544c18cca68c.json)

The [rebuild](../../readiness/receipts/a684ccd249c30db8b97943b8ccf968988bf6111acc3911cdf516836fd36e65d3.json) used spring-data-build `e357e6ada5b86ccb296bdb3346fe08aacdbbfb98` and spring-data-commons `44f0f3188be21649834ee2a8d362bfbf48c909ba`. The six-file tree digest was `fe0d8f3d6ef73b00ba83411b3bff8140c39e67ccf9446864d7635a8bef534b71`. The same tree served both project revisions.

**D08.** The later 4.2.0-SNAPSHOT parent selected Surefire 3.6.1. The pinned Develocity extension failed at SurefireMojo.generateTestClasspath and the selected tests could not start. [First consumer failure](../../results/2026/12/15/20261215-010323-resolve-09163a30e1f1-d08-build-the-jars/outputs/verification/readiness/receipts/09163a30e1f1a9e6e9c0a20f40926becb8f7920154238f4025f0ea7ffdc489ed.json)

The [rebuild](../../readiness/receipts/891245a704ec43654ee572243c5f00568e3db8fb064569bab37e4a45a9afb34f.json) used spring-data-build `bea433eede5cb4d98cf3677b91ec49260503d25e` and spring-data-commons `bd0ccbb5125463b50116f52ffef51b7b3951a5a5`. The six-file tree digest was `67d817abb14d959f79ab325e8e110a9517f3b0de3ab4fe77c27a2a24e706ec79`. The same tree served both project revisions.

The original published snapshot obligation remains open. Reproducing those environments would require the corresponding historical POM, Commons JAR and supporting artifacts with verifiable identities. The reconstruction shows the caller result under the recorded inputs only.

## What the upstream tests cover

The parent and landing columns count tests run on their own code. The separate transplant puts landed tests on parent code. No test failed or was skipped on its own revision. A transplant failure is useful evidence of a difference, and contributes nothing to the independent caller count.

| Case | Parent | Landing | Transplant on parent | Shared archive members | Changed or added classes | Shared resources |
|---|---:|---:|---|---:|---:|---:|
| D01 | 10 | 10 | 10 passed | 596 | 1 | 63 |
| D02 | Build only | Build only | No tests | 653 | 1 | 67 |
| D03 | 10 | 11 | 1 of 11 failed | 660 | 6 | 67 |
| D04 | 11 | 12 | 1 of 12 failed | 672 | 6 | 69 |
| D05 | 84 | 84 | 84 passed | 659 | 8 | 67 |
| D06 | 84 | 84 | 84 passed | 659 | 3 | 67 |
| D07 | Build only | 4 | 1 of 4 failed | 672 | 1 | 69 |
| D08 | 132 | 132 | 1 of 132 failed | 692 | 1 | 70 |
| D09 | 45 | 45 | 1 of 45 failed | 653 | 1 | 67 |
| D10 | 83 | 84 | 1 of 84 failed | 653 | 8 | 67 |

D01 and D05–D06 used neighboring tests. The sort changes touched integration tests that need a cluster. D02 had no applicable unit test. D07’s parent had no copy of the new test class. D04’s transplanted timing test concerns long chains, while the registered counter measures calls without a time threshold.

The 6,569 matched member names include 673 resources with identical bytes. The 36 class differences include one addition, D06’s `MappingElasticsearchConverter$PropertyNamesUpdate`. No resource changed. These counts describe archive contents and say nothing about branch coverage.

## Reopen a launch order

With the setup storage available, replace the receipt prefix below with any prefix from the first table.

```sh
python3 jobs/classpath.py write 2129c0796118 --module .
```

The resolver uses a compact reference in the checkout. The original D01 read stopped at “records no inventory of the fix” because the reader never opened the referenced metadata. The repaired classpath reader verifies that metadata, and the project handoff gives the isolated job the relevant inventory. The publisher checks it again against the verified original. The recorded setup JAR and a rebuilt JAR can have different archive bytes. A binding by entries requires identical member names and contents. The executed runtime files in the reviews identify the JARs that actually ran.
