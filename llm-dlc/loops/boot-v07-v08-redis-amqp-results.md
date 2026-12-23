# Spring Boot V07–V08 · Redis session timeouts and AMQP virtual hosts

**Both merges did what the brief predicted, on all eight of its rows.** Two callers ran 18 histories on both original revisions: the brief's eight rows and ten that this run added and registered with them, before any measurement. All 36 observations matched the registered predictions. Eleven histories changed and seven stayed the same. Nothing differed unexpectedly. One added row shows a misreading of an address that #52819 leaves in place.

| What stands out | Parent | Landing | What it means |
|---|---|---|---|
| [V08.9 · The client asks the broker for another virtual host](#v08--the-virtual-host-of-an-address-without-a-port) | The client's open frame names `vhost:shop%2Fwest` | `vhost:shop/west` | The wrong name was not only in a bean. Boot's real client sent it. |
| [V08.8 · A stray percent sign is now refused](#v08--the-virtual-host-of-an-address-without-a-port) | `amqp://mq.example/100%` gives the virtual host `100%` | Every read throws `IllegalArgumentException` | An address that is no legal URI worked while its port was left out. After the merge it fails, as it already did with a port. |
| [V08.10 · An unescaped `@` in the path moves the host](#the-at-sign-that-stays) | `amqp://mq.example/team@west` gives the host `west` | The same | Left in place by the merge. RabbitMQ's URI grammar allows this address. |
| [V07.6 and V07.7 · Independence, seen from outside](#v07--the-timeout-of-a-reactive-redis-session) | The nested bean is created with its outer configuration, and cannot be built alone | It is created with nothing, and can | What `isIndependent` reports holds in the container too. |

The brief asks what a caller can establish about the two changes.

- **Redis session timeout (V07).** #52898 makes one nested class independent, and nothing a session user sees changes. Both builds choose the same repository, and a new session has the timeout the settings ask for, through the repository and through WebFlux.
- **AMQP virtual host (V08).** After #52819 an address gives the same decoded virtual host with its default port left out or written. Before, the short form kept its escapes. The path is decoded once, and a plus sign stays a plus sign.

By kind of outcome:

- **Changed as intended:** 11 rows. The brief's V07.1, V07.2, V08.1 and V08.4, and the added V07.6, V07.7, V08.5, V08.6, V08.7, V08.8 and V08.9.
- **Stayed fixed:** seven rows. The brief's V07.3, V07.4, V08.2 and V08.3, and the added V07.5, V07.8 and V08.10. The last is the misreading that stays.
- **Differed unexpectedly:** none.

By kind of evidence:

- **Finite JVM observation:** all 18 rows on both sides. Each is one history on named inputs and says nothing about its neighbours.
- **Bounded proof or checker counterexample:** none was tried ([why](#no-symbolic-attempt)).
- **Read in the source and not run:** marked as such where it is used.
- **Open question:** one, for the maintainers ([V08.10](#the-at-sign-that-stays)).

Every row runs in a JVM of its own. No Redis server and no broker takes part.

## V07 · The timeout of a reactive Redis session

[#52898 review](../../verification/projects/spring-projects/spring-boot/52898/79d3cc26509620e47d9f3db445795b4984b6f567-906029c2a9b33ef5052141a91eac5de8177ede9d/review.md) · `79d3cc265096` → `906029c2a9b3` · [Plan](../../verification/projects/spring-projects/spring-boot/52898/79d3cc26509620e47d9f3db445795b4984b6f567-906029c2a9b33ef5052141a91eac5de8177ede9d/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52898/79d3cc26509620e47d9f3db445795b4984b6f567-906029c2a9b33ef5052141a91eac5de8177ede9d/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52898/79d3cc26509620e47d9f3db445795b4984b6f567-906029c2a9b33ef5052141a91eac5de8177ede9d/runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52898/79d3cc26509620e47d9f3db445795b4984b6f567-906029c2a9b33ef5052141a91eac5de8177ede9d/runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/runtime.json)

Each context holds the three auto-configurations the brief names, a recording double of `ReactiveRedisConnectionFactory`, and `server.reactive.session.timeout=2m`. Unless a row says otherwise, `spring.session.timeout` is 45 seconds.

| Row | History | Parent | Landing |
|---|---|---|---|
| V07.1 | Read `isIndependent`, then create a session through the repository | `false`. One `ReactiveRedisSessionRepository`, 45 s | `true`. The same repository type, 45 s |
| V07.2 | The same with `spring.session.timeout=1m` | `false`. 60 s | `true`. 60 s |
| V07.3 · Control | No connection factory | The context starts, with no session repository | The same |
| V07.4 | No `spring.session.timeout`. Read through the repository, then through the context's `WebSessionManager` | 120 s and 120 s | The same |
| V07.5 · added | Both timeouts, read through the `WebSessionManager`. Beside it, a mock exchange's own default session manager | 45 s. The unrelated store gives 1800 s | The same |
| V07.6 · added | What the container created the nested class's bean with | `[SessionDataRedisAutoConfiguration]` | `[]` |
| V07.7 · added | `BeanUtils.instantiateClass` on the nested class, with no context | `BeanInstantiationException`, caused by `NoSuchMethodException` | An instance |
| V07.8 · added | A `ReactiveMapSessionRepository` of the application beside the factory | It is the only repository, with no bean of the nested class and 1800 s | The same |

**What was expected to change** is independence, and it did. V07.6 and V07.7 read it without asking Spring's metadata: on the parent the container injects the outer configuration, and on the landing it injects nothing.

**What should stay fixed** is the repository and the timeout. The explicit setting wins over the server's (V07.1, V07.5), a different value arrives as itself (V07.2), and the server's value is the fallback (V07.4). The brief's alternative was a session manager that silently uses another timeout. V07.5 shows what that would look like: an exchange with a store of its own answers 1800 seconds, and the context's manager answers 45.

V07.1, V07.2, V07.4, V07.5 and V07.8 report the calls on the connection factory, and there were none, so none of them attempted a connection to Redis. V07.6 starts the context of V07.1 and does not report them.

**Scope and reuse.** The brief names [`examples/640-boot-session-timeout-provider`](../../examples/640-boot-session-timeout-provider/README.md), as of `c998f984f008`. Its question of competing timeout sources is kept. Its caller, observations and verdicts are not. [`Recorder.java`](../../verification/projects/spring-projects/spring-boot/50908/d849df08b6c48d98af7c6596e61596b2637ca76f-d2b538be086aa7af6c16a3d157a19ee76ee6499e/public/caller/Recorder.java) and [`Starts.java`](../../verification/projects/spring-projects/spring-boot/50908/d849df08b6c48d98af7c6596e61596b2637ca76f-d2b538be086aa7af6c16a3d157a19ee76ee6499e/public/caller/Starts.java) are copied unchanged from #50908's caller at `e3be2a63befc`, and [`Doubles.java`](../../verification/projects/spring-projects/spring-boot/52592/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f-efc07db70d8b74118a0509f3dee6719133d34065/public/caller/Doubles.java) from #52592's at `47c473de4db4`. No earlier evidence was reused.

The observations are of the two pinned `module/spring-boot-session-data-redis` archives, 4.0.11-SNAPSHOT, with Spring Framework 7.0.11, Spring Session 4.0.6 and Spring Data Redis 4.0.9. Unexamined:

- **The indexed repository type.** By its class file, `ReactiveRedisIndexedSessionRepository` subscribes to Redis events when it is created, so a context with it attempts a connection.
- **The servlet branch,** which the merge does not touch.
- **A saved or expired session, a committed response and a native image.**

## V08 · The virtual host of an address without a port

[#52819 review](../../verification/projects/spring-projects/spring-boot/52819/702af5e07240a15435e07c5ffee42d1103986187-61c339f1b03494b64048c5dc378e8c5bd90b3e5f/review.md) · `702af5e07240` → `61c339f1b034` · [Plan](../../verification/projects/spring-projects/spring-boot/52819/702af5e07240a15435e07c5ffee42d1103986187-61c339f1b03494b64048c5dc378e8c5bd90b3e5f/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52819/702af5e07240a15435e07c5ffee42d1103986187-61c339f1b03494b64048c5dc378e8c5bd90b3e5f/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52819/702af5e07240a15435e07c5ffee42d1103986187-61c339f1b03494b64048c5dc378e8c5bd90b3e5f/runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52819/702af5e07240a15435e07c5ffee42d1103986187-61c339f1b03494b64048c5dc378e8c5bd90b3e5f/runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/runtime.json)

Each context holds `AmqpRabbitAutoConfiguration`, a recording double of the client's `Environment`, and `fallback` as the configured virtual host. The connection details bean is read twice in V08.1 to V08.5, V08.7 and V08.8, and both reads agree on each build. The host is `mq.example` and the port 5672 on both builds unless a cell says otherwise.

| Row | Address | Parent | Landing |
|---|---|---|---|
| V08.1 | `amqp://mq.example/shop%2Fwest` | `shop%2Fwest` | `shop/west` |
| V08.2 | `amqp://mq.example:5672/shop%2Fwest` | `shop/west` | The same |
| V08.3 · Control | `amqp://mq.example` | `fallback` | The same |
| V08.4 | `amqp://mq.example/team+west%252Fblue`. `java.net.URI` gives the path `team+west%2Fblue` | `team+west%252Fblue` | `team+west%2Fblue` |
| V08.5 · added | `amqp://mq.example/%2F`, the default virtual host written out | `%2F` | `/` |
| V08.6 · added | V08.1 with an escaped user and password | User `us%3Aer`, the password still escaped, `shop%2Fwest` | User `us:er`, the password decoded, `shop/west` |
| V08.7 · added | `amqp://[::1]/shop%2Fwest` | Host `[::1]`, `shop%2Fwest` | Host `[::1]`, `shop/west` |
| V08.8 · added | The virtual host `100%`, its percent sign unescaped, without a port and then with one | Without: `100%`. With: every read throws `IllegalArgumentException` | Every read throws, in both forms |
| V08.9 · added | V08.1, with the real client connecting to a peer on loopback | The open frame names `vhost:shop%2Fwest`, once | `vhost:shop/west`, once |
| V08.10 · added | `amqp://mq.example/team@west` | Host `west`, `fallback`, user `mq.example/team` | The same |

**What was expected to change** is the short form, and it did. V08.1 and V08.2 disagree on the parent and agree on the landing. V08.4 rules out the brief's alternatives: form decoding would have turned the plus sign into a space, and a second pass would have made `%2F` a slash. V08.7 takes the changed branch by its second condition, because the colons of an IPv6 host stand inside brackets.

**What should stay fixed** is the endpoint, the long form and the fallback, and each did.

V08.6 shows that the changed line covers the user and the password as well. V08.8 is the other side of the change. `100%` is no legal path, and `java.net.URI` refuses it too, but an application that wrote it without a port was served by the parent. After the merge it must write `100%25`.

V08.9 follows the value to where it is used. Boot builds the real client environment, and a customizer changes only the host and port. The peer reads the client's AMQP 1.0 open frame and hangs up. It is no broker, so whether RabbitMQ accepts either name was not observed. In every other row the client's environment was asked for a connection builder, which Spring AMQP's connection factory does when it is created, and never for a connection.

### The at sign that stays

Boot splits the address at its first at sign, before it looks for the path. So `amqp://mq.example/team@west` is read as the user `mq.example/team` at the host `west`, with the fallback virtual host. Both builds do this, and the merge does not touch the statement.

RabbitMQ's [URI specification](https://www.rabbitmq.com/docs/uri-spec) defines the virtual host as an RFC 3986 segment, which may hold an at sign, and `java.net.URI` reads the same text as host `mq.example` and path `/team@west`. Against calling it a defect: the Boot sources and guides read for this page do not promise to accept every AMQP URI, and an escaped at sign is no separator (V08.6 has one in its password).

It is the review's one finding, `RC-7b033464ba`, assessed here as a **question for the maintainers**. Five searches of Spring Boot's tracker on 23 December 2026 found no report of it. By reading, the older `module/spring-boot-rabbitmq` holds the same statement at the landing. The user decides whether to file it.

**Scope and reuse.** The brief names [`examples/616-boot-compose-rabbit-vhost`](../../examples/616-boot-compose-rabbit-vhost/caller/PublicCaller.java), as of `34da303ab808`. Its check of the selected virtual host against what the client uses is kept. Its Compose service, broker and classic client are not, and no observation or verdict of it was reused. The three helper files are the same copies as in V07. `AmqpPeer.java` is new.

The observations are of the two pinned `module/spring-boot-amqp-rabbitmq` archives, 4.2.1-SNAPSHOT, with Spring Framework 7.1.0, Spring AMQP 4.2.0 and the RabbitMQ AMQP 1.0 client 1.7.0. Unexamined: an SSL bundle, the `amqps` scheme, a query after the path, a listener, a message sent, and the older RabbitMQ module.

## Inputs and limits

[Commission](../../briefs/accepted/boot-v07-v08-redis-amqp.md) · [Ordered comparisons](../../verification/project-submissions/f738d988b2d1d2b60d1b26509171858f2abba9c4bf9571c9f4589015e3d2a284/6ccf54fb57838e40299a221a134f5e03bffeddaf1e6f721640a89996185f0b80.json) · [Setup](boot-v01-v10-organic-setup.md) · [Caller manifest](../../verification/experiments/boot-v07-v08-redis-amqp/observations.manifest.json) · [Job history](../../verification/batches/boot-v07-v08-redis-amqp-observations.json)

Registration took the two cases with `--part`, reproduced both routing decisions of the brief and left the setup's other eight cases alone. The shared setup is unchanged, and no further task was needed. The optional companion package was not opened.

**One difference from the brief's wording.** Where it says a mock connection factory and a mock `Environment`, the callers use hand-written doubles, as the earlier Boot batches did. Each records every call by name, and no mocking library or agent runs in the observation JVM.

| Case | Tests setup executed | Landed tests transplanted onto the parent | Launch entries a side | Class files that differ |
|---|---:|---|---:|---:|
| V07 | None: its module's tests need Docker | None ran | 102 | 4 of 28 members |
| V08 | 63 | 33, of which 2 fail | 107 | 1 of 48 members |

No upstream test tells V07's two builds apart. V07.1, V07.2, V07.6 and V07.7 do. Setup's word `does-not-build` for V07's landed tests is no finding about the change: both sides built.

Compile and observation JVM are Temurin 25.0.5+8 in both cases. The class path is each module's `testRuntimeClasspath` from its receipt, because the runtime scope does not hold Boot Test's context runners.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| V07 | `20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00` | `787e9fa1a43e43590ec6978888a7b3d3de2591697738e8c778872c0e2025b026` | 17.1 s | 38.4 s | 56 s | 244 MiB |
| V08 | `20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513` | `67c714f25b461aa74e96dc6f85b4dce1ddb4888cbf61e7a5eef581af615e5f38` | 31.6 s | 36.5 s | 69 s | 279 MiB |

The times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`, all measured. Both jobs passed on their first attempt.

### Checks on the evidence

- **Every side against its prediction.** The plans and callers at `4f0aff84cc58` precede measurement. A script compared `observations.json` and the rows of `execution.json` with the registered value of each of the 36 outcomes. All are equal, and each staged review binds the plan it was measured under.
- **The bytes that ran.** All 418 ordered launch entries have the digests setup recorded. Within each pair only the changed module's own archive differs, at position 0.
- **One caller for both sides.** Before registration each caller was compiled against both class paths with no warning, and the class files were the same. The job compiled it once and used it on both sides. No caller was run on a pinned Boot archive outside the jobs.
- **Facts checked apart from Boot.** The decoding of each path was checked with the JDK and `spring-core` alone, and the peer of V08.9 with the client library alone, before registration.

### No symbolic attempt

No bounded proof was tried, by judgment and not because a checker stopped. V07's claims are about what a container creates, so a bounded model would be a proof about the model. V08's change is one call to a decoder that Spring owns, and a proof over short strings would mostly be a proof of that decoder.

### State of publication

Both reviews are staged from the collected receipts, read at `404bb1961941` on the canonical line. The review and run links above resolve once this line lands and maintenance publishes the reviews.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| V07 | `796867caa39ad2333b910d9786a0955dfb523751ad54692cbf03c62a8d19e8ef` | `45b295411b0b8aa05f1c1bcec6182b2bc0ce4bc5b9f7ccaed499834b9ee8cd78` |
| V08 | `c185b58fbccfde28950a185575579d0c687068d7a1e6f32c36fdbb884ecd7dd5` | `0e019f650c453d61aa83d3efe70435ce00312eff60fb86ad986c590f1d7769ad` |

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/f738d988b2d1d2b60d1b26509171858f2abba9c4bf9571c9f4589015e3d2a284/6ccf54fb57838e40299a221a134f5e03bffeddaf1e6f721640a89996185f0b80.json
```

### What waits for the watcher or the user

- **Landing and publication.** The watcher lands this line after review.
- **One assessment to record.** The request for `RC-7b033464ba` is ready for the watcher to record after landing, at `~/.cache/in-the-loop/boot-v07-v08/finding-preview/request.json`, SHA-256 `4438dacdd91998718f5a116ae1ece1982222b66c3e652e6076f40bd313071d71`.
- **Whether to ask upstream** about V08.10 is the user's decision.
- **Checks nobody ran.** A saved session on a Redis server for V07, and a RabbitMQ broker with a virtual host whose name holds a slash for V08. Each needs its own setup.

## Stopping point

Reached for both comparisons and all eight rows of the brief, and for the ten added. Every row has a finite observation on both pinned revisions, with its control, pins and receipt. No row awaits a retry, no case is withheld and no prerequisite is unmet. No result extends to later revisions, released archives, other JDKs or untested inputs.
