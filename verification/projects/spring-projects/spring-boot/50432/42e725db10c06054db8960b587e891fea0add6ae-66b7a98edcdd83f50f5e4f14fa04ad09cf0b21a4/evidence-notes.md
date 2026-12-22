# An omitted leave-group property is assigned as false

[Caller](public/caller/PublicCaller.java) · [Shared Kafka runner](public/caller/KafkaContexts.java) · [Registered histories](plan.json) · [Deployment](original-deployment.json) · [JVM observations](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json) · [Executed class path](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/runtime.json)

Spring Boot #50432 adds the property `spring.kafka.streams.leave-group-on-close` and passes it to the Kafka Streams factory through the `StreamsBuilderFactoryBeanConfigurer` that Boot contributes. This run added row U30.5 and registered it before any measurement: when the property is not set, the merged configurer would still assign `false`, and a factory that an application had already told to leave its group would be reset. It was. The parent's configurer does not touch the flag.

## Reproduce U30.5

Use the pinned `module/spring-boot-kafka` archive with its recorded runtime class path and that of `core/spring-boot-test`, on Java 25. These are the essential steps of the registered caller. `Recipient` is a `StreamsBuilderFactoryBean` subclass that records each `setLeaveGroupOnClose` call and keeps the flag it was last given, because the factory has no getter for it.

```java
new ApplicationContextRunner()
    .withConfiguration(AutoConfigurations.of(KafkaAutoConfiguration.class, SslAutoConfiguration.class))
    .withUserConfiguration(Streams.class)            // a class annotated @EnableKafkaStreams
    .withPropertyValues("spring.application.name=demo", "spring.kafka.admin.auto-create=false",
            "spring.kafka.listener.auto-startup=false", "spring.kafka.streams.auto-startup=false")
    .run((context) -> {                              // spring.kafka.streams.leave-group-on-close is not set
        StreamsBuilderFactoryBeanConfigurer boot = context.getBean(StreamsBuilderFactoryBeanConfigurer.class);
        Recipient recipient = new Recipient();
        recipient.setLeaveGroupOnClose(true);        // the application's own choice
        recipient.leaveGroupCalls.clear();
        boot.configure(recipient);
        // read recipient.leaveGroupCalls and recipient.leaveGroupOnClose
    });
```

| Pin | What Boot's configurer assigned | The flag afterwards |
|---|---|---|
| `42e725db10c0` (parent) | Nothing | `true` |
| `66b7a98edcdd` (landing) | `false` | `false` |

On both pins the same configurer set auto-startup to `false` once, as the property asks.

Three rows bound this one. The control U30.3 applies the configurer to a fresh recipient with the property omitted: the flag is `false` on both pins. U30.6 and U30.7 add a configurer bean of the application's own that calls `setLeaveGroupOnClose(true)`, and apply the context's configurers to a fresh recipient in the order `ObjectProvider.orderedStream()` gives them.

| Row | The application's configurer | Order applied, on both pins | Parent | Landing |
|---|---|---|---|---|
| U30.6 | Default order, 0 | Boot's, then the application's | Assignments `[true]`, flag `true` | Assignments `[false, true]`, flag `true` |
| U30.7 | `Ordered.HIGHEST_PRECEDENCE` | The application's, then Boot's | Assignments `[true]`, flag `true` | Assignments `[true, false]`, flag `false` |

## Why the revisions differ

