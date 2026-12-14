# Spring Web · HTTP conversion, request state and MVC dispatch

**Four comparisons complete.** All 32 observations on W01, W06, W08 and W10 matched their registered predictions. Ten histories changed and six held steady, including all four independent controls. The evidence consists of finite JVM observations on the recorded deployments.

The most revealing result came after a successful request. In W06, the second controller returned `OK` on both revisions. The parent restored the failed request’s attributes to the caller, while the landing restored the caller’s own sentinel.

Each comparison links its registered domain, falsifiers and independent control in the plan, the consumer Java source, and the separately recorded JVM outcomes. Row 3 is the unchanged control in every comparison.

## W01 · Select a form writer for an Object declaration

`b87492c8cc05` → `3e21b82fabde` · [#37857 review](../../verification/projects/spring-projects/spring-framework/37857/b87492c8cc057ea3028d1a1db4a33a52e8805422-3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37857/b87492c8cc057ea3028d1a1db4a33a52e8805422-3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37857/b87492c8cc057ea3028d1a1db4a33a52e8805422-3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37857/b87492c8cc057ea3028d1a1db4a33a52e8805422-3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea/runs/20261214-155830-spring-02-web-observ-w01-871093e2/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37857/b87492c8cc057ea3028d1a1db4a33a52e8805422-3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea/runs/20261214-155830-spring-02-web-observ-w01-871093e2/runtime.json)

The pair in each cell lists the URL-encoded form decision first and multipart second. Both writers received explicit media types and the actual body class.

| Row | Declaration and value | Parent | Landing |
|---|---|---|---|
| W01.1 | Object, multivalue map | `false, false` | `true, true` |
| W01.2 | No declared type, same value shape | `false, false` | `true, true` |
| W01.3 · Control | Concrete multivalue map | `true, true` | `true, true` |
| W01.4 | Object, plain ordered map | `false, false`, no write | `true, false`, body `field=value` |

The last row writes through the selected converter and decodes its output bytes as UTF-8. Automatic negotiation and multipart emission remain open.

**Fixture.** EW-2 uses a fresh output message. [Example 487](../../examples/487-spring-multipart-file-cursors/README.md) (`a38ebf4b7cff` → `18860f5732ac`) and [Example 490](../../examples/490-spring-multipart-empty-fields/README.md) (`2028c54d01de` → `4c8c6409a27a`) at `500f11347a3e` served only as references for the read path. No earlier verdict transferred.

## W06 · Restore the caller’s request context after MockMvc failure

`7b5ed7cd1b0e` → `6d0d9592db55` · [#37791 review](../../verification/projects/spring-projects/spring-framework/37791/7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef-6d0d9592db5525f4ada02560eaed6d2eeb8eb171/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37791/7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef-6d0d9592db5525f4ada02560eaed6d2eeb8eb171/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37791/7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef-6d0d9592db5525f4ada02560eaed6d2eeb8eb171/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37791/7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef-6d0d9592db5525f4ada02560eaed6d2eeb8eb171/runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37791/7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef-6d0d9592db5525f4ada02560eaed6d2eeb8eb171/runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/runtime.json)

Each action ran once on the caller’s thread and saw its own request by identity. Both revisions propagated the exact precreated `IllegalStateException` with a null cause. The table shows the binding seen by the caller after each exit.

| Row | Initial state and actions | Parent | Landing |
|---|---|---|---|
| W06.1 | Sentinel, throw | Failed request | Original sentinel |
| W06.2 | Absent, throw | Failed request | Absent |
| W06.3 · Control | Sentinel, succeed | 200 `OK`, original sentinel | 200 `OK`, original sentinel |
| W06.4 | Sentinel, throw then succeed | Failed request after both | Original sentinel after both |

In W06.4 the second standalone instance was ready before binding the sentinel. Its action saw a distinct second request and returned 200 `OK` on both pins. That success concealed what the parent restored. The caller inspected the holder before clearing it in `finally`.

**Fixture.** New controller, actions and sentinels. No previous fixture or verdict. This covers synchronous result actions on one thread. It leaves worker-thread propagation open.

## W08 · Clear a reactive JDK request deadline with zero

`11d2c457e7bc` → `439741622052` · [#37412 review](../../verification/projects/spring-projects/spring-framework/37412/11d2c457e7bc32cc3670dbedc6a47503757fdd6f-4397416220525eb7e4dea6e2c4c97f2185bd64f9/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37412/11d2c457e7bc32cc3670dbedc6a47503757fdd6f-4397416220525eb7e4dea6e2c4c97f2185bd64f9/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37412/11d2c457e7bc32cc3670dbedc6a47503757fdd6f-4397416220525eb7e4dea6e2c4c97f2185bd64f9/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37412/11d2c457e7bc32cc3670dbedc6a47503757fdd6f-4397416220525eb7e4dea6e2c4c97f2185bd64f9/runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37412/11d2c457e7bc32cc3670dbedc6a47503757fdd6f-4397416220525eb7e4dea6e2c4c97f2185bd64f9/runs/20261214-155830-spring-02-web-observ-w08-97deadea/runtime.json)

A successful request invoked its callback exactly once. Each failure was a synchronous `IllegalArgumentException` with no cause and zero callbacks. An empty deadline is `Optional.empty()` on the native JDK request.

| Row | Configuration | Parent | Landing |
|---|---|---|---|
| W08.1 | Zero | Exception | Empty deadline |
| W08.2 | 1 ms | 1 ms | 1 ms |
| W08.3 · Control | Default | Empty deadline | Empty deadline |
| W08.4 | 3 s, then zero | 3 s, then exception | 3 s, then empty deadline |

After the second call, the first native request still reported three seconds on both sides. The returned publishers remained unsubscribed. No network send or elapsed-time claim follows.

**Fixture.** The [#37234 reassessment](../../verification/projects/spring-projects/spring-framework/37234/2d478f7d9b7afa47e625a19a4f27a3b63b6f434f-85c8bb674cd7dbef46f172da8b7fc048f45f53be/assessments/first-evidence-v1/review.md) at `500f11347a3e` compares `2d478f7d9b7a` and `85c8bb674cd7`. The original review path holds an intake stub. Only the contrast between zero and a positive setting carries over. This caller uses the reactive connector and reads the native timeout.

## W10 · Read structured date headers in milliseconds and as instants

`815911b39cab` → `130b0ec50cd7` · [#37224 review](../../verification/projects/spring-projects/spring-framework/37224/815911b39cab66c1e353bd871bf8f416b2b1a71b-130b0ec50cd7cc0f89aa035d21086a8b66fa3e13/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37224/815911b39cab66c1e353bd871bf8f416b2b1a71b-130b0ec50cd7cc0f89aa035d21086a8b66fa3e13/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37224/815911b39cab66c1e353bd871bf8f416b2b1a71b-130b0ec50cd7cc0f89aa035d21086a8b66fa3e13/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37224/815911b39cab66c1e353bd871bf8f416b2b1a71b-130b0ec50cd7cc0f89aa035d21086a8b66fa3e13/runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37224/815911b39cab66c1e353bd871bf8f416b2b1a71b-130b0ec50cd7cc0f89aa035d21086a8b66fa3e13/runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/runtime.json)

The caller caught each getter’s failure separately, then checked that the fields retained their order. Every exception below was an `IllegalArgumentException` with a null cause from each getter. The successful results matched an independent `Instant.ofEpochSecond` reference.

| Row | Deprecation values, first to last | Parent | Landing |
|---|---|---|---|
| W10.1 | `@1`, `@-1` | Both threw | 1000 ms, `1970-01-01T00:00:01Z` |
| W10.2 | `@-1`, `@1` | Both threw | −1000 ms, `1969-12-31T23:59:59Z` |
| W10.3 · Control | `Thu, 1 Jan 1970 00:00:01 GMT` | 1000 ms, `1970-01-01T00:00:01Z` | 1000 ms, `1970-01-01T00:00:01Z` |
| W10.4 | `@`, `@1` | Both threw | Both threw |

**Fixture.** Fresh headers with independent additions. No previous fixture or verdict. These signed one-second values leave range limits, overflow and other structured date syntax open.

## Inputs and bounds

[Brief](spring-02-web.md) · [Comparison index](../../verification/project-submissions/704e803eac26ff5a1994155a6a1a41b974a67f972a990621d14fc4dcd5aa9467/bda0f12eeb8fa9465a4f041786dcb3a0c52071b4cbf535893ce415eff34150cb.json) · [Input lock](../../verification/setups/spring-02-web/input-lock.json) · [Setup record](../../verification/setups/spring-02-web/setup-record.md) · [Observation attempts](../../verification/batches/spring-02-web-observations.json)

All ten source classifications reproduced the brief’s decision digests from the locked Git trees. The ranges include three first-parent commits for W01, two each for W05 and W09 and one each elsewhere. W02’s landing is W03’s parent. The mirror lacked submitted-head refs for W01 through W04. The parent and landing in each comparison determine the measurement.

The [Spring Framework profile](../../jobs/profiles/spring-projects/spring-framework.json) at `500f11347a3e` supplied the Gradle and JDK choices throughout. The builds used Gradle 9.9.3 for W01–W06, 9.9.2 for W07, 9.8.0 for W08 and 9.7.1 for W09 and W10. They had the actual JDKs 17, 21 and 25 available. The input lock pins 19 distinct commits by Git object ID. Thirteen were unsigned and six used a key outside the setup keyring. The resolved Reactor and Micrometer snapshots are the bytes served during setup. The receipts do not establish which snapshots an upstream CI run used on the day of the merge.

The observation worker compiles the consumer once per comparison against the landed modules and runs the same classes in a fresh Eclipse Temurin 25.0.5+8-LTS JVM for each history and each revision. Each runtime record lists the ordered JARs and digests, provider positions and JDK release digest. The observation record binds the Java sources, compiled callers, launcher and both outcomes. All inputs are in memory. No servlet container or live HTTP endpoint is required.

## Where setup first stopped

The first ten setup jobs passed their test promises. For six cases, constructing the caller’s classpath from the receipt first failed at `jobs/classpath.py write RECEIPT --module spring-test`. The original setup had requested that runtime, but its build kept only changed modules and their dependencies. The mock classes were missing. The [supplemental tasks](../../verification/setups/spring-02-web/tasks.manifest.json) explicitly select the original production modules and Spring Test together on both revisions. Each review retains the first receipt and the replacement.

W01, W08 and W10 use the original Web scope with 107 entries per side. W06 uses the original Spring Test scope with 117 entries, including MVC as a sibling. W06’s parent has no copy of the newly added upstream tests. Setup built its JARs and the independent caller exercises both revisions.

| Pair | First receipt without Spring Test | Follow-up receipt | Entries per side |
|---|---|---|---:|
| W02 | [Landed tests](../../verification/readiness/receipts/8638b10b059eb982b00a55e3251563f15f56512789f44a1c2b54511555559cd8.json) | Awaiting receipt | — |
| W03 | [Landed tests](../../verification/readiness/receipts/024fe6899ea6c1f56cedd545986f45ce6617d03e91684bce1955e06a39d1dd98.json) | Awaiting receipt | — |
| W04 | [Landed tests](../../verification/readiness/receipts/2d9ee6bb75732ddd5c392cb359f0af82a621ee49eeb5195d91669229570ceb13.json) | Awaiting receipt | — |
| W05 | [Landed tests](../../verification/readiness/receipts/c968b51144b8c99251d950ada61a9878cc9094cdeee0c781e4e2cabcfd1be166.json) | Awaiting receipt | — |
| W07 | [Landed tests](../../verification/readiness/receipts/29de7a257a5c4ad853ad7fd82cedae759e29d8d42f4318c8e7e45f4e211a3046.json) | Awaiting receipt | — |
| W09 | [Landed tests](../../verification/readiness/receipts/71b74e8a06b1879642b452ab8300f6d71ff5465cfd14d28b2edda8d28c6c67bc.json) | Awaiting receipt | — |

## Stopping point

Four of ten comparisons and 16 of 40 registered histories have paired observations. The other six comparisons need the matching Spring Test classes described above. Their public callers have no verdict yet. No symbolic proof, performance guarantee or later Spring revision is included.
