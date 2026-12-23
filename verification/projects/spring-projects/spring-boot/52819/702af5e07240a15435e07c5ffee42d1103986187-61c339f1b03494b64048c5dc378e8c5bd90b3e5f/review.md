# Proof Workflow review

Spring Boot #52819 · Decode the AMQP virtual host once when the port is omitted

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `V08.10` · Both split the address at the at sign: the host is `west`, the user is `mq.example/team` and the virtual host is the fallback. Both revisions returned `java.net.URI reads host mq.example, user null, path /team@west; host west, port 5672, virtual host fallback, user mq.example/team; calls on the client [environment.connectionBuilder]`. [Claim](#remaining-defect--v0810) · [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json) · candidate [`RC-7b033464ba`](../../../../../review-candidates.md#rc-7b033464ba)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows V08.1 to V08.4 are the brief’s. Rows V08.5 to V08.10 were added by this run and registered with them, before any measurement. The observations are of the two pinned module/spring-boot-amqp-rabbitmq archives (4.2.1-SNAPSHOT) with Spring Framework 7.1.0, Spring AMQP 4.2.0 and the RabbitMQ AMQP 1.0 client 1.7.0 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it, because the runtime scope does not hold Boot Test’s context runners. The same names stand in the same order on both sides, and the changed module’s own jar is first. No JUnit engine runs in a history. Where the brief says a mock Environment, the caller uses a hand-written double, a JDK dynamic proxy that records every call by name, so no mocking library or agent runs in the observation JVM. Spring AMQP’s connection factory asks the environment for a connection builder when it is created, and that call is part of each answer. A connection would show as builder.build after it. V08.9 is the one row with a socket. Boot builds the real client environment, and the caller’s peer on loopback reads the open frame and closes. The peer is no broker: whether RabbitMQ accepts the name was not observed. V08.6 puts its user and password together at run time and reports only which form the password has. An SSL bundle, the amqps scheme, a query after the path, the listener containers, a message sent and the older module/spring-boot-rabbitmq are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `702af5e07240`.** The original JVM observation was `{"return": "first read: host mq.example, port 5672, virtual host shop%2Fwest; second read: host mq.example, port 5672, virtual host shop%2Fwest; calls on the client [environment.connectionBuilder]"}`.

**Landed revision `61c339f1b034`.** The original JVM observation was `{"return": "first read: host mq.example, port 5672, virtual host shop/west; second read: host mq.example, port 5672, virtual host shop/west; calls on the client [environment.connectionBuilder]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/702af5e07240a15435e07c5ffee42d1103986187...61c339f1b03494b64048c5dc378e8c5bd90b3e5f) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52819) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V08.1

The virtual host is `shop%2Fwest` → `shop/west` on each read.

Use `amqp://mq.example/shop%2Fwest`.

The path after the leading separator encodes one slash inside the virtual host. An explicit 5672 selects the same address.

Falsifier — The merge preserves the escape, drops a segment, uses the fallback or changes the address.

Alternative implementation — The merge preserves the escape, drops a segment, uses the fallback or changes the address.

Distinguishing public observation — Use `amqp://mq.example/shop%2Fwest`. The virtual host is `shop%2Fwest` → `shop/west` on each read.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "first read: host mq.example, port 5672, virtual host shop%2Fwest; second read: host mq.example, port 5672, virtual host shop%2Fwest; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "first read: host mq.example, port 5672, virtual host shop/west; second read: host mq.example, port 5672, virtual host shop/west; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Variation · V08.2

Both return `shop/west`. The first two histories disagree on the parent and agree on the merge.

Change only the port from implicit to explicit in `amqp://mq.example:5672/shop%2Fwest`.

An explicit default port affects the parser branch while preserving both the endpoint and raw path.

Falsifier — The explicit form fails on either side, or the merged pair disagrees.

Alternative implementation — The explicit form fails on either side, or the merged pair disagrees.

Distinguishing public observation — Change only the port from implicit to explicit in `amqp://mq.example:5672/shop%2Fwest`. Both return `shop/west`. The first two histories disagree on the parent and agree on the merge.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "first read: host mq.example, port 5672, virtual host shop/west; second read: host mq.example, port 5672, virtual host shop/west; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "first read: host mq.example, port 5672, virtual host shop/west; second read: host mq.example, port 5672, virtual host shop/west; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Control · V08.3

Both return `fallback` on both reads.

Use `amqp://mq.example` with no path at all.

The URI contributes no virtual host. The independently configured fallback remains observable.

Falsifier — A null, default slash or empty host replaces the configured fallback.

Alternative implementation — A null, default slash or empty host replaces the configured fallback.

Distinguishing public observation — Use `amqp://mq.example` with no path at all. Both return `fallback` on both reads.

Independent control — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "first read: host mq.example, port 5672, virtual host fallback; second read: host mq.example, port 5672, virtual host fallback; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "first read: host mq.example, port 5672, virtual host fallback; second read: host mq.example, port 5672, virtual host fallback; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Challenge · V08.4

Parent repeats `team+west%252Fblue` → merge repeats `team+west%2Fblue`. The independent value is `team+west%2Fblue`.

Use `amqp://mq.example/team+west%252Fblue`. Compute `URI.create(input).getPath().substring(1)` independently before reading the bean twice.

One decoding pass turns the encoded percent into a literal percent and leaves a path plus sign intact. A second decoding would introduce a slash.

Falsifier — The merge introduces a space or slash, leaves the encoded percent intact or changes across reads.

Alternative implementation — The merge introduces a space or slash, leaves the encoded percent intact or changes across reads.

Distinguishing public observation — Use `amqp://mq.example/team+west%252Fblue`. Compute `URI.create(input).getPath().substring(1)` independently before reading the bean twice. Parent repeats `team+west%252Fblue` → merge repeats `team+west%2Fblue`. The independent value is `team+west%2Fblue`.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "java.net.URI's path is team+west%2Fblue; first read: host mq.example, port 5672, virtual host team+west%252Fblue; second read: host mq.example, port 5672, virtual host team+west%252Fblue; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "java.net.URI's path is team+west%2Fblue; first read: host mq.example, port 5672, virtual host team+west%2Fblue; second read: host mq.example, port 5672, virtual host team+west%2Fblue; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Variation · V08.5

The virtual host is `%2F` → `/` on each read.

Use `amqp://mq.example/%2F`, the default virtual host written out.

`%2F` is how a URI path writes RabbitMQ’s default virtual host, whose name is one slash.

Falsifier — The merge keeps the escape, returns an empty name or falls back.

Alternative implementation — The merge keeps the escape, returns an empty name or falls back.

Distinguishing public observation — Use `amqp://mq.example/%2F`, the default virtual host written out. The virtual host is `%2F` → `/` on each read.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "first read: host mq.example, port 5672, virtual host %2F; second read: host mq.example, port 5672, virtual host %2F; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "first read: host mq.example, port 5672, virtual host /; second read: host mq.example, port 5672, virtual host /; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Variation · V08.6

Parent returns the user, the password and the virtual host as written → merge returns all three decoded.

Put an escaped user and password before the host of V08.1. The caller builds the address at run time and says only which form the password has.

The changed line decodes three values: the user, the password and the virtual host. The user holds an escaped colon and the password an escaped at sign, so each must be escaped in a URI.

Falsifier — The merge decodes the virtual host and leaves the user or the password as written.

Alternative implementation — The merge decodes the virtual host and leaves the user or the password as written.

Distinguishing public observation — Put an escaped user and password before the host of V08.1. The caller builds the address at run time and says only which form the password has. Parent returns the user, the password and the virtual host as written → merge returns all three decoded.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "user us%3Aer; password is the escaped text; host mq.example, port 5672, virtual host shop%2Fwest; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "user us:er; password is the decoded text; host mq.example, port 5672, virtual host shop/west; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Variation · V08.7

The virtual host is `shop%2Fwest` → `shop/west`. The host stays `[::1]` and the port 5672 on both.

Change only the host of V08.1 to the IPv6 literal `[::1]`.

The colons of an IPv6 address stand inside its brackets, so this address omits the port too. It takes the changed branch by its second condition.

Falsifier — The merge keeps the escape for an IPv6 host, or reads part of the address as a port.

Alternative implementation — The merge keeps the escape for an IPv6 host, or reads part of the address as a port.

Distinguishing public observation — Change only the host of V08.1 to the IPv6 literal `[::1]`. The virtual host is `shop%2Fwest` → `shop/west`. The host stays `[::1]` and the port 5672 on both.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "first read: host [::1], port 5672, virtual host shop%2Fwest; second read: host [::1], port 5672, virtual host shop%2Fwest; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "first read: host [::1], port 5672, virtual host shop/west; second read: host [::1], port 5672, virtual host shop/west; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Challenge · V08.8

Without a port, `100%` is returned as written → every read throws `IllegalArgumentException`. With a port, every read throws on both.

Use the virtual host `100%`, with its percent sign unescaped, first without a port and then with `:5672`.

A percent sign that starts no escape is not legal in a URI: `java.net.URI` refuses the address. Spring’s `uriDecode` refuses it as well.

Falsifier — The merge returns a shortened name in place of an error, or the two forms still disagree.

Alternative implementation — The merge returns a shortened name in place of an error, or the two forms still disagree.

Distinguishing public observation — Use the virtual host `100%`, with its percent sign unescaped, first without a port and then with `:5672`. Without a port, `100%` is returned as written → every read throws `IllegalArgumentException`. With a port, every read throws on both.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "port omitted: first read: host mq.example, port 5672, virtual host 100%; second read: host mq.example, port 5672, virtual host 100%; calls on the client [environment.connectionBuilder] | port given: first read: host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), port throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), virtual host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern); second read: host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), port throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), virtual host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern); calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "port omitted: first read: host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), port throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), virtual host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern); second read: host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), port throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), virtual host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern); calls on the client [environment.connectionBuilder] | port given: first read: host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), port throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), virtual host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern); second read: host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), port throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern), virtual host throws java.lang.IllegalArgumentException(Incomplete trailing escape (%) pattern); calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Challenge · V08.9