The landing adds a field [`private boolean leaveGroupOnClose`](https://github.com/spring-projects/spring-boot/blob/66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaProperties.java#L815-L818) to the Streams properties and one line to Boot's configurer, [`factoryBean.setLeaveGroupOnClose(this.properties.getStreams().isLeaveGroupOnClose())`](https://github.com/spring-projects/spring-boot/blob/66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaStreamsAnnotationDrivenConfiguration.java#L99-L105). A primitive `boolean` is `false` when nothing was bound to it, so the configurer cannot tell an omitted property from one set to `false`, and it assigns on every use. The [parent's configurer](https://github.com/spring-projects/spring-boot/blob/42e725db10c06054db8960b587e891fea0add6ae/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaStreamsAnnotationDrivenConfiguration.java#L99-L104) sets auto-startup and the cleanup settings and nothing else.

Boot's configurer returns `Ordered.HIGHEST_PRECEDENCE` on both pins. Spring for Apache Kafka 4.1.0 creates the factory and [applies every configurer bean in order](https://github.com/spring-projects/spring-kafka/blob/v4.1.0/spring-kafka/src/main/java/org/springframework/kafka/annotation/KafkaStreamsDefaultConfiguration.java#L71-L72), and a configurer has [order 0 unless it says otherwise](https://github.com/spring-projects/spring-kafka/blob/v4.1.0/spring-kafka/src/main/java/org/springframework/kafka/config/StreamsBuilderFactoryBeanConfigurer.java#L40-L42). Two configurers of equal order keep the order in which their beans were registered, and an application's beans are registered before Boot's. That is why Boot's configurer runs first in U30.6 and second in U30.7.

## Whose obligation this is

The pull request's description says: *The default is `false`, which is the same as `StreamsBuilderFactoryBean.leaveGroupOnClose` default, so there should be no change in behaviour unless the property is explicitly set.* That sentence is the reading for a defect. It holds for a factory that Boot's configurer reaches first, and U30.5 and U30.7 are histories where it does not: the property is not set, and the flag the factory ends with changes from `true` to `false`.

The strongest reading against a defect is the convention of this configurer. On both pins it assigns auto-startup and the cleanup settings from their properties in the same way, whether or not they were set, and it has the highest precedence so that later configurers can override it. Under that reading the new line follows the existing pattern, and an application that wants the last word uses the default order, as U30.6 shows it still can. Boot's reference documentation at the landing says that configurer beans can be registered for more advanced customizations, and says nothing about their order. The configuration metadata of the landing gives the property the default `false`.

## Who can reach it

`StreamsBuilderFactoryBeanConfigurer` is the public extension point for this factory, and before this change a configurer bean was the way to set the option. With the default order such a bean keeps working (U30.6). The reset needs a recipient whose flag is already `true` when Boot's configurer runs. In a context that means a configurer that runs before Boot's, which only one at the same highest precedence does (U30.7). It also covers code that applies the context's configurers to a factory it has configured itself. No application with a configurer ahead of Boot's was looked for.

One other caller of these configurers was read, on its main branch and not at a pin: the Kafka Streams binder of Spring Cloud Stream [creates its own factories, sets auto-startup and then applies the configurers](https://github.com/spring-cloud/spring-cloud-stream/blob/704dd0a46ec4504e0ab6662834ddc4c1be7c25ea/binders/kafka-binder/spring-cloud-stream-binder-kafka-streams/src/main/java/org/springframework/cloud/stream/binder/kafka/streams/AbstractKafkaStreamsBinderProcessor.java#L343-L361). It does not set the leave-group flag before it does, so that caller is not a witness.

What a factory does with the flag is read from source and was not run: on `stop()` it [closes Kafka Streams with `LEAVE_GROUP` or `REMAIN_IN_GROUP`](https://github.com/spring-projects/spring-kafka/blob/v4.1.0/spring-kafka/src/main/java/org/springframework/kafka/config/StreamsBuilderFactoryBean.java#L443-L456). An application whose setting is reset would have its consumers remain in the group when it stops.

## Limits and what would reopen this

- One history with a control and two variations, on Temurin 25.0.5+8 and the reconstructed `4.2.0-SNAPSHOT` archives of the pins. No released artifact was run.
- The rows read a recording subclass that the configurers were applied to. The factory bean of the context itself was not read, because it has no getter for the flag, and no Kafka Streams instance was started or closed. No broker took part.
- The combination of an explicit `false` property with a flag that starts `true` was not run. By the same line it gives `false`, which is then what the property asks.
- Upstream on 22 December 2026: `main` at `4f153f065644` has the same two lines. The change is listed in the release notes of 4.2.0-M1 and shipped in 4.2.0. A search of open and closed issues and pull requests of `spring-projects/spring-boot` for `leaveGroupOnClose`, `leave-group-on-close`, `setLeaveGroupOnClose` and `StreamsBuilderFactoryBeanConfigurer`, and of the release notes from 4.2.0-M1 to 4.2.0, found no report of this. Related and distinct: #50432 (this change), #46675 (the move to Spring Kafka's configurer interface) and spring-projects/spring-kafka#3168 (the option itself).
- A remedy that fits the pull request's own sentence would be a property that can be absent, passed on only when it was set. That is a suggestion and was not built or tested.
- Reopen on a maintainer statement about whether an omitted property should leave the factory's flag alone, or on an application that sets the option ahead of Boot's configurer. Nothing is prepared for upstream.
