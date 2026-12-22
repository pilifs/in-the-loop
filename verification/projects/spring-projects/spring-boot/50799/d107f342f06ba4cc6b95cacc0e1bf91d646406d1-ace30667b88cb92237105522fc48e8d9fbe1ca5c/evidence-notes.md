# With overall health disabled, the overall name always answers `SERVING`

[Caller](public/caller/PublicCaller.java) · [Registered histories](plan.json) · [Deployment](original-deployment.json) · [JVM observations](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json) · [Executed class path](runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/runtime.json)

Spring Boot #50799 makes `spring.grpc.server.health.include-overall-health=false` take effect. The auto-configured components then have no server component, so a health update sends nothing for the overall name `""` and asks only the indicators that a named service includes. This run added row U35.5 and registered it before any measurement: a client that asks the context's own health service for `""` would still get an answer, and after the merge that answer would be `SERVING` whatever the indicators report. It was. On the parent the property is bound and ignored, and the same client is told `NOT_SERVING`.

## Reproduce U35.5

Use the pinned `module/spring-boot-grpc-server` archive with the test runtime class path that setup recorded for it, on Java 25. These are the essential steps of the registered caller. `orders` is a `HealthIndicator` bean that reports `DOWN` and `mail` one that reports `UP`. Both count how often they are asked.

```java
new ApplicationContextRunner()
    .withConfiguration(AutoConfigurations.of(HealthContributorRegistryAutoConfiguration.class,
            GrpcServerHealthAutoConfiguration.class))
    .withBean("orders", HealthIndicator.class, () -> orders)        // reports DOWN
    .withBean("mail", HealthIndicator.class, () -> mail)            // reports UP
    .withPropertyValues("spring.grpc.server.health.enabled=true",
            "spring.grpc.server.health.include-overall-health=false",
            "spring.grpc.server.health.service.checkout.include=orders")
    .run((context) -> {
        HealthStatusManager manager = context.getBean(HealthStatusManager.class);
        HealthGrpc.HealthImplBase service = (HealthGrpc.HealthImplBase) manager.getHealthService();
        // service.check(...) for "" and for "checkout"
        context.getBean(GrpcServerHealth.class).update(manager);     // what Boot's scheduler does at each period
        // service.check(...) for "" and for "checkout" again
    });
```

| Pin | `check("")` before any update | `check("")` after one update | `check("checkout")` after one update | Indicators the update asked |
|---|---|---|---|---|
| `d107f342f06b` (parent) | `SERVING` | `NOT_SERVING` | `NOT_SERVING` | `orders` once, `mail` once |
| `ace30667b88c` (landing) | `SERVING` | `SERVING` | `NOT_SERVING` | `orders` once |

Before any update `check("checkout")` ends with the gRPC error `NOT_FOUND` and the description `unknown service checkout`, on both pins.

Three rows bound this one. They read the components bean and give one update a recording consumer in place of the status manager. Both indicators report `UP`.

| Row | Properties | Parent | Landing |
|---|---|---|---|
| U35.1 | Overall health disabled | A server component of which both indicators are members. The update sends `("", SERVING)` and asks both | `getServer()` is `null`. The update sends nothing and asks neither |
| U35.3 · Control | The property is not set | A server component. The update sends `("", SERVING)` and asks both | The same |
| U35.4 | Overall health disabled, and `checkout` includes `orders` | The update sends `("", SERVING)` and `("checkout", SERVING)` and asks both | The update sends `("checkout", SERVING)` and asks `orders` alone |

## Why the revisions differ