The client asks for `vhost:shop%2Fwest` → `vhost:shop/west`, once.

Let Boot build the real client environment from the address of V08.1. A customizer changes only where it connects, to a peer on loopback that reads the open frame and hangs up.

The client names the virtual host in the `hostname` field of its AMQP 1.0 open frame, as `vhost:` and the name it was given. A broker looks up that name.

Falsifier — The bean gives the decoded name while the client still asks for the escaped one, or the client decodes it a second time.

Alternative implementation — The bean gives the decoded name while the client still asks for the escaped one, or the client decodes it a second time.

Distinguishing public observation — Let Boot build the real client environment from the address of V08.1. A customizer changes only where it connects, to a peer on loopback that reads the open frame and hangs up. The client asks for `vhost:shop%2Fwest` → `vhost:shop/west`, once.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "host mq.example, port 5672, virtual host shop%2Fwest; the client's open frames name [vhost:shop%2Fwest]; the connection was refused by the peer"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "host mq.example, port 5672, virtual host shop/west; the client's open frames name [vhost:shop/west]; the connection was refused by the peer"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

### Remaining defect · V08.10

Both split the address at the at sign: the host is `west`, the user is `mq.example/team` and the virtual host is the fallback.

Use `amqp://mq.example/team@west`, whose virtual host holds an unescaped at sign.

