# Java fast-follow proof results

All 50 landed comparisons have a project review. Of the 233 questions in the generated brief, the application change plan established **215**, refuted **2** and left **16** open. The original JVMs supplied 436 side observations for brief questions. The follow-up registrations contributed 3 additional questions, with 3 established. Every prepared PR passed its independent control. The 50 broader public-input obligations remain open.

Each established result covers the enumerated inputs, operation history, initial state, and observation in its registration. The two original deployments used the same compiled caller. The verifier checked its actual entry on both JVMs, repeated the observations and compared them with the separately executed public caller. The reviews retain the original source pins, JDK, ordered artifacts, controls, falsifiers, and each completed or interrupted attempt.

The 47 prepared PRs used 65 proof jobs including retries. Their case directories contain the collected outputs. The three Caffeine cases stopped in setup. [Verification job history](../../verification/batches/java-pr-fast-follow-proofs.json) · [Setup record](../../verification/setups/java-pr-fast-follow/setup-record.md)

The final audit matched 621 retained files to their collector digests. All 50 reviews reopened by URL and landed revision, all 1,280 local review links resolved, and all 84 affected test suites passed. [Validation record](../../verification/experiments/java-pr-fast-follow/validation.json)

## Results that changed the interpretation

- JUnit #6281 accounts for both refuted brief predictions. Each expected an annotated `@AfterEach` after cancellation in a `BeforeEachCallback`, before the annotated lifecycle phase was entered. The q5 follow-up observed the extension's `AfterEachCallback`. Upstream's phase rules explain both refutations as claim errors. [Contract check and corrected expectations](../../verification/projects/junit-team/junit-framework/6281/d5bb51782c9c66addfdecb22b9cd7cdd1609f57b-7d2f611ee153f8cf031ef03093c393c26520ad6d/hints.md)
- Jackson Core #1838 emitted the expected benign JSON on both pins. The parent requested pre-quoted bytes for both fields and values and also consulted raw field-name text. The original exact callback prediction and the narrower positive request claim are both retained.
- Vavr #3353 separates acquisition, iterator consumption and stream production. The first fixture counted stream production inside a probe. The replacement counts calls to the public iterator's next method itself.
- Jackson Core #1818 preserved an exact decimal readback and then lost a unit converting the same token to a long on the landed revision. The positive 2⁶³ boundary also saturated in the registered decimal-first history.
- Commons Lang #1733 qualified both signed-zero argument orders and the downstream float reciprocals. An earlier strict native check used the same revision pair and an independently compiled source slice for maximum on 84 arrays. [Numbered target 313 and its original proof](../../examples/313-commons-lang-signed-zero-max/README.md)
- HotSpot padded the class-load tag in some original runs. The earlier verifier rejected the correct JAR origin. The fix accepts padding in that tag and still requires the exact class and file. Each affected review links its first stop and its successors.

## Scope and remaining inputs

The Caffeine simulator comparisons #1982 and #1990 require the project's JDK 26 toolchain. No simulator release supplied either exact runtime. For #2028, two releases matched the parent's changed JCache source, while the proposed landed release artifacts were unavailable. The parent release alone cannot settle an exact before-and-after claim.

JUnit #6046 covers left-to-right placeholder expansion, repeated use of one request and distinct draws across independent requests. The repeated-draw, cross-request isolation claim remains open. Jackson's snapshot runtime dependencies are the bytes pinned at setup time. Logback #1077 was measured on the classpath. These qualifications apply to the deployments named in the corresponding reviews.

## Per-comparison reviews

The counts below include independently registered follow-ups. Each PR also retains its broader open obligation.

