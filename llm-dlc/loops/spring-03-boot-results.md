# Spring Boot · Configuration, value semantics and diagnostics

**All ten merges met the primary predictions. Two registered problems remain visible.** The callers ran 43 histories on both original revisions. All 86 observations matched the preregistered predictions, including the predicted failures. Thirty-one histories changed and twelve stayed stable, including the ten independent controls.

| Finding | Parent | Landing | What it means |
|---|---|---|---|
| [B06.5 · Escaped colon in a JSON name](#b06--a-decoded-colon-becomes-a-separator) · `RC-6faa6ff922` | Wrong key `au003Ab` | `JsonParseException` | Neither recovers `a:b`. The landing introduces an exception for this input. |
| [B08.5 · View of a lazy MIME copy](#b08--complete-mime-copies-and-a-stale-lazy-view) · `RC-7fec332c3a` | First lookup misses HTML, second follows the owner | First lookup succeeds, second misses the write | A live view would follow the owner on both reads. |

**One intent question remains** (`RC-2edfbeb071`). Should the unmodifiable MIME view reflect writes to its lazy owner, or may it retain a snapshot? The two readings are settled. The answer determines whether the stale second read is a defect under the intended contract.

The evidence below consists of finite observations on the original JVM deployments. No symbolic proof or checker counterexample is claimed. Each table lists the unchanged control in row three. Each linked review identifies the full revisions, registered plan, claim boundaries, falsifiers and job receipt.

## B01 · Updating annotations after a binding restriction

[#52877 review](../../verification/projects/spring-projects/spring-boot/52877/ebd9a5094ee3286558fb30585daeb71fe1faa707-fbf092964d437bb92ffa7b75c3c6c0f405c8b666/review.md) · `ebd9a5094ee3` → `fbf092964d43` · [Plan](../../verification/projects/spring-projects/spring-boot/52877/ebd9a5094ee3286558fb30585daeb71fe1faa707-fbf092964d437bb92ffa7b75c3c6c0f405c8b666/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52877/ebd9a5094ee3286558fb30585daeb71fe1faa707-fbf092964d437bb92ffa7b75c3c6c0f405c8b666/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52877/ebd9a5094ee3286558fb30585daeb71fe1faa707-fbf092964d437bb92ffa7b75c3c6c0f405c8b666/runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52877/ebd9a5094ee3286558fb30585daeb71fe1faa707-fbf092964d437bb92ffa7b75c3c6c0f405c8b666/runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/runtime.json)

R adds `NO_DIRECT_PROPERTY`. A installs a runtime annotation with no conversion behavior. The caller retained the original descriptor and both intermediate results where applicable.

| Row | Operation | Parent | Landing |
|---|---|---|---|
| B01.1 | R then A | Marker only | Marker and restriction |
| B01.2 | A then R | Marker and restriction | Marker and restriction |
| B01.3 · Control | A only | Marker only | Marker only |
| B01.4 | Bind `x=blue` with R then A, then with A alone | Bound to `blue` both times | Unbound, then bound to `blue` |

The original stayed unmarked and unrestricted. R alone stayed restricted. A alone stayed unrestricted. Reversing the updates would have hidden the copy error. The real binder distinguishes the effect of the flag when there is one direct match and no descendant.

**Scope and reuse.** Fresh marker and source. No earlier caller or verdict was reused. This leaves collection binding, descendants and other restrictions open.

## B02 · Strict names and appended suffixes

[#52206 review](../../verification/projects/spring-projects/spring-boot/52206/07fc2a630ee9da4fa518f15d62b03d87a37588bc-54aa8e789e001ea43307d9ceb09eeb6f2031f2c4/review.md) · `07fc2a630ee9` → `54aa8e789e00` · [Plan](../../verification/projects/spring-projects/spring-boot/52206/07fc2a630ee9da4fa518f15d62b03d87a37588bc-54aa8e789e001ea43307d9ceb09eeb6f2031f2c4/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52206/07fc2a630ee9da4fa518f15d62b03d87a37588bc-54aa8e789e001ea43307d9ceb09eeb6f2031f2c4/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52206/07fc2a630ee9da4fa518f15d62b03d87a37588bc-54aa8e789e001ea43307d9ceb09eeb6f2031f2c4/runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52206/07fc2a630ee9da4fa518f15d62b03d87a37588bc-54aa8e789e001ea43307d9ceb09eeb6f2031f2c4/runs/20261214-201315-spring-03-boot-obser-b02-c6453378/runtime.json)

The first three rows call `isValid`, `ofIfValid` and `of` separately. Counts and elements come from the parsed name in `Form.ORIGINAL`.

| Row | Input | Parent | Landing |
|---|---|---|---|
| B02.1 | `foo[` | Valid, both parsers return one element `foo` | Invalid, null, exception for `[` |
| B02.2 | `[` | Valid, both parsers return a non-null empty name | Invalid, null, exception for `[` |
| B02.3 · Control | `foo[0]` | Valid, two elements, numeric index `0` last | Valid, two elements, numeric index `0` last |
| B02.4 | Append `foo[` to `app` | Two elements `app` and `foo` | Exception for `[` |

Each rejection by `of` or `append` was an `InvalidConfigurationPropertyNameException` naming the input, with the sole invalid character U+005B and a null cause. After append, the original receiver still rendered as `app` with one element on each JVM.

**Scope and reuse.** Fresh string inputs and receiver. No earlier caller or verdict was reused. Lenient adaptation and other malformed names remain outside the comparison.

## B03 · The trailing space is part of the key

[#52989 review](../../verification/projects/spring-projects/spring-boot/52989/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b-a5a20ef7269b31a92eac23ff946ac61460006bb1/review.md) · `0274313ccd4e` → `a5a20ef7269b` · [Plan](../../verification/projects/spring-projects/spring-boot/52989/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b-a5a20ef7269b31a92eac23ff946ac61460006bb1/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52989/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b-a5a20ef7269b31a92eac23ff946ac61460006bb1/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52989/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b-a5a20ef7269b31a92eac23ff946ac61460006bb1/runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52989/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b-a5a20ef7269b31a92eac23ff946ac61460006bb1/runs/20261214-201315-spring-03-boot-obser-b03-4a7552da/runtime.json)

The two assignments set `plain` to `first` and a second spelling to `second`. Each cell gives the lookup for `plain` followed by the lookup for `plain` with one final space. Every load returned one source. The JDK reader consumed the same bytes.

| Row | Second spelling and order | Parent | Landing | JDK on both |
|---|---|---|---|---|
| B03.1 | Backslash and space, original order | `second, null` | `first, second` | `first, second` |
| B03.2 | Same two lines reversed | `first, null` | `first, second` | `first, second` |
| B03.3 · Control | Unescaped space, original order | `second, null` | `second, null` | `second, null` |
| B03.4 | Six literal characters `\u0020` | `second, null` | `first, second` | `first, second` |

Reversing the lines switched the surviving value on the parent. The landing kept both escaped keys distinct and still treated an unescaped space as padding. The Unicode spelling used explicit bytes to avoid Java source translation.

**Scope and reuse.** EW-1 uses the shared [byte-array loader](../../verification/projects/spring-projects/spring-boot/52989/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b-a5a20ef7269b31a92eac23ff946ac61460006bb1/public/caller/PropertyFixture.java) at `4f823df01b6f`. Neither runtime exposed the upstream test fixture to the loader. Its [separate placement check](../../verification/projects/spring-projects/spring-boot/52989/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b-a5a20ef7269b31a92eac23ff946ac61460006bb1/evidence-notes.md) covers the pinned blobs, test consumer, transplant and production JAR inventories. The original classifier still lists `subject-54c12695335f` as open. List expansion and XML resources were outside the caller.

## B04 · A document boundary and the next value’s origin

[#52657 review](../../verification/projects/spring-projects/spring-boot/52657/574496a65b73da4589fee7e42929e213fb85d4f9-3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/review.md) · `574496a65b73` → `3b8d0143a891` · [Plan](../../verification/projects/spring-projects/spring-boot/52657/574496a65b73da4589fee7e42929e213fb85d4f9-3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52657/574496a65b73da4589fee7e42929e213fb85d4f9-3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52657/574496a65b73da4589fee7e42929e213fb85d4f9-3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52657/574496a65b73da4589fee7e42929e213fb85d4f9-3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/runs/20261214-201315-spring-03-boot-obser-b04-e660be59/runtime.json)

Every load used three physical lines separated by LF. The caller read `a` and then `b` in every source. The lists below show the only present key in each source, in return order. Each value equals its key.

| Row | Separator and next line | Parent | Landing |
|---|---|---|---|
| B04.1 | One space after `#---`, two before `b=b` | `[a]` | `[a, b]` |
| B04.2 | Swap the assignments only | `[b]` | `[b, a]` |
| B04.3 · Control | Remove the space after `#---` | `[a, b]` | `[a, b]` |
| B04.4 | Keep the separator space and remove the indentation | `[a, b]`, origin `3:9` | `[a, b]`, origin `3:3` |

The value of `b` in the last row starts after `b=` at the third character of line three. Both revisions exposed the value. Only the landing reported that one-based position through `OriginLookup` and `TextResourceOrigin`.

**Scope and reuse.** EW-1 uses the same [byte-array loader](../../verification/projects/spring-projects/spring-boot/52657/574496a65b73da4589fee7e42929e213fb85d4f9-3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/public/caller/PropertyFixture.java) at `4f823df01b6f` as B03. The two cases built their own deployments. No verdict transferred. Other separator spellings, line endings and encodings remain open.

## B05 · Microseconds at the signed limits

[#52557 review](../../verification/projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/review.md) · `7c1bef5e4d7d` → `9ef5b48b9a07` · [Plan](../../verification/projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/runtime.json)

| Row | Duration | Parent | Landing |
|---|---|---|---|
| B05.1 | Long maximum in microseconds | Overflow | `9223372036854775807us` |
| B05.2 | Long minimum in microseconds | Overflow | `-9223372036854775808us` |
| B05.3 · Control | −1,999 ns | `-1us` | `-1us` |
| B05.4 | Maximum plus 999 ns, then maximum plus 1,000 ns | Both prints overflowed | First printed the maximum and parsed back to the original endpoint. Second overflowed. |

Every overflow was an `ArithmeticException` with a null cause during printing. For the two adjacent probes, integer division of `1000 × (2^63 − 1) + delta` by 1,000 yields the maximum for delta 999 and one beyond it for delta 1,000. Each addition starts from the original endpoint. The negative control checks truncation toward zero.

**Scope and reuse.** Fresh JDK durations. No earlier caller or verdict was reused. The arithmetic explains the chosen inputs. JVM evidence covers these probes only and leaves other counts and units open.

## B06 · A decoded colon becomes a separator

[#52528 review](../../verification/projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/review.md) · `26538599508a` → `a8113be3b9b1` · [Plan](../../verification/projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/runtime.json)

**B06.5 · Remaining defect.** The valid input `{"a\u003Ab":"v"}` asks for one key `a:b` with value `v`. The parent returned a map but changed the key. The landing threw before it returned a map. The other four rows exercise values and do not settle property names.

| Row | JSON input | Parent | Landing |
|---|---|---|---|
| B06.1 | `{"a":"x\u0026y"}` | `xu0026y` | `x&y` |
| B06.2 | `{"a":"x\ny"}` | `xny` | `x`, LF, `y` |
| B06.3 · Control | `{"a":"x&y"}` | `x&y` | `x&y` |
| B06.4 | `{"outer":{"a":"x\u005Cny"}}` | `xu005Cny` | Four characters, `x`, backslash, `n`, `y` |
| B06.5 | `{"a\u003Ab":"v"}` | Sole key `au003Ab` maps to `v`. Lookup of `a:b` returns null. | `JsonParseException` caused by `IllegalStateException` |

The returned scalars were Java strings. The nested observation distinguishes one decoding pass from an extra pass that would produce a newline. [Reproduction and code path](../../verification/projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/evidence-notes.md)

**Scope and reuse.** A fresh caller constructs the backslashes at runtime and selects `BasicJsonParser` directly. No earlier caller or verdict was reused. Other parsers, other key syntax and non-string values remain open.

## B07 · Distinct resource wrappers in a map

[#52205 review](../../verification/projects/spring-projects/spring-boot/52205/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979-a9060ac592051d4fc91a164af81a79696d29f087/review.md) · `42b182259cc6` → `a9060ac59205` · [Plan](../../verification/projects/spring-projects/spring-boot/52205/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979-a9060ac592051d4fc91a164af81a79696d29f087/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52205/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979-a9060ac592051d4fc91a164af81a79696d29f087/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52205/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979-a9060ac592051d4fc91a164af81a79696d29f087/runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52205/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979-a9060ac592051d4fc91a164af81a79696d29f087/runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/runtime.json)

The caller never opened `one.txt`. It wrapped the same `ClassPathResource` twice with the same enum origin except in the control. The wrappers were distinct on every call.

| Row | Operation | Parent | Landing |
|---|---|---|---|
| B07.1 | `a.equals(b)` | False, equal hashes | True, equal hashes |
| B07.2 | `b.equals(a)` | False, equal hashes | True, equal hashes |
| B07.3 · Control | Use different origins | False in both directions | False in both directions |
| B07.4 | Put `old` via a, then `new` via b | Second put returned null, size 2, reads `old` and `new` | Second put returned `old`, size 1, both reads `new` |

The hashes already matched before the change. The map exposed the consequence of the equality decision.

**Scope and reuse.** Fresh enum and wrapper fixture. No earlier caller or verdict was reused. Both wrappers were non-writable and used the same class loader.

## B08 · Complete MIME copies and a stale lazy view

[#52282 review](../../verification/projects/spring-projects/spring-boot/52282/6e3602f4a3d208d15e48e250d28653c85d324d76-aaca41eb4262b0570d610d97e30857fb3cb17089/review.md) · `6e3602f4a3d2` → `aaca41eb4262` · [Plan](../../verification/projects/spring-projects/spring-boot/52282/6e3602f4a3d208d15e48e250d28653c85d324d76-aaca41eb4262b0570d610d97e30857fb3cb17089/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52282/6e3602f4a3d208d15e48e250d28653c85d324d76-aaca41eb4262b0570d610d97e30857fb3cb17089/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52282/6e3602f4a3d208d15e48e250d28653c85d324d76-aaca41eb4262b0570d610d97e30857fb3cb17089/runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52282/6e3602f4a3d208d15e48e250d28653c85d324d76-aaca41eb4262b0570d610d97e30857fb3cb17089/runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/runtime.json)

**B08.5 · Remaining defect under live view semantics.** The owner changed from `text/html` to `text/x-demo` on both revisions. The view missed the initial entry on the parent and missed the update on the landing. The original default remained `text/html`. [Table provenance and reproduction](../../verification/projects/spring-projects/spring-boot/52282/6e3602f4a3d208d15e48e250d28653c85d324d76-aaca41eb4262b0570d610d97e30857fb3cb17089/evidence-notes.md)

| Row | Operation | Parent | Landing |
|---|---|---|---|
| B08.1 | Default equals copy | HTML absent, 0 entries, false | `text/html`, 1,021 entries, true |
| B08.2 | Copy equals default | HTML absent, 0 entries, true | `text/html`, 1,021 entries, true |
| B08.3 · Control | Copy one eager mapping | `text/html`, 1 entry, equal both ways | `text/html`, 1 entry, equal both ways |
| B08.4 | Replace HTML on the copy | Previous value null | Previous value `text/html` |
| B08.5 | Read an unmodifiable view before and after updating its lazy owner | null, then `text/x-demo` | `text/html` twice |

In B08.1 and B08.2, the original matched every packaged mapping on both sides. Only the landed copies did. In B08.4 the modified copy returned `text/x-demo` on each side without changing the original. In B08.5 the owner's write returned `text/html` on each revision.

**Scope and reuse.** Fresh JVM per row and the web-server module’s own table. No earlier caller or verdict was reused. The view question concerns one write on one thread. Snapshot semantics would change the interpretation of the landed second read.

## B09 · Arrival order and eviction at capacity two

[#52991 review](../../verification/projects/spring-projects/spring-boot/52991/a5a20ef7269b31a92eac23ff946ac61460006bb1-19fc0da6f84960233224b687af77b8e6fc2c49cd/review.md) · `a5a20ef7269b` → `19fc0da6f849` · [Plan](../../verification/projects/spring-projects/spring-boot/52991/a5a20ef7269b31a92eac23ff946ac61460006bb1-19fc0da6f84960233224b687af77b8e6fc2c49cd/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52991/a5a20ef7269b31a92eac23ff946ac61460006bb1-19fc0da6f84960233224b687af77b8e6fc2c49cd/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52991/a5a20ef7269b31a92eac23ff946ac61460006bb1-19fc0da6f84960233224b687af77b8e6fc2c49cd/runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52991/a5a20ef7269b31a92eac23ff946ac61460006bb1-19fc0da6f84960233224b687af77b8e6fc2c49cd/runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/runtime.json)

A, B and C stand for GET, POST and DELETE. All three exchanges have timestamp `Instant.EPOCH`, the same URI and a 200 response. The first three rows show the method order after the first two additions and any switch, then after adding C.

| Row | Input | Parent | Landing |
|---|---|---|---|
| B09.1 | A, B, switch to chronological | `[B,A]` then `[A,C]` | `[A,B]` then `[B,C]` |
| B09.2 | B, A, switch to chronological | `[A,B]` then `[B,C]` | `[B,A]` then `[A,C]` |
| B09.3 · Control | A, B, keep default direction | `[B,A]` then `[C,B]` | `[B,A]` then `[C,B]` |
| B09.4 | Repeat B09.1, then select reverse twice | `[A,C]` twice | `[C,B]` twice |

In B09.4 the snapshot saved before the switch was `[B,A]` both when acquired and after the last call. Reapplying the same setting left the order alone. In both insertion orders, the landing evicted the oldest exchange.

**Scope and reuse.** Fresh public exchanges and in-memory repository. No earlier caller or verdict was reused. Concurrency, other capacities and real traffic remain open.

## B10 · The final LF at the exact trace limit

[#52992 review](../../verification/projects/spring-projects/spring-boot/52992/dde2debdb0985a0e62e174c9c949cd356c2f8e24-0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/review.md) · `dde2debdb098` → `0274313ccd4e` · [Plan](../../verification/projects/spring-projects/spring-boot/52992/dde2debdb0985a0e62e174c9c949cd356c2f8e24-0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52992/dde2debdb0985a0e62e174c9c949cd356c2f8e24-0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52992/dde2debdb0985a0e62e174c9c949cd356c2f8e24-0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52992/dde2debdb0985a0e62e174c9c949cd356c2f8e24-0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/runs/20261214-201315-spring-03-boot-obser-b10-e9353a05/runtime.json)

The input was one exception with one synthetic frame, fixed formatters and LF separators. The notation below shows a tab as `\t` and LF as `\n`. Each denotes a single character.

| Row | Maximum length | Parent | Landing |
|---|---:|---|---|
| B10.1 | 15 | `head\n\tat fra...` | `head\n\tat frame\n` |
| B10.2 | 14 | `head\n\tat fr...` | `head\n\tat fr...` |
| B10.3 · Control | 18 | `head\n\tat frame\n` | `head\n\tat frame\n` |
| B10.4 | 8 | `head\n` through both entries | `head\n...` through both entries |
| B10.5 | 2 | Accepted, empty string on printing | `IllegalArgumentException` with null cause at configuration |

The two 15-character outputs have the same length. Comparing every character distinguishes the complete second line from the omitted suffix. At eight, the string-returning call and a fresh `StringBuilder` agreed.

**Scope and reuse.** Fresh exception and frame. No earlier caller or verdict was reused. Other line separators, suppressed exceptions, nested causes and multiple frames remain open.

## Inputs, attempts and limits

[Commission](spring-03-boot.md) · [Ordered comparisons](../../verification/project-submissions/07b1f12dce389089880288974a35cefca59889f4ce64fcfc2f7c6e7dab9ffbce/f091ceab9a810a3d251a1ece9988c2c3a4b776fd1cafd7a5fd31ae59463cf282.json) · [Setup](../../verification/setups/spring-03-boot/setup-record.md) · [Input lock](../../verification/setups/spring-03-boot/input-lock.json) · [Caller manifest](../../verification/experiments/spring-03-boot/observations.manifest.json) · [Job history](../../verification/batches/spring-03-boot-observations.json)

All ten source decisions at `ea1fdf2614be` match the brief’s SHA-256 values. Each supplied parent is the merge’s first parent. B02 and B08 were shallow boundaries in the mirror, so those checks used the parent fields of the raw commit object. Both trees matched the input lock in every case. The 18 distinct commits were unsigned and pinned by Git object ID.

The [Spring Boot profile](../../jobs/profiles/spring-projects/spring-boot.json) at `3aff3aa005fa` supplied the conditional Gradle exclusion. Each side recorded the exclusion of the build plugins’ own `:buildSrc:test` task. The upstream module tests ran on both sides. The wrapper chose Gradle 9.9.2 for B01, B03, B09 and B10, 9.9.1 for B04 and 9.8.1 for the rest. B02, B04, B07 and B08 used the Spring Framework, Micrometer and Reactor snapshots supplied at setup. The external dependencies matched by digest and position within each pair. Historical CI could have resolved other snapshot bytes.

| Case | Setup tests passed on parent | On landing | Landed tests or resources transplanted onto parent, failures | Launch entries per side |
|---|---:|---:|---:|---:|
| B01 | 27 | 28 | 1 | 34 |
| B02 | 87 | 91 | 3 | 34 |
| B03 | 45 | 45 | 1 | 34 |
| B04 | 43 | 45 | 2 | 34 |
| B05 | 33 | 46 | 4 | 34 |
| B06 | 128 | 140 | 4 | 34 |
| B07 | 21 | 21 | 1 | 34 |
| B08 | 21 | 24 | 3 | 18 |
| B09 | 2 | 3 | 1 | 92 |
| B10 | 23 | 33 | 7 | 34 |
| **Total** | **430** | **476** | **27** | **382** |

The [setup jobs](../../verification/batches/spring-03-boot.json) separate each unmodified build from the transplant. The 27 failures show what the upstream regressions distinguished on the old code. All ten setup jobs passed. The public callers have their own controls, inputs and evidence.

The eight core cases used `core/spring-boot`. B08 used `module/spring-boot-web-server` and three sibling modules. B09 used `module/spring-boot-actuator` and two siblings. Of 10,282 corresponding members across 15 archive pairs, 30 changed in content, all class files. There were no additions or removals. The archive comparison describes the build output. It gives no branch coverage measure.

### What the shared revisions establish

- B04’s landing and B03’s parent contain the same loader source blob `6d97623efcef7236afdda4c3de0dfd0d9e7f7256` and matching loader, reader and document class bytes. Their full modules and dependencies differ. Both copies of the EW-1 fixture have SHA-256 `34cae065541328cc8c655a1f7a5503294d0a0c815d022fd074b9b6660c021d48`.
- B10’s landing is B03’s parent. The 34 ordered launch digests agree. B03’s landing is B09’s parent. The same Boot core JAR appeared in both builds, with different surrounding classpaths.

The plans and caller sources at `4f823df01b6f` precede measurement. Each job rebuilt the pinned artifacts offline and compiled its caller once against the landing. Both revisions used the same compiled caller. The launcher started a fresh Eclipse Temurin 25.0.5+8-LTS JVM for each row and revision. Within a row only the registered history retained state.

### Checks on the evidence

All ten caller jobs passed on their first attempts. All rebuilt project JARs matched the setup bytes. The audit reopened the ten reviews by PR and landing, checked the 30 collector outputs, rebuilt each measurement key and compared the 764 ordered classpath entries. Repeating publication in private directories reproduced each review. All ten preparations rejected an altered observation file. On each pair, changing either JDK role, swapping classpath entries or replacing the original module digest also failed validation.

In memory, each of 86 single-sided changes to an execution record disagreed with the independent observation record and was rejected. When both copies were changed together, each of 20 control substitutions left all its dependent claims open. Of 66 substitutions on other claims, 64 refuted their predictions. The two for B06.5 lost qualification and stayed open because the paired refutation rule only handles two return values. Its actual exception chain is recorded and matched on the untouched landing.

An independent check used integer arithmetic for the duration probes, Python’s JSON reader for the exact five JSON texts, an arrival-order list for exchange eviction and the complete 15-character string for the trace limits. The scalar JSON values agreed on the landing. The escaped name gave the independent reader a single key `a:b` and the value `v`. The [upstream defect register](../../verification/findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report) records this lookup failure in entry 33.

Reopen the ordered results with the following command.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/07b1f12dce389089880288974a35cefca59889f4ce64fcfc2f7c6e7dab9ffbce/f091ceab9a810a3d251a1ece9988c2c3a4b776fd1cafd7a5fd31ae59463cf282.json
```

## Stopping point

Reached for all ten comparisons and all 43 registered histories. The ordered report counts ten covered primary outcomes and 43 established finite predictions. There were zero unexpected differences and zero strict proofs. B06.5 and B08.5 matched predictions of problems. No claim awaits a measurement retry.

The source classifier counts nine fully classified comparisons and one with an open subject. That subject is the B03 test resource. Its original classification would need a byte-preserving packaging check in the classifier to change on a new assessment. The separate placement evidence above leaves the frozen decision intact. The only outstanding maintainer interpretation concerns B08.5. No result extends to later Spring Boot versions, other JDKs or untested inputs.