RFC 3986 allows an at sign in a path segment, and only one before the first slash ends the user. `java.net.URI` reads the host `mq.example`, no user and the path `/team@west`.

Falsifier — Either side returns the host `mq.example` and the virtual host `team@west`.

Alternative implementation — Either side returns the host `mq.example` and the virtual host `team@west`.

Distinguishing public observation — Use `amqp://mq.example/team@west`, whose virtual host holds an unescaped at sign. Both split the address at the at sign: the host is `west`, the user is `mq.example/team` and the virtual host is the fallback.

Independent control — V08.3 — The URI contributes no virtual host. The independently configured fallback remains observable.

Independent control — V08.3

- **parent** · finite original JVM · matched. {"return": "java.net.URI reads host mq.example, user null, path /team@west; host west, port 5672, virtual host fallback, user mq.example/team; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)
- **fix** · finite original JVM · matched. {"return": "java.net.URI reads host mq.example, user null, path /team@west; host west, port 5672, virtual host fallback, user mq.example/team; calls on the client [environment.connectionBuilder]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/observations.json)

## Preservation and coverage

Registered controls include V08.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 14.2 minutes after submission.

[`20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513` job specification](../../../../../jobs/2026/12/23/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513.json)

[Execution record and original classpath](runs/20261223-074121-boot-v07-v08-redis-a-v08-5fbe5513/execution.json)

examples/616-boot-compose-rabbit-vhost/caller/PublicCaller.java (as of 34da303ab808), which the brief names, reads the virtual host of the classic RabbitMQ connection details of a Compose service and connects to it. What is kept is the check of the selected virtual host against what the client then uses. Its Compose lifecycle, broker and classic client are not used, as the brief asks: the URI is supplied directly, and the client’s open frame is read by a peer in the caller. No observation or verdict of it is reused. Recorder.java and Starts.java come from the case of Spring Boot #50908 and Doubles.java from that of #52592, all three unchanged. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
