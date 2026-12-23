# Spring Boot V03–V04 · MongoDB connection text and Lombok metadata

**Both merges did what the brief predicted, on all eight rows. One added row shows a side effect of #53001 that the pull request does not mention.** The callers ran 18 histories on both original revisions: the brief's eight and ten that this run added and registered with them, before any measurement. All 36 observations matched the registered predictions. Fourteen histories changed and four stayed the same.

| What stands out | Parent | Landing | What it means |
|---|---|---|---|
| [V04.8 · A property over a static field loses its description and default](#v04--lomboks-static-fields-in-the-configuration-metadata) | `data.attempts` has default 3 and both properties have a description | Neither has either | The landing drops static fields before the lookup that supplies both texts. The two properties are real: Boot binds them on both builds. This is a small loss that the landing introduces. |
| [V04.5 · The unwanted key was one that Boot refuses](#v04--lomboks-static-fields-in-the-configuration-metadata) | Strict binding refuses the advertised `data.defaults[0]`, and default binding ignores it | Every advertised key binds | The parent's metadata offered a setting that could never take effect. |
| [V04.6 · More than collections](#v04--lomboks-static-fields-in-the-configuration-metadata) | A static scalar, a static map and a static nested object are listed too | None is listed | The change is wider than its test, which has one static list. |
| [V03.5 · A second text changes](#v03--empty-options-in-the-mongodb-connection-string) | `?&authSource=authdb` | `?authSource=authdb` | The brief had this from the source. It is now observed. |
| [V03.8 · The driver cannot tell the two texts apart](#v03--empty-options-in-the-mongodb-connection-string) | Another text, equal driver objects, equal client settings | The same text, equal objects, equal settings | Only a reader of the text sees #53003. A test that compares driver objects passes on the parent. |

- **Changed as intended:** 13 rows. The brief's V03.1, V03.2, V03.4, V04.1, V04.2 and V04.4, and the added V03.5, V03.8, V03.9, V04.5, V04.6, V04.7 and V04.9.
- **Changed as a side effect, as predicted:** V04.8.
- **Stayed fixed:** four rows. The brief's controls V03.3 and V04.3, and the added V03.6 and V03.7.
- **Differed unexpectedly:** none.

Each kind of result is reported on its own:

- **Bounded proof:** none was attempted ([why](#no-symbolic-attempt)).
- **Finite JVM observation:** all 18 rows on both sides. Each row covers its named inputs and nothing beside them.
- **Source check:** what the sources say about reach and causes is marked as reading where it appears.
- **Open question:** one, for the user: whether V04.8 is worth a report upstream ([what waits](#what-waits-for-the-watcher-or-the-user)).

Every row and side runs in a JVM of its own. No connection is opened, no name is resolved and no application is started. The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

## V03 · Empty options in the MongoDB connection string

[#53003 review](../../verification/projects/spring-projects/spring-boot/53003/e27cc0d10a1d2ae929429e8c0b690a74c4229078-aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/review.md) · `e27cc0d10a1d` → `aaae5bb09c4f` · [Plan](../../verification/projects/spring-projects/spring-boot/53003/e27cc0d10a1d2ae929429e8c0b690a74c4229078-aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/53003/e27cc0d10a1d2ae929429e8c0b690a74c4229078-aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/53003/e27cc0d10a1d2ae929429e8c0b690a74c4229078-aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/53003/e27cc0d10a1d2ae929429e8c0b690a74c4229078-aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/runtime.json)

The properties hold host `db.example` and database `orders`. `U` is `mongodb://db.example/orders`. Each row reads the driver object's original text and then its database, hosts and required replica set.

| Row | History | Parent | Landing |
|---|---|---|---|
| V03.1 | No replica set | `U?`, database `orders`, hosts `[db.example]`, replica set null | `U`, the same parsed values |
| V03.2 | A replica set name of three spaces | `U?`, replica set null | `U`, replica set null |
| V03.3 · Control | Replica set `rs0` | `U?replicaSet=rs0`, required name `rs0` | The same |
| V03.4 | Obtain A with `rs0`, clear the name, obtain B, read A again | A is unchanged. B is `U?`, and its raw query is the empty string | A is unchanged. B is `U`, and its raw query is null |
| V03.5 · added | User `user`, authentication database `authdb`, no replica set | Raw query `&authSource=authdb`. The credential's source is `authdb` | Raw query `authSource=authdb`. The same credential |
| V03.6 · added control | The same with `rs0` | Raw query `replicaSet=rs0&authSource=authdb` | The same |
| V03.7 · added control | The URI property itself is `U?` | `U?` | The same |
| V03.8 · added | Boot's object for V03.1 against `new ConnectionString(U)` | Texts differ. Driver objects and client settings are equal | Texts are the same. Objects and settings are equal |
| V03.9 · added | 20 inputs: five replica set names, a user or none, an authentication database or none | 4 texts as assembled from the inputs, 12 with a bare `?`, 4 with an empty first option | 20 texts as assembled |

The two fixed texts have one cause. The parent always puts a first element in its option list, and that element is empty when there is no usable replica set name. Alone it gives a bare `?`, and before `authSource` it gives `?&`. The landing adds the element only when the name has text. V03.9 finds these two shapes and no third in its 20 inputs. The caller assembles the expected texts itself, with the JDK alone.

All 20 inputs parse to the given database, host and replica set on both builds. So an assertion on the parsed values passes on the parent for every one of them. V03.8 goes further: the driver's `equals` and the `MongoClientSettings` built from the string do not differ either, while `rs0` changes both. A client configured by Boot therefore gets the same settings from either text. The correction matters to whoever reads, logs, compares or extends the text. V03.7 marks its limit: a URI that the application writes itself is passed on as it is.

**Scope and reuse.** [`examples/615-boot-compose-postgres-database`](../../examples/615-boot-compose-postgres-database/caller/PublicCaller.java), as of `b1dedc72c398`, is the fixture the brief names. Its pairing of a connection detail with a second reader is kept, with the MongoDB driver and `java.net.URI` as readers. No file, observation or verdict of it was reused. `Recorder.java` is reused byte for byte from [#52179's caller](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java), registered at `94c1a335194c`. The observations are of 4.0.11-SNAPSHOT with the MongoDB driver 5.6.5.

Setup left one method of the landed test class out. `protocolCanBeConfigured()` parses a `mongodb+srv` address, which needs a DNS query, and a job has no network. It failed the same way on both sides, and the change does not touch it. The other 17 methods ran. The `mongodb+srv` protocol, additional hosts, ports, encoded names and SSL are outside the rows.

## V04 · Lombok's static fields in the configuration metadata

[#53001 review](../../verification/projects/spring-projects/spring-boot/53001/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2-d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/review.md) · `9c0ca3fc0a72` → `d93dbb17cbff` · [Plan](../../verification/projects/spring-projects/spring-boot/53001/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2-d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/53001/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2-d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/53001/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2-d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/53001/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2-d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/runs/20261223-074150-boot-v03-v04-mongodb-v04-7987edbf/runtime.json)

Each row compiles one public `probe.Options` in its JVM, with `@ConfigurationProperties("data")` and, except in V04.8, `@lombok.Data`. The fields are a static final list `defaults`, a final list `items` and a `String name`. Boot's processor is handed to the compiler as an instance, and Lombok works only where a row names it. The caller reads the JSON with Jackson. Names below omit `data.`.

| Row | History | Parent | Landing |
|---|---|---|---|
| V04.1 | The three fields in that order | `[defaults, items, name]`, one group | `[items, name]`, one group, the same types |
| V04.2 | Declared as `name, items, defaults` | `[defaults, items, name]` | `[items, name]` |
| V04.3 · Control | `defaults` without `static` | `[defaults, items, name]`, each once | The same |
| V04.4 | Lombok alone compiles the source again. Look up the three getters | `getDefaults` absent, the others present. `defaults` is advertised without an accessor | The same getters. Exactly the two with a getter are advertised |
| V04.5 · added | Set each advertised key alone and bind it to Lombok's class | `defaults[0]` is refused by strict binding and ignored by default. `items[0]` and `name` bind | Both advertised keys bind |
| V04.6 · added | In place of `defaults`: a static `String`, a static final `Map` and a static final nested `@Data` object | Also `shared` with default `"s"`, `lookup`, a group `nested` and `nested.depth` with default 2 | `[items, name]`, one group |
| V04.7 · added | Both processors on the processor path, Boot first and then Lombok first | `[defaults, items, name]` in both orders. The class has two getters | `[items, name]` in both orders. The same getters |
| V04.8 · added | No Lombok: hand-written instance accessors over a static list and a static `int` | Both listed with their descriptions, `attempts` with default 3. Both bind | Both listed, without description or default. Both bind |
| V04.9 · added | `@lombok.Getter` on the static list itself | `getDefaults` is present and static. `defaults` is advertised, and strict binding refuses it | The same getter and refusal. `defaults` is not advertised |

Every property has the type its field declares, `java.util.List<java.lang.String>` for the lists and `java.lang.String` for `name`, and belongs to `probe.Options`. V04.3 rules out the alternative the brief names: processing still ran, and an instance list of the same name is still found.

**The entry could never work.** V04.5 asks Boot's own binder. Its archive is the same bytes on both sides. On the parent the metadata offers `data.defaults`, and the binder does nothing with it. With the handler that refuses unknown elements, binding fails. By the source, `ignoreUnknownFields = false` on `@ConfigurationProperties` selects that handler. V04.7 shows that a build with both processors had the entry too, in either order. The registration had marked one step of that prediction as an assumption, that `@Data` is still visible to Boot after Lombok has run, and the result agrees with it.

**An accessor is not the test of a property.** V04.4 compares the metadata with the getters a consumer can call. V04.9 is where that comparison would mislead: Lombok writes a public static getter when asked, and the binder still refuses the key. The landing omits the entry there too, in agreement with the binder.

**What the landing loses.** V04.8 is a class whose instance getter and setter read and write a static field. Boot binds it, so its two properties belong in the metadata, and both builds list them. The processor takes a property's description and default value from the field of the same name. The landing no longer records static fields, so for these properties it finds no field, and an IDE shows neither text. By the same reading, a `@Deprecated` on such a field would no longer count, which no row tests.

The pattern is unusual. A text search of the 216 main source files that name the annotation at the landing found 80 static fields and none with an instance getter of its name, so none of Boot's own properties is affected. A narrower change would skip static fields only when it looks for Lombok properties. That is a suggestion from reading, and nothing here was built or tested with it.

**Scope and reuse.** [`examples/597-boot-gradle-incremental-descriptions`](../../examples/597-boot-gradle-incremental-descriptions/README.md), as of `b1dedc72c398`, is the fixture the brief names. It has no caller source. Its separation of compiler inputs from the generated resource is kept, with a fresh folder for each compilation. The in-process compiler with an explicit processor path follows the [caller of Micronaut #14581](../../verification/projects/micronaut-projects/micronaut-core/14581/e63b92c178b05bc16a590bf53d94937ab1c5e91b-d9ef39aeed1a3c93a04a664b705a77eaedc52057/public/caller/PublicCaller.java). No file, observation or verdict of either was reused. The observations are of 4.0.11-SNAPSHOT with the compiler of Temurin 25.0.5+8 and Lombok 1.18.48. Incremental builds, the description cache, additional metadata files, constructor binding, records and other compilers are outside the rows.

## Inputs and limits

[Commission](../../briefs/accepted/boot-v03-v04-mongodb-lombok.md) · [Ordered comparisons](../../verification/project-submissions/3db4b9cd885f93b1196222b1c4d55524b85479d6294d4f69e242b74d239fa148/3cc2016f7a8f1c4b0069864ae89e382846f13519efcad1315d471cec7d740770.json) · [Shared setup](../../verification/setups/boot-v01-v10-organic/setup-record.md) · [Input lock](../../verification/setups/boot-v01-v10-organic/input-lock.json) · [Batch manifest](../../verification/experiments/boot-v03-v04-mongodb-lombok/observations.manifest.json) · [Job history](../../verification/batches/boot-v03-v04-mongodb-lombok-observations.json)

Both routing decisions and both pairs of source blobs match the brief. The shared setup was left unchanged and no further task was needed. Both cases were built, compiled and observed on Temurin 25.0.5+8.

| Case | Module | Tests setup executed | Landed tests that fail on the parent | Launch entries a side | Changed class files |
|---|---|---:|---|---:|---|
| V03 | `module/spring-boot-mongodb` | 58 | 4 of 29 | 48 | `PropertiesMongoConnectionDetails`, of 58 members |
| V04 | `configuration-metadata/spring-boot-configuration-processor` | 20 | 1 of 10 | 36 | `TypeElementMembers`, of 77 members |

V04's class path joins the processor's module, `core/spring-boot` and, as a declared extra entry at the end, the one Lombok archive of setup's `lombok` scope. The compiler runs inside the observation JVM and takes its class path from there. Lombok is on the processor path only in V04.4, V04.5, V04.7 and V04.9.

The plans and callers at `59b754cda3da` precede measurement. Each caller was compiled once, against the landing, and the same class files ran on both sides.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| V03 | `20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d` | `a03c7df5123c95371ac70c5a963201f04af8d8a5f5327c316f3186821bc0af1b` | 5.5 s | 26.6 s | 33 s | 236 MiB |
| V04 | `20261223-074150-boot-v03-v04-mongodb-v04-7987edbf` | `77cd611736c7ee8c7671ea86ecd5fdec517ef76e447eef052f85f7cab277a027` | 28.5 s | 25.6 s | 54 s | 264 MiB |

The times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`, measured on the runner's clock. Both jobs passed on their first attempt and started 91 and 92 seconds after they were written to the queue. The canonical line holds their results at `9a48eb9b25a2`.

### Checks on the evidence

- **Every side against its prediction.** A script compared the 36 collected outcomes with the plans, with `execution.json` and with the staged reviews. All are equal, both plan digests and both receipt digests agree, and neither review lists a finding.
- **The bytes that ran.** All 168 ordered launch entries have the names and digests setup recorded. Within each pair only the archive at position 0 differs, and in it one class file. The launcher checked from each JVM's class-loading log that Boot's changed class, the MongoDB driver, the binder, Jackson and Lombok's processor came from their registered archives, in the rows that name them.
- **Before registration.** Both callers compiled against the sources of both revisions and were not run. A separate small program, with no Boot class and no fixture of a claim, confirmed that the class-loading log names Lombok's archive when the compiler loads it. The predictions came from the pinned Boot sources and the class file of `ConnectionString`.

### No symbolic attempt

Both changes add one condition before one list or map insertion. A proof of that condition would restate the changed line. What a caller sees depends on the driver's parser, the Java compiler, Lombok and Boot's binder, and a bounded model of those would be a proof about the model. The one small input space, V03.9, was covered in full on the JVM.

### State of publication

Both reviews are staged from the collected receipts in the private cache `verification/.state/staged-reviews/`. Maintenance publishes `review.md` and `review.json` beside each plan after this line lands, and the review and run links above resolve then.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| V03 | `c036a51e4d53298d42b0e67f88a8b301bc5672deb629547c9f8365b8ff3af422` | `7f46cc610b004bbfa0d4abdd12bf182853d63e7f6cd8cc29d5e3bac7897a5d5c` |
| V04 | `7bbdb5021ca7cd9a73d251d940f4f7390cc0b665f4a109035eb5574763d6b2e8` | `21bf00920814f9c2f93b6fc88dae7b512be888029526948f09f24c7204fc6eaa` |

Reopen the ordered results once the reviews are published:

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/3db4b9cd885f93b1196222b1c4d55524b85479d6294d4f69e242b74d239fa148/3cc2016f7a8f1c4b0069864ae89e382846f13519efcad1315d471cec7d740770.json
```

### What waits for the watcher or the user

- **V04.8, for the user.** The lost description and default value are observed on both pins with a small public reproduction. Whether that is worth a report to Spring Boot is the user's decision. The row was registered as a `Challenge` and not as a `Remaining defect`, so the generated review matches it like any other row and does not list it as a candidate. This page is where it is named. A successor assessment could register it under the other role.
- **Landing and publication.** The watcher lands this line after review, and maintenance then publishes the two reviews. No finding assessment is owed.
- **Checks nobody ran.** A MongoDB client started from an application context, a `mongodb+srv` address, an incremental Gradle or Maven build with both processors, and an IDE reading the generated file.

## Stopping point

Reached for both comparisons, for all eight rows of the brief and for the ten rows added. Every row has a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt. There are no bounded proofs, no checker counterexamples, no unexpected differences and no disagreements with the brief. No row awaits a retry and no prerequisite is unmet.

Nothing here extends to later Spring Boot revisions, released archives, other JDKs, other Lombok or driver versions or untested inputs.
