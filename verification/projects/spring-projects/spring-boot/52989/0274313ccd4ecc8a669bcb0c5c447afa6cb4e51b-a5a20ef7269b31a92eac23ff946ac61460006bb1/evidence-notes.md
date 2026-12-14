# Where the properties fixture ran

The [frozen classifier](routing.json) leaves `subject-54c12695335f` open because it could not read the changed fixture as UTF-8. The public loader questions target the separate shipped class. This check follows the fixture through the upstream tests.

Both trees place `test-properties.properties` under `core/spring-boot/src/test/resources/org/springframework/boot/env/`. The complete Git blobs were read as bytes. Each contains ten bytes above 127 and uses LF with no CR.

| Revision | Git blob | Bytes | LF | SHA-256 |
|---|---|---:|---:|---|
| [Parent](https://github.com/spring-projects/spring-boot/blob/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/core/spring-boot/src/test/resources/org/springframework/boot/env/test-properties.properties) | `96046334270bf183880747932c297fbf11cb9c94` | 944 | 50 | `24e6c4041191397a9ee1d40c04a3f03ba9c9fb03ff1f3c6ca04e69fcecc4d5b3` |
| [Landing](https://github.com/spring-projects/spring-boot/blob/a5a20ef7269b31a92eac23ff946ac61460006bb1/core/spring-boot/src/test/resources/org/springframework/boot/env/test-properties.properties) | `02cbe6b0ce92299261e3c8b2ebbf817babc9ec2c` | 1,017 | 54 | `eb80c3ccb358f2f417e1405eb3e367bd9e8022bc0c63ded1e5760cd9952b3118` |

[OriginTrackedPropertiesLoaderTests](https://github.com/spring-projects/spring-boot/blob/a5a20ef7269b31a92eac23ff946ac61460006bb1/core/spring-boot/src/test/java/org/springframework/boot/env/OriginTrackedPropertiesLoaderTests.java#L41-L55) has the same blob `cb24fc753e75de15667905ca224a525bb0573a2e` on both revisions. It opens the file relative to the test class and compares the loader with Java properties. The [parent](../../../../../results/2026/12/14/20261214-185432-spring-03-boot-b03-landed-tests-12c7a201/logs/2-parent.log) and [landing](../../../../../results/2026/12/14/20261214-185432-spring-03-boot-b03-landed-tests-12c7a201/logs/1-fix.log) each processed the test resources and passed 45 tests. In the [separate transplant](../../../../../results/2026/12/14/20261214-185432-spring-03-boot-b03-landed-tests-12c7a201/logs/3-transplant.log), placing just the landed fixture on the parent caused one failure, `compareToJavaProperties()`. The [collector](../../../../../results/2026/12/14/20261214-185432-spring-03-boot-b03-landed-tests-12c7a201/result.json) records all three steps.

Neither 926-member production JAR in the [setup inventories](handoff.json) contains this fixture. This identifies its test consumer and separates it from the public caller’s in-memory ISO-8859-1 resource. The build retained no digest of the intermediate test output directory. The two file digests above identify the source bytes.
