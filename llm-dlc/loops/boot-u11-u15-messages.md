# Spring Boot U11–U15 · Message sources and property files

**5 merged pull requests · 21 claims · spring-projects/spring-boot**

## Objective

Determine which message or property reaches the application when a filename contains a space, a file selects an encoding, or punctuation has two possible meanings. Distinguish activation of the source from the value it ultimately returns.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U11** | [#51484](https://github.com/spring-projects/spring-boot/pull/51484) | Reuse Boot’s message settings with a custom message source |
| **U12** | [#52872](https://github.com/spring-projects/spring-boot/pull/52872) | Find a message bundle whose filename contains a space |
| **U13** | [#52829](https://github.com/spring-projects/spring-boot/pull/52829) | Decode common messages with the selected charset |
| **U14** | [#52180](https://github.com/spring-projects/spring-boot/pull/52180) | Keep an unmatched closing brace literal during message lookup |
| **U15** | [#52270](https://github.com/spring-projects/spring-boot/pull/52270) | Keep the first property after a comment ending in a backslash |

## Setup and shared fixtures

Give each context its own class loader, locale and resource root. Write property resources with the encoding specified in the case. Record the bytes, requested key and selected source alongside the result. Keep validation-provider interpolation separate from resource loading.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1, EW-2 and EW-3.** Prepare one resource root and message lookup adapter for U11–U13. U11 and U12 can share the auto-configuration harness. U11 and U13 can share the resource-based source and ordered properties. On a revision without the new configurer, use the existing supported path for the baseline and record API availability separately.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U11 · spring-projects/spring-boot#51484 — Reuse Boot’s message settings with a custom message source

Applications providing their own resource-based message source can obtain a configurer and explicitly apply `spring.messages` settings. Boot still backs off from replacing the user bean.

**Merged [#51484](https://github.com/spring-projects/spring-boot/pull/51484)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/2772023050341e293af9fc38b53115e810aa5cfb...4e534dd80e6c8ea0eb354f782bae31dc2028fb00) · [Routing](#comparison-index)

Parent `2772023050341e293af9fc38b53115e810aa5cfb` → landed `4e534dd80e6c8ea0eb354f782bae31dc2028fb00`

**Public scenario.** Put `proof/a.properties` and `proof/b.properties` on the classpath with `greeting=Alpha` and `greeting=Bravo` respectively. Use `ApplicationContextRunner` with `AutoConfigurations.of(MessageSourceAutoConfiguration.class)`, `spring.messages.basename=proof/a,proof/b` and `spring.messages.use-code-as-default-message=true`. Supply a fresh `ReloadableResourceBundleMessageSource` as `messageSource` with no basenames. After refresh verify its identity, look up the new configurer by type if available, and explicitly call `configure(source)` before the first lookup. Use `context.getMessage(code, null, Locale.ROOT)` without an explicit default. Use a classpath-backed resource loader on the custom source for the unprefixed basenames and verify both resources resolve before the message lookup.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U11.1 · Intent | Look up `greeting` with `proof/a,proof/b`. | Parent lacks the configurer and the untouched source throws `NoSuchMessageException` → merge provides one configurer and returns `Alpha`. The supplied source remains installed on both. | Issue #20791 asks to opt a custom source into Boot’s settings. The first bundle supplies `Alpha` for this key. | The merge replaces the bean, offers no configurer or returns anything other than `Alpha`. |
| U11.2 · Variation | Reverse only the basename order to `proof/b,proof/a` in a new context. | Parent still lacks the configurer and throws → merge returns `Bravo`. | The first matching basename wins when both resources define a key. Reversing precedence changes that winner. | The merged lookup still returns `Alpha` or fails to resolve the key. |
| U11.3 · Control | Omit the user source and let Boot create the default with the original basename order. Read `greeting`. | Both expose a `ResourceBundleMessageSource` and return `Alpha`. | Both properties files are available to the standard loader and the first defines the selected text. | The default source disappears or resolves `Bravo` on either revision. |
| U11.4 · Challenge | In the original custom context, follow `greeting` with `getMessage("unlisted", null, Locale.ROOT)`. | Parent throws `NoSuchMessageException` → merge returns the literal `unlisted`. | Neither file contains this key. The explicitly enabled code-as-default policy is independent of bundle selection. | The merge resolves ordinary messages but still throws for a missing key. |

**Evidence and limits.** Issue #20791 describes losing property configuration when supplying a source. The landed tests cover configurer availability, internal settings and use of a custom configurer. The conflicting messages and fallback read are public predictions. A bean count alone cannot establish which settings took effect.

**Technical notes.** Use `core/spring-boot-autoconfigure`, Spring Context and Boot's test runner. To keep the caller loadable on both pins, resolve `org.springframework.boot.autoconfigure.context.ResourceBasedMessageSourceConfigurer` by name and invoke its public `configure(AbstractResourceBasedMessageSource)` only when present. Record type absence separately from a missing bean or failed invocation. The classpath files should remain visible through the context’s resource loader.

**Earlier work and fixture.** `examples/595-boot-indexed-message-bundles` — EW-1 through EW-3 add an application-owned source, ordered basenames and a second lookup of a missing key.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/2772023050341e293af9fc38b53115e810aa5cfb/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/MessageSourceAutoConfiguration.java) · [MessageSourceAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/4e534dd80e6c8ea0eb354f782bae31dc2028fb00/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/MessageSourceAutoConfiguration.java) · [MessageSourceAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/4e534dd80e6c8ea0eb354f782bae31dc2028fb00/core/spring-boot-autoconfigure/src/test/java/org/springframework/boot/autoconfigure/context/MessageSourceAutoConfigurationTests.java) · [core/spring-boot-autoconfigure/build.gradle](https://github.com/spring-projects/spring-boot/blob/4e534dd80e6c8ea0eb354f782bae31dc2028fb00/core/spring-boot-autoconfigure/build.gradle) · [Related #20791](https://github.com/spring-projects/spring-boot/issues/20791) · [ResourceBasedMessageSourceConfigurer.java](https://github.com/spring-projects/spring-boot/blob/4e534dd80e6c8ea0eb354f782bae31dc2028fb00/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/ResourceBasedMessageSourceConfigurer.java)

**Implementation Git blobs.** `942dffed95c219adb6cb4d9ea207fdbcf065b95c` → `bf0d706849f9d462be0eada4fddfed3a0551602d`

## U12 · spring-projects/spring-boot#52872 — Find a message bundle whose filename contains a space

A space inside a bundle name belongs to the resource path. Trimming a comma-separated list should preserve that space so the application can load its messages.

**Merged [#52872](https://github.com/spring-projects/spring-boot/pull/52872)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/bc329b57d1dde87e4af07c516e1ce8a8143e5077...a28cc138eea239e9a3a400043e3bbf78d499f7bd) · [Routing](#comparison-index)

Parent `bc329b57d1dde87e4af07c516e1ce8a8143e5077` → landed `a28cc138eea239e9a3a400043e3bbf78d499f7bd`

**Public scenario.** Start an `ApplicationContextRunner` with `AutoConfigurations.of(MessageSourceAutoConfiguration.class)` and `spring.messages.basename=test/my messages, test/other`. Supply only `test/my messages.properties` containing `foo=bar`. Check whether the bean named `messageSource` is a `ResourceBundleMessageSource`, then call `context.getMessage("foo", null, "missing", Locale.UK)`. Each row uses a fresh context.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U12.1 · Intent | Only the spaced file exists, first in the list. | `(false, missing)` → `(true, bar)` | The resource path matches the first token literally. Removing the space targets a nonexistent file. | The merge falls back to `missing` or never activates the bundle source. |
| U12.2 · Variation | Reverse only the basename order to `test/other, test/my messages`. | `(false, missing)` → `(true, bar)` | The missing first choice supplies no value. The second token still names the same file. | The merge finds the bundle only when listed first. |
| U12.3 · Control | Use the single basename `test/plain` with `test/plain.properties` containing `foo=bar`. | Both return `(true, bar)`. | An ordinary basename and its physical file agree under either whitespace rule. | Either context uses the default message. |
| U12.4 · Challenge | Keep the original list and add `test/other.properties` containing `foo=other` and `extra=second`. Read `foo`, then `extra` with the same fallback. | Both activate the bundle source and return `[bar, second]` in that order. | The plain file suffices to activate either revision. Bundle lookup prefers the first matching key and continues for a key absent there. | `foo` resolves to `other`, or `extra` is lost. |

**Evidence and limits.** The report explains why deleting interior spaces prevents activation. The landed test resolves `foo` from a spaced path. Reversal and competition between bundles are predictions. A generic `MessageSource` check can pass when the context supplies its default delegating source.

**Technical notes.** Use `spring-boot-autoconfigure` and Boot’s context runner with isolated classpath resources. Give each resource set a fresh class loader because the condition caches matches by loader and basename. Exclude user message sources, localized variants and a `test/mymessages.properties` alias.

**Earlier work and fixture.** `examples/601-boot-isolated-message-loaders` — EW-1 and EW-3 need the isolated loader. Preserve spaces inside a name while varying the precedence of two bundles.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/bc329b57d1dde87e4af07c516e1ce8a8143e5077/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/MessageSourceAutoConfiguration.java) · [MessageSourceAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/a28cc138eea239e9a3a400043e3bbf78d499f7bd/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/MessageSourceAutoConfiguration.java) · [MessageSourceAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/a28cc138eea239e9a3a400043e3bbf78d499f7bd/core/spring-boot-autoconfigure/src/test/java/org/springframework/boot/autoconfigure/context/MessageSourceAutoConfigurationTests.java) · [core/spring-boot-autoconfigure/build.gradle](https://github.com/spring-projects/spring-boot/blob/a28cc138eea239e9a3a400043e3bbf78d499f7bd/core/spring-boot-autoconfigure/build.gradle)

**Implementation Git blobs.** `b983370c33bad1ef660c15c769fb582511de1723` → `7564c06ceef9e7896a4fb91ead2cf0bd922e9b4c`

## U13 · spring-projects/spring-boot#52829 — Decode common messages with the selected charset

Applications that load common message files should get the same character decoding they requested for resource bundles, including when a later file replaces a key.

**Merged [#52829](https://github.com/spring-projects/spring-boot/pull/52829)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/bab1d6ef59066459ced0ed18b5620d5d13374fc8...00eb79cfdf1e23790a25f63ecfd64ff4123bd8de) · [Routing](#comparison-index)

Parent `bab1d6ef59066459ced0ed18b5620d5d13374fc8` → landed `00eb79cfdf1e23790a25f63ecfd64ff4123bd8de`

**Public scenario.** Create `MessageSourceProperties`, call `setBasename(List.of())`, set UTF-8 and use `setCommonMessages` with two `ByteArrayResource` instances A and B. Encode `k=é` in A and `k=ö` in B with UTF-8. Run `new ResourceBasedMessageSourceConfigurer(properties).configure(source)` on a fresh `ResourceBundleMessageSource`. Read `source.getMessage("k", null, "missing", Locale.UK)` and compare the actual Unicode characters.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U13.1 · Intent | Configure `[A, B]` and read `k`. | `U+00C3 U+00B6` → `ö` | B overwrites A. Decoding B’s UTF-8 value as Latin-1 yields two characters, while UTF-8 yields one. | The merge returns two characters, `é` or a fallback. |
| U13.2 · Variation | Reverse only the common file order to `[B, A]`. | `U+00C3 U+00A9` → `é` | A now supplies the last definition. The expected character is the string used to encode A. | The last file loses or the merged text is garbled. |
| U13.3 · Control | Configure ISO-8859-1 and supply a single resource encoded in ISO-8859-1 with `k=ö`. | Both return `ö`. | The explicit charset agrees with the legacy properties reader. | Either revision returns a replacement character or fails to load. |
| U13.4 · Challenge | Set `windows-1252`, supply `k=€` encoded in that charset, then read `k` for `Locale.UK` and `Locale.JAPAN`. | Before, each returns `U+0080`. After, each returns `€`. | The Windows code page decodes the euro sign differently from Latin-1 and UTF-8. Common messages are independent of locale. | The merge assumes UTF-8 for every charset or changes the answer with locale. |
| U13.5 · Remaining defect | Configure a single ASCII `k=old` resource, read `k`, then call `setCommonMessages(null)` and configure the same source again. Read `k` a second time. | `[old, missing]` → `[old, old]` predicted. Reconfiguration may leave a stale key. | The parent explicitly applies the cleared value. The merged [property mapper](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot/src/main/java/org/springframework/boot/context/properties/PropertyMapper.java) skips nulls. A fresh source with no resources has no such key. | The second merged read falls back to `missing`, or the parent also retains `old`. |

**Evidence and limits.** The report describes garbled Swedish text and the landed context test reads a UTF-8 common message. The ordered files, alternative charset and reused source are predictions. The last row is a compatibility risk because the configurer does not explicitly promise reset semantics. An ASCII-only success cannot establish the selected decoder.

**Technical notes.** Use the public configurer in `spring-boot-autoconfigure` with Spring Context and Spring Core. Plain property resources keep this independent of auto-configuration activation and ordinary bundle precedence. Include the JDK `windows-1252` charset for the challenge.

**Earlier work and fixture.** `examples/595-boot-indexed-message-bundles` — EW-2 and EW-3 add overlapping common properties with an explicit charset and the same source across reconfiguration.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/bab1d6ef59066459ced0ed18b5620d5d13374fc8/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/ResourceBasedMessageSourceConfigurer.java) · [ResourceBasedMessageSourceConfigurer.java](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/ResourceBasedMessageSourceConfigurer.java) · [MessageSourceAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot-autoconfigure/src/test/java/org/springframework/boot/autoconfigure/context/MessageSourceAutoConfigurationTests.java) · [core/spring-boot-autoconfigure/build.gradle](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot-autoconfigure/build.gradle)

**Implementation Git blobs.** `2a1598da9ef2ec206bcdce943977b959b2abd568` → `b97c5a6dbfdb05eb8489bbfaa0886a6ff730441f`

## U14 · spring-projects/spring-boot#52180 — Keep an unmatched closing brace literal during message lookup

A message resolved from a balanced parameter should retain a trailing unmatched brace even when the resolved text is itself a registered code.

**Merged [#52180](https://github.com/spring-projects/spring-boot/pull/52180)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/a6332d94a1f07bbe302db96c7e03022f95f238c9...14793c32c8e17333b38dbc52b751054ed1ad0951) · [Routing](#comparison-index)

Parent `a6332d94a1f07bbe302db96c7e03022f95f238c9` → landed `14793c32c8e17333b38dbc52b751054ed1ad0951`

**Public scenario.** Register English messages `top` → `other` and `other` → `otherValue` on a `StaticMessageSource`. Obtain `new MessageInterpolatorFactory(source).getObject()`. Call `interpolate(template, context, Locale.ENGLISH)` with a fixed Jakarta Validation interpolation context. Record the exact result or exception and compare the expected literal text with the same provider's default interpolator alone.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U14.1 · Intent | Interpolate `{top}}`. | `StringIndexOutOfBoundsException` → `other}`. | Only `{top}` is delimited. Its replacement is plain text and the final brace remains literal. | The merged call throws, drops the closing brace or expands `other` again. |
| U14.2 · Variation | Change only the registered value of `top` to `plain`, a code with no entry. | Both return `plain}`. | The same balanced parameter resolves and the trailing character still has no opener. | Either call removes the brace or fails despite the absence of a second matching code. |
| U14.3 · Control | Use the original source with the balanced template `{top}`. | Both return `other`. | The replacement contains no parameter delimiters. | Either call turns the bare result into `otherValue`. |
| U14.4 · Challenge | Pass `other}` directly to the original interpolator, with no first replacement. | `StringIndexOutOfBoundsException` → the exact literal `other}`. | The direct input is what the first legitimate replacement produces. Its bare registered name has no opening delimiter. | The merge handles the original template but throws on the direct text or resolves the bare name. |

**Evidence and limits.** The reporter and regression establish the exception and corrected result on Boot's internal wrapper with an identity delegate. The public factory and provider are an extension. Check provider-only interpolation of `other}` and `plain}` first to distinguish provider formatting from Boot's lookup. A balanced template alone cannot expose the error.

**Technical notes.** `core/spring-boot`, `org.springframework.boot.validation.MessageInterpolatorFactory` with Spring Context, Jakarta Validation and a common validation provider such as Hibernate Validator. Keep the provider and locale fixed on both sides. A stub `MessageInterpolator.Context` suffices for these literal messages.

**Earlier work and fixture.** `examples/595-boot-indexed-message-bundles` — Reuse explicit locale and key selection. Add a separate interpolator and a distinct fallback for validation messages.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/a6332d94a1f07bbe302db96c7e03022f95f238c9/core/spring-boot/src/main/java/org/springframework/boot/validation/MessageSourceMessageInterpolator.java) · [MessageSourceMessageInterpolator.java](https://github.com/spring-projects/spring-boot/blob/14793c32c8e17333b38dbc52b751054ed1ad0951/core/spring-boot/src/main/java/org/springframework/boot/validation/MessageSourceMessageInterpolator.java) · [MessageSourceMessageInterpolatorTests.java](https://github.com/spring-projects/spring-boot/blob/14793c32c8e17333b38dbc52b751054ed1ad0951/core/spring-boot/src/test/java/org/springframework/boot/validation/MessageSourceMessageInterpolatorTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/14793c32c8e17333b38dbc52b751054ed1ad0951/core/spring-boot/build.gradle) · [MessageInterpolatorFactory.java](https://github.com/spring-projects/spring-boot/blob/14793c32c8e17333b38dbc52b751054ed1ad0951/core/spring-boot/src/main/java/org/springframework/boot/validation/MessageInterpolatorFactory.java)

**Implementation Git blobs.** `3a7ea3dc092a2dc156ae5b11e7a96dc1511c6c6e` → `5b9eb917468521524cf664f53549e0187b3ec294`

## U15 · spring-projects/spring-boot#52270 — Keep the first property after a comment ending in a backslash

A physical comment line should terminate at its line break even when the final character is a backslash.

**Merged [#52270](https://github.com/spring-projects/spring-boot/pull/52270)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/01ab90a29820b1ab099b4b674eead68de4896b42...76427ff43040524ada8b8d14ff57d86dc62c51a7) · [Routing](#comparison-index)

Parent `01ab90a29820b1ab099b4b674eead68de4896b42` → landed `76427ff43040524ada8b8d14ff57d86dc62c51a7`

**Public scenario.** Create an ISO-8859-1 `ByteArrayResource` with three LF-separated lines, `#\`, `key=value` and `keep=ok`. The first line has exactly one backslash. Call `new PropertiesPropertySourceLoader().load("case", resource)`, count sources and read `getProperty("key")` and `getProperty("keep")` on the returned source. Independently load the same bytes through JDK `Properties.load`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U15.1 · Intent | Read the two properties following the comment. | One source with `(null, ok)` → one source with `(value, ok)` in lookup order. | JDK properties comments consume one physical line and both following assignments have complete keys and values. | The merged source loses `key`, changes `keep` or splits the document. |
| U15.2 · Variation | Reverse only the two assignment lines while keeping the lookup order fixed. | One source with `(value, null)` → one with `(value, ok)`. | If the first following line is being consumed, the missing value follows its position. | The parent still loses `key` or the merge loses the now-adjacent `keep`. |
| U15.3 · Control | Remove only the comment's backslash. | Both return one source with `(value, ok)`. | A bare comment marker clearly terminates at LF. | Either loader drops a property even here. |
| U15.4 · Challenge | Load `a=a`, `#---\` and `b=b` as three successive lines and read `a` then `b`. | One source with `(a, null)` → one with `(a, b)`. | A backslash after the three hyphens prevents a complete document separator. The JDK reader treats the entire middle line as a comment. | The merged loader produces two sources or consumes the final assignment. |

**Evidence and limits.** The PR reports the lost line with one assignment. The regression checks the internal document reader, including the separator-like comment. Propagation to the public property source and the reversed pair are predictions. A nonempty source alone can hide the missing first key.

**Technical notes.** `core/spring-boot`, `org.springframework.boot.env.PropertiesPropertySourceLoader` and Spring Core's `ByteArrayResource`. The resource has no XML filename. The extra assignment keeps a source available for observation on both revisions.

**Earlier work and fixture.** `examples/592-boot-properties-literal-keys` — Keep the public loader and property lookup. Supply the comment and following logical lines as one resource.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/01ab90a29820b1ab099b4b674eead68de4896b42/core/spring-boot/src/main/java/org/springframework/boot/env/OriginTrackedPropertiesLoader.java) · [OriginTrackedPropertiesLoader.java](https://github.com/spring-projects/spring-boot/blob/76427ff43040524ada8b8d14ff57d86dc62c51a7/core/spring-boot/src/main/java/org/springframework/boot/env/OriginTrackedPropertiesLoader.java) · [OriginTrackedPropertiesLoaderTests.java](https://github.com/spring-projects/spring-boot/blob/76427ff43040524ada8b8d14ff57d86dc62c51a7/core/spring-boot/src/test/java/org/springframework/boot/env/OriginTrackedPropertiesLoaderTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/76427ff43040524ada8b8d14ff57d86dc62c51a7/core/spring-boot/build.gradle) · [PropertiesPropertySourceLoader.java](https://github.com/spring-projects/spring-boot/blob/76427ff43040524ada8b8d14ff57d86dc62c51a7/core/spring-boot/src/main/java/org/springframework/boot/env/PropertiesPropertySourceLoader.java)

**Implementation Git blobs.** `3d264d7126cd8a74dfaa0444cc7b3ef68df9d7a3` → `27ad609a65cf633e3fdb8f8abea175f8692922d3`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U11 | `subject-af0190bfc1b8` | 4 | `1040c3fa4358d4486df015bf4dc6957151eee1e50afd7fbbf5994679ba4caa49` |
| U12 | `subject-af0190bfc1b8` | 2 | `84353ccaaec65e5a6cd70f53ac939d83f99013334cfa12e0f8151ca0e6c5a731` |
| U13 | `subject-af0190bfc1b8` | 2 | `d1a698a58ffe8bee260b6306502d37d790c4b6dc3212887307b4e2d76a6e9d62` |
| U14 | `subject-af0190bfc1b8` | 2 | `cfd0a22058e349cab7aac95eec824f7b6573a5cc7b7d1a5af4512cb3b8f52ba4` |
| U15 | `subject-af0190bfc1b8` | 2 | `b48b6ac663a8edb91ecdf804d311c645dedc437bced45aba790693aaf698ce9c` |

## Stopping point

Account for all five comparisons and all 21 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
