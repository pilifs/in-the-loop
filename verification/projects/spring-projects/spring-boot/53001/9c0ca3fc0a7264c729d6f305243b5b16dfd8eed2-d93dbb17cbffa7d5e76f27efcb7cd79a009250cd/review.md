# Proof Workflow review

Spring Boot #53001 · Keep Lombok’s static collections out of configuration metadata

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows V04.1 to V04.4 are the brief’s. Rows V04.5 to V04.9 were added by this run and registered with them, before any measurement. The observations are of the configuration processor in the two pinned archives, 4.0.11-SNAPSHOT, with the compiler of Temurin 25.0.5+8 and Lombok 1.18.48. Each compilation has one source type and no earlier output. Incremental builds, the description cache, additional metadata files, constructor binding, records, other Lombok versions and other compilers are outside the rows, and no application is started. V04.8 states a side effect of the change that neither the pull request nor its test mentions.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `9c0ca3fc0a72`.** The original JVM observation was `{"return": "groups [data: probe.Options of probe.Options]; properties [data.defaults: java.util.List<java.lang.String> of probe.Options, data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"}`.

**Landed revision `d93dbb17cbff`.** The original JVM observation was `{"return": "groups [data: probe.Options of probe.Options]; properties [data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2...d93dbb17cbffa7d5e76f27efcb7cd79a009250cd) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/53001) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V04.1

`[defaults, items, name]` → `[items, name]`. All entries belong to `probe.Options`.

Compile the declared fixture and read the generated properties.

A static list is shared by the class. The instance list can receive values through its getter and the scalar has a setter.

Falsifier — The merge still advertises `data.defaults`, loses a live property or changes its type.

Alternative implementation — The merge still advertises `data.defaults`, loses a live property or changes its type.

Distinguishing public observation — Compile the declared fixture and read the generated properties. `[defaults, items, name]` → `[items, name]`. All entries belong to `probe.Options`.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "groups [data: probe.Options of probe.Options]; properties [data.defaults: java.util.List<java.lang.String> of probe.Options, data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "groups [data: probe.Options of probe.Options]; properties [data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

### Variation · V04.2

Again `[defaults, items, name]` → `[items, name]` with the original types.

Reverse only field declaration order to `name, items, defaults`.

The same three fields have the same modifiers. The metadata writer sorts these non-deprecated keys by name.

Falsifier — The order follows declaration position or one entry appears twice.

Alternative implementation — The order follows declaration position or one entry appears twice.

Distinguishing public observation — Reverse only field declaration order to `name, items, defaults`. Again `[defaults, items, name]` → `[items, name]` with the original types.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "groups [data: probe.Options of probe.Options]; properties [data.defaults: java.util.List<java.lang.String> of probe.Options, data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "groups [data: probe.Options of probe.Options]; properties [data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

### Control · V04.3

Both emit `[defaults, items, name]`, each exactly once.

Remove only `static` from `defaults`, leaving it a final collection.

The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Falsifier — The merge suppresses the instance declaration as well or either list loses its generic argument.

Alternative implementation — The merge suppresses the instance declaration as well or either list loses its generic argument.

Distinguishing public observation — Remove only `static` from `defaults`, leaving it a final collection. Both emit `[defaults, items, name]`, each exactly once.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "groups [data: probe.Options of probe.Options]; properties [data.defaults: java.util.List<java.lang.String> of probe.Options, data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "groups [data: probe.Options of probe.Options]; properties [data.defaults: java.util.List<java.lang.String> of probe.Options, data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

### Challenge · V04.4

Both Lombok runs give `[absent, present, present]`. The parent advertises one property with no accessor → the merge advertises exactly the two with getters.

Compile the original source again in an isolated output directory with Lombok alone processing annotations. Load that class and use `Class.getMethod` for `getDefaults`, `getItems` and `getName` in sequence. Compare their presence with the Boot metadata from the first compilation.

The independently generated class establishes which accessors a consumer can actually invoke.

Falsifier — The class supplies `getDefaults`, lacks an expected getter or merged metadata disagrees with its public accessors.

Alternative implementation — Disabling processing removes the unwanted entry but drops legitimate properties too.

Distinguishing public observation — Compile the original source again in an isolated output directory with Lombok alone processing annotations. Load that class and use `Class.getMethod` for `getDefaults`, `getItems` and `getName` in sequence. Compare their presence with the Boot metadata from the first compilation. Both Lombok runs give `[absent, present, present]`. The parent advertises one property with no accessor → the merge advertises exactly the two with getters.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "Lombok's class: [getDefaults absent, getItems present, getName present]; Boot advertises [defaults, items, name]; advertised without an accessor [defaults]; accessor without an entry []"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "Lombok's class: [getDefaults absent, getItems present, getName present]; Boot advertises [items, name]; advertised without an accessor []; accessor without an entry []"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

### Challenge · V04.5

The parent advertises a key that strict binding refuses and default binding ignores. Every key the merge advertises binds.

Set each advertised property alone and bind it to Lombok’s class with Boot’s `Binder`, once with `NoUnboundElementsBindHandler` and once without.

The binder looks for non-static accessor methods, and Lombok generates none for the static field. The binder’s archive is the same bytes on both sides.

Falsifier — `data.defaults[0]` binds on the parent, or a key the merge advertises does not.

Alternative implementation — The entry is harmless, because a value given for it reaches the class.

Distinguishing public observation — Set each advertised property alone and bind it to Lombok’s class with Boot’s `Binder`, once with `NoUnboundElementsBindHandler` and once without. The parent advertises a key that strict binding refuses and default binding ignores. Every key the merge advertises binds.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "data.defaults[0] refused, left unbound [data.defaults[0]], and ignored without the strict handler | data.items[0] bound, getItems() gives [7] | data.name bound, getName() gives 7"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "data.items[0] bound, getItems() gives [7] | data.name bound, getName() gives 7"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

### Variation · V04.6

The parent also lists `data.shared` with a default value, `data.lookup`, and a group `data.nested` with `data.nested.depth` → the merge lists `items` and `name` alone, in one group.

In place of `defaults`, declare a static `String` that is not final, a static final `Map` and a static final instance of a nested `@Data` type with one `int` field.

The parent keeps every field. A field that is not final counts as having a Lombok setter, a map as a collection, and a type nested in the same class as a group. The merge drops static fields before any of the three rules.

Falsifier — The merge keeps a static scalar, map or nested group, or the parent lists none of them.

Alternative implementation — The change covers static collections alone, as its title and its test do.

Distinguishing public observation — In place of `defaults`, declare a static `String` that is not final, a static final `Map` and a static final instance of a nested `@Data` type with one `int` field. The parent also lists `data.shared` with a default value, `data.lookup`, and a group `data.nested` with `data.nested.depth` → the merge lists `items` and `name` alone, in one group.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "groups [data: probe.Options of probe.Options, data.nested: probe.Options$Nested of probe.Options]; properties [data.items: java.util.List<java.lang.String> of probe.Options, data.lookup: java.util.Map<java.lang.String,java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options, data.nested.depth: java.lang.Integer of probe.Options$Nested, default 2, data.shared: java.lang.String of probe.Options, default \"s\"]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "groups [data: probe.Options of probe.Options]; properties [data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

### Variation · V04.7

In both orders `[defaults, items, name]` → `[items, name]`, and the compiled class has the two getters.

Let the compiler find both processors on its processor path, as an application’s build does, with Boot’s archive first and then with Lombok’s first.

Lombok does not write a getter for the static field, so it stays a plain field whichever processor runs first. That the `@Data` annotation is still visible to Boot after Lombok has run is an assumption, not a reading.

Falsifier — The two orders give different entries, or a build with both processors never listed the static field.

Alternative implementation — The entry appears only when Boot’s processor runs without Lombok, as in this case’s other rows, and in no real build.

Distinguishing public observation — Let the compiler find both processors on its processor path, as an application’s build does, with Boot’s archive first and then with Lombok’s first. In both orders `[defaults, items, name]` → `[items, name]`, and the compiled class has the two getters.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "Boot first: properties [data.defaults: java.util.List<java.lang.String> of probe.Options, data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options], [getDefaults absent, getItems present, getName present] | Lombok first: properties [data.defaults: java.util.List<java.lang.String> of probe.Options, data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options], [getDefaults absent, getItems present, getName present]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "Boot first: properties [data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options], [getDefaults absent, getItems present, getName present] | Lombok first: properties [data.items: java.util.List<java.lang.String> of probe.Options, data.name: java.lang.String of probe.Options], [getDefaults absent, getItems present, getName present]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

### Challenge · V04.8

Both sides list both properties and bind them. The parent gives each its description and `attempts` its default value 3 → the merge gives neither.

Without Lombok, give two static fields with a Javadoc comment, a list and an `int` set to 3, instance accessors. Read the metadata with its descriptions and default values, and bind both.

The description and the default value are read from the field of the property’s name. The merge no longer records a static field, so the lookup finds none.

Falsifier — The merge keeps the description or the default value, or drops one of the two properties.

Alternative implementation — The change removes unwanted entries and alters nothing about the entries that stay.

Distinguishing public observation — Without Lombok, give two static fields with a Javadoc comment, a list and an `int` set to 3, instance accessors. Read the metadata with its descriptions and default values, and bind both. Both sides list both properties and bind them. The parent gives each its description and `attempts` its default value 3 → the merge gives neither.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "properties [data.attempts: java.lang.Integer of probe.Options, default 3, described \"Attempts before giving up.\", data.defaults: java.util.List<java.lang.String> of probe.Options, described \"Names tried first.\"]; data.attempts bound, getAttempts() gives 7 | data.defaults[0] bound, getDefaults() gives [7]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "properties [data.attempts: java.lang.Integer of probe.Options, data.defaults: java.util.List<java.lang.String> of probe.Options]; data.attempts bound, getAttempts() gives 7 | data.defaults[0] bound, getDefaults() gives [7]"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

### Challenge · V04.9

Lombok now writes a static `getDefaults`, and the binder still refuses the key on both. The metadata is `[defaults, items, name]` → `[items, name]`.

Put `@lombok.Getter` on the static list itself. Read the accessors of Lombok’s class, Boot’s metadata and the binding of `data.defaults[0]`.

Lombok copies the field’s `static` to the getter it is asked for. The binder skips static methods, so the entry is unwanted although an accessor exists.

Falsifier — The merge lists `defaults`, the getter is absent or an instance method, or the binder accepts the key.

Alternative implementation — The presence of a public accessor alone decides whether an entry belongs in the metadata, as V04.4 reads it.

Distinguishing public observation — Put `@lombok.Getter` on the static list itself. Read the accessors of Lombok’s class, Boot’s metadata and the binding of `data.defaults[0]`. Lombok now writes a static `getDefaults`, and the binder still refuses the key on both. The metadata is `[defaults, items, name]` → `[items, name]`.

Independent control — V04.3 — The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability.

Independent control — V04.3

- **parent** · finite original JVM · matched. {"return": "Lombok's class: [getDefaults present and static, getItems present, getName present]; Boot advertises [defaults, items, name]; data.defaults[0] refused, left unbound [data.defaults[0]], and ignored without the strict handler"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)
- **fix** · finite original JVM · matched. {"return": "Lombok's class: [getDefaults present and static, getItems present, getName present]; Boot advertises [items, name]; data.defaults[0] refused, left unbound [data.defaults[0]], and ignored without the strict handler"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json)

## Preservation and coverage

Registered controls include V04.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 11.8 minutes after submission.

[`20261223-074150-boot-v03-v04-mongodb-v04-7987edbf` job specification](../../../../../jobs/2026/12/23/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf.json)

[Execution record and original classpath](runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/execution.json)

examples/597-boot-gradle-incremental-descriptions (as of b1dedc72c398) holds the record of a comparison that reads generated metadata after a compilation, and no caller source of its own. What is taken from it is that compiler inputs and the generated resource are captured apart, with fresh outputs. The in-process compiler and the explicit processor path follow the caller of Micronaut #14581 in this repository. No file, observation or verdict of either is reused.

[Job states, qualified conclusions and reproduction details](review.json)