| PR | Established | Refuted | Open | Proof job attempts |
|---|---:|---:|---:|---:|
| [apache/commons-io#932](../../verification/projects/apache/commons-io/932/841736875c179084964a688753c3857003e709a1-8b35938f980905e35a0f5274d0afaf5f2d5e2bd9/review.md) | 4 | 0 | 0 | 2 |
| [google/gson#3035](../../verification/projects/google/gson/3035/c22b2dcf2a287da45d1d341dc3144cbdfa26fafc-fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab/review.md) | 5 | 0 | 0 | 1 |
| [spring-projects/spring-framework#37593](../../verification/projects/spring-projects/spring-framework/37593/4b0880ef1b639c24cee7e27663d6a62af73df031-02ae0d4790499ae81c66020f1fbaa1a5855234c4/review.md) | 5 | 0 | 0 | 1 |
| [jhy/jsoup#2596](../../verification/projects/jhy/jsoup/2596/444c5a5d9ebf958aa5e834841455bf74384b9297-cd22c55b4628e5bc4d02d46973df7cc57cd2493d/review.md) | 4 | 0 | 0 | 1 |
| [apache/commons-collections#696](../../verification/projects/apache/commons-collections/696/970c4da2ad02562d82a6047088e1828e13413ca0-95283b08ea1ec83b09b4bb8ae0c8004da5476b8d/review.md) | 5 | 0 | 0 | 1 |
| [google/gson#3130](../../verification/projects/google/gson/3130/6c06cbc679fc088fbc36117c9e45244b6b1fe9c4-c616243d1d78c0466b53be39f893094ebb7c6918/review.md) | 4 | 0 | 0 | 2 |
| [FasterXML/jackson-core#1818](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/review.md) | 7 | 0 | 0 | 1 |
| [vavr-io/vavr#3387](../../verification/projects/vavr-io/vavr/3387/8a8e055575e649bb53b7978a0ac565e3fccee20b-e57be79979c946de8bb66eace3b0d6e416ee36b8/review.md) | 5 | 0 | 0 | 1 |
| [apache/commons-collections#692](../../verification/projects/apache/commons-collections/692/e776a1cc9ac10a968c34fac26417fe95435c3ed0-eca074f6e218df3a1da6da24e302f6d50914870b/review.md) | 4 | 0 | 0 | 2 |
| [apache/commons-lang#1733](../../verification/projects/apache/commons-lang/1733/c3e09d34864d434ad671944d693d67ee07206cfc-aafee70bfdfc7617ed509b54e3971441a3a5f57d/review.md) | 4 | 0 | 0 | 3 |
| [spring-projects/spring-framework#37718](../../verification/projects/spring-projects/spring-framework/37718/ef3426f033060917e38d519c43dc47f30c036774-797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1/review.md) | 4 | 0 | 0 | 1 |
| [FasterXML/jackson-databind#6479](../../verification/projects/fasterxml/jackson-databind/6479/b2ab08ea9d8021c2bee036951bbaae2b44402f59-66ade176743438d3b8247348465aa31eb95e24f7/review.md) | 4 | 0 | 0 | 1 |
| [assertj/assertj#4280](../../verification/projects/assertj/assertj/4280/74383c3c521fca354d3f2913d9e47b6b717f7a94-c7c7e93047ce934f3daf575f53a4ecb47d02946d/review.md) | 5 | 0 | 0 | 2 |
| [apache/commons-codec#448](../../verification/projects/apache/commons-codec/448/98eead1dcb3c469210f04832cfd309be46f680be-38087c0fc5233120a60c23de5318a4fb12ba648a/review.md) | 5 | 0 | 0 | 1 |
| [jhy/jsoup#2610](../../verification/projects/jhy/jsoup/2610/922ee0113abc7c450819b07c3330b865d7961b84-da752cdcf8df5e960c8d51335263424147efdddd/review.md) | 4 | 0 | 0 | 2 |
| [FasterXML/jackson-core#1846](../../verification/projects/fasterxml/jackson-core/1846/2c6141a9916040d9013e0490d0d7859b63c11f76-7083c4c1f292bd285a083f493739ee3f4e42a006/review.md) | 4 | 0 | 0 | 1 |
| [ben-manes/caffeine#1982](../../verification/projects/ben-manes/caffeine/1982/ca8d5a554f31312008fb69e6f2448dc5787ec575-a9454a0486cbd6e4949ff42eb2801e3b759b56fc/review.md) | 0 | 0 | 5 | 0 |
| [vavr-io/vavr#3358](../../verification/projects/vavr-io/vavr/3358/5c05d6b53a805d3c52c2832c78475b22b00b8cba-b4a639f209547a80834125a67274649392fcdb32/review.md) | 4 | 0 | 0 | 1 |
| [qos-ch/logback#1072](../../verification/projects/qos-ch/logback/1072/1c6f0bd528882cfb75e760116f3c5f5f0e277ae3-564e55695d01fe9aea9c14f28997f53e79f2c610/review.md) | 7 | 0 | 0 | 1 |
| [apache/commons-lang#1749](../../verification/projects/apache/commons-lang/1749/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c-98dc24990bf93234cf63ed5c5dd43a4f07847baa/review.md) | 4 | 0 | 0 | 3 |
| [junit-team/junit-framework#6046](../../verification/projects/junit-team/junit-framework/6046/2f834cd3f44d5aad9cf1f1e2b33d40ea38542b08-17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94/review.md) | 5 | 0 | 1 | 2 |
| [qos-ch/logback#1077](../../verification/projects/qos-ch/logback/1077/c74b5f592959c2df6740b3a3cf1c951f561d02b3-a82d3fa6e3a928a81bf01e0639c45feb362a203a/review.md) | 5 | 0 | 0 | 1 |
| [junit-team/junit-framework#5852](../../verification/projects/junit-team/junit-framework/5852/4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f-9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441/review.md) | 4 | 0 | 0 | 1 |
| [FasterXML/jackson-databind#6427](../../verification/projects/fasterxml/jackson-databind/6427/7a28c809d8ba6472b08a18e65c7a2fb5c2ca13bb-d26cb644d4d9f914106462f77952e7d3e0af041c/review.md) | 4 | 0 | 0 | 1 |
| [ben-manes/caffeine#1990](../../verification/projects/ben-manes/caffeine/1990/37b9bd971a122eb36f0dcd13c80deb263df1f935-b1a39030476a7667bc1b78de687d901686d93618/review.md) | 0 | 0 | 4 | 0 |
| [assertj/assertj#4423](../../verification/projects/assertj/assertj/4423/01230a16a2812f8596974c09b4fee9a128c556c0-ef7ca9655ec8200a072cc4bc2f81a1e1944927f3/review.md) | 5 | 0 | 0 | 1 |
| [jhy/jsoup#2567](../../verification/projects/jhy/jsoup/2567/3c6e73f0fdede3679a05e41b4cb55a35b3c3ae94-25abf40684f598f93b1fdbb7ca80a99bf8107c94/review.md) | 4 | 0 | 0 | 1 |
| [apache/commons-lang#1729](../../verification/projects/apache/commons-lang/1729/ae9c787a68a7a97aead7d2d7e02e78aed56922c9-7e29cde71c6c1673c2dd1d7f88f58416582d7158/review.md) | 4 | 0 | 0 | 2 |
| [spring-projects/spring-framework#37586](../../verification/projects/spring-projects/spring-framework/37586/e52815a5cbb01bc9f3a585f1425644091f38d820-a13ae0678b35b4d676f47ce3b05c0acae8b38163/review.md) | 4 | 0 | 0 | 1 |
| [junit-team/junit-framework#6180](../../verification/projects/junit-team/junit-framework/6180/07663f0ccae40bfed632b42470c7a8456d62df30-df9857ddc678e459e9220c19779ed1ac3c76013b/review.md) | 4 | 0 | 0 | 1 |
| [FasterXML/jackson-core#1838](../../verification/projects/fasterxml/jackson-core/1838/d5111cba1d2869cd1add583da3ddee1c83617d0c-2d37cb842e1dd2d02c76b8ed2f2266874891d1fb/review.md) | 4 | 0 | 1 | 2 |
| [google/gson#3144](../../verification/projects/google/gson/3144/b8bc58254c4bc1c3ef93372c547ccc42b948dd56-6c06cbc679fc088fbc36117c9e45244b6b1fe9c4/review.md) | 4 | 0 | 0 | 2 |
| [apache/commons-collections#702](../../verification/projects/apache/commons-collections/702/4db4327796f9679b9e57f6788d1d7bb2e8459360-751a9868cb995423355ffe2d76c90109df20a7bf/review.md) | 8 | 0 | 0 | 1 |
| [vavr-io/vavr#3353](../../verification/projects/vavr-io/vavr/3353/607177756008736c272fc42bd371c0761eb3ab07-6d4ac13c448599ebfe36512a4cae7c00c6f861fe/review.md) | 5 | 0 | 0 | 2 |
| [qos-ch/logback#1051](../../verification/projects/qos-ch/logback/1051/42d75d76bebc4789edcd06869e8ad6f5b74c8da4-ddc7459d0022d4c07b2800490f6e607258d1f567/review.md) | 7 | 0 | 0 | 1 |
| [jhy/jsoup#2630](../../verification/projects/jhy/jsoup/2630/093e2f58492c531667e551e8793513a41b22443e-37aea49902972cec9a53dc2c65023729f1c3715b/review.md) | 4 | 0 | 0 | 1 |
| [FasterXML/jackson-databind#6454](../../verification/projects/fasterxml/jackson-databind/6454/e47547ce754ca3f2bb2d588e72f93ead778038e6-b63b8749041d31159c24d46018559bdcc23dc3a9/review.md) | 6 | 0 | 0 | 1 |
| [apache/commons-lang#1758](../../verification/projects/apache/commons-lang/1758/e0394dccff43d878051c7cbcbf3255b47858a439-4c83821cf01bfd13314ffb6a026b9c2e96fd2b63/review.md) | 5 | 0 | 0 | 1 |
| [ben-manes/caffeine#2028](../../verification/projects/ben-manes/caffeine/2028/6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5-b9e876532a618690936c933f593911d0e3a9ce63/review.md) | 0 | 0 | 5 | 0 |
| [spring-projects/spring-framework#37776](../../verification/projects/spring-projects/spring-framework/37776/fe4f1859749febef72762b4b86e1ffff5d2d989c-ee247528d86f68ec5bbd1c3321275e212e82731d/review.md) | 4 | 0 | 0 | 1 |
| [FasterXML/jackson-core#1839](../../verification/projects/fasterxml/jackson-core/1839/3665a997cb889329f6c263013b24344ce4f8f902-2c6141a9916040d9013e0490d0d7859b63c11f76/review.md) | 4 | 0 | 0 | 1 |
| [junit-team/junit-framework#6111](../../verification/projects/junit-team/junit-framework/6111/6c686ef812a7830217bbd8b75e9213aa78880352-eb84c3c12895b8346f6a9f2faa0f703720e199d7/review.md) | 5 | 0 | 0 | 1 |
| [vavr-io/vavr#3355](../../verification/projects/vavr-io/vavr/3355/d8c77137bf2aea80fe918ef2861584725e84bf5d-37a9398bec81f288ae789b65d974a851d25c3704/review.md) | 4 | 0 | 0 | 1 |
| [apache/commons-collections#704](../../verification/projects/apache/commons-collections/704/b219ccbe7b95250abd3ba3143edf340b7fad1943-6171ecbb1dc89f3e2d3bae659b6364995fbc6027/review.md) | 4 | 0 | 0 | 2 |
| [google/gson#3112](../../verification/projects/google/gson/3112/115bcc7e1136f50eb89c9f7ae579e340fd27d117-698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f/review.md) | 5 | 0 | 0 | 1 |
| [qos-ch/logback#1052](../../verification/projects/qos-ch/logback/1052/f4491a53f05db4298d4e53751597837933305daa-92a42fede1379244af6a6cf4a5c5a2924dba0537/review.md) | 5 | 0 | 0 | 2 |
| [spring-projects/spring-framework#37585](../../verification/projects/spring-projects/spring-framework/37585/393e5c4b14baa4f56692299178d1fc9b6a7088fc-62c0f6f59e6be8cd4f20046cceceb5b31f56f63c/review.md) | 5 | 0 | 0 | 1 |
| [jhy/jsoup#2616](../../verification/projects/jhy/jsoup/2616/1eb02ea3948ea7bc2aaac4019f615736f266828f-fcdb20f8f059b86a3ce1fc39bd93c8eed5e8893e/review.md) | 5 | 0 | 0 | 2 |
| [junit-team/junit-framework#6281](../../verification/projects/junit-team/junit-framework/6281/d5bb51782c9c66addfdecb22b9cd7cdd1609f57b-7d2f611ee153f8cf031ef03093c393c26520ad6d/review.md) | 3 | 2 | 0 | 2 |
| [apache/commons-lang#1718](../../verification/projects/apache/commons-lang/1718/034fea0a8d8b87cd3bacdf52334186d3ec74aa97-3e50a7f9cf103357d781483d41ec9c9386e69e9d/review.md) | 4 | 0 | 0 | 1 |