The landing changes one statement. It [creates the server component only when the property is `true`](https://github.com/spring-projects/spring-boot/blob/ace30667b88cb92237105522fc48e8d9fbe1ca5c/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/health/AutoConfiguredHealthCheckedGrpcComponents.java#L71-L72), where the [parent always creates it](https://github.com/spring-projects/spring-boot/blob/d107f342f06ba4cc6b95cacc0e1bf91d646406d1/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/health/AutoConfiguredHealthCheckedGrpcComponents.java#L71-L72). `GrpcServerHealth` is the same file on both pins. Its update [sends a status for `""` only when there is a server component](https://github.com/spring-projects/spring-boot/blob/ace30667b88cb92237105522fc48e8d9fbe1ca5c/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/health/GrpcServerHealth.java#L72-L84), so on the landing nothing is ever sent for the overall name.

What a client is told comes from gRPC Java 1.81.0, the same archive on both sides. Boot [creates the `HealthStatusManager` with its default constructor](https://github.com/spring-projects/spring-boot/blob/ace30667b88cb92237105522fc48e8d9fbe1ca5c/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/health/GrpcServerHealthAutoConfiguration.java#L62-L66). Its health service [starts with `""` set to `SERVING`](https://github.com/grpc/grpc-java/blob/6951542f66c59f63cbf5348b38a2306a3964adda/services/src/main/java/io/grpc/protobuf/services/HealthServiceImpl.java#L63-L66) and [answers `NOT_FOUND` only for a name without an entry](https://github.com/grpc/grpc-java/blob/6951542f66c59f63cbf5348b38a2306a3964adda/services/src/main/java/io/grpc/protobuf/services/HealthServiceImpl.java#L71-L74). Boot does not call `clearStatus("")` on either pin. With overall health disabled the entry for `""` therefore keeps its first value for as long as the server runs.

## Whose obligation this is

The reading for a defect starts from what the property promises. Its description is *Whether to include the overall server health*, and the [reference documentation of the landing](https://github.com/spring-projects/spring-boot/blob/ace30667b88cb92237105522fc48e8d9fbe1ca5c/documentation/spring-boot-docs/src/docs/antora/modules/reference/pages/io/grpc.adoc#L413) says that setting it to `false` will *disable the overall server status health if you only want to provide service-specific health*. After the merge the server still provides an answer for the overall name, and that answer says healthy while an indicator is down. The [gRPC health checking protocol](https://github.com/grpc/grpc/blob/c71593104a1f22492fa44d3a66b217b9cfee9723/doc/health-checking.md) says a server *should use an empty string as the key for server's overall health status, so that a client not interested in a specific service can query the server's status with an empty request*, and that a name which is not registered gets `NOT_FOUND`. On this reading a server that provides only service-specific health would answer `NOT_FOUND` for `""`.

The strongest reading against a defect is the purpose the pull request states: scheduled updates evaluated every health contributor even when overall reporting was disabled, and the change *omits* the server component then. It does that. The update asks `mail` no longer, here and in U35.4. `SERVING` for the empty name is gRPC Java's own default for a server that never sets a status. The [class comment of `HealthStatusManager`](https://github.com/grpc/grpc-java/blob/6951542f66c59f63cbf5348b38a2306a3964adda/services/src/main/java/io/grpc/protobuf/services/HealthStatusManager.java#L30-L31) states it, and the constructor's comment calls it a copy of what Go and C++ do. An operator who turns the overall computation off then has a server that says about its overall health what any gRPC Java server says by default. Neither the reference documentation nor the property's description says what a client that asks the overall name is told in that case.

The pull request's own regression tests do not decide between the two. They read `getServer()` and give the update a map to fill, as U35.1 does. No upstream test asks the status manager with the property off.

## Who can reach it

Two things are needed: an application that sets the property to `false`, which is not the default, and a client that asks for the empty name. The empty name is what a client asks when it names no service. A Kubernetes gRPC probe is one such client: its [`service` field is optional and defaults to `""`](https://github.com/kubernetes/api/blob/26c10fb2002f819b9c5cc98848cfbfe14b343bdd/core/v1/types.go#L3004-L3010). On the landing that client is told `SERVING` at every check. On the parent the property had no effect, so the same deployment was answered from all its indicators. An application that already had the property set, as the reporter of #50791 had tried, changes its answer for `""` from the aggregate to a constant when it takes this change.

No application with that combination was looked for, and no deployment that probes the empty name was read. No client, channel or probe was run.

## Limits and what would reopen this

- One history with a control and two bounding rows, on Temurin 25.0.5+8 and the reconstructed `4.1.1-SNAPSHOT` archives of the pins. No released artifact was run.
- The health service was asked in process: the caller calls `check` on the `BindableService` bean with a `StreamObserver` of its own. No gRPC server was started, no channel was opened, and `watch` was not called. That Boot's scheduler calls the same `update(manager)` at each period is [read from source](https://github.com/spring-projects/spring-boot/blob/ace30667b88cb92237105522fc48e8d9fbe1ca5c/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/health/GrpcServerHealthScheduler.java#L63-L64) and was not run.
- Not run: overall health disabled with no service configured and an indicator down, which by the same lines sends nothing and leaves `""` at `SERVING`. Also not run: a `HealthStatusManager` or a `HealthCheckedGrpcComponents` bean of the application's own. Either replaces what was read here.
- Upstream on 22 December 2026: `main` at `4f153f065644` has the same statement and the same two sentences in the reference documentation, read and not run. The change is in the release notes of 4.1.1 and was forward-ported to 4.2.0-M1 as #51106. A search of open and closed issues and pull requests of `spring-projects/spring-boot` for `include-overall-health`, `includeOverallHealth`, `HealthStatusManager overall`, `grpc health overall SERVING` and `GrpcServerHealth clearStatus` found no report of this. Related and distinct: #50799 (this change), #51106 (its forward port) and #50791, which asks for a way to keep an indicator from being invoked at all. A maintainer left #50791 open after the merge, because the change may not settle it completely.
- Two remedies would each fit one reading. Clearing the entry for `""` when overall health is disabled would make the overall name answer `NOT_FOUND`. A sentence in the reference documentation would say that the overall name then always answers `SERVING`. Both are suggestions. Neither was built or tested.
- Reopen on a maintainer statement about what the overall name should answer when overall health is disabled, or on a deployment that probes the empty name with the property off. Nothing is prepared for upstream.
