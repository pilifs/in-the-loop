> **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this page names `brief_queue.py prove`, which is no longer in the repository. See [`llm-dlc/retired.md#assembly-line`](../retired.md#assembly-line) for what replaced it and the last commit that has it.

# Spring Boot U11–U15 · Message sources and property files

**All five merges did what the brief predicted, on every row. One predicted difference is not a repair: after #52829 a message source keeps its common messages when the property is cleared and the source is configured again.** The callers ran 32 histories on both original revisions: the brief's 21 rows and eleven that this run added and registered with them, before any measurement. All 64 observations matched the registered predictions, the predicted failures included. Twenty-three histories changed and nine stayed the same, six of them independent controls. Of the brief's 21 rows, fourteen changed and seven stayed the same. Nothing differed unexpectedly.

| Finding | Parent | Landing | What it means |
|---|---|---|---|
| [U13.5 · Common messages after the property is cleared](#u13--common-messages-in-the-selected-charset) · `RC-1962e6ae62` | `old`, then `missing` | `old`, then `old` | The merge rewrote `configure` so that a null property calls no setter. Common messages from an earlier call then stay. An empty list still clears them on both builds. No document says which a second call owes, so this is a question of intent, introduced by this merge. Nobody has reported it upstream. |

One question for the maintainers is prepared and not filed ([what waits](#what-waits-for-the-watcher-or-the-user)).

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made, by judgment and not because a checker stopped ([why](#no-symbolic-attempt)).
- **Counterexample from a checker:** none.
- **Finite JVM observation:** all 32 rows on both sides. Four of the added rows cover a whole named finite set, each in one process a side: U12.6 (the eight ASCII whitespace characters other than the two line terminators, once and doubled inside a name), U13.7 (the 165 charsets of this JDK that carry a probe character), U14.6 (the 3,905 templates of one to five characters over five symbols) and U15.7 (726 documents around one comment line). A row about one input says nothing about its neighbours.
- **Open question:** one, raised by the registered row U13.5: what `configure` owes a message source it has configured before. No other was registered or raised by an observation. What each comparison leaves outside its evidence is listed under its *Scope and reuse*.

The brief asks which behavior changed as intended, which stayed fixed and which differed unexpectedly:

- **Changed as intended:** U11.1, U11.2 and U11.4, all of U12 but its control and U12.4, U13.1, U13.2, U13.4 and U13.7, U14.1, U14.4 and U14.6, and all of U15 but its control. In U11.5 and U11.6 the messages are the same on both sides and only the new configurer bean differs.
- **Changed as predicted, and not a repair:** U13.5.
- **Stayed fixed:** the six controls (U11.3, U12.3, U13.3, U13.6, U14.3, U15.3) and U12.4, U14.2 and U14.5.
- **Differed unexpectedly:** nothing.

Each table has its unchanged control in row three. The linked plan holds the full revisions, the claim boundaries, the falsifiers and the alternative each challenge can tell apart. The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

## U11 · Boot's message settings on an application's own source

[#51484 review](../../verification/projects/spring-projects/spring-boot/51484/2772023050341e293af9fc38b53115e810aa5cfb-4e534dd80e6c8ea0eb354f782bae31dc2028fb00/review.md) · `277202305034` → `4e534dd80e6c` · [Plan](../../verification/projects/spring-projects/spring-boot/51484/2772023050341e293af9fc38b53115e810aa5cfb-4e534dd80e6c8ea0eb354f782bae31dc2028fb00/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/51484/2772023050341e293af9fc38b53115e810aa5cfb-4e534dd80e6c8ea0eb354f782bae31dc2028fb00/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/51484/2772023050341e293af9fc38b53115e810aa5cfb-4e534dd80e6c8ea0eb354f782bae31dc2028fb00/runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/51484/2772023050341e293af9fc38b53115e810aa5cfb-4e534dd80e6c8ea0eb354f782bae31dc2028fb00/runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/runtime.json)

Each row starts a new `ApplicationContextRunner` with `MessageSourceAutoConfiguration`, over a class loader and a resource root of its own. The root holds `proof/a.properties` (`greeting=Alpha`) and `proof/b.properties` (`greeting=Bravo`). Every context sets `spring.messages.basename` as the row says and `spring.messages.use-code-as-default-message=true`, with `de_DE` as the default locale. The custom rows register the application's own `ReloadableResourceBundleMessageSource`, with no basenames, as the bean `messageSource`. Codes are read through the context with `Locale.ROOT` and no default text. The parent has no `ResourceBasedMessageSourceConfigurer` class. The caller therefore looks the type up by name and records three answers apart: whether the type exists, how many beans of it the context holds, and whether `configure` was called.

| Row | Context | Parent | Landing |
|---|---|---|---|
| U11.1 | Custom source, basenames `proof/a,proof/b`. Read `greeting` | No configurer type. `NoSuchMessageException` | One configurer bean, `configure` applied. `Alpha` |
| U11.2 | The same with `proof/b,proof/a` | No configurer type. `NoSuchMessageException` | One configurer bean, `configure` applied. `Bravo` |
| U11.3 · Control | No custom source, `proof/a,proof/b` | Boot's `ResourceBundleMessageSource`. `Alpha` | Boot's `ResourceBundleMessageSource`. `Alpha` |
| U11.4 | U11.1, then read `unlisted` | Both codes throw `NoSuchMessageException` | `Alpha`, then `unlisted` comes back as its own code |
| U11.5 · added | Custom source and no `configure` call. Read both codes | No configurer type. Both codes throw | One configurer bean, not called. Both codes throw |
| U11.6 · added | No custom source, basename `proof/none`. Read `greeting` | No configurer type. `DelegatingMessageSource`. Throws | One configurer bean. `DelegatingMessageSource`. Throws |

In every custom row the bean `messageSource` is the very object the application supplied, on both builds, and both bundle files resolve through its resource loader. The parent's failure is therefore a source nobody configured and not a missing file or a replaced bean. U11.4 asks whether the configurer carries more than the basenames: it does, since the missing code comes back as itself, which is the second property and not a bundle entry. U11.5 shows that the bean alone changes nothing: without the call, the landing's custom source answers as the parent's does. U11.6 shows that the landing offers the configurer even where no bundle file is found and Boot installs no source of its own.

**Scope and reuse.** The resource root, class loader and `ApplicationContextRunner` call of [`examples/595-boot-indexed-message-bundles`](../../examples/595-boot-indexed-message-bundles/caller/PublicCaller.java), as of `6b3d80f838e6`, are kept. The application's own source, two basenames that both define the key and the second lookup of a missing code are new. No observation or verdict of that example was reused. `Recorder.java` is new here and byte-identical in U11 to U15, and the context harness `MessageContexts.java` is new and byte-identical in U11 and U12 (EW-1 to EW-3). Outside the evidence: a configurer bean of the application's own, XML bundles, reloading, parent and child contexts, and locales other than the root.

## U12 · A bundle name with a space

[#52872 review](../../verification/projects/spring-projects/spring-boot/52872/bc329b57d1dde87e4af07c516e1ce8a8143e5077-a28cc138eea239e9a3a400043e3bbf78d499f7bd/review.md) · `bc329b57d1dd` → `a28cc138eea2` · [Plan](../../verification/projects/spring-projects/spring-boot/52872/bc329b57d1dde87e4af07c516e1ce8a8143e5077-a28cc138eea239e9a3a400043e3bbf78d499f7bd/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52872/bc329b57d1dde87e4af07c516e1ce8a8143e5077-a28cc138eea239e9a3a400043e3bbf78d499f7bd/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52872/bc329b57d1dde87e4af07c516e1ce8a8143e5077-a28cc138eea239e9a3a400043e3bbf78d499f7bd/runs/20261221-135850-boot-u11-u15-message-u12-6629738d/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52872/bc329b57d1dde87e4af07c516e1ce8a8143e5077-a28cc138eea239e9a3a400043e3bbf78d499f7bd/runs/20261221-135850-boot-u11-u15-message-u12-6629738d/runtime.json)

Each row starts a new context as in U11, over a root that holds the files the row names, and reads `foo` with the fallback text `missing` and `Locale.UK`. A context in which Boot installed no source still answers with the fallback. The caller therefore records the class of the bean `messageSource` beside the value: activation and value are two observations.

| Row | Files, and `spring.messages.basename` | Parent | Landing |
|---|---|---|---|
| U12.1 | `test/my messages.properties` (`foo=bar`). `test/my messages, test/other` | Not activated. `missing` | Activated. `bar` |
| U12.2 | The same file. `test/other, test/my messages` | Not activated. `missing` | Activated. `bar` |
| U12.3 · Control | `test/plain.properties` (`foo=bar`). `test/plain` | Activated. `bar` | Activated. `bar` |
| U12.4 | The spaced file and `test/other.properties` (`foo=other`, `extra=second`). `test/my messages, test/other` | Activated. `bar`, and `extra` is `second` | Activated. `bar`, and `extra` is `second` |
| U12.5 · added | Only `test/mymessages.properties` (`foo=alias`). `test/my messages, test/other` | Activated. `missing` | Not activated. `missing` |
| U12.6 · added | For each of 16 separators, `test/my<separator>messages.properties` (`foo=bar`) with that name first in the list | 0 of 16 activated. 16 `missing` | 16 of 16 activated. 16 `bar` |

U12.4 separates the two effects on the parent. Once the plain bundle activates the source, the parent reads the spaced file correctly and in the listed order, because the source takes its basenames from the bound list and only the activation check removed the whitespace. U12.5 shows the other side of the same rule: on the parent a file at the squeezed name `test/mymessages` switches the source on, and the source then asks for the real name and finds no message. The landing does not take that file for the bundle. U12.6 shows that the rule was never about the space alone. The separators are the eight ASCII characters that Java calls whitespace, the two line terminators left out (U+0009, U+000B, U+000C, U+001C to U+001F and U+0020), each once and doubled.

**Scope and reuse.** The class loader over a resource root of its own in [`examples/601-boot-isolated-message-loaders`](../../examples/601-boot-isolated-message-loaders/caller/PublicCaller.java), as of `6b3d80f838e6`, is kept, with its check of the bundle source beside the value. The space inside a name and two bundles in varying order are new. No observation or verdict of that example was reused. Each context has a class loader of its own, which the activation check's cache is keyed by. Outside the evidence: user message sources and localized variants, which the brief leaves out, other Unicode spaces, whitespace at the ends of a name, and the two line terminators.

## U13 · Common messages in the selected charset

[#52829 review](../../verification/projects/spring-projects/spring-boot/52829/bab1d6ef59066459ced0ed18b5620d5d13374fc8-00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/review.md) · `bab1d6ef5906` → `00eb79cfdf1e` · [Plan](../../verification/projects/spring-projects/spring-boot/52829/bab1d6ef59066459ced0ed18b5620d5d13374fc8-00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52829/bab1d6ef59066459ced0ed18b5620d5d13374fc8-00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52829/bab1d6ef59066459ced0ed18b5620d5d13374fc8-00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52829/bab1d6ef59066459ced0ed18b5620d5d13374fc8-00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/runtime.json) · [Notes on U13.5](../../verification/projects/spring-projects/spring-boot/52829/bab1d6ef59066459ced0ed18b5620d5d13374fc8-00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/evidence-notes.md)

Each row builds `MessageSourceProperties` with no basenames, the charset the row names and its common messages as `ByteArrayResource`s, calls the public `ResourceBasedMessageSourceConfigurer.configure` on a new `ResourceBundleMessageSource` and reads `k` with the fallback text `missing`. No application context is started. The caller records the bytes of every resource and the code points of every answer.

| Row | Charset and resources | Parent | Landing |
|---|---|---|---|
| U13.1 | UTF-8. A is `k=é` (`6B 3D C3 A9`), B is `k=ö` (`6B 3D C3 B6`). Order A, B | Two characters, `U+00C3 U+00B6` | `ö`, `U+00F6` |
| U13.2 | The same, order B, A | Two characters, `U+00C3 U+00A9` | `é`, `U+00E9` |
| U13.3 · Control | ISO-8859-1. One resource, `k=ö` (`6B 3D F6`) | `ö`, `U+00F6` | `ö`, `U+00F6` |
| U13.4 | windows-1252. One resource, `k=€` (`6B 3D 80`). Read for `en_GB` and `ja_JP` | `U+0080` for both locales | `€`, `U+20AC`, for both locales |
| U13.5 · Remaining defect | UTF-8. `k=old`. Read, set the common messages to null, configure the same source again, read | `old`, then `missing` | `old`, then `old` |
| U13.6 · added Control | U13.5 with an empty list in place of null | `old`, then `missing` | `old`, then `missing` |
| U13.7 · added | One resource for each of 165 charsets, holding one character that the charset carries unchanged | 28 answers are the character written. All 165 are the ISO-8859-1 reading of the bytes. The first that differs is `Big5` | All 165 answers are the character written |

The last file wins on both builds, and only the decoding changed. U13.4 rules out a merge that reads every file as UTF-8: the byte `80` is not valid UTF-8, and the landing returns the euro sign that windows-1252 gives it, whichever locale asks. U13.7 covers every charset of this JDK that can encode and that carries one of nine probe characters unchanged: 165 of 173, where two cannot encode and six carry no probe. The 28 that already agreed on the parent are those whose bytes for the probe happen to read the same in ISO-8859-1.

**The finding, investigated once.** U13.5 is the row the brief registered as a remaining defect, and both builds gave what it predicted. On the parent every `configure` call sets the source's common messages, to null when the list is null or empty. The landing maps the property through Boot's `PropertyMapper`, which by its own documentation does not apply a null. U13.6 holds the row to that one cause: an empty list is applied and clears the messages on both builds. The mapper came with the maintainer's commit [`cf778e5`](https://github.com/spring-projects/spring-boot/commit/cf778e5b353782023f481e1df6342af68b15d763), "Polish ResourceBasedMessageSourceConfigurer", and not with the contributor's encoding fix. The documentation of the configurer promises sensible defaults from the properties and no reset. The strongest reading against a defect is that an unset property should leave the application's own value alone, which the landing now does and the parent did not. Spring Boot's own caller configures a source it has just constructed and cannot meet a stale value. Application code can, through public calls. A search of the project's issues and pull requests on 21 December 2026 found no report. The assessment is prepared as *ambiguous intent, public API, demonstrated, introduced by this merge, no upstream match*, with a question for the maintainers recommended ([what waits](#what-waits-for-the-watcher-or-the-user)). The [notes](../../verification/projects/spring-projects/spring-boot/52829/bab1d6ef59066459ced0ed18b5620d5d13374fc8-00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/evidence-notes.md) hold the calls, the source lines and the search.

**Scope and reuse.** The ordered property resources of [`examples/595-boot-indexed-message-bundles`](../../examples/595-boot-indexed-message-bundles/caller/PublicCaller.java), as of `6b3d80f838e6`, are the model for A and B. Here they are byte arrays given to the public configurer, with an explicit charset and one source across a second `configure` call. No observation or verdict of that example was reused. Outside the evidence: the property bound from `spring.messages.common-messages` in a running context, XML common messages, bundle files and their own decoding, and more than one character for a charset in U13.7.

## U14 · A closing brace with no opening one

[#52180 review](../../verification/projects/spring-projects/spring-boot/52180/a6332d94a1f07bbe302db96c7e03022f95f238c9-14793c32c8e17333b38dbc52b751054ed1ad0951/review.md) · `a6332d94a1f0` → `14793c32c8e1` · [Plan](../../verification/projects/spring-projects/spring-boot/52180/a6332d94a1f07bbe302db96c7e03022f95f238c9-14793c32c8e17333b38dbc52b751054ed1ad0951/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52180/a6332d94a1f07bbe302db96c7e03022f95f238c9-14793c32c8e17333b38dbc52b751054ed1ad0951/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52180/a6332d94a1f07bbe302db96c7e03022f95f238c9-14793c32c8e17333b38dbc52b751054ed1ad0951/runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52180/a6332d94a1f07bbe302db96c7e03022f95f238c9-14793c32c8e17333b38dbc52b751054ed1ad0951/runs/20261221-135850-boot-u11-u15-message-u14-3887b16d/runtime.json)

Each row fills a `StaticMessageSource` with English entries (`top` as the row says, `other` as `otherValue`), takes the interpolator from `new MessageInterpolatorFactory(source).getObject()` and interpolates the template with `Locale.ENGLISH` and a fixed context that has no constraint attributes. Beside it the caller asks the validation provider's own default interpolator for the expected literal text, and afterwards asks the same Boot interpolator for `{top}` again. The provider is Hibernate Validator 9.0.2.Final on both sides.

| Row | `top` | Template | Parent | Landing | Provider alone, on the expected text |
|---|---|---|---|---|---|
| U14.1 | `other` | `{top}}` | `StringIndexOutOfBoundsException`, no cause | `other}` | `other}` |
| U14.2 | `plain` | `{top}}` | `plain}` | `plain}` | `plain}` |
| U14.3 · Control | `other` | `{top}` | `other` | `other` | `other` |
| U14.4 | `other` | `other}` | `StringIndexOutOfBoundsException`, no cause | `other}` | `other}` |
| U14.5 · added | `other` | `{top}\}` | `other}` | `other}` | `other}` |
| U14.6 · added | `t` is `o`, `o` is `v` | Every template of one to five characters over `{`, `}`, `\`, `t` and `o` | Of 3,905 templates, 3,587 return and 318 throw `StringIndexOutOfBoundsException`. The first is `t}` | All 3,905 return | For the 1,364 templates with no opening brace: the parent threw on 170 and equalled the provider on 1,194. The landing equalled it on all 1,364 |

The parent fails only when the text before the stray brace is itself a message code. In U14.1 that text is the replacement `other`. In U14.2 the replacement `plain` is no code, and the parent returns the right text. U14.4 needs no parameter at all: a bare code before a closing brace is enough. After each failure the same interpolator answered `{top}` with `other`, so the failure leaves no state behind. U14.5 shows that an escaped closing brace was already right. In U14.6 no template throws anything else on either side, and on the landing a template without an opening brace is handed to the provider as if Boot's interpolator were not there.

**Scope and reuse.** The explicit locale and key of [`examples/595-boot-indexed-message-bundles`](../../examples/595-boot-indexed-message-bundles/caller/PublicCaller.java), as of `6b3d80f838e6`, are kept, as a `StaticMessageSource` read with `Locale.ENGLISH`. The interpolator, the comparison with the provider alone and the fixed context are new. No observation or verdict of that example was reused. `core/spring-boot` takes a validation provider for its tests only, so its runtime scope has none. Hibernate Validator, `jboss-logging` 3.6.3.Final, `classmate` 1.7.3 and `tomcat-embed-el` 11.0.27 were added to the launch as four declared files of the pin's own test runtime class path, which setup had recorded at both pins, with the same bytes on both sides. Outside the evidence: other providers, expression-language terms, circular codes, a real constraint violation through a `Validator`, and templates longer than five characters or over other symbols.

## U15 · A comment that ends in a backslash

[#52270 review](../../verification/projects/spring-projects/spring-boot/52270/01ab90a29820b1ab099b4b674eead68de4896b42-76427ff43040524ada8b8d14ff57d86dc62c51a7/review.md) · `01ab90a29820` → `76427ff43040` · [Plan](../../verification/projects/spring-projects/spring-boot/52270/01ab90a29820b1ab099b4b674eead68de4896b42-76427ff43040524ada8b8d14ff57d86dc62c51a7/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52270/01ab90a29820b1ab099b4b674eead68de4896b42-76427ff43040524ada8b8d14ff57d86dc62c51a7/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52270/01ab90a29820b1ab099b4b674eead68de4896b42-76427ff43040524ada8b8d14ff57d86dc62c51a7/runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52270/01ab90a29820b1ab099b4b674eead68de4896b42-76427ff43040524ada8b8d14ff57d86dc62c51a7/runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/runtime.json)

Each row gives ISO-8859-1 bytes to `new PropertiesPropertySourceLoader().load` as a `ByteArrayResource`, counts the property sources that come back, reads each key from each source and compares with what `java.util.Properties` reads from the same bytes. The lines of a row are joined with a line feed. The JDK read every key of every row, and both keys of all 726 documents of U15.7.

| Row | Lines | Parent | Landing |
|---|---|---|---|
| U15.1 | `#\`, `key=value`, `keep=ok` | `key` is absent. `keep` is `ok` | `value` and `ok` |
| U15.2 | `#\`, `keep=ok`, `key=value` | `keep` is absent. `key` is `value` | `ok` and `value` |
| U15.3 · Control | `#`, `key=value`, `keep=ok` | `value` and `ok` | `value` and `ok` |
| U15.4 | `a=a`, `#---\`, `b=b` | One source. `a` is `a`, `b` is absent | One source. `a` and `b` |
| U15.5 · added | `#\users`, `key=value`, `keep=ok` | The load throws `IllegalStateException`, "Malformed \uxxxx encoding.", no cause. The same loader then read a plain file | One source. `value` and `ok` |
| U15.6 · added | `a=a`, `#\---`, `b=b` | Two sources: `a` in document 0, `b` in document 1 | One source. `a` and `b` |
| U15.7 · added | `a=a`, a comment, `b=b`, for 726 documents | 702 give one source and 24 give two. 636 equal the JDK and 90 lose `b`. The first is `#\` before a line feed | 720 give one source and 6 give two. All 726 equal the JDK |

The parent drops whichever property follows the comment (U15.1 and U15.2), and the property after it is kept. In U15.4 neither build takes `#---\` for a document separator, and the parent loses `b`. U15.5 is a comment that looks like a Windows path: on the parent the look-ahead for a separator decodes `\u` and four characters that are no hex digits, and the whole file fails to load. U15.6 is the opposite error: on the parent an escaped hyphen counts as a hyphen, so `#\---` splits the file in two. Read the way an environment reads, first source first, both keys still equal the JDK's there, so a check of values alone would have passed it: the number of sources is the observation that differs. U15.7 covers both comment prefixes (`#` and `!`), every comment body of up to four characters over a backslash, a hyphen and `x`, and the three line terminators. The six documents that give two sources on the landing are the two real separators, `#---` and `!---`, under each terminator. Nothing threw on either side: the family holds no `u`.

**Scope and reuse.** The public loader call beside the JDK's reading of the same bytes in [`examples/592-boot-properties-literal-keys`](../../examples/592-boot-properties-literal-keys/caller/PublicCaller.java), as of `a2597cc1379d`, is kept. A comment with the logical lines after it as one resource, and the count of sources, are new. No observation or verdict of that example was reused. Outside the evidence: XML property files, list keys, a backslash anywhere but in a comment line, charsets other than ISO-8859-1, and comment bodies outside the family of U15.7.

## Inputs, attempts and limits

[Commission](boot-u11-u15-messages.md) · [Ordered comparisons](../../verification/project-submissions/4d7e759089f950c2020989602e0c0acf662b92e38e6cc6438e9ee720d7e362db/8652a530115579f6265c9362b1d3eee565dd81d4bd22b84ee7bb71fc77e25c40.json) · [Setup](../../verification/setups/boot-u11-u15-messages/setup-record.md) · [Input lock](../../verification/setups/boot-u11-u15-messages/input-lock.json) · [Caller manifest](../../verification/experiments/boot-u11-u15-messages/observations.manifest.json) · [Job history](../../verification/batches/boot-u11-u15-messages-observations.json)

All five source decisions match the brief's SHA-256 values, and the main-source blobs match its *Implementation Git blobs*. Each landing is a merge commit one first-parent step after the supplied parent. Both trees matched the input lock in every case. Setup had already made all five `landed-tests` tasks ready, on 15 December, and this run changed none of it.

The [Spring Boot profile](../../jobs/profiles/spring-projects/spring-boot.json) at `65afffa51d89` supplied the build JDK and the conditional buildSrc rule. The wrapper chose Gradle 9.7.0 for U11, 9.9.2 for U12 and U13, and 9.8.1 for U14 and U15. U11 used Spring Framework 7.1.0-M1, U12 released 7.0.11 and U13 released 7.1.0. U14 and U15 resolved the Spring Framework 7.0.10 snapshot of 16 October 2026, as setup recorded. Within each pair every launch entry but the changed module's own archive is the same bytes at the same position. Historical CI could have resolved other snapshot bytes.

| Case | Setup tests passed on parent | On landing | Landed tests transplanted onto parent, failures | Launch entries per side | Changed class files in the archive |
|---|---:|---:|---:|---:|---:|
| U11 | 19 | 22 | none run | 114 | 4 |
| U12 | 20 | 21 | 1 | 114 | 1 |
| U13 | 22 | 23 | 1 | 20 | 1 |
| U14 | 9 | 11 | 2 | 38 | 1 |
| U15 | 40 | 43 | 3 | 34 | 3 |
| **Total** | **110** | **120** | **7** | **320** | **10** |

The seven transplant failures show what the upstream regressions distinguish on the old code. For U11 the setup ran no transplanted test: the parent ran its own copy of the test class. Of 5,830 corresponding members across the ten archive pairs, ten class files changed, all of the changed sources. One of them, U11's `ResourceBasedMessageSourceConfigurer.class`, is new on the landing, and none was removed. The archive comparison describes the build output. It measures no branch coverage.

The plans and callers at `60c3a13afa9e` precede measurement: no caller ran on a pinned archive before that commit. The predictions of the two string sweeps (U14.6 and U15.7) were computed beforehand from line-by-line models of the changed methods, and those of U12.6 and U13.7 from the sources and a run of the JDK alone. Each job rebuilt both pinned archives offline from the readiness bundle, compiled its caller once against the landing and used that one compiled caller on both sides. The launcher started a new Eclipse Temurin 25.0.5+8-LTS JVM for each row and side with a 256 MB heap. Within a row only the registered history kept state.

| Case | Observation job | Collected receipt SHA-256 | Wall time |
|---|---|---|---:|
| U11 | `20261221-135850-boot-u11-u15-message-u11-a465e2f6` | `6540b3cf7369d5d8797613dd41c9dfa52142d1c961d4b634bafe671c18bedf0c` | 6 m 17 s |
| U12 | `20261221-135850-boot-u11-u15-message-u12-6629738d` | `dfa48ae333bcaadf1d383633ed87b1dc2ca59fa754e899ee88e878e3ed148ed4` | 6 m 5 s |
| U13 | `20261221-135850-boot-u11-u15-message-u13-bfd1e090` | `dcdebcf7a0d034e6d418c217a317c96d0f293f25a39ad0631eae459d1ef611f7` | 6 m 7 s |
| U14 | `20261221-135850-boot-u11-u15-message-u14-3887b16d` | `9d46ed041d0ef5a3088264aee5be544e50e183d0a818a57b3e91ed04cb227c29` | 6 m 23 s |
| U15 | `20261221-135850-boot-u11-u15-message-u15-2c2ddf08` | `7de8ade322ba8864ce2cdd2f3a686eed4f7fda9029eafb751888347658c90cbc` | 3 m 46 s |

All five jobs passed on their first attempt. The watcher's runner collected U11 to U14 in `caf7140c09f2` and U15 in `dabbb97fd585`.

### What the shared revisions establish

- U14's parent `a6332d94a1f0` is the landing of #52179 and U14's landing `14793c32c8e1` is the parent of #52182, the first two comparisons of [boot-u06-u10-json-conversion](boot-u06-u10-json-conversion-results.md). Those comparisons ran the JSON parser of the same module. Nothing of them is used as evidence here, and their setup kept no validation provider.
- U14's landing is an ancestor of U15's parent, and both U15 pins hold the interpolator source of U14's landing (blob `5b9eb9174685`). U15's rows call no interpolator, so nothing follows from it for them.

### Checks on the evidence

- **Every side against its prediction.** The 64 outcomes in the five staged reviews were compared, by a script and not by eye, with the 64 values registered before measurement, and the 64 raw outcomes of the collected runs with the expected values in the committed comparisons. All are equal. Every row is `established` as a finite original-JVM observation, every job's fulfilment is complete, and no review lists an unexpected difference or a contradicted property. One review lists a finding, the registered row U13.5.
- **The bytes that ran.** The 640 ordered launch entries of the five jobs have the digests the setup handoff recorded, the ten rebuilt Spring Boot archives and U14's four added files included. Each Spring Boot provider class was loaded from the pinned archive at launch position 0, `ApplicationContextRunner` from `spring-boot-test` at position 1 in U11 and U12, and the validation provider's interpolator from Hibernate Validator at position 34 in U14.
- **An independent recomputation.** Python's codecs gave the registered bytes and code points of U13.1 to U13.4: the UTF-8 bytes of `ö` and `é` read as two characters in ISO-8859-1, and the byte `80` is `U+0080` in ISO-8859-1 and the euro sign in windows-1252. Python string operations gave the names each activation check asks for in U12: the parent's rule turns `test/my messages` into `test/mymessages` and keeps none of the 16 separators, and the landing's keeps the name. Counting gave the 3,905 templates of U14.6, 1,364 of them without an opening brace, and the 726 documents of U15.7. Before measurement, a run of the JDK alone had given the 173, 165 and 28 of U13.7 and both keys for all 726 documents, and a run of the validation provider alone had returned every one of 9,330 short strings without throwing.
- **Staging again.** Staging the five reviews a second time, after a later commit on this line and a later collector commit, gave the same `review.md` and `review.json` digests for U11, U12, U14 and U15. U13's changed in one way, as intended: the review gained its link to the evidence notes.

### No symbolic attempt

No bounded proof was tried, and that is a judgment about cost, not a stop a checker reported. Three of the five changes sit behind code a bounded checker would need stand-ins for: an application context with its condition evaluation and resource loading (U11 and U12) and the JDK's charset decoders (U13). A proof under stand-ins for those would be a proof about the stand-ins. The other two are small loops over characters (U14 and U15), and their sweeps do the part of that work that is finite: each covers its whole named set on the original bytes, and each count was predicted from a model of the source before it was measured. A reader who wants a universal claim, for instance *no template makes the landed interpolator throw* or *the landed loader reads every comment line as the JDK does*, would need a checked model of `StringBuilder` replacement or of the character reader over strings of any length, and that is not built. For U14 the argument by hand is short: on the landing the end index is set only while a brace is open, so the start index is never −1 when the replacement runs. It is an argument, not a proof by a checker, and it is not counted above.

### State of publication

The five reviews are staged from the collected receipts and verified, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes the canonical `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The collected run records under each `runs/` folder are in the collector's commits `caf7140c09f2` and `dabbb97fd585` on the canonical line and join this line at the same landing. Until then the ordered report says that no published review binds the plans, which is the expected state of an unlanded private workspace.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| U11 | `7e9de6aa678b760bab8f64bb5026408acd0a868230dd7628ff8662c2d5540f96` | `d5bbc13207f38edbe05b21429660e6a0d776bf7fd03e5d667429489b9b156d43` |
| U12 | `336fe6beffbe7957c2c570288d75fc0f683f94913354c5fb66d3b2f8d5eb3949` | `2562a81378da37b98923c147c0d8c2ab1d642ded68a20a7e7b54e590e7e1f775` |
| U13 | `8f4aa62ecec7800690e8ed2c94f4fa409f0162fe8ff376f3fbc214f26df55517` | `a457c2ded455bb88d01261346461ec9138a0ad487a35a20a509455bccb02f24d` |
| U14 | `1990813db2d9712f1ff844dc6880431d90e26b579cc7978a665d5801e2ac846c` | `c11eacbd0c8804655e38d8f25e072a1cb18b85f3c9d349942439bb0bfa77ea51` |
| U15 | `3d2f5db8f03e5c714b20db207c654654ac332d014ce43ec74b898568ac4ef2f4` | `9263501ea8769f2b530e7dfbf412bcb4e9cc3f62168476fbbaa33a500aa0ea79` |

Reopen the ordered results with the following command, once the reviews are published.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/4d7e759089f950c2020989602e0c0acf662b92e38e6cc6438e9ee720d7e362db/8652a530115579f6265c9362b1d3eee565dd81d4bd22b84ee7bb71fc77e25c40.json
```

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line, and maintenance then publishes the five reviews.
- **The U13.5 assessment.** One investigation pass was made for `RC-1962e6ae62`, the only triggered candidate. Its preview validated against the prepared case: reviewed, ambiguous intent on a public API, demonstrated on the landing, introduced by this merge, no upstream match, action a question for the maintainers. The frozen request is `~/.cache/in-the-loop/u11-u15/confirmation/preview-20261221T144602Z/request.json`. Recording it changes the canonical line and is done from integration after this evidence lands: `python3 llm-dlc/tools/review_candidates.py record FILE`. No draft was written, since a draft needs a public link to these results. Whether to ask the maintainers is the user's choice. The question would be whether `ResourceBasedMessageSourceConfigurer.configure` is meant to leave common messages in place when `spring.messages.common-messages` is unset, as it has since the polish commit of #52829.
- **A check nobody ran.** The reverse history of U13.5: a source that holds common messages of the application's own, configured once with the property unset. By source reading the parent clears them and the landing keeps them. It belongs to a successor assessment of the same pair.
- **Scratch.** The allocation `a986de94de7cd10b03fbcdbd04731837` under `/srv/in-the-loop/proof-data/scratch/boot-u11-u15-messages/` is reviewed and not released. It holds the scripts that registered these five comparisons through the library, the models and answers behind the predictions, the two runs made without Spring Boot, and the scripts of the checks above. As in the run before, `brief_queue.py prove` was not used, since under `as-briefed` it would also have put an entry a pull request on the watcher's queue. No evidence lives only there.

## Stopping point

Reached for all five comparisons and all 21 rows of the brief, and for the eleven rows added. Every row has the strongest result this run could justify: a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt, and for four added rows a sweep of a whole named finite set. There are zero bounded proofs, zero checker counterexamples, zero unexpected differences and zero disagreements with the brief's predictions. U13.5 matched the prediction of a remaining problem, is investigated once, and stands as a question of intent. No row awaits a measurement retry and no prerequisite is unmet.

No result extends to later Spring Boot revisions, other JDKs, other validation providers or untested inputs. Later repairs and every other change after the five landings stay outside these comparisons.
