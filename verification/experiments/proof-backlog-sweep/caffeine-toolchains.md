# Caffeine module settings and executed classes

All six builds were offered Temurin 11.0.33+10, 25.0.5+8-LTS and 26.0.2.1+1. The [input lock](../../setups/proof-backlog-sweep/input-lock.json) pins the three trees. The [build records](../../../llm-dlc/loops/13-proof-backlog-sweep.md#setup-record) identify the wrappers and the publisher-checked Error Prone inputs. The setup steps used 26 for Gradle. Build logic selects 25 and the Java compiler selects 26 on these Temurin pins. All three subsequent public callers ran on 26.0.2.1+1.

| Pair | Gradle | Module | Release | Test launcher setting | Upstream tests executed, parent / fix | Base classes, parent / fix | Class major |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| #1982 | 9.6.0 | simulator | 26 | 26 | 0 / 2 | 394 / 394 | 70 |
| #1990 | 9.6.1 | simulator | 26 | 26 | 0 / 1 | 394 / 395 | 70 |
| #2028 | 9.8.2 | jcache | 11 | 11 | 37 / 38 | 55 / 55 | 55 |

The [pin-by-pin record](caffeine-toolchains.json) identifies the source blobs, setup and caller jobs, observations' JDK release digest and both JARs per side. In the Gradle plugins, `ProjectExtensions.kt` defaults to 11 and selects at least 26 for the compiler. The simulator overrides the module language version with the runtime version. The Java library plugin derives `options.release` from that language version. The testing plugin takes the maximum of the test version and the module language version. JCache keeps 11. These are launcher settings inferred from the pinned builds. The receipts do not separately fingerprint the test worker processes. Neither simulator parent ran its own named tests.

For each ordered caller path, the first two JARs matched the recorded SHA-256. Reading the major version in every class outside `META-INF/` confirmed the releases above. The sibling caffeine JAR remained at 55 on all six pins. The separate transplant steps ran 2, 1 and 38 tests against the respective parents, with 2, 1 and 1 failures. They are excluded from the suite counts. The [eight report streams](confirmed.json) match their individual predictions byte for byte. For example, the first table has the same header and row, with one extra line feed on the fix.
