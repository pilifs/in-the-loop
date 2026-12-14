# Spring Web · HTTP conversion, request state and MVC dispatch

**10 merged pull requests · 40 claims · spring-projects/spring-framework**

## Objective

Follow each decision to the next boundary a developer actually uses. Write the selected body, inspect the next request on the same thread, resume the async result, or consume the returned collection. For the two observation optimizations, preserve exact values without making a performance claim.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **W01** | [#37857](https://github.com/spring-projects/spring-framework/pull/37857) | Select a form writer for an Object declaration |
| **W02** | [#37850](https://github.com/spring-projects/spring-framework/pull/37850) | Read absent and repeated trace headers without losing a value |
| **W03** | [#37849](https://github.com/spring-projects/spring-framework/pull/37849) | Preserve servlet metric labels when reusing key values |
| **W04** | [#37830](https://github.com/spring-projects/spring-framework/pull/37830) | Distinguish an unchecked checkbox from an omitted field |
| **W05** | [#37806](https://github.com/spring-projects/spring-framework/pull/37806) | Recover a fallback view after a publisher fails |
| **W06** | [#37791](https://github.com/spring-projects/spring-framework/pull/37791) | Restore the caller’s request context after MockMvc failure |
| **W07** | [#37711](https://github.com/spring-projects/spring-framework/pull/37711) | Consume an XML collection through its requested queue interface |
| **W08** | [#37412](https://github.com/spring-projects/spring-framework/pull/37412) | Clear a reactive JDK request deadline with zero |
| **W09** | [#37272](https://github.com/spring-projects/spring-framework/pull/37272) | Read the parsed MVC route alongside its existing text |
| **W10** | [#37224](https://github.com/spring-projects/spring-framework/pull/37224) | Read structured date headers in milliseconds and as instants |

## Setup and shared fixtures

Start from `jobs/profiles/spring-projects/spring-framework.json`. Its Gradle profile proposes JDK 25 and toolchains 17, 21 and 25. Keep the exact Web, MVC, Core and Test artifacts aligned on each side. Use in-memory servlet or reactive requests. Mark an async timeout inconclusive unless an independently successful control shows the scheduling path ran.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1** · Build a fresh mock servlet request, response and `ServerRequestObservationContext`. Use the same factory for the header getter and low-cardinality tags. Mutate only the inputs a row authorizes, retaining snapshots where requested.

**EW-2** · `examples/487-spring-multipart-file-cursors` and `examples/490-spring-multipart-empty-fields` touch the same converter. Their read-side fixtures do not settle writer selection. Use a fresh in-memory output message for the write check.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## W01 · spring-projects/spring-framework#37857 — Select a form writer for an Object declaration

The form and multipart writers should recognize a map from the value’s runtime class even when a caller declares the body as `Object`.

**Merged [#37857](https://github.com/spring-projects/spring-framework/pull/37857)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/b87492c8cc057ea3028d1a1db4a33a52e8805422...3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea) · [Routing](#comparison-index)

Parent `b87492c8cc057ea3028d1a1db4a33a52e8805422` → landed `3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea`

**Public scenario.** Construct `FormHttpMessageConverter` and `MultipartHttpMessageConverter`. For a `LinkedMultiValueMap<String,String>` with one `field=value` entry, ask each `canWrite(target, body.getClass(), media)` using its own media type, URL-encoded form first and multipart form second. Record the two booleans in that order. Use explicit content types throughout.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W01.1 · Intent | `target = ResolvableType.forClass(Object.class)`. | `[false,false]` → `[true,true]`. | The smart writer API identifies `valueClass` as the class to write. Both writers accept this concrete map. | Either writer refuses the actual value on the merge. |
| W01.2 · Variation | Change only `target` to `ResolvableType.NONE`. | `[false,false]` → `[true,true]`. | Omitting generic metadata changes neither the runtime value nor its encodings. | A missing declaration still prevents selection. |
| W01.3 · Control | Declare `LinkedMultiValueMap.class` via `ResolvableType.forClass`. | Both return `[true,true]`. | This fully specified body already fits both converters. | Either explicit map declaration loses a writer. |
| W01.4 · Challenge | Keep `Object`. Substitute a plain `LinkedHashMap<String,String>` containing the same pair. For an affirmative form decision, call `write` into a fresh in-memory HTTP output message and read the UTF-8 body. | `[false,false]` with no write → `[true,false]` with `field=value`. | Ordinary maps support URL encoding. The multipart writer requires a `MultiValueMap`. One field has a unique literal encoding here. | Both accept the plain map, both reject it, or the selected form writer emits different text. |

**Evidence and limits.** The PR reports selection failures with broad declarations. The pinned converter tests cover capability checks. The emitted form body distinguishes a real writer from a permissive selector. Automatic MVC content negotiation remains outside this claim.

**Technical notes.** `spring-web` with matching `spring-core`. The companion writer is `http/converter/multipart/MultipartHttpMessageConverter.java` under the same Spring package tree. Use a byte-array-backed `HttpOutputMessage` and UTF-8, without a client or server.

**Earlier work and fixture.** EW-2 uses the output path. Keep the older part-reader cases as scope references only.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/b87492c8cc057ea3028d1a1db4a33a52e8805422/spring-web/src/main/java/org/springframework/http/converter/FormHttpMessageConverter.java) · [FormHttpMessageConverter.java](https://github.com/spring-projects/spring-framework/blob/3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea/spring-web/src/main/java/org/springframework/http/converter/FormHttpMessageConverter.java) · [FormHttpMessageConverterTests.java](https://github.com/spring-projects/spring-framework/blob/3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea/spring-web/src/test/java/org/springframework/http/converter/FormHttpMessageConverterTests.java) · [spring-web/spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea/spring-web/spring-web.gradle) · [Related #36408](https://github.com/spring-projects/spring-framework/issues/36408)

## W02 · spring-projects/spring-framework#37850 — Read absent and repeated trace headers without losing a value

Avoid copying an absent servlet header while preserving what a tracing library sees for every lookup.

**Merged [#37850](https://github.com/spring-projects/spring-framework/pull/37850)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6...0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120) · [Routing](#comparison-index)

Parent `9dd7a2b0575f9e918be3f0847b300b58ab2d38a6` → landed `0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120`

**Public scenario.** Create `ServerRequestObservationContext(request, response)` around `MockHttpServletRequest` and `MockHttpServletResponse`. Call `getGetter().getAll(request, "X-Trace")`, iterate the result and compare it with a fresh `request.getHeaders("X-Trace")` enumeration. Also compare `getGetter().get` with `request.getHeader`. Use a fresh request for each row. For the repeated-value control also reverse the two additions. Both should then return `[B,A]` and scalar `B`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W02.1 · Intent | Add no `X-Trace` header. | Both yield `[]` and a null scalar. | The request has no supplied values. Looking ahead in an empty enumeration cannot create one. | A placeholder value, exception or non-null scalar. |
| W02.2 · Variation | Change only the header value sequence from absent to a single empty string. | Both yield `[""]` and scalar `""`. | A supplied empty value occupies one position and differs from absence. | The result collapses to zero values or returns null. |
| W02.3 · Control | Add `A` then `B` as two values of the same header. | Both yield `[A,B]` and scalar `A`. | The getter projects this fixture’s enumeration and first-value access. | A consumed first item, swapped order or joined string. |
| W02.4 · Challenge | Read the absent header, append `B`, `A`, `B` to the same request, then repeat the lookup on the same context. Reiterate the earlier result. | Both retain `[]` for the first result, then yield `[B,A,B]` and scalar `B` for the new lookup. | The earlier collection is a snapshot. A new call reads the current carrier, including repetitions. | An empty result is cached across calls, an old result changes, or a duplicate disappears. |

**Evidence and limits.** The regression checks an empty iterable and a populated request. Presence of an empty string and later mutation distinguish an overbroad shortcut. These are value-preservation predictions. They do not establish an allocation count or a particular list type.

**Technical notes.** `spring-web` servlet observation package, Micrometer Observation, Jakarta Servlet and matching `spring-test` public servlet mocks. Use the non-reactive context. Record the order supplied by this mock.

**Earlier work and fixture.** EW-1 records both the scalar getter and the full value sequence. Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6/spring-web/src/main/java/org/springframework/http/server/observation/ServerRequestObservationContext.java) · [ServerRequestObservationContext.java](https://github.com/spring-projects/spring-framework/blob/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/spring-web/src/main/java/org/springframework/http/server/observation/ServerRequestObservationContext.java) · [ServerRequestObservationContextTests.java](https://github.com/spring-projects/spring-framework/blob/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/spring-web/src/test/java/org/springframework/http/server/observation/ServerRequestObservationContextTests.java) · [spring-web/spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/spring-web/spring-web.gradle)

## W03 · spring-projects/spring-framework#37849 — Preserve servlet metric labels when reusing key values

Precomputing request method and response outcome labels should preserve the tags a metrics consumer receives at each read.

**Merged [#37849](https://github.com/spring-projects/spring-framework/pull/37849)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120...d3a75df5a800d1235addca1cc2c96a5a140e48f2) · [Routing](#comparison-index)

Parent `0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120` → landed `d3a75df5a800d1235addca1cc2c96a5a140e48f2`

**Public scenario.** Create a servlet `DefaultServerRequestObservationConvention` and a `ServerRequestObservationContext` around a mock `GET /orders/7` and response. Set the path pattern to `/orders/{id}`. Iterate `getLowCardinalityKeyValues(context)` in order. Expect exactly `exception, method, outcome, status, uri` with `none` first and `/orders/{id}` last. Rows give the middle three values.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W03.1 · Intent | Set status 503. | Both return `[GET, SERVER_ERROR, 503]`. | 503 belongs to the server error series. The request method and numeric status are independent inputs. | A shifted series index, duplicate tag or altered status. |
| W03.2 · Variation | Change only 503 to 599. | Both return `[GET, UNKNOWN, 599]`. | The regression distinguishes an unregistered non-success code from an enumerated 5xx status. | A numeric-series shortcut emits `SERVER_ERROR`. |
| W03.3 · Control | Set status 200 with the same GET. | Both return `[GET, SUCCESS, 200]`. | Success already had its own label before the optimization. | The label becomes `SUCCESSFUL` or a non-success value. |
| W03.4 · Challenge | Retain the first 503 tag collection. On the same context replace the method with `SPRING` and set status 302. Read again and revisit the retained collection. | Both return `[UNKNOWN, REDIRECTION, 302]` for the new call and the original 503 tuple for the first. | Unknown methods use a fixed label. Reusing immutable values must allow a new observation without mutating prior readings. | A previous tag persists in the new call, the raw method appears or the stored values change. |

**Evidence and limits.** The pinned tests cover status series and standard method helpers. The combined read checks what gets exported. The question is whether reuse preserves tag values and order in the default servlet convention. Whether object reuse lowers allocation cost remains open, as do the other client, reactive and OpenTelemetry conventions.

**Technical notes.** Use `spring-web`, Micrometer Observation, Jakarta Servlet and matching public `spring-test` mocks. Select `org.springframework.http.server.observation`, with the path pattern explicit so redirect classification cannot change the URI tag. Keep the default servlet convention separate from the OpenTelemetry convention, which classifies 599 differently.

**Earlier work and fixture.** EW-1 reads a tag collection twice across a status change and retains the earlier collection. Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120/spring-web/src/main/java/org/springframework/http/server/observation/DefaultServerRequestObservationConvention.java) · [DefaultServerRequestObservationConvention.java](https://github.com/spring-projects/spring-framework/blob/d3a75df5a800d1235addca1cc2c96a5a140e48f2/spring-web/src/main/java/org/springframework/http/server/observation/DefaultServerRequestObservationConvention.java) · [DefaultServerRequestObservationConventionTests.java](https://github.com/spring-projects/spring-framework/blob/d3a75df5a800d1235addca1cc2c96a5a140e48f2/spring-web/src/test/java/org/springframework/http/server/observation/DefaultServerRequestObservationConventionTests.java) · [spring-web/spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/d3a75df5a800d1235addca1cc2c96a5a140e48f2/spring-web/spring-web.gradle)

## W04 · spring-projects/spring-framework#37830 — Distinguish an unchecked checkbox from an omitted field

WebFlux constructor binding should recognize a field marker when no ordinary field was sent and honor a configured default ahead of the marker.

**Merged [#37830](https://github.com/spring-projects/spring-framework/pull/37830)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/feafc11c3c36e92da7f77079856bc8cef8fd1433...36e544dc1cb4a0358a13998e3b86502b11e30f0d) · [Routing](#comparison-index)

Parent `feafc11c3c36e92da7f77079856bc8cef8fd1433` → landed `36e544dc1cb4a0358a13998e3b86502b11e30f0d`

**Public scenario.** For each form, point a fresh `WebExchangeDataBinder(null)` at a Java record with one nullable boxed `Boolean newsletter` via `setTargetType(ResolvableType.forClass(...))`. Create a URL-encoded POST with `MockServerHttpRequest` and `MockServerWebExchange.from`, await `construct(exchange)` and read binding errors followed by `getTarget().newsletter()` after casting. Never invoke setter binding. Expect no errors on either side.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W04.1 · Intent | Submit only `_newsletter=visible`. | `null` → `false`. | A visible checkbox with no selected value has the binder’s empty Boolean value, distinct from absence. | The merge leaves it unset, sets true, or reports a conversion error. |
| W04.2 · Variation | Add only the field default `!newsletter=on` to that form. | `null` → `true`. | An explicit default supplies a value before the marker is considered. | The marker overrides the default or the default is ignored. |
| W04.3 · Control | Include `newsletter=off` alongside `!newsletter=on` and `_newsletter=visible`. | Both bind `false`. | The explicit field takes precedence over either fallback. | A fallback replaces the submitted value. |
| W04.4 · Challenge | Keep the original marker form. Change only the binder’s marker prefix to `__` via `setFieldMarkerPrefix`. | Both return `null`. | The single underscore no longer marks this field. Omission must stay distinguishable from unchecked. | A hard-coded prefix still resets the omitted field to false. |

**Evidence and limits.** The PR describes primitive binding failures. The pinned tests also exercise nullable values, defaults and prefix customization. The boxed record makes three distinct outcomes observable. A later call to `bind` could conceal a constructor error.

**Technical notes.** `spring-web` with Spring Beans, Reactor Core and matching `spring-test` reactive mocks. Keep record metadata and the nullable annotation used by the regression. Use `application/x-www-form-urlencoded` with distinct keys, a fresh body per case and a bounded wait.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/feafc11c3c36e92da7f77079856bc8cef8fd1433/spring-web/src/main/java/org/springframework/web/bind/support/WebExchangeDataBinder.java) · [WebExchangeDataBinder.java](https://github.com/spring-projects/spring-framework/blob/36e544dc1cb4a0358a13998e3b86502b11e30f0d/spring-web/src/main/java/org/springframework/web/bind/support/WebExchangeDataBinder.java) · [WebExchangeDataBinderTests.java](https://github.com/spring-projects/spring-framework/blob/36e544dc1cb4a0358a13998e3b86502b11e30f0d/spring-web/src/test/java/org/springframework/web/bind/support/WebExchangeDataBinderTests.java) · [spring-web/spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/36e544dc1cb4a0358a13998e3b86502b11e30f0d/spring-web/spring-web.gradle) · [Related #20426](https://github.com/spring-projects/spring-framework/issues/20426)

## W05 · spring-projects/spring-framework#37806 — Recover a fallback view after a publisher fails

A WebMvc.fn handler that supplies a fallback view should deliver the view and model through async dispatch when the body publisher fails.

**Merged [#37806](https://github.com/spring-projects/spring-framework/pull/37806)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/598765ffabfb92a3228f99cacdcec726ee20dba0...41da9d6b1dca0936ba71ea60d5ef7512e95703c6) · [Routing](#comparison-index)

Parent `598765ffabfb92a3228f99cacdcec726ee20dba0` → landed `41da9d6b1dca0936ba71ea60d5ef7512e95703c6`

**Public scenario.** Prepare async-enabled mock servlet `GET /` and response. Set `RouterFunctions.REQUEST_ATTRIBUTE` to `ServerRequest.create(request, List.of(new StringHttpMessageConverter()))`. Apply `HandlerFilterFunction.ofErrorHandler` matching `IllegalArgumentException` to a handler returning `ServerResponse.ok().body(sink.asMono())` with a fresh `Sinks.One<String>`. Render view `error` with status 400 and model `reason` from the message. Call `HandlerFunctionAdapter.handle`, expect null, signal the sink, read `MockAsyncContext.getDispatchedPath()` and call `handle` again only on dispatch.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W05.1 · Intent | Signal `IllegalArgumentException("bad")` before any data. | No dispatch on the signal → dispatch to `/`, view `error`, reason `bad`, status 400. | The adapter must receive a `ModelAndView` to render the fallback. A status change alone cannot carry the model. | A missing dispatch, null view or dropped reason on the merge. |
| W05.2 · Variation | Change only the exception message to `late`. | No dispatch → `/` with view `error`, reason `late`, status 400. | The provider projects the exact message for this request. | A stale reason or missing view. |
| W05.3 · Control | Complete the same sink empty without an error. | Both dispatch to `/`, resume with null view and status 200, and invoke no fallback. | Normal completion ends the empty body without an error handler. | An error view appears or the normal completion stalls. |
| W05.4 · Challenge | Keep the original exception object but change the predicate to match only `IllegalStateException`. | Both dispatch to `/`. The adapter throws `ServletException` carrying that object as cause → throws the identical original `IllegalArgumentException`. | The final landed test explicitly requires identity on an unmatched error. The earlier response error path wraps non-servlet exceptions. | A wrapper remains after the merge, a fallback runs, or the cause changes on the parent. |

**Evidence and limits.** The PR describes preserving wrapping. The final polishing commit deliberately changes unmatched-error handling, and the landed regression records that distinction. An HTTP status alone misses the discarded view. This checks dispatch in the mock, leaving real servlet timeouts and already-committed bodies open.

**Technical notes.** `spring-webmvc`, matching `spring-web`, `spring-test` servlet mocks, Reactor Core and Jakarta Servlet. Use the request setup from `HandlerFunctionAdapterTests`, synchronous sink signals and no wall-clock timeout as an oracle.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/598765ffabfb92a3228f99cacdcec726ee20dba0/spring-webmvc/src/main/java/org/springframework/web/servlet/function/DefaultEntityResponseBuilder.java) · [DefaultEntityResponseBuilder.java](https://github.com/spring-projects/spring-framework/blob/41da9d6b1dca0936ba71ea60d5ef7512e95703c6/spring-webmvc/src/main/java/org/springframework/web/servlet/function/DefaultEntityResponseBuilder.java) · [HandlerFunctionAdapterTests.java](https://github.com/spring-projects/spring-framework/blob/41da9d6b1dca0936ba71ea60d5ef7512e95703c6/spring-webmvc/src/test/java/org/springframework/web/servlet/function/support/HandlerFunctionAdapterTests.java) · [spring-webmvc/spring-webmvc.gradle](https://github.com/spring-projects/spring-framework/blob/41da9d6b1dca0936ba71ea60d5ef7512e95703c6/spring-webmvc/spring-webmvc.gradle) · [Related #26831](https://github.com/spring-projects/spring-framework/issues/26831)

## W06 · spring-projects/spring-framework#37791 — Restore the caller’s request context after MockMvc failure

A failed request should leave the invoking thread with the request attributes it had before `perform`.

**Merged [#37791](https://github.com/spring-projects/spring-framework/pull/37791)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef...6d0d9592db5525f4ada02560eaed6d2eeb8eb171) · [Routing](#comparison-index)

Parent `7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef` → landed `6d0d9592db5525f4ada02560eaed6d2eeb8eb171`

**Public scenario.** Build `MockMvcBuilders.standaloneSetup` around a controller serving `GET /` with body `OK`. Install an `alwaysDo` callback recording the bound request and optionally throwing a precreated `IllegalStateException`. Build the second successful instance for the challenge in advance. Then bind a distinct `ServletWebRequest` sentinel using `RequestContextHolder.setRequestAttributes`. On one thread call `perform(get("/"))`, catch any failure, and inspect `getRequestAttributes()` by identity before final cleanup. Reset the holder after every row.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W06.1 · Intent | Throw the precreated exception in `alwaysDo`. | Both propagate that exception. The failed request remains bound → the sentinel is restored. | The callback runs inside the request scope. Its exceptional exit must end that scope. | The caller sees the failed request or a cleared holder in place of the sentinel on the merge. |
| W06.2 · Variation | Change only the initial binding to absent via `resetRequestAttributes()`. | Same exception on both. The failed request remains bound → no binding remains. | With no prior value, restoring the caller means returning null. | Any new binding survives the failure on the merge. |
| W06.3 · Control | Keep the sentinel and let the callback return normally. | Both record the current request inside the callback, return `OK` and expose the original sentinel afterwards. | Restoring too early hides the active request from result actions. | Callback sees the sentinel or caller sees the request after normal return. |
| W06.4 · Challenge | Following the intent failure, perform a successful `GET /` on a second standalone instance on that thread without rebinding. | Both see the second request inside its action. The second call restores the first failed request → restores the original sentinel. | A successful nested scope should restore exactly the state it inherited. | The second action sees stale attributes, or its return loses the sentinel on the merge. |

**Evidence and limits.** Upstream covers failure in a filter, controller or default expectation. A throwing result action and a second instance exercise the same scope through public APIs. Checking only the exception type would miss a leaked binding.

**Technical notes.** `spring-test` production `MockMvc`, matching `spring-webmvc` and `spring-web`, Jakarta Servlet and a synchronous controller. Retain references to actual request objects within each deployment. No server or test worker reuse is required.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef/spring-test/src/main/java/org/springframework/test/web/servlet/MockMvc.java) · [MockMvc.java](https://github.com/spring-projects/spring-framework/blob/6d0d9592db5525f4ada02560eaed6d2eeb8eb171/spring-test/src/main/java/org/springframework/test/web/servlet/MockMvc.java) · [MockMvcRequestAttributesTests.java](https://github.com/spring-projects/spring-framework/blob/6d0d9592db5525f4ada02560eaed6d2eeb8eb171/spring-test/src/test/java/org/springframework/test/web/servlet/MockMvcRequestAttributesTests.java) · [spring-test/spring-test.gradle](https://github.com/spring-projects/spring-framework/blob/6d0d9592db5525f4ada02560eaed6d2eeb8eb171/spring-test/spring-test.gradle)

## W07 · spring-projects/spring-framework#37711 — Consume an XML collection through its requested queue interface

Reading a parameterized queue should return a usable queue that preserves document order.

**Merged [#37711](https://github.com/spring-projects/spring-framework/pull/37711)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/bf18bcd4c977f83084a057ed8c3b31b20af969bd...ef3426f033060917e38d519c43dc47f30c036774) · [Routing](#comparison-index)

Parent `bf18bcd4c977f83084a057ed8c3b31b20af969bd` → landed `ef3426f033060917e38d519c43dc47f30c036774`

**Public scenario.** Define a public JAXB `@XmlRootElement(name="item")` class with a public no-arg constructor and `@XmlAttribute` string field `id`. Wrap two `item` elements under `list` in a UTF-8 `MockHttpInputMessage`. Pass the reflected `Type` from `new ParameterizedTypeReference<Queue<Item>>() {}.getType()` to `Jaxb2CollectionHttpMessageConverter.read(type, null, message)`. Observe the interface, cast at the caller, then `poll()` until empty.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W07.1 · Intent | Read items with IDs `B, A` as a queue. | The caller’s cast throws `ClassCastException` → `poll` yields `B`, `A`, then null. | The requested interface must be usable and normal insertion into this FIFO queue follows XML order. | A set is returned, order changes, or a third item appears. |
| W07.2 · Variation | Reverse just the two XML children to `A, B`. | The same cast fails → `A`, `B`, then null. | Only the source order changed. Delivery must reverse with it. | The new queue still yields `B` first or loses an item. |
| W07.3 · Control | Read the original document as `List<Item>` and access positions 0 and 1. | Both yield a two-element list in order `B, A`. | List binding already preserves document order and uses the same JAXB element mapping. | Either index is wrong, missing or accompanied by extra elements. |
| W07.4 · Challenge | Read the original document as `Deque<Item>`. Remove last, then first, then inspect emptiness. | The deque cast fails → `A`, `B`, then empty. | A FIFO-only replacement cannot satisfy both ends of the requested subtype. | The result is only a queue, the tail is wrong or an element remains. |

**Evidence and limits.** The upstream queue regression checks assignability and size. The PR reports a set before the fix. Consuming the queue and then testing the deque variant checks ordering and separate interface obligations. Sorted collections and arbitrary custom interfaces are outside scope.

**Technical notes.** `spring-web`, matching `spring-test` HTTP mocks, Jakarta XML Binding API plus a compatible runtime provider and StAX. Use the same JAXB provider on both sides and retain the generic parameter. No MVC application context is needed.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/bf18bcd4c977f83084a057ed8c3b31b20af969bd/spring-web/src/main/java/org/springframework/http/converter/xml/Jaxb2CollectionHttpMessageConverter.java) · [Jaxb2CollectionHttpMessageConverter.java](https://github.com/spring-projects/spring-framework/blob/ef3426f033060917e38d519c43dc47f30c036774/spring-web/src/main/java/org/springframework/http/converter/xml/Jaxb2CollectionHttpMessageConverter.java) · [Jaxb2CollectionHttpMessageConverterTests.java](https://github.com/spring-projects/spring-framework/blob/ef3426f033060917e38d519c43dc47f30c036774/spring-web/src/test/java/org/springframework/http/converter/xml/Jaxb2CollectionHttpMessageConverterTests.java) · [spring-web/spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/ef3426f033060917e38d519c43dc47f30c036774/spring-web/spring-web.gradle)

## W08 · spring-projects/spring-framework#37412 — Clear a reactive JDK request deadline with zero

`Duration.ZERO` should leave the native JDK request without a read timeout, including after a positive deadline has been configured.

**Merged [#37412](https://github.com/spring-projects/spring-framework/pull/37412)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/11d2c457e7bc32cc3670dbedc6a47503757fdd6f...4397416220525eb7e4dea6e2c4c97f2185bd64f9) · [Routing](#comparison-index)

Parent `11d2c457e7bc32cc3670dbedc6a47503757fdd6f` → landed `4397416220525eb7e4dea6e2c4c97f2185bd64f9`

**Public scenario.** On a new `JdkClientHttpConnector`, call `setReadTimeout` as indicated and then `connect(GET, URI.create("https://example.invalid/"), callback)`. The callback obtains `java.net.http.HttpRequest` via `ClientHttpRequest.getNativeRequest()`, records `timeout()` and returns `Mono.empty()`. Record any synchronous failure and callback count. At these pins the callback runs during `connect`. Leave the returned publisher unsubscribed so no send occurs.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W08.1 · Intent | Set `Duration.ZERO` once. | `IllegalArgumentException` before callback → one callback with `Optional.empty()`. | Zero denotes an infinite timeout here. The JDK request expresses that by omitting a deadline. | An exception or any positive duration remains on the merge. |
| W08.2 · Variation | Change only zero to `Duration.ofMillis(1)`. | Both call back once with exactly 1 ms. | One millisecond is a positive duration and must survive without a unit conversion error. | A missing timeout, rounded value or rejection. |
| W08.3 · Control | Do not set a timeout. | Both call back once with an empty timeout. | The default connector supplies no explicit request deadline. | A finite duration appears without configuration. |
| W08.4 · Challenge | Set 3 seconds and observe one request. On the same connector set zero and observe a second. Recheck the first native request. | Both first report 3 seconds. The second fails before callback → succeeds with no timeout. The first retains 3 seconds on both. | Omitting an update could leave the previous deadline in effect. Each native request is an independent snapshot. | The merge inherits 3 seconds on the second request or changes the first. |

**Evidence and limits.** The PR reports a synchronous JDK builder exception and uses a mock server. The callback observes the actual native request earlier, distinguishing no deadline from an arbitrary long one. The duration of a live HTTP exchange remains untested.

**Technical notes.** Use `spring-web` on the landed `7.0.x` line with Reactor Core and the same JDK `java.net.http` implementation. Distinguish the reactive connector from the related blocking factory in #37232.

**Earlier work and fixture.** `verification/projects/spring-projects/spring-framework/37234/2d478f7d9b7afa47e625a19a4f27a3b63b6f434f-85c8bb674cd7dbef46f172da8b7fc048f45f53be/review.md` — Reuse the zero-timeout and positive-timeout distinction. This reactive callback reads the native request before subscription. The earlier blocking factory’s timing result does not qualify it.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/11d2c457e7bc32cc3670dbedc6a47503757fdd6f/spring-web/src/main/java/org/springframework/http/client/reactive/JdkClientHttpConnector.java) · [JdkClientHttpConnector.java](https://github.com/spring-projects/spring-framework/blob/4397416220525eb7e4dea6e2c4c97f2185bd64f9/spring-web/src/main/java/org/springframework/http/client/reactive/JdkClientHttpConnector.java) · [ClientHttpConnectorTests.java](https://github.com/spring-projects/spring-framework/blob/4397416220525eb7e4dea6e2c4c97f2185bd64f9/spring-web/src/test/java/org/springframework/http/client/reactive/ClientHttpConnectorTests.java) · [spring-web/spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/4397416220525eb7e4dea6e2c4c97f2185bd64f9/spring-web/spring-web.gradle) · [Related #37232](https://github.com/spring-projects/spring-framework/issues/37232)

## W09 · spring-projects/spring-framework#37272 — Read the parsed MVC route alongside its existing text

An annotated MVC handler should expose the actual matched `PathPattern` on the request while keeping the existing pattern string.

**Merged [#37272](https://github.com/spring-projects/spring-framework/pull/37272)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5...f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29) · [Routing](#comparison-index)

Parent `12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5` → landed `f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29`

**Public scenario.** Build standalone `MockMvc` with `setPatternParser(new PathPatternParser())` and a controller mapping `GET /books/{id}` that returns the captured ID. Call `perform(get(path)).andReturn()`. Inspect the request’s `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` and the new key formed by `HandlerMapping.class.getName() + ".bestMatchingPathPattern"` so a single caller compiles on both revisions. Compare object type, pattern string, status and body.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W09.1 · Intent | Request `/books/7`. | Both report 200, body `7` and text `/books/{id}`. The second key is absent → a `PathPattern` whose `getPatternString()` matches the text. | The new attribute describes the route selected by the mapping. Its source template is independent of the concrete ID. | Only a string appears under the new key or the old text changes. |
| W09.2 · Variation | Replace only segment `7` with `8`. | Both report 200 and body `8` with unchanged pattern text. The second key is absent → the same template as a `PathPattern`. | The route is unchanged while the captured value changes. | The object or string is specialized to one ID. |
| W09.3 · Control | Keep `/books/7` and select the string matcher with `setPatternParser(null)`. | Both return 200, `7`, the original text and no parsed pattern. | No parsed pattern was used in this configuration. | A synthetic parsed attribute appears or the old attribute vanishes. |
| W09.4 · Challenge | After matching `/books/7`, call `matchAndExtract` on the exposed object with `PathContainer.parsePath("/books/9")` and then `/authors/9`. | Parent has no object. The merge extracts `id=9` for the first path and returns null for the second. | A reusable route accepts another ID and enforces its fixed prefix. | A literal reconstruction rejects a new ID, or an overly broad pattern accepts another route. |

**Evidence and limits.** Issue #37270 and the landed mapping tests support the dual attributes. Reusing the object checks that it behaves like a pattern. This slice covers annotated parsed routes and the string-mode control. Functional and URL handler mappings remain separate.

**Technical notes.** `spring-webmvc` with matching `spring-test`, Jakarta Servlet and `spring-web`. Use a `@RestController` with explicit `@PathVariable("id")` on a `String` argument. Use a fresh request and avoid any compile-time dependency on the new constant.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5/spring-webmvc/src/main/java/org/springframework/web/servlet/mvc/method/RequestMappingInfoHandlerMapping.java) · [RequestMappingInfoHandlerMapping.java](https://github.com/spring-projects/spring-framework/blob/f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29/spring-webmvc/src/main/java/org/springframework/web/servlet/mvc/method/RequestMappingInfoHandlerMapping.java) · [RequestMappingInfoHandlerMappingTests.java](https://github.com/spring-projects/spring-framework/blob/f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29/spring-webmvc/src/test/java/org/springframework/web/servlet/mvc/method/RequestMappingInfoHandlerMappingTests.java) · [spring-webmvc/spring-webmvc.gradle](https://github.com/spring-projects/spring-framework/blob/f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29/spring-webmvc/spring-webmvc.gradle) · [Related #37270](https://github.com/spring-projects/spring-framework/issues/37270)

## W10 · spring-projects/spring-framework#37224 — Read structured date headers in milliseconds and as instants

The first HTTP date value may now be a signed epoch-second count prefixed with `@`. Both public accessors should identify the same instant.

**Merged [#37224](https://github.com/spring-projects/spring-framework/pull/37224)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/815911b39cab66c1e353bd871bf8f416b2b1a71b...130b0ec50cd7cc0f89aa035d21086a8b66fa3e13) · [Routing](#comparison-index)

Parent `815911b39cab66c1e353bd871bf8f416b2b1a71b` → landed `130b0ec50cd7cc0f89aa035d21086a8b66fa3e13`

**Public scenario.** Populate fresh `HttpHeaders` with separate `add("Deprecation", value)` calls in the indicated order. Independently call `getFirstDate("Deprecation")` and `getFirstZonedDateTime("Deprecation").toInstant()`, catching each exception separately. Compare milliseconds with `Instant.ofEpochSecond(seconds).toEpochMilli()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| W10.1 · Intent | Add `@1` then `@-1`. | Both calls throw `IllegalArgumentException` → 1000 ms and instant one second after the epoch. | The first entry is one second. Its short representation tests the parser’s minimum length. | The merge rejects `@1`, selects the second entry or treats seconds as milliseconds. |
| W10.2 · Variation | Reverse only the value order to `@-1`, `@1`. | Both calls throw `IllegalArgumentException` → −1000 ms and instant one second before the epoch. | First-value selection must follow insertion order. Minus one second is distinct from the absent-header sentinel. | A positive instant, −1 ms, null or mismatch between readers. |
| W10.3 · Control | Set just `Thu, 1 Jan 1970 00:00:01 GMT`. | Both return 1000 ms and the same instant as `Instant.ofEpochSecond(1)`. | The established HTTP date spelling already denotes that instant. | A classical date stops parsing or drifts with the local timezone. |
| W10.4 · Challenge | Put invalid `@` first and valid `@1` second. | Both accessors throw `IllegalArgumentException` on both revisions. | The first field needs a numeric payload. A usable later field cannot repair the first. | Either getter silently chooses the second or reports absence. |

**Evidence and limits.** Pinned tests exercise individual valid and invalid values with the millisecond accessor. The paired instant and repeated-header reads are additional predictions. Merely accepting the syntax misses sign, scale and value selection.

**Technical notes.** `spring-web` and matching `spring-core`, standard `java.time` with a common JDK. Use the public strict getters and compare instants independently of displayed zone names. No web context is needed.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/815911b39cab66c1e353bd871bf8f416b2b1a71b/spring-web/src/main/java/org/springframework/http/HttpHeaders.java) · [HttpHeaders.java](https://github.com/spring-projects/spring-framework/blob/130b0ec50cd7cc0f89aa035d21086a8b66fa3e13/spring-web/src/main/java/org/springframework/http/HttpHeaders.java) · [HttpHeadersTests.java](https://github.com/spring-projects/spring-framework/blob/130b0ec50cd7cc0f89aa035d21086a8b66fa3e13/spring-web/src/test/java/org/springframework/http/HttpHeadersTests.java) · [spring-web/spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/130b0ec50cd7cc0f89aa035d21086a8b66fa3e13/spring-web/spring-web.gradle)

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| W01 | `subject-af0190bfc1b8` | 5 | `b4e8a6338b302205564908e3e41f39cdeb60b5a49c52715a718a72c7531aae09` |
| W02 | `subject-af0190bfc1b8` | 2 | `609bd53775277eb5a4fabaa6d8a3d85e0326f3a78bb09bc658a3108092bc1611` |
| W03 | `subject-af0190bfc1b8` | 12 | `55bd3bf0a413e64fa2638826f237f222525aa75a48638a19e1a7f06da1267f67` |
| W04 | `subject-af0190bfc1b8` | 2 | `1e9a717ed8b44c475525d211459d8551ed31e612e397178d4facb863f2de5404` |
| W05 | `subject-af0190bfc1b8` | 2 | `3dbdae42908c54853b5bbbaae96ceb79df38890cd4efdfa4c19d612d93dfabd2` |
| W06 | `subject-af0190bfc1b8` | 2 | `2f5a207020a626783a42ab5fdb9aeb28996f2b5d9057d03561f0f35d2e784d23` |
| W07 | `subject-af0190bfc1b8` | 2 | `065c81223a5700ef44dd0c47b393cc2e9b8a4b305b3d0e418493a1da307f6bcb` |
| W08 | `subject-af0190bfc1b8` | 2 | `e9bb94322606cbbc942527f3b0a6ab4e9744107f67677010b32646b2fefc45f2` |
| W09 | `subject-af0190bfc1b8` | 7 | `32f32e248c7649b83fd679d51ff89b56254b1c2f23763b4e8f6440487846e03b` |
| W10 | `subject-af0190bfc1b8` | 2 | `b491314046ed8661bcc3bfdadbc89bf9176ffa6ad8f408331e93adf5918b3b41` |

## Stopping point

Account for all ten comparisons and all 40 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
