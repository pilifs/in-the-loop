# Spring Web · HTTP conversion, request state and MVC dispatch

**All 40 registered histories matched on both original revisions.** The ten PR comparisons produced 80 finite JVM observations. Twenty-one histories changed as predicted. Nineteen stayed the same, including all ten independent controls. There were no unexpected differences.

Two changes would have been easy to miss by checking only the HTTP response.

- [W05](#w05--recover-a-fallback-view-after-a-publisher-fails) returned status 400 on both revisions. Only the landing dispatched and returned the fallback view with its reason.
- [W06](#w06--restore-the-callers-request-context-after-mockmvc-failure) returned 200 and `OK` on a second request on both revisions. The parent restored the failed request’s attributes afterwards. The landing restored the original caller’s binding.

The two servlet observation optimizations preserved the measured values, including the order of repeated headers and the earlier tag collection after mutation. Allocation counts and timing remain open.

Each case links its registered predictions, falsifiers, public caller, observations and deployment. Row 3 is the unchanged control. The review records each revision separately.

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

## W02 · Read absent and repeated trace headers without losing a value

`9dd7a2b0575f` → `0a9d70caec4a` · [#37850 review](../../verification/projects/spring-projects/spring-framework/37850/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6-0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37850/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6-0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37850/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6-0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37850/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6-0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37850/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6-0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/runtime.json) · [EW-1](../../verification/projects/spring-projects/spring-framework/37850/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6-0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/public/caller/ServletFixture.java)

Each cell gives the complete header sequence and scalar. On every read, the two getter results matched a fresh servlet enumeration and a direct first-value lookup.

| Row | Header history | Parent | Landing |
|---|---|---|---|
| W02.1 | Absent | `[]`, null | `[]`, null |
| W02.2 | One empty value | `[""]`, `""` | `[""]`, `""` |
| W02.3 · Control | A then B, reverse on a fresh request | `[A,B]`, A then `[B,A]`, B | `[A,B]`, A then `[B,A]`, B |
| W02.4 | Absent, then append B, A, B | `[]`, null then `[B,A,B]`, B | `[]`, null then `[B,A,B]`, B |

The retained first iterable in W02.4 was still empty after mutation. Both fresh lookups included the duplicate.

**Fixture.** The [W03 factory](../../verification/projects/spring-projects/spring-framework/37849/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120-d3a75df5a800d1235addca1cc2c96a5a140e48f2/public/caller/ServletFixture.java) at `d632217ce6ac` supplies EW-1. Both copies are byte-identical. All 196 launch entries at the W02 landing matched their W03 parent counterparts by position and digest. Each caller made fresh observations. The evidence concerns values on the mock carrier and leaves memory allocation and concrete collection types open.

## W03 · Preserve servlet metric labels when reusing key values

`0a9d70caec4a` → `d3a75df5a800` · [#37849 review](../../verification/projects/spring-projects/spring-framework/37849/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120-d3a75df5a800d1235addca1cc2c96a5a140e48f2/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37849/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120-d3a75df5a800d1235addca1cc2c96a5a140e48f2/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37849/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120-d3a75df5a800d1235addca1cc2c96a5a140e48f2/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37849/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120-d3a75df5a800d1235addca1cc2c96a5a140e48f2/runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37849/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120-d3a75df5a800d1235addca1cc2c96a5a140e48f2/runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/runtime.json) · [EW-1](../../verification/projects/spring-projects/spring-framework/37849/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120-d3a75df5a800d1235addca1cc2c96a5a140e48f2/public/caller/ServletFixture.java)

Both deployments yielded exactly `exception, method, outcome, status, uri` in that order. The outside values were always `none` and `/orders/{id}`. The cells give the three intervening values.

| Row | Input | Parent | Landing |
|---|---|---|---|
| W03.1 | GET 503 | `GET, SERVER_ERROR, 503` | `GET, SERVER_ERROR, 503` |
| W03.2 | GET 599 | `GET, UNKNOWN, 599` | `GET, UNKNOWN, 599` |
| W03.3 · Control | GET 200 | `GET, SUCCESS, 200` | `GET, SUCCESS, 200` |
| W03.4 | Change GET 503 to SPRING 302 | `UNKNOWN, REDIRECTION, 302` | `UNKNOWN, REDIRECTION, 302` |

In W03.4 the caller read the W03.1 values before the change and again when it iterated the original collection afterwards. The unregistered 599 response distinguished this convention’s lookup from a numeric 5xx classification.

**Fixture.** EW-1 at `d632217ce6ac` supplies the servlet request, response and context for both W03 and W02. These cases share one source revision but execute separately. This covers the default servlet convention only. It establishes no allocation or speed improvement.

## W04 · Distinguish an unchecked checkbox from an omitted field

`feafc11c3c36` → `36e544dc1cb4` · [#37830 review](../../verification/projects/spring-projects/spring-framework/37830/feafc11c3c36e92da7f77079856bc8cef8fd1433-36e544dc1cb4a0358a13998e3b86502b11e30f0d/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37830/feafc11c3c36e92da7f77079856bc8cef8fd1433-36e544dc1cb4a0358a13998e3b86502b11e30f0d/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37830/feafc11c3c36e92da7f77079856bc8cef8fd1433-36e544dc1cb4a0358a13998e3b86502b11e30f0d/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37830/feafc11c3c36e92da7f77079856bc8cef8fd1433-36e544dc1cb4a0358a13998e3b86502b11e30f0d/runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37830/feafc11c3c36e92da7f77079856bc8cef8fd1433-36e544dc1cb4a0358a13998e3b86502b11e30f0d/runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/runtime.json)

All eight constructor calls completed within the five-second wait and reported no binding errors. The caller inspected the errors first, then read the boxed Boolean on the constructed record. It never invoked setter binding.

| Row | Form and marker prefix | Parent | Landing |
|---|---|---|---|
| W04.1 | Only `_newsletter=visible` | `null` | `false` |
| W04.2 | Add `!newsletter=on` | `null` | `true` |
| W04.3 · Control | Also send `newsletter=off` | `false` | `false` |
| W04.4 | Only the original marker, prefix `__` | `null` | `null` |

On the landing, the configured marker distinguishes an unchecked field from an omitted one. A default overrides the marker, and the ordinary field overrides both.

**Fixture.** The nullable component and construct-only sequence follow [WebExchangeDataBinderTests at the landing](https://github.com/spring-projects/spring-framework/blob/36e544dc1cb4a0358a13998e3b86502b11e30f0d/spring-web/src/test/java/org/springframework/web/bind/support/WebExchangeDataBinderTests.java). This caller uses public Spring Test mocks and a one-component record. Primitive fields and multipart requests remain open.

## W05 · Recover a fallback view after a publisher fails

`598765ffabfb` → `41da9d6b1dca` · [#37806 review](../../verification/projects/spring-projects/spring-framework/37806/598765ffabfb92a3228f99cacdcec726ee20dba0-41da9d6b1dca0936ba71ea60d5ef7512e95703c6/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37806/598765ffabfb92a3228f99cacdcec726ee20dba0-41da9d6b1dca0936ba71ea60d5ef7512e95703c6/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37806/598765ffabfb92a3228f99cacdcec726ee20dba0-41da9d6b1dca0936ba71ea60d5ef7512e95703c6/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37806/598765ffabfb92a3228f99cacdcec726ee20dba0-41da9d6b1dca0936ba71ea60d5ef7512e95703c6/runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37806/598765ffabfb92a3228f99cacdcec726ee20dba0-41da9d6b1dca0936ba71ea60d5ef7512e95703c6/runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/runtime.json)

Every initial adapter call returned null. For each matching error, both revisions invoked the fallback once and produced status 400. Only the landing dispatched to `/` and handed the caller a view with its model.

| Row | Signal | Parent | Landing |
|---|---|---|---|
| W05.1 | Matching error, `bad` | No dispatch, 400 | `/`, view `error`, reason `bad`, 400 |
| W05.2 | Matching error, `late` | No dispatch, 400 | `/`, view `error`, reason `late`, 400 |
| W05.3 · Control | Empty completion | `/`, null view, 200 | `/`, null view, 200 |
| W05.4 | Unmatched argument error | `/`, `ServletException` with the original cause | `/`, the identical `IllegalArgumentException` with null cause |

Neither the control nor the unmatched error invoked the fallback. Status stayed 200 for W05.4. The caller read the dispatched path immediately after a synchronous signal and resumed only when the path was present. The successful empty completion independently exercised the same scheduling path.

**Fixture.** The request attribute and adapter sequence follow [HandlerFunctionAdapterTests at the landing](https://github.com/spring-projects/spring-framework/blob/41da9d6b1dca0936ba71ea60d5ef7512e95703c6/spring-webmvc/src/test/java/org/springframework/web/servlet/function/support/HandlerFunctionAdapterTests.java). This caller uses the public mocks and a fresh sink per history. The comparison includes both commits. A real container, delays and a previously committed body remain open.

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

## W07 · Consume an XML collection through its requested queue interface

`bf18bcd4c977` → `ef3426f03306` · [#37711 review](../../verification/projects/spring-projects/spring-framework/37711/bf18bcd4c977f83084a057ed8c3b31b20af969bd-ef3426f033060917e38d519c43dc47f30c036774/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37711/bf18bcd4c977f83084a057ed8c3b31b20af969bd-ef3426f033060917e38d519c43dc47f30c036774/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37711/bf18bcd4c977f83084a057ed8c3b31b20af969bd-ef3426f033060917e38d519c43dc47f30c036774/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37711/bf18bcd4c977f83084a057ed8c3b31b20af969bd-ef3426f033060917e38d519c43dc47f30c036774/runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37711/bf18bcd4c977f83084a057ed8c3b31b20af969bd-ef3426f033060917e38d519c43dc47f30c036774/runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/runtime.json)

The converter decoded two items on both sides. On the parent the queue and deque requests produced sets. Each `ClassCastException` arose at the consumer’s cast, had a null cause and left both items in the returned collection.

| Row | Requested type and XML IDs | Parent | Landing |
|---|---|---|---|
| W07.1 | Queue, B then A | Cast failed | Polls `B, A, null`, empty |
| W07.2 | Queue, A then B | Cast failed | Polls `A, B, null`, empty |
| W07.3 · Control | List, B then A | Size 2, indices `B, A` | Size 2, indices `B, A` |
| W07.4 | Deque, B then A | Cast failed | Last `A`, first `B`, empty |

**Fixture.** New public JAXB item and UTF-8 XML document. Both pins used the same JAXB 3.0.2 implementation and core from the receipt’s `jaxbProvider` scope. The worker checked the loaded `JAXBContextImpl` against the implementation JAR at index 196. The XML Binding API and activation dependencies already occurred on the original classpath. Custom interfaces and sorted collections remain open.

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

## W09 · Read the parsed MVC route alongside its existing text

`12cf9b7d5420` → `f6e53b76ae80` · [#37272 review](../../verification/projects/spring-projects/spring-framework/37272/12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5-f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29/review.md) · [Plan](../../verification/projects/spring-projects/spring-framework/37272/12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5-f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37272/12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5-f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37272/12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5-f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29/runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-framework/37272/12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5-f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29/runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/runtime.json)

Every call returned status 200 and the original string attribute `/books/{id}`. The new attribute was read by its key on both sides so the caller worked without the new field declaration. Here “pattern” means an actual `PathPattern` with the same template text.

| Row | Request | Parent body and new attribute | Landing body and new attribute |
|---|---|---|---|
| W09.1 | Parsed, `/books/7` | `7`, absent | `7`, pattern |
| W09.2 | Parsed, `/books/8` | `8`, absent | `8`, pattern |
| W09.3 · Control | String matcher, `/books/7` | `7`, absent | `7`, absent |
| W09.4 | Match again after `/books/7` | `7`, no object to reuse | `7`, pattern yielded `{id=9}` for `/books/9` and null for `/authors/9` |

**Fixture.** New annotated controller with a named path variable. No earlier fixture or verdict. The comparison includes both commits of the supplied range. Functional and URL handler mappings remain outside this caller.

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

The observation worker compiles the consumer once per comparison against the landed modules and runs the same classes in a fresh Eclipse Temurin 25.0.5+8-LTS JVM for each history and each revision. Each runtime record lists the ordered JARs and digests, provider positions and JDK release digest. The observation record binds the Java sources, compiled callers, launcher and both outcomes. The request and response fixtures use in-memory data. No servlet container or live HTTP endpoint is required.

The selected setup inventories contain 121 paired Spring archives. Of 68,401 corresponding member names, 41 differed in content. All 41 were class files. No member was added or removed. This comparison includes WebFlux on W03 even though only the servlet caller ran. Archive differences alone say nothing about coverage of the changed methods.

## Where setup first stopped

The first ten setup jobs passed their test promises. For six cases, constructing the caller’s classpath from the receipt first failed at `jobs/classpath.py write RECEIPT --module spring-test`. The original setup had requested that runtime, but its build kept only changed modules and their dependencies. The mock classes were missing. The [supplemental tasks](../../verification/setups/spring-02-web/tasks.manifest.json) explicitly select the original production modules and Spring Test together on both revisions. Each review retains the first receipt and the replacement.

W01, W08 and W10 use the original Web scope with 107 entries per side. W06 uses the original Spring Test scope with 117 entries, including MVC as a sibling. W06’s parent has no copy of the newly added upstream tests. Setup built its JARs and the independent caller exercises both revisions.

| Pair | First receipt without Spring Test | Follow-up receipt | Entries per side |
|---|---|---|---:|
| W02 | [Landed tests](../../verification/readiness/receipts/8638b10b059eb982b00a55e3251563f15f56512789f44a1c2b54511555559cd8.json) | [Caller runtime](../../verification/readiness/receipts/673ab0c97e93df6ddfe6e556d8615019529ac5b0355f8e51b0faeb691cf6bb8a.json) | 196 |
| W03 | [Landed tests](../../verification/readiness/receipts/024fe6899ea6c1f56cedd545986f45ce6617d03e91684bce1955e06a39d1dd98.json) | [Caller runtime](../../verification/readiness/receipts/46581051a48b5203c652b1c38e6991f75cd32e1593df7b5e2e4dc10b2dc587e7.json) | 196 |
| W04 | [Landed tests](../../verification/readiness/receipts/2d9ee6bb75732ddd5c392cb359f0af82a621ee49eeb5195d91669229570ceb13.json) | [Caller runtime](../../verification/readiness/receipts/23d5fa3d67091c419d196643715e3c667242874137538a8f76324696fa068437.json) | 196 |
| W05 | [Landed tests](../../verification/readiness/receipts/c968b51144b8c99251d950ada61a9878cc9094cdeee0c781e4e2cabcfd1be166.json) | [Caller runtime](../../verification/readiness/receipts/a1c29dc8efac5f70ce765290245cdcc385fd48bc51503175347ac73f562210ce.json) | 163 |
| W07 | [Landed tests](../../verification/readiness/receipts/29de7a257a5c4ad853ad7fd82cedae759e29d8d42f4318c8e7e45f4e211a3046.json) | [Caller runtime](../../verification/readiness/receipts/5d39b3b4086282425c2adc1146e17134b8f26af702cb02def86229403804da50.json) | 198 |
| W09 | [Landed tests](../../verification/readiness/receipts/71b74e8a06b1879642b452ab8300f6d71ff5465cfd14d28b2edda8d28c6c67bc.json) | [Caller runtime](../../verification/readiness/receipts/4e228b0d6b71f7a8ac47f8e95a274d3bfca701ee4681d8b5c65c76aee73c4224.json) | 162 |

Each follow-up passed. All 96 previously built Spring JARs across the six comparisons and both revisions retained their original byte digests. Each main module’s runtime scope was unchanged. The [Gradle template](../../jobs/template.py) now includes unchanged modules named in a runtime request, keeping an explicit JAR list authoritative. Expanding the original request with this correction reproduced all six supplemental case specifications without manual JAR selections. It also reproduced the ten preceding Spring Core specifications unchanged.

## Where publication first stopped

The [W03 publisher stop](../../verification/projects/spring-projects/spring-framework/37849/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120-d3a75df5a800d1235addca1cc2c96a5a140e48f2/first-publication-stop.json) names Micrometer’s `KeyValues`. The [W04 publisher stop](../../verification/projects/spring-projects/spring-framework/37830/feafc11c3c36e92da7f77079856bc8cef8fd1433-36e544dc1cb4a0358a13998e3b86502b11e30f0d/first-publication-stop.json) names Reactor’s `Mono`. JVM class-origin checks had passed. Publication then required every class to come from a project-built JAR. The [corrected publisher](../tools/project_review.py) checks an additional dependency against the job’s exact prepared bundle, including file path and digest. The same history must still check the original Spring provider. Both reviews reopened the initial measurements. No caller, input, bound or prediction changed.

## Stopping point

Reached for all ten comparisons and 40 registered histories. The ten observation jobs passed on their first attempts. The audit reopened all 30 collected outputs, checked 3,098 ordered classpath entries and retrieved each review by PR and landed revision. On copies, substituting each side of a control in turn left its three dependent claims open. Each of the 60 individual substitutions for a non-control observation refuted its prediction.

**Evidence boundary.** There are 40 confirmed finite JVM histories, zero strict bounded proofs, zero counterexamples to the registered predictions and no unanswered intent questions. The observations cover these receivers, ordered inputs, providers and JDK. No result extends to a later Spring release, a different environment or unobserved branches.

Reopen the ordered review counts from the repository root.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/704e803eac26ff5a1994155a6a1a41b974a67f972a990621d14fc4dcd5aa9467/bda0f12eeb8fa9465a4f041786dcb3a0c52071b4cbf535893ce415eff34150cb.json
```
