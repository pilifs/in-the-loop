# Proof Workflow review

Spring Boot #52802 · Apply inbound size limits before Netty builds a gRPC server

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows V02.1 to V02.5 are the brief’s. Rows V02.6 to V02.11 were added by this run and registered with them, before any measurement. The observations are of `GrpcServerAutoConfiguration` in the two pinned module/spring-boot-grpc-server archives (4.2.1-SNAPSHOT) with Spring gRPC 1.1.2, gRPC 1.84.1, Spring Framework 7.1.1 build 20261210.175743-14, Micrometer 1.18.1 build 20261211.190246-14, Spring Security 7.2.1 build 20261210.102520-58 and Reactor Core 3.9.1 build 20261209.070611-1 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it, without `io.grpc:grpc-netty-shaded`: the brief asks for unshaded Netty alone. The same names stand in the same order on both sides, and the changed module’s own jar is first and the only one that differs. Mockito 5.24.0 supplies the lifecycle bean in every row, and in V02.4 and V02.10 the recorder and the static stub of `forPort`, which is confirmed and closed. It attaches its agent to the observation JVM. An answer says whether the builder that reached the application callback was genuine. V02.10 sets each count on the bound `GrpcServerProperties` of one running context. It is a named finite set and no statement about the counts between them. V02.8 and V02.9 start the created server on the loopback address and call it with zero, one, seven and eight bytes, which the brief leaves outside. They say nothing about large messages or about metadata in a real call. `UNAVAILABLE` is reported without its text, which depends on when the connection is lost. TLS, shaded Netty, the servlet transport and keep-alive settings are outside the rows.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `9787e53cbc00`.** The original JVM observation was `{"return": "bound message -1 and metadata 8192; NettyGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: bytes must be non-negative: -1, without a cause, raised in io.grpc.netty.NettyServerBuilder.maxInboundMessageSize; 0 application callback(s)"}`.

