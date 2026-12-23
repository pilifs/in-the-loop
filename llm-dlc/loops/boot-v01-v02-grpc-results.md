# Spring Boot V01–V02 · gRPC channel names and server limits

**Both merges did what they set out to do, and one brief prediction was wrong on both sides.** The callers ran 22 histories on both original revisions: the brief's nine rows and 13 that this run added and registered with them, before any measurement. All 44 observations matched the registered predictions. Fourteen histories changed and eight stayed the same. For the last step of V01.4 this run registered another outcome than the brief, and the observation matched it. One row found a defect that #52984 leaves in place.

| What stands out | Parent | Landing | What it means |
|---|---|---|---|
| [V01.4 and V01.9 · A mapped name is supported and cannot be created](#v01--a-named-in-process-channel) | `supports("custom")` is true, and `createChannel("custom")` throws | The same | The brief expected a channel on both sides. Boot sets a load-balancing policy for a name that has no channel property, and gRPC refuses a policy on an in-process builder. One property avoids it (V01.10). |
| [V01.6 · A longer name reached the wrong server](#v01--a-named-in-process-channel) | A call on `long-alias-other` is answered by the server `other` | It is answered by `test`, the configured one | The parent cut eleven characters off any name. A short name failed loudly. A longer one gave an open channel, the right callback and the wrong server. |
| [V02.8 · A limit of `4GB` made a server that refused even an empty call](#v02--inbound-size-limits) | The server starts, and calls with no byte and with one both end with `UNAVAILABLE` | Both are answered | 4 GB has 32 zero bits at its low end, so the limit became zero. Netty's builder accepts zero and its connection handler does not. |
| [V02.9 · The brief's overflowing count is the enforced limit](#v02--inbound-size-limits) | Seven bytes are answered, and eight are refused | Both are answered | A configured 4,294,967,303 bytes was a limit of seven. |

The brief asks what a caller can establish about the two changes.

- **The client (V01).** After #52984 the in-process factory resolves a configured name before it picks a transport. `local` with the target `in-process:test` is supported, gives a channel through the composite and directly, and a call on it reaches the server `test`. An application's own mapping still replaces Boot's, and it can read Boot's first.
- **The server (V02).** After #52802 a limit of `-1` or above 2,147,483,647 reached the builder as 2,147,483,647 in every row, for messages and for metadata. Boot refused every other negative in the rows with its own message, before the transport saw it. Zero is still passed on, and Netty refuses it for metadata.

- **Changed as intended:** 14 rows. The brief's V01.1, V01.2, V01.4, V02.1, V02.2, V02.4 and V02.5, and the added V01.5, V01.6, V02.6, V02.8, V02.9, V02.10 and V02.11.
- **Stayed fixed:** eight rows. The controls V01.3 and V02.3, and the added V01.7, V01.8, V01.9, V01.10, V01.11 and V02.7.
- **Differed from the brief:** the last step of V01.4, on both sides.
- **Differed from the registered prediction:** none.

Each kind of result is reported on its own:

- **Finite JVM observation:** all 22 rows on both sides. V02.10 covers a named set of 373 counts. Every other row is one history on named inputs.
- **Bounded proof and counterexample from a checker:** none. No symbolic attempt was made ([why](#no-symbolic-attempt)).
- **Source check:** the cause of V01.4 and V01.9 was read in the pinned class files before it was observed. That Boot's property customizer is the same Git blob `69ed2c336092` on both pins was read from the mirror.
- **Open question:** whether Boot should set no policy for a name whose mapping it cannot see. That is for its maintainers.

The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

## V01 · A named in-process channel

[#52984 review](../../verification/projects/spring-projects/spring-boot/52984/05c8ed6977e1f6efe40897da09f94992bee503bf-f28642af3ed7ec3480af952a7eda2eb90e54b7e4/review.md) · `05c8ed6977e1` → `f28642af3ed7` · [Plan](../../verification/projects/spring-projects/spring-boot/52984/05c8ed6977e1f6efe40897da09f94992bee503bf-f28642af3ed7ec3480af952a7eda2eb90e54b7e4/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52984/05c8ed6977e1f6efe40897da09f94992bee503bf-f28642af3ed7ec3480af952a7eda2eb90e54b7e4/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52984/05c8ed6977e1f6efe40897da09f94992bee503bf-f28642af3ed7ec3480af952a7eda2eb90e54b7e4/runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52984/05c8ed6977e1f6efe40897da09f94992bee503bf-f28642af3ed7ec3480af952a7eda2eb90e54b7e4/runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/runtime.json)

Each row starts one context with the three auto-configurations the brief names. A customizer typed for the in-process builder records the target it is given. *Composite* is what `getBean(GrpcChannelFactory.class)` returns when both transports are there.

| Row | History | Parent | Landing |
|---|---|---|---|
| V01.1 | `local` on the composite | Not supported. `IllegalStateException`: `No grpc channel factory found that supports target : local`. No callback | Supported. An open channel and `[local]` |
| V01.2 | `local` on the in-process factory | Not supported. `StringIndexOutOfBoundsException`: `Range [11, 5) out of bounds for length 5`. No callback | Supported. An open channel and `[local]` |
| V01.3 · Control | The literal `in-process:test` on the composite | Supported. An open channel and `[in-process:test]` | The same |
| V01.4 | An application's customizer reads `supports("local")`, then maps only `custom`. After refresh, `local`, `custom` and a channel for `custom` | `false`, then `[false, true]`. `createChannel("custom")` throws. No callback | `true`, then `[false, true]`. `createChannel("custom")` throws. No callback |
| V01.5 · added | V01.1 and one call, with in-process servers `test` and `other` | No channel | The call is answered by `test` |
| V01.6 · added | `long-alias-other`, configured for `in-process:test`, on the in-process factory, and one call | Not supported. An open channel and `[long-alias-other]`. The call is answered by `other` | Supported. The same callback. The call is answered by `test` |
| V01.7 · added | The literal, with channel settings of its own, on the composite, and one call | Supported. `[in-process:test]`, answered by `test` | The same |
| V01.8 · added | `remote`, configured for `static://localhost:9090`, on the composite | Not supported by the in-process factory. Netty builds the channel: `[remote]` | The same |
| V01.9 · added, remaining defect | V01.4's customizer in a context without Netty. The injected factory is the in-process one | `supports("custom")` is true. `createChannel("custom")` throws. No callback | The same |
| V01.10 · added | V01.9 with `spring.grpc.client.channel.custom.target=in-process:test` | An open channel and `[custom]` | The same |
| V01.11 · added | V01.4's customizer, and `custom` on the composite | The in-process factory supports it. Netty builds the channel: `[custom]` from its builder and no in-process callback | The same |

**The change.** The parent's composite asks both factories and neither accepts `local`: Netty resolves the name to an in-process target and declines, and the in-process factory does not resolve it. On the landing the in-process factory resolves it (V01.1). Asked directly, the parent's factory takes the name for a target and drops its first eleven characters, the length of `in-process:`. `local` has five (V01.2). A name of eleven or more leaves a remainder, and `long-alias-other` leaves `other`, which is a server of its own in V01.6. The channel is open and the callback is right, and the call goes to the wrong server. The pull request's text describes this for longer names.

**What a weaker check would miss.** V01.7 gives the literal target an entry of its own, whose target stays the default network address. A mapping that also looked literals up would send the channel there. V01.3 could not show it, because the factory accepts the prefix before it asks the mapping. The landing leaves literals alone. In V01.8 the landing's in-process factory does not take a name that belongs to Netty.

**The brief's V01.4.** The three booleans are as the brief says: `[false, false, true]` on the parent and `[true, false, true]` on the landing. The brief expects that both sides then create the channel and report `[custom]`. Both throw `IllegalStateException`: `directServerAddress is set (test), which forbids the use of load-balancing policy`. It is raised in gRPC's `ManagedChannelImplBuilder`. Boot's property customizer runs before the application's, finds no entry for `custom` and uses the default settings. Their target is a network address, so it sets the `round_robin` policy. An in-process builder has a direct address, and gRPC refuses a policy on one. The landed test of this customization asks `supports("custom")` and creates no channel.

V01.9 shows the same without the second transport, where the in-process factory is the one an application is given. V01.10 adds one property for `custom` with an in-process target. Boot then sets no policy, and the channel opens. The mapping itself is therefore not what gRPC refuses. The customizer is the same file on both pins, so #52984 neither made this nor set out to fix it. An application that builds its mapping from the channel properties is not affected. The pull request names one such project.

V01.11 is a limit of the same extension point and no defect. The composite takes the first factory that supports a name, and the Netty factory supports every name that its own mapping does not turn into an in-process target. A mapping set on the in-process factory alone is therefore not used through the composite.

**Scope and reuse.** [`examples/598-boot-fallback-bean-order`](../../examples/598-boot-fallback-bean-order/caller/PublicCaller.java), as of `6b3d80f838e6`, is the fixture the brief names. Its reading of the selected bean and its alternatives is kept. No observation or verdict of it was reused. `Recorder.java` is reused byte for byte from [#52179's caller](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java), registered at `94c1a335194c`, and `Starts.java` from [#52562's caller](../../verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/public/caller/Starts.java), registered at `47c473de4db4`, in both cases. No row saw the failed context start they report. The calls stay in one JVM. No Netty channel was connected and no address was resolved. TLS, coroutine stubs, health checks and a remote server are outside the rows.

## V02 · Inbound size limits

[#52802 review](../../verification/projects/spring-projects/spring-boot/52802/9787e53cbc00107478564624ff1ff08b390f761b-effdb9c2a66597b2e648336a672157aefd3d84e1/review.md) · `9787e53cbc00` → `effdb9c2a665` · [Plan](../../verification/projects/spring-projects/spring-boot/52802/9787e53cbc00107478564624ff1ff08b390f761b-effdb9c2a66597b2e648336a672157aefd3d84e1/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52802/9787e53cbc00107478564624ff1ff08b390f761b-effdb9c2a66597b2e648336a672157aefd3d84e1/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52802/9787e53cbc00107478564624ff1ff08b390f761b-effdb9c2a66597b2e648336a672157aefd3d84e1/runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52802/9787e53cbc00107478564624ff1ff08b390f761b-effdb9c2a66597b2e648336a672157aefd3d84e1/runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/runtime.json)

Each row binds two byte counts, reads them back from `GrpcServerProperties` and calls `createServer()` once. The lifecycle bean is a mock, so the context starts nothing. A server that was made says `Not started` when asked for its port. *Callbacks* counts the application's customizer, which runs after Boot's.

| Row | Message | Metadata | Parent | Landing |
|---|---|---|---|---|
| V02.1 | `-1` | `8192` | Netty's `IllegalArgumentException`: `bytes must be non-negative: -1`. 0 callbacks | A server, not started. 1 callback |
| V02.2 | `2147483648` | `8192` | The same exception with `-2147483648`. 0 callbacks | A server, not started. 1 callback |
| V02.3 · Control | `2147483647` | `8192` | A server, not started. 1 callback | The same |
| V02.4, real Netty | `4294967303` | `-1` | `maxInboundMetadataSize must be positive: -1`. 0 callbacks | A server, not started. 1 callback |
| V02.4, recorder | `4294967303` | `-1` | `[message(7), metadata(-1), callback, build]` | `[message(2147483647), metadata(2147483647), callback, build]` |
| V02.5 | `1024` | `-2` | Netty's `IllegalArgumentException`: `maxInboundMetadataSize must be positive: -2`. 0 callbacks | Boot's `IllegalStateException`: `Unsupported max size value -2B`. 0 callbacks |
| V02.6 · added | `-2` | `8192` | Netty's `bytes must be non-negative: -2`. 0 callbacks | Boot's `Unsupported max size value -2B`. 0 callbacks |
| V02.7 · added | `1024` | `0` | Netty's `maxInboundMetadataSize must be positive: 0`. 0 callbacks | The same |
| V02.8 · added, started | `4GB` | `8192` | Calls with 0 and 1 bytes end with `UNAVAILABLE` | Both are answered |
| V02.9 · added, started | `4294967303` | `8192` | 7 bytes are answered. 8 end with `RESOURCE_EXHAUSTED`: `gRPC message exceeds maximum size 7: 8` | Both are answered |
| V02.10 · added | 373 counts | 373 counts | 91 arrive as the documented rule says, on each path | All 373, on each path |
| V02.11 · added, in-process | `-1` | `-1` | gRPC's `bytes must be >= 0`. 0 callbacks | A server, not started. 1 callback |

**The change.** The parent keeps the low 32 bits of the configured count and lets the transport judge the result. That works up to 2,147,483,647 (V02.3). Above it the result depends on those bits: negative for `2147483648`, which Netty refuses (V02.2), and seven for `4294967303`, which it accepts (V02.4). The landing applies the rule first. V02.4's recorder confirms that `forPort(0, …)` was the entry the factory used, once, and that the application's callback comes between the setters and `build` on both sides.

**What the wrapped limit does.** The brief makes no claim about traffic, and its rows stop before a server starts. Two added rows start the created server on the loopback address, because there a user meets the difference. With the brief's count the parent refuses a message of eight bytes (V02.9). With `4GB` the limit is zero. Netty's setter accepts that, the server starts and no error is reported. When a connection arrives its handler refuses a limit of zero, and the connection is dropped, so even an empty call fails (V02.8). The handler's own message, `maxMessageSize must be positive: 0`, was seen in a check with the libraries alone and is not part of the row.

**The rule over the whole range.** V02.10 compares what the recorder receives with the rule computed in arbitrary precision. The counts are each power of two up to 2^62 with its two neighbours, their negatives and the two ends of `long`. On the parent 91 of 373 agree on each path. Of the 96 counts above 2,147,483,647, 62 arrive as zero or more, which a transport's message setter takes without an error. On the landing all agree. The set meets every bit position. It says nothing about the counts between.

**What stays.** Zero metadata is passed on, and Netty refuses it with a message that does not name the property (V02.7). The landing refuses other negatives itself on both paths (V02.5 and V02.6), with the value and without the property's name. The in-process server factory gets its limits from the same customizer and changes with it (V02.11).

**Scope and reuse.** [`examples/607-boot-webserver-restart-drain`](../../examples/607-boot-webserver-restart-drain/caller/PublicCaller.java), as of `c679a48e3aac`, is the fixture the brief names. Its separation of making a server from its lifecycle is kept. No observation or verdict of it was reused. `Outcome.java` and `Probe.java` are new and shared with V01. Mockito supplies the lifecycle bean, as the brief asks, and the recorder of V02.4 and V02.10. It attaches its agent to the observation JVM. Each answer says that the builder at the callback was genuine where no recorder was used. V02.10 sets its counts on the bound properties of one running context. TLS, the servlet transport, keep-alive settings, large messages and metadata in a real call are outside the rows. Shaded Netty was left off the class path.

## Inputs and limits

[Commission](../../briefs/accepted/boot-v01-v02-grpc.md) · [Ordered comparisons](../../verification/project-submissions/5ff533079ed2b8b6f37aec834e2781e973007732109906e3161d1a5040d9c749/f7230f5eb1e0b7197316f2f9eff1ab0bac1ec6dbe4cdb5f3547a5525e8260cba.json) · [Setup](../../verification/setups/boot-v01-v10-organic/setup-record.md) · [Input lock](../../verification/setups/boot-v01-v10-organic/input-lock.json) · [Caller manifest](../../verification/experiments/boot-v01-v02-grpc/observations.manifest.json) · [Job history](../../verification/batches/boot-v01-v02-grpc-observations.json)

Both source decisions match the brief's SHA-256 values, and the main-source blobs match its *Primary Git blobs*. Registration checked each parent as the first parent of its landing in the local mirror. Setup had made both cases ready on 22 December. This run changed nothing of it and asked for no further task.

| Case | Module | Tests setup executed | Landed tests on the parent | Launch entries a side | Members | Changed members |
|---|---|---:|---|---:|---:|---:|
| V01 | `module/spring-boot-grpc-client`, 4.1.4-SNAPSHOT | 69 | 1 of 36 fails | 127 | 58 | 1 |
| V02 | `module/spring-boot-grpc-server`, 4.2.1-SNAPSHOT | 12 | 6 of 9 fail | 128 | 103 | 12 |

V02's twelve are the changed customizer, the configuration metadata and ten nested classes of `GrpcServerProperties`, which differ in their line numbers alone. Only the module's own archive differs between the sides of a case, and it is first on the class path. Both cases were built, compiled and run on Temurin 25.0.5+8. They stand on snapshot builds, which setup's J12 names and its receipts pin by digest: V01 on Spring Framework 7.0.12 and Micrometer 1.17.4, V02 on Spring Framework 7.1.1, Micrometer 1.18.1, Spring Security 7.2.1 and Reactor Core 3.9.1. Both use Spring gRPC 1.1.2 and gRPC 1.84.1. The class path is each module's `testRuntimeClasspath` without `io.grpc:grpc-netty-shaded`, with the reason on record. A result holds for these builds.

The plans and callers at `b97f288caba5` precede measurement. Each job took the archives setup had built and rebuilt nothing. It compiled its caller once against the landing, used that caller on both sides and started a new JVM for each row and side.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| V01 | `20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea` | `989c77b5269895605ac8db227f8b39da2449a0b937ba74bfccfb0c6e22f9609a` | 47.9 s | 39.5 s | 89.0 s | 267 MiB |
| V02 | `20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35` | `c751d0e7c533aadec7823f0c1e0f6cd36beec9fb800d3a3384e2fecda482024d` | 71.4 s | 40.6 s | 112.0 s | 271 MiB |
| **Total** | | | **119.3 s** | **80.1 s** | **201.0 s** | |

The three times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`.

### Checks on the evidence

- **Every side against its prediction.** A script compared three readings of each of the 44 outcomes with the values registered in the plans: the collected `observations.json`, the rows of `execution.json` and the staged review. All are equal. Every row is `established` as a finite original-JVM observation, both jobs are fulfilled, and neither review lists an unexpected difference or a contradicted property.
- **The bytes that ran.** All 510 ordered launch entries of the two jobs have the names and digests that setup recorded. In each JVM the launcher checked from the class-loading log that every named class came from its registered archive: Boot’s changed class from the archive at position 0 in every row, and the Spring gRPC and gRPC classes from theirs.
- **Staging again.** Both reviews were staged twice, and every file kept its digest.
- **Callers that compile on both sides.** Before registration both callers compiled against the parent's and the landing's class paths without a warning. No caller was run on a pinned Boot archive outside the jobs.
- **Facts checked without Boot.** Before registration two programs ran with no Boot class on their class path. One used the JDK alone, for the bounds message, the narrowed counts and the totals of V02.10. The other used gRPC, Spring gRPC and Mockito, for the exceptions of the setters, the refused policy, the static stub and the answers of a started server at limits of zero, seven and 2,147,483,647.
- **Predictions from the sources.** The remaining values come from the pinned Boot sources, gRPC's sources at `c0ba89f3492e` and the class files of Spring gRPC 1.1.2.

### No symbolic attempt

V01 is about which bean and builder a container uses, and a bounded model of the container would be a proof about the model. V02's rule is a conversion of a `long`, where a proof for every count is possible in principle. The way to it from the public API leads through a started context, a property mapper with method references and a builder. The nearest class is package-private. V02.10 was chosen in its place: it goes through the context and the real factory and meets every bit position. A proof would add the counts between them.

### State of publication

Both reviews are staged from the collected receipts, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The run records under each `runs/` folder are in the collector's commit `e6b5f7b18e42` on the canonical line and join this line at the same landing.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| V01 | `bb06e3c70fc3cb447a3b6e236301aab18fd2a27aa18132bcece93d5b87b89170` | `756b874e8374e7f2f7047af3b8a24ab4e2d200e3e177e55cef4420a72eacfa04` |
| V02 | `f5852e258066ccaa492825a43d995e1ca7fce74d67888fbf00b2587836341563` | `3025b3083fe4bbe2c468d6bcdfcece8e9a98c02eda30ff011ca45af747d38bd9` |

Reopen the ordered results with the following command, once the reviews are published.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/5ff533079ed2b8b6f37aec834e2781e973007732109906e3161d1a5040d9c749/f7230f5eb1e0b7197316f2f9eff1ab0bac1ec6dbe4cdb5f3547a5525e8260cba.json
```

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line after review, and maintenance then publishes both reviews.
- **One candidate finding.** The review of #52984 lists `RC-4f6b74999f`, the remaining defect of V01.9. This run’s assessment is prepared and not recorded: *ambiguous*, present before the merge, no matching upstream report on 23 December, and *hold*. The request is `~/.cache/in-the-loop/finding-confirmation/boot-v01-v02-grpc/request.json` on this machine, for the watcher. A maintainer’s word on whether such a name needs a channel property would settle it. Whether to ask upstream is the user’s decision.
- **The status fix.** `project-register` registered both cases and then exited 1. The status it prints read a queue file of 30 November that was left in this workspace, whose entries carry fields retired on 22 December, and not the watcher's queue. `brief_queue.py status` failed the same way for every pull request here. `d1f7a577b9fe` makes `project_status` read the watcher's queue, with a test. The left file, `llm-dlc/loop-summaries/queue.json`, is ignored by Git and was not removed.
- **Two tests that fail inside a run.** `test_machine_budget.py` and `test_queue_order.py` call `brief_queue.py machine` and `archive`, which refuse to work inside a loop (VF-045). Each has one test that fails for every agent of a run, and both tests pass with that check stubbed out. An agent that changes `llm-dlc/tools/brief_queue.py` meets them. The tests could stub the check themselves. This run did not change them, because the brief's cases do not need it.
- **The job IDs.** The commit that registered the plans has an empty `Jobs:` line in its message. The IDs are in the table above and in the job history.
- **Checks nobody ran.** A channel to a remote server and an application that hits V01.9 in practice, for V01. Metadata limits in a real call, a message near 2 GB and the servlet transport, for V02.
- **Scratch.** The allocation `af5238f725e840138e30b8dc1dcc0af7` under `/srv/in-the-loop/proof-data/scratch/boot-v01-v02-grpc/` is not released. It holds the scripts that wrote the plans, the checks without Boot and the audit. No evidence lives only there.

## Stopping point

Reached for both comparisons and all nine rows of the brief, and for the 13 rows added. Every row has a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt. There are zero bounded proofs, zero checker counterexamples and zero differences from the registered predictions. One prediction of the brief, the last step of V01.4, did not hold on either side. One remaining defect is registered and was observed on both sides. No row awaits a measurement and no prerequisite is unmet.

No result extends to later Spring Boot revisions, released archives, other JDKs, other dependency builds or untested inputs.
