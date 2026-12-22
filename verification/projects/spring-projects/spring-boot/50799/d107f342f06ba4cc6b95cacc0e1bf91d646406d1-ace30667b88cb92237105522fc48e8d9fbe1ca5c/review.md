# Proof Workflow review

Spring Boot #50799 · Disabling overall gRPC health while keeping named services

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `U35.5` · Before the update both answer `SERVING` for `""` and `NOT_FOUND` for `checkout`. After it `checkout` is `NOT_SERVING` on both, and `""` is `NOT_SERVING` → `SERVING`. The parent `d107f342f06b` returned `orders reports DOWN and mail UP; before any update: check("") SERVING, check("checkout") error NOT_FOUND (unknown service checkout); after one update: check("") NOT_SERVING, check("checkout") NOT_SERVING; indicator calls during the update: …`. The merge `ace30667b88c` returned `orders reports DOWN and mail UP; before any update: check("") SERVING, check("checkout") error NOT_FOUND (unknown service checkout); after one update: check("") SERVING, check("checkout") NOT_SERVING; indicator calls during the update: orde…`. [Claim](#remaining-defect--u355) · [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json) · candidate [`RC-d45a747ada`](../../../../../review-candidates.md#rc-d45a747ada)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U35.1 to U35.4 are the brief’s. Row U35.5 was added by this run and registered with them, before any measurement. The observations are of the context Boot builds from the two pinned module/spring-boot-grpc-server archives (4.1.1-SNAPSHOT) with gRPC 1.81.0, Spring gRPC 1.1.0 and Spring Framework 7.0.8 on Temurin 25.0.5+8, from `HealthContributorRegistryAutoConfiguration` and `GrpcServerHealthAutoConfiguration`. No gRPC server, listener, scheduler or timer takes part, and `update` is called directly. U35.1 to U35.4 read the components and one update with a recording consumer. U35.5 updates the context’s own `HealthStatusManager` and asks its health service in process, as a server would for a unary check: it shows what a client would be told, and no call crosses a channel. The streaming `watch` call, reactive contributors, composite contributors and a status aggregator or mapper of the application’s own are outside the rows. The class path is the module’s `testRuntimeClasspath` as setup recorded it (its J2 and J5): one resolution by the build itself, which brings the context runner and AssertJ. Only the changed module’s jar differs between the sides, and no library is there at two versions.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `d107f342f06b`.** The original JVM observation was `{"return": "getServer() a component with isMember(orders) true and isMember(mail) true; service names []; indicator calls before the update: orders 0, mail 0; updates [(\"\", SERVING)]; indicator calls during the update: orders 1, mail 1"}`.

**Landed revision `ace30667b88c`.** The original JVM observation was `{"return": "getServer() null; service names []; indicator calls before the update: orders 0, mail 0; updates []; indicator calls during the update: orders 0, mail 0"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/d107f342f06ba4cc6b95cacc0e1bf91d646406d1...ace30667b88cb92237105522fc48e8d9fbe1ca5c) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50799) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U35.1

A server component, one `("", SERVING)` callback and one call to each indicator → null server, no callback and zero calls to either indicator.

Disable overall health with no named service entries.

`getServer()` documents null for no overall health. With no named consumers there is no work requiring a contributor result.

Falsifier — The merge suppresses the callback but still invokes an indicator, or publishes the empty service name.

Alternative implementation — The merge suppresses the callback but still invokes an indicator, or publishes the empty service name.

Distinguishing public observation — Disable overall health with no named service entries. A server component, one `("", SERVING)` callback and one call to each indicator → null server, no callback and zero calls to either indicator.

Independent control — U35.3 — Existing configuration defaults to overall health reporting.

Independent control — U35.3

- **parent** · finite original JVM · matched. {"return": "getServer() a component with isMember(orders) true and isMember(mail) true; service names []; indicator calls before the update: orders 0, mail 0; updates [(\"\", SERVING)]; indicator calls during the update: orders 1, mail 1"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)
- **fix** · finite original JVM · matched. {"return": "getServer() null; service names []; indicator calls before the update: orders 0, mail 0; updates []; indicator calls during the update: orders 0, mail 0"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)

### Variation · U35.2

Both have a server component, emit just `("", SERVING)` and invoke each indicator once.

Change only `include-overall-health` to `true`.

The overall component includes every contributor. Both report `UP`.

Falsifier — The merge suppresses all reporting or evaluates a contributor twice.

Alternative implementation — The merge suppresses all reporting or evaluates a contributor twice.

Distinguishing public observation — Change only `include-overall-health` to `true`. Both have a server component, emit just `("", SERVING)` and invoke each indicator once.

Independent control — U35.3 — Existing configuration defaults to overall health reporting.

Independent control — U35.3

- **parent** · finite original JVM · matched. {"return": "getServer() a component with isMember(orders) true and isMember(mail) true; service names []; indicator calls before the update: orders 0, mail 0; updates [(\"\", SERVING)]; indicator calls during the update: orders 1, mail 1"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)
- **fix** · finite original JVM · matched. {"return": "getServer() a component with isMember(orders) true and isMember(mail) true; service names []; indicator calls before the update: orders 0, mail 0; updates [(\"\", SERVING)]; indicator calls during the update: orders 1, mail 1"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)

### Control · U35.3

Both accept `orders` and `mail` via `getServer().isMember` and produce one `("", SERVING)` update.

Leave the property unset with the same two indicators and no named services.

Existing configuration defaults to overall health reporting.

Falsifier — Omitting the property behaves like explicit opt-out.

Alternative implementation — Omitting the property behaves like explicit opt-out.

Distinguishing public observation — Leave the property unset with the same two indicators and no named services. Both accept `orders` and `mail` via `getServer().isMember` and produce one `("", SERVING)` update.

Independent control — Existing configuration defaults to overall health reporting.

Independent control — U35.3

- **parent** · finite original JVM · matched. {"return": "getServer() a component with isMember(orders) true and isMember(mail) true; service names []; indicator calls before the update: orders 0, mail 0; updates [(\"\", SERVING)]; indicator calls during the update: orders 1, mail 1"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)
- **fix** · finite original JVM · matched. {"return": "getServer() a component with isMember(orders) true and isMember(mail) true; service names []; indicator calls before the update: orders 0, mail 0; updates [(\"\", SERVING)]; indicator calls during the update: orders 1, mail 1"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)

### Challenge · U35.4

Both include `orders` and exclude `mail` for checkout. Parent emits `("", SERVING)` then `("checkout", SERVING)` and reads each indicator once. Merge emits only checkout, reads orders once and never reads mail.

Keep overall health disabled and set `spring.grpc.server.health.service.checkout.include=orders`. Read `getService("checkout")` and update once.

Named service membership is independent of overall reporting. The updater shares results for the same contributor within a single pass.

Falsifier — The merge drops checkout or still consults mail, or the parent repeats the orders lookup.

Alternative implementation — Disabling overall health could switch off named services as well, or the named service could still be computed by asking every contributor. The null server and the empty update of U35.1 look the same in both cases.

Distinguishing public observation — Keep overall health disabled and set `spring.grpc.server.health.service.checkout.include=orders`. Read `getService("checkout")`, set the counters to zero and call `update` once with a recording consumer.

Independent control — U35.3 — Existing configuration defaults to overall health reporting.

Independent control — U35.3

- **parent** · finite original JVM · matched. {"return": "getServer() a component with isMember(orders) true and isMember(mail) true; service names [checkout]; getService(\"checkout\") a component with isMember(orders) true and isMember(mail) false; indicator calls before the update: orders 0, mail 0; updates [(\"\", SERVING), (\"checkout\", SERVING)]; indicator calls during the update: orders 1, mail 1"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)
- **fix** · finite original JVM · matched. {"return": "getServer() null; service names [checkout]; getService(\"checkout\") a component with isMember(orders) true and isMember(mail) false; indicator calls before the update: orders 0, mail 0; updates [(\"checkout\", SERVING)]; indicator calls during the update: orders 1, mail 0"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)

### Remaining defect · U35.5

Before the update both answer `SERVING` for `""` and `NOT_FOUND` for `checkout`. After it `checkout` is `NOT_SERVING` on both, and `""` is `NOT_SERVING` → `SERVING`.

Let `orders` report `DOWN` and `mail` `UP`. Disable overall health and set the `checkout` service to include `orders`. Ask the health service of the context’s `HealthStatusManager` for the names `""` and `checkout`, call `GrpcServerHealth.update(manager)` once and ask again.

gRPC’s `HealthStatusManager` starts with the overall name set to `SERVING`. The merge stops updating that name and does not clear it, so the initial value stays whatever the contributors report.

Falsifier — The merged service answers `NOT_FOUND` or `NOT_SERVING` for the overall name, or drops `checkout`.

Alternative implementation — With overall health disabled the overall name could stop being answered. A client that checks the empty service name, which is the default of a Kubernetes gRPC probe, would then be told that the service is unknown, and not that it is serving.

Distinguishing public observation — Let `orders` report `DOWN` and `mail` `UP`. Disable overall health and set the `checkout` service to include `orders`. Ask the health service of the context’s `HealthStatusManager` for the names `""` and `checkout`, call `GrpcServerHealth.update(manager)` once and ask again. Before the update both answer `SERVING` for `""` and `NOT_FOUND` for `checkout`. After it `checkout` is `NOT_SERVING` on both, and `""` is `NOT_SERVING` → `SERVING`.

Independent control — U35.3 — Existing configuration defaults to overall health reporting.

Independent control — U35.3

- **parent** · finite original JVM · matched. {"return": "orders reports DOWN and mail UP; before any update: check(\"\") SERVING, check(\"checkout\") error NOT_FOUND (unknown service checkout); after one update: check(\"\") NOT_SERVING, check(\"checkout\") NOT_SERVING; indicator calls during the update: orders 1, mail 1"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)
- **fix** · finite original JVM · matched. {"return": "orders reports DOWN and mail UP; before any update: check(\"\") SERVING, check(\"checkout\") error NOT_FOUND (unknown service checkout); after one update: check(\"\") SERVING, check(\"checkout\") NOT_SERVING; indicator calls during the update: orders 1, mail 0"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json)

## Preservation and coverage

Registered controls include U35.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.3 minutes after submission.

[`20261222-054808-boot-u31-u35-actuato-u35-96f6585d` job specification](../../../../../jobs/2026/12/22/20261222-054808-boot-u31-u35-actuato-u35-96f6585d.json)

[Execution record and original classpath](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/execution.json)

examples/618-boot-liveness-group-status/caller/PublicCaller.java with HealthHttp.java (as of 34da303ab808), the fixture the brief names, tells an overall health aggregate from a named group with an indicator the caller controls. That distinction and the controllable indicator are kept: here the overall gRPC component and the named service are read apart, and the indicators count their calls. Its HTTP transport, Tomcat, liveness group and availability beans are not used, and no observation or verdict of it is reused. Starts.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/public/caller/Starts.java (registered at 47c473de4db4, SHA-256 e8e2f75d597a): it reports a context that failed to start, which no row predicts. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and a value with its class. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