**Landed revision `effdb9c2a665`.** The original JVM observation was `{"return": "bound message -1 and metadata 8192; NettyGrpcServerFactory.createServer() returns a server that says: Not started; 1 application callback(s) on [a genuine NettyServerBuilder]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/9787e53cbc00107478564624ff1ff08b390f761b...effdb9c2a66597b2e648336a672157aefd3d84e1) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52802) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V02.1

Parent throws `IllegalArgumentException` from the message setter with `-1` and zero callbacks → merge builds an unstarted server with one callback.

Set message to `-1` and metadata to `8192`.

The documented sentinel means the highest possible limit. Netty rejects negative message sizes before subsequent customizers run.

Falsifier — The merged factory fails or skips the application callback.

Alternative implementation — The merged factory fails or skips the application callback.

Distinguishing public observation — Set message to `-1` and metadata to `8192`. Parent throws `IllegalArgumentException` from the message setter with `-1` and zero callbacks → merge builds an unstarted server with one callback.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message -1 and metadata 8192; NettyGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: bytes must be non-negative: -1, without a cause, raised in io.grpc.netty.NettyServerBuilder.maxInboundMessageSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message -1 and metadata 8192; NettyGrpcServerFactory.createServer() returns a server that says: Not started; 1 application callback(s) on [a genuine NettyServerBuilder]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Variation · V02.2

Parent throws `IllegalArgumentException` with `-2147483648` and zero callbacks → merge builds with one callback.

Change only the message count to `2147483648`.

The first count above the positive int range has only the sign bit set when narrowed. Saturation should instead allow construction.

Falsifier — The merge still throws, the parent accepts the count, or the callback runs on a failed conversion.

Alternative implementation — The merge still throws, the parent accepts the count, or the callback runs on a failed conversion.

Distinguishing public observation — Change only the message count to `2147483648`. Parent throws `IllegalArgumentException` with `-2147483648` and zero callbacks → merge builds with one callback.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message 2147483648 and metadata 8192; NettyGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: bytes must be non-negative: -2147483648, without a cause, raised in io.grpc.netty.NettyServerBuilder.maxInboundMessageSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message 2147483648 and metadata 8192; NettyGrpcServerFactory.createServer() returns a server that says: Not started; 1 application callback(s) on [a genuine NettyServerBuilder]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Control · V02.3

Both build with one callback on the Netty builder.

Use message `2147483647` and metadata `8192`.

The largest representable count needs no special conversion and meets the transport’s input check.

Falsifier — An exception or a callback count other than one.

Alternative implementation — An exception or a callback count other than one.

Distinguishing public observation — Use message `2147483647` and metadata `8192`. Both build with one callback on the Netty builder.

Independent control — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message 2147483647 and metadata 8192; NettyGrpcServerFactory.createServer() returns a server that says: Not started; 1 application callback(s) on [a genuine NettyServerBuilder]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message 2147483647 and metadata 8192; NettyGrpcServerFactory.createServer() returns a server that says: Not started; 1 application callback(s) on [a genuine NettyServerBuilder]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Challenge · V02.4

With a non-validating recorder, `[message(7), metadata(-1), callback, build]` → `[message(2147483647), metadata(2147483647), callback, build]`.

Set message to `4294967303` and metadata to `-1`. Repeat the factory call on a fresh context with a recording Netty builder substituted at its public factory method. Trace only the message setter, metadata setter, application callback and build.

The message count is 4,294,967,296 plus seven. Simply accepting the request could hide a positive truncated value. The second setter checks the independent metadata path.

Falsifier — A successful merge that forwards seven, forwards a negative number, omits a setter or changes the sequence.

Alternative implementation — An overflowing count could wrap to seven and still build. The recorder shows the number that arrives. Two setters show that the metadata limit has a path of its own.

Distinguishing public observation — Bind message `4294967303` and metadata `-1`. Call the factory with real Netty. On a fresh context call it again while `NettyServerBuilder.forPort(int, ServerCredentials)` returns a recorder that checks nothing, and read the order and arguments of the two size setters, the application callback and `build`.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "genuine: bound message 4294967303 and metadata -1; NettyGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: maxInboundMetadataSize must be positive: -1, without a cause, raised in io.grpc.netty.NettyServerBuilder.maxInboundMetadataSize; 0 application callback(s) | recorder: createServer() returns the recorder's server; substituted [forPort(0, InsecureServerCredentials)]; trace [message(7), metadata(-1), callback, build]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "genuine: bound message 4294967303 and metadata -1; NettyGrpcServerFactory.createServer() returns a server that says: Not started; 1 application callback(s) on [a genuine NettyServerBuilder] | recorder: createServer() returns the recorder's server; substituted [forPort(0, InsecureServerCredentials)]; trace [message(2147483647), metadata(2147483647), callback, build]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Boundary · V02.5

Parent throws `IllegalArgumentException` at Netty’s metadata setter → merge throws `IllegalStateException` with `Unsupported max size value -2B`. No application callback on either.

With real Netty, use message `1024` and metadata `-2`.

Only `-1` is a sentinel. Other negatives must be rejected before the merged configuration calls the transport setter.

Falsifier — Construction succeeds or the merge still relies on Netty to reject the value.

Alternative implementation — Construction succeeds or the merge still relies on Netty to reject the value.

Distinguishing public observation — With real Netty, use message `1024` and metadata `-2`. Parent throws `IllegalArgumentException` at Netty’s metadata setter → merge throws `IllegalStateException` with `Unsupported max size value -2B`. No application callback on either.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message 1024 and metadata -2; NettyGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: maxInboundMetadataSize must be positive: -2, without a cause, raised in io.grpc.netty.NettyServerBuilder.maxInboundMetadataSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message 1024 and metadata -2; NettyGrpcServerFactory.createServer() throws java.lang.IllegalStateException: Unsupported max size value -2B, without a cause, raised in org.springframework.boot.grpc.server.autoconfigure.PropertiesServerBuilderCustomizer.maxSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Variation · V02.6

Parent throws `IllegalArgumentException` at Netty’s message setter → merge throws `IllegalStateException` with `Unsupported max size value -2B`. No application callback on either.

With real Netty, use message `-2` and metadata `8192`.

The rule is the same for both limits. V02.5 shows it on the metadata path only.

Falsifier — The merge passes the value to Netty or accepts it.

Alternative implementation — The merge could check one of the two limits and leave the other to the transport.

Distinguishing public observation — With real Netty, use message `-2` and metadata `8192`. Parent throws `IllegalArgumentException` at Netty’s message setter → merge throws `IllegalStateException` with `Unsupported max size value -2B`. No application callback on either.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message -2 and metadata 8192; NettyGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: bytes must be non-negative: -2, without a cause, raised in io.grpc.netty.NettyServerBuilder.maxInboundMessageSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message -2 and metadata 8192; NettyGrpcServerFactory.createServer() throws java.lang.IllegalStateException: Unsupported max size value -2B, without a cause, raised in org.springframework.boot.grpc.server.autoconfigure.PropertiesServerBuilderCustomizer.maxSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Variation · V02.7

Both throw Netty’s `IllegalArgumentException`: `maxInboundMetadataSize must be positive: 0`. No application callback on either.

With real Netty, use message `1024` and metadata `0`.

The rule refuses negatives other than `-1`. Zero is a representable count and is passed on, and Netty requires a positive metadata size.

Falsifier — The merge replaces zero, or refuses it before Netty does.

Alternative implementation — The merge could treat zero as unlimited, as some settings do.

Distinguishing public observation — With real Netty, use message `1024` and metadata `0`. Both throw Netty’s `IllegalArgumentException`: `maxInboundMetadataSize must be positive: 0`. No application callback on either.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message 1024 and metadata 0; NettyGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: maxInboundMetadataSize must be positive: 0, without a cause, raised in io.grpc.netty.NettyServerBuilder.maxInboundMetadataSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message 1024 and metadata 0; NettyGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: maxInboundMetadataSize must be positive: 0, without a cause, raised in io.grpc.netty.NettyServerBuilder.maxInboundMetadataSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Challenge · V02.8

The server starts and both calls end with `UNAVAILABLE` → both calls are answered.

Set message to `4GB` and metadata to `8192`. Start the created server on a free local port and make one call without a byte and one with a single byte.

4 GB is 4,294,967,296 bytes, whose low 32 bits are zero. Netty’s setter accepts zero, and its connection handler requires a positive message size.

Falsifier — The parent answers a call, or the merge fails one.

Alternative implementation — A server that is created and started without an error could be taken to have the configured limit.

Distinguishing public observation — Set message to `4GB` and metadata to `8192`. Start the created server on a free local port and make one call without a byte and one with a single byte. The server starts and both calls end with `UNAVAILABLE` → both calls are answered.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message 4294967296 and metadata 8192; the server starts; 0 byte(s): ended with UNAVAILABLE; 1 byte(s): ended with UNAVAILABLE"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message 4294967296 and metadata 8192; the server starts; 0 byte(s): answered by the server after 0 byte(s); 1 byte(s): answered by the server after 1 byte(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Variation · V02.9

Seven bytes are answered and eight end with `RESOURCE_EXHAUSTED`: `gRPC message exceeds maximum size 7: 8` → both calls are answered.

Set message to `4294967303`, as in V02.4, and metadata to `8192`. Start the created server on a free local port and make calls with seven and eight bytes.

V02.4 records the argument seven at the builder. The size at which a call is refused is where a client meets it.

Falsifier — The parent answers eight bytes, or the merge refuses either call.

Alternative implementation — The setter’s argument might not be the limit that is enforced.

Distinguishing public observation — Set message to `4294967303`, as in V02.4, and metadata to `8192`. Start the created server on a free local port and make calls with seven and eight bytes. Seven bytes are answered and eight end with `RESOURCE_EXHAUSTED`: `gRPC message exceeds maximum size 7: 8` → both calls are answered.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message 4294967303 and metadata 8192; the server starts; 7 byte(s): answered by the server after 7 byte(s); 8 byte(s): ended with RESOURCE_EXHAUSTED: gRPC message exceeds maximum size 7: 8"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message 4294967303 and metadata 8192; the server starts; 7 byte(s): answered by the server after 7 byte(s); 8 byte(s): answered by the server after 8 byte(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Challenge · V02.10

On each path 91 counts arrive as the rule says, and 62 of the 96 counts above the int range arrive as zero or more → all 373 arrive as the rule says on each path.

For 373 counts, compare what the recorder receives with the documented rule in arbitrary precision, once on the message path and once on the metadata path. The counts are each power of two up to 2^62 with its two neighbours, the negatives of these and the two ends of `long`.

The rule: `-1` is 2147483647, other negatives are refused, and every other count is the smaller of itself and 2147483647. The parent keeps the low 32 bits.

Falsifier — One count that the merge does not treat as the rule says, on either path.

Alternative implementation — The merge could handle only the overflows that narrow to a negative number, or only counts up to a certain width. The rows above meet three counts beyond the int range.

Distinguishing public observation — For 373 counts, compare what the recorder receives with the documented rule in arbitrary precision, once on the message path and once on the metadata path. The counts are each power of two up to 2^62 with its two neighbours, the negatives of these and the two ends of `long`. On each path 91 counts arrive as the rule says, and 62 of the 96 counts above the int range arrive as zero or more → all 373 arrive as the rule says on each path.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "message: 91 of 373 counts arrive as the rule says; otherwise -1: 1, below -1: 185, above 2147483647: 96, of which 62 arrive as a count that is not negative | metadata: 91 of 373 counts arrive as the rule says; otherwise -1: 1, below -1: 185, above 2147483647: 96, of which 62 arrive as a count that is not negative"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "message: 373 of 373 counts arrive as the rule says; otherwise -1: 0, below -1: 0, above 2147483647: 0, of which 0 arrive as a count that is not negative | metadata: 373 of 373 counts arrive as the rule says; otherwise -1: 0, below -1: 0, above 2147483647: 0, of which 0 arrive as a count that is not negative"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

### Variation · V02.11

Parent throws `IllegalArgumentException`: `bytes must be >= 0` and zero callbacks → merge builds an unstarted server with one callback.

Add `spring.grpc.server.inprocess.name=probe` and set both limits to `-1`. Call `createServer()` on the context’s in-process factory, with the application’s customizer typed for the in-process builder.

Both factories receive their settings through the same property customizer.

Falsifier — The merge fails, or the parent accepts the value.

Alternative implementation — The merge could special-case the Netty builder.

Distinguishing public observation — Add `spring.grpc.server.inprocess.name=probe` and set both limits to `-1`. Call `createServer()` on the context’s in-process factory, with the application’s customizer typed for the in-process builder. Parent throws `IllegalArgumentException`: `bytes must be >= 0` and zero callbacks → merge builds an unstarted server with one callback.

Independent control — V02.3 — The largest representable count needs no special conversion and meets the transport’s input check.

Independent control — V02.3

- **parent** · finite original JVM · matched. {"return": "bound message -1 and metadata -1; InProcessGrpcServerFactory.createServer() throws java.lang.IllegalArgumentException: bytes must be >= 0, without a cause, raised in io.grpc.ServerBuilder.maxInboundMessageSize; 0 application callback(s)"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound message -1 and metadata -1; InProcessGrpcServerFactory.createServer() returns a server that says: Not started; 1 application callback(s) on [a genuine InProcessServerBuilder]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/observations.json)

## Preservation and coverage

Registered controls include V02.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 24.1 minutes after submission.

[`20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35` job specification](../../../../../jobs/2026/12/23/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35.json)

[Execution record and original classpath](runs/20261223-074130-boot-v01-v02-grpc-ob-v02-3eedad35/execution.json)

examples/607-boot-webserver-restart-drain/caller/PublicCaller.java (as of c679a48e3aac), the fixture the brief names, makes a web server and controls its start, stop and drain itself. What is kept is that separation: creating the server is one step and its lifecycle another, and the context starts nothing. No observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15). Starts.java, which writes a failed context start as its chain of causes, is reused byte for byte from verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/public/caller/Starts.java (registered at 47c473de4d, SHA-256 e8e2f75d597a). No row predicts such a failure. Outcome.java and Probe.java are new and are the same bytes in V01 and V02. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
