# Common messages that stay after the property is cleared

Spring Boot #52829 reads the files of `spring.messages.common-messages` with the selected charset. The merge also rewrote the configurer's `configure` method with Boot's property mapper, which leaves a setter uncalled when its property is null. Row U13.5 registered the consequence before any run, as a remaining defect: a message source that was configured with common messages keeps them when it is configured again after the property was set to null. Both pinned builds then returned what the row predicted.

## Reproduce U13.5

Use the pinned `core/spring-boot-autoconfigure` module and its [recorded dependencies](original-deployment.json). The [full caller](public/caller/PublicCaller.java) calls the public configurer directly, with no application context. The essential calls are below.

```java
MessageSourceProperties properties = new MessageSourceProperties();
properties.setEncoding(StandardCharsets.UTF_8);
properties.setCommonMessages(List.of(new ByteArrayResource("k=old".getBytes(StandardCharsets.US_ASCII))));
ResourceBasedMessageSourceConfigurer configurer = new ResourceBasedMessageSourceConfigurer(properties);
ResourceBundleMessageSource source = new ResourceBundleMessageSource();
configurer.configure(source);
String first = source.getMessage("k", null, "missing", Locale.UK);
properties.setCommonMessages(null);
configurer.configure(source);
String second = source.getMessage("k", null, "missing", Locale.UK);
```

| Pin | First read | Second read, [original JVM observation](runs/20261221-135850-boot-u11-u15-message-u13-bfd1e090/observations.json) |
|---|---|---|
| `bab1d6ef5906` (parent) | `old` | `missing` |
| `00eb79cfdf1e` (landing) | `old` | `old` |

The added control U13.6 is the same history with an empty list in place of null. It returned `old` and then `missing` on both pins, so the second `configure` call does reach the source on the landing and an empty list does clear it. Null alone is skipped.

## Why the revisions differ

The [parent](https://github.com/spring-projects/spring-boot/blob/bab1d6ef59066459ced0ed18b5620d5d13374fc8/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/ResourceBasedMessageSourceConfigurer.java#L51-L83) calls `messageSource.setCommonMessages(loadCommonMessages(...))` on every `configure`, and its loader returns null for a null or empty list. The call therefore always replaces what the source held. The [landing](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/ResourceBasedMessageSourceConfigurer.java#L53-L80) maps the property with `map.from(this.properties::getCommonMessages).as(this::loadCommonMessages).to(messageSource::setCommonMessages)`. The [property mapper](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot/src/main/java/org/springframework/boot/context/properties/PropertyMapper.java#L43-L45) documents that null values are filtered and not applied to consumers, so the setter is not called. An empty list is not null: it is loaded as an empty `Properties` and applied.

The pull request has two commits. The contributor's commit [`7316267`](https://github.com/spring-projects/spring-boot/commit/7316267106609b4f450cf088d83e8480a97805e1) changed the one line that reads a resource. The maintainer's commit [`cf778e5`](https://github.com/spring-projects/spring-boot/commit/cf778e5b353782023f481e1df6342af68b15d763), "Polish ResourceBasedMessageSourceConfigurer", introduced the mapper. The change of behavior for null came with the second.

## Whose obligation this is

Nothing found at the landing promises that `configure` resets a setting whose property is null. The [class documentation](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/ResourceBasedMessageSourceConfigurer.java#L23-L34) says the configurer applies sensible defaults tuned by the configuration properties, and the method documentation adds that the message source can be further tuned and default settings overridden. The [reference page](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/documentation/spring-boot-docs/src/docs/antora/modules/reference/pages/features/internationalization.adoc) says the bean applies the same settings as the auto-configured message source. The landed tests cover common messages that are set, their encoding and a missing file. None configures a source twice.

The strongest reading against a defect is that the landing is the usual Spring Boot idiom and the better one: a property nobody set should leave the application's own value alone. On the parent, an application that put its own common messages on a source and then called `configure` lost them when the property was unset. The landing keeps them. Under that reading the parent was the odd one and the merge improved it. The reading for a defect is narrower: one configurer and one source, configured again after the property went from a list to null, now disagree with a fresh source configured from the same properties. The parent did not have that disagreement.

Neither reading is settled by a document. This is a question of intent, not a breach.

## Who can reach it

`ResourceBasedMessageSourceConfigurer` and `MessageSourceProperties` are public, the setter takes a nullable list, and the class is documented for use from application code. The history above is therefore a legal sequence of public calls. It is not a path Spring Boot itself takes: the one caller in its main sources, the [auto-configured bean method](https://github.com/spring-projects/spring-boot/blob/00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/context/MessageSourceAutoConfiguration.java#L63-L68), configures a message source it has just constructed, which holds nothing to keep. An application reaches the difference only by configuring a source that already holds common messages, either its own or an earlier call's. No application was started for this row.

## Limits and what would reopen this

- One witness: one ASCII resource, one key, a `ResourceBundleMessageSource` with no basenames, Temurin 25.0.5+8 and the two reconstructed `4.2.1-SNAPSHOT` archives with Spring Framework 7.1.0. No released artifact was run.
- The reverse history was not run: a source that holds the application's own common messages, configured once with the property unset. The source reading says the parent clears them and the landing keeps them.
- The other mapped settings were not asked. Encoding and cache duration were already skipped when null on the parent, and the three boolean settings are never null.
- Upstream search, 21 December 2026: open and closed issues and pull requests of `spring-projects/spring-boot` for `ResourceBasedMessageSourceConfigurer`, `common-messages`, `commonMessages`, `setCommonMessages` and `MessageSourceProperties PropertyMapper`. No issue or pull request reports this. The matches are the two changes that made the class, [#51484](https://github.com/spring-projects/spring-boot/pull/51484) with its issue [#20791](https://github.com/spring-projects/spring-boot/issues/20791) and [#52829](https://github.com/spring-projects/spring-boot/pull/52829), and an earlier pull request on the property, [#42472](https://github.com/spring-projects/spring-boot/pull/42472), closed in October 2024. The `configure` method on the main branch that day has the same mapper line. Release notes were not searched.
- Reopen if a maintainer states what `configure` owes a source it has configured before, if the method's documentation gains or loses a promise about unset properties, or if an application reports stale common messages after a refresh of its properties.
