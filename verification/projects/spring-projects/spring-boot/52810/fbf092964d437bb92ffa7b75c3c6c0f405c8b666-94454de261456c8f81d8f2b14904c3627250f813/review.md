# Proof Workflow review

Spring Boot #52810 · Carry a deprecated Liquibase label list into its replacement key

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `V09.5` · Predicted `[live]` → `[a, b]` even though the original source still stores `live` for the current key. The parent `fbf092964d43` returned `label-filter is live; the binder gives 1 items [live]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent; defaultProperties holds spring.l…`. The merge `94454de26145` returned `label-filter is a,b; the binder gives 2 items [a, b]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, migrate-defaultProperties, defaultProperties]; migrate-defaultProperties holds spring.liqu…`. [Claim](#remaining-defect--v095) · [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json) · candidate [`RC-feff4f90fb`](../../../../../review-candidates.md#rc-feff4f90fb)

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `V09.10` · Both leave the replacement unset and report nothing, although Boot’s own binder reads `[a, b]` under the old key. Both revisions returned `the binder reads [a, b] under the old key; label-filter is null; the binder gives nothing bound; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties i…`. [Claim](#remaining-defect--v0910) · [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json) · candidate [`RC-413dccbf96`](../../../../../review-candidates.md#rc-413dccbf96)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows V09.1 to V09.6 are the brief’s. Rows V09.7 to V09.12 were added by this run and registered with them, before any measurement. The observations are of the two pinned builds of 4.0.11-SNAPSHOT with Spring Framework 7.0.11 on Temurin 25.0.5+8. Setup built both JARs from the pinned trees. No JAR is rebuilt here. The Liquibase class path is the one the brief gives, without one more optional module: spring-boot-docker-compose, whose listener refuses to start any application without a compose file. Its removal is the same on both sides. V09.9 and V09.10 also leave out slf4j-api, which has no provider here and would discard the migrator’s report, and spring-boot-testcontainers, which needs it. V09.6 to V09.8 run on the runtime scopes of the eight changed modules and the migrator, where only the eight changed JARs differ between the sides. V09.10 supplies the indexed names directly. That a YAML list becomes these names was read in Spring’s YAML processor and not run. V09.8 shows that each pair is copied and not that each new value binds: the values are markers and nothing reads them. No database is opened and Liquibase does not run. Whether an old key should win over an explicit new one in the same source is not stated in the PR or in the migrator’s documentation.

| Subject | Registered method |
|---|---|
| shipped-resource | artifact-check |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`boot-v09-v10-liquibase-mvc`), 2026-12-23T08:06:08Z: V09.6 and V09.7 name the metadata reader of Spring Boot as the class each call must load. V09.6 no longer names the JSON parser. V09.7 asks the reader for each type as well and stops if it disagrees with the parser. No prediction, input, class path or control changes. Why: The first job measured all 24 sides, and each equals its prediction. The publisher refuses a row that names a class of a dependency without a class of the project beside it, which these two rows did. The caller changes for V09.7, so the whole case is measured again. Changes: control, observation, prediction. **Made after results were collected** for what it registers (`20261223-074211-boot-v09-v10-liquiba-v09-1c73a9f9`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/1.json)

**Parent `fbf092964d43`.** The original JVM observation was `{"return": "in the Liquibase JAR label-filter has java.util.List<java.lang.String>, labels has no type and is replaced by spring.liquibase.label-filter; label-filter is null; the binder gives nothing bound; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent"}`.

**Landed revision `94454de26145`.** The original JVM observation was `{"return": "in the Liquibase JAR label-filter has java.util.List<java.lang.String>, labels has java.util.List<java.lang.String> and is replaced by spring.liquibase.label-filter; label-filter is a,b; the binder gives 2 items [a, b]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, migrate-defaultProperties, defaultProperties]; migrate-defaultProperties holds spring.liquibase.label-filter=a,b"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/fbf092964d437bb92ffa7b75c3c6c0f405c8b666...94454de261456c8f81d8f2b14904c3627250f813) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52810) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V09.1

Old type absent → `java.util.List<java.lang.String>`, equal to the replacement type. The new key goes from null and unbound → `a,b` and `[a, b]`.

Set only `spring.liquibase.labels=a,b`.

The replacement is a [list of strings](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-liquibase/src/main/java/org/springframework/boot/liquibase/autoconfigure/LiquibaseProperties.java). A rename should preserve both original values and positions.

Falsifier — The metadata disagrees, no copy reaches the environment or the binder drops or reorders an element.

Alternative implementation — The new key could resolve from a source other than the migrated one, or the type could be right in the source file and missing from the JAR.

Distinguishing public observation — Set only `spring.liquibase.labels=a,b`. Old type absent → `java.util.List<java.lang.String>`, equal to the replacement type. The new key goes from null and unbound → `a,b` and `[a, b]`.

Independent control — V09.3 — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "in the Liquibase JAR label-filter has java.util.List<java.lang.String>, labels has no type and is replaced by spring.liquibase.label-filter; label-filter is null; the binder gives nothing bound; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "in the Liquibase JAR label-filter has java.util.List<java.lang.String>, labels has java.util.List<java.lang.String> and is replaced by spring.liquibase.label-filter; label-filter is a,b; the binder gives 2 items [a, b]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, migrate-defaultProperties, defaultProperties]; migrate-defaultProperties holds spring.liquibase.label-filter=a,b"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Variation · V09.2

Null and unbound → `b,a` and `[b, a]`.

Reverse only the legacy input to `b,a`.

The new spelling cannot justify sorting the supplied list.

Falsifier — The merge gives `[a, b]` again or binds a single comma-containing item.

Alternative implementation — The migrator could sort or rebuild the list and still pass V09.1, whose input is already in alphabetical order.

Distinguishing public observation — Reverse only the legacy input to `b,a`. Null and unbound → `b,a` and `[b, a]`.

Independent control — V09.3 — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "label-filter is null; the binder gives nothing bound; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "label-filter is b,a; the binder gives 2 items [b, a]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, migrate-defaultProperties, defaultProperties]; migrate-defaultProperties holds spring.liquibase.label-filter=b,a"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Control · V09.3

Both return `a,b` and bind `[a, b]`.

Set only the current key `spring.liquibase.label-filter=a,b`.

The direct spelling needs no migration and gives an independent reference for the intended output.

Falsifier — Either revision loses the direct value or changes its order.

Alternative implementation — The reading of the new key could itself be at fault, and a difference in V09.1 would then say nothing about migration.

Distinguishing public observation — Set only the current key `spring.liquibase.label-filter=a,b`. Both return `a,b` and bind `[a, b]`.

Independent control — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "label-filter is a,b; the binder gives 2 items [a, b]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "label-filter is a,b; the binder gives 2 items [a, b]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Challenge · V09.4

Both resolve `live` and bind `[live]`. The migration source is absent → present with `a,b` below the command-line source and immediately before `defaultProperties`.

Keep the original legacy defaults. Add `--spring.liquibase.label-filter=live` as a command-line argument to `run`. Then inspect the replacement in the environment and separately in `migrate-defaultProperties`.

The command line outranks defaults. The [reporter](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/java/org/springframework/boot/context/properties/migrator/PropertiesMigrationReporter.java) inserts a migrated value next to its original source. Reading the lower value distinguishes successful migration from a skipped copy.

Falsifier — The migrated default masks the command line, the merge skips the lower copy, or it changes source order.

Alternative implementation — The new key could resolve from the command line although migration never produced a value in the lower source. The value there is read on its own.

Distinguishing public observation — Keep the original legacy defaults. Add `--spring.liquibase.label-filter=live` as a command-line argument to `run`. Then inspect the replacement in the environment and separately in `migrate-defaultProperties`. Both resolve `live` and bind `[live]`. The migration source is absent → present with `a,b` below the command-line source and immediately before `defaultProperties`.

Independent control — V09.3 — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "label-filter is live; the binder gives 1 items [live]; sources [configurationProperties, commandLineArgs, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "label-filter is live; the binder gives 1 items [live]; sources [configurationProperties, commandLineArgs, systemProperties, systemEnvironment, random, applicationInfo, migrate-defaultProperties, defaultProperties]; migrate-defaultProperties holds spring.liquibase.label-filter=a,b"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Remaining defect · V09.5

Predicted `[live]` → `[a, b]` even though the original source still stores `live` for the current key.

Put both spellings in the same default map, legacy `a,b` and explicit replacement `live`. Read the resolved list and the original map entry separately.

The migrator adds a higher-priority source for compatible old values without checking for a competing explicit replacement in that source. This may override an intentional setting.

Falsifier — The merge keeps `live` effective, or the parent already overrides it.

Alternative implementation — The merge could copy the old value only where the new key is missing from the same source. Both keys stand in one map, and the map is read again afterwards.

Distinguishing public observation — Put both spellings in the same default map, legacy `a,b` and explicit replacement `live`. Read the resolved list and the original map entry separately. Predicted `[live]` → `[a, b]` even though the original source still stores `live` for the current key.

Independent control — V09.3 — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "label-filter is live; the binder gives 1 items [live]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent; defaultProperties holds spring.liquibase.label-filter=live; defaultProperties holds spring.liquibase.labels=a,b"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "label-filter is a,b; the binder gives 2 items [a, b]; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, migrate-defaultProperties, defaultProperties]; migrate-defaultProperties holds spring.liquibase.label-filter=a,b; defaultProperties holds spring.liquibase.label-filter=live; defaultProperties holds spring.liquibase.labels=a,b"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Artifact · V09.6

The parent supplemental entries omit type. On the merge expect all 30 packaged type strings to equal those specified by the landed entries, including `java.lang.Boolean` for Reactor. Record any types already inferred in the parent JAR separately.

Open each module’s generated `META-INF/spring-configuration-metadata.json` individually. For the 30 names whose supplemental metadata gained a type, record the owning JAR, name, type and replacement. In particular inspect `spring.reactor.stacktrace-mode.enabled`.

An independent JSON comparison of the pinned sources found 30 added type fields and no other parsed changes. The counts are ActiveMQ 1, Actuator 3, Artemis 1, Cassandra 10, Groovy 12, Liquibase 1, Reactor 1 and web server 1.

Falsifier — Any expected key missing from its merged artifact, a conflicting duplicate, a changed replacement or a type that differs from the supplied value.

Alternative implementation — The change could reach the source files and not the packaged metadata, or a second JAR could define a key with another type. Every key is looked for in all eight JARs, by a JSON parser and by the migrator’s reader.

Distinguishing public observation — Open each module’s generated `META-INF/spring-configuration-metadata.json` individually. For the 30 names whose supplemental metadata gained a type, record the owning JAR, name, type and replacement. In particular inspect `spring.reactor.stacktrace-mode.enabled`. The parent supplemental entries omit type. On the merge expect all 30 packaged type strings to equal those specified by the landed entries, including `java.lang.Boolean` for Reactor. Record any types already inferred in the parent JAR separately.

Independent control — V09.7 — The replacement types come from the Java properties classes and from core Spring Boot’s own metadata, which the merge does not touch. They were read there, not from the landed entries.

Independent control — V09.7

- **parent** · finite original JVM · matched. {"return": "30 keys, 30 of them packaged once in the 8 JARs, 0 with a type; the metadata reader agrees on 30: activemq spring.activemq.pool.maximum-active-session-per-connection : no type > spring.activemq.pool.max-sessions-per-connection; actuator-autoconfigure management.trace.http.enabled : no type > management.httpexchanges.recording.enabled; actuator-autoconfigure management.trace.http.include : no type > management.httpexchanges.recording.include; actuator-autoconfigure management.trace.include : no type > management.httpexchanges.recording.include; artemis spring.artemis.pool.maximum-active-session-per-connection : no type > spring.artemis.pool.max-sessions-per-connection; data-cassandra spring.data.cassandra.compression : no type > spring.cassandra.compression; data-cassandra spring.data.cassandra.connection.connect-timeout : no type > spring.cassandra.connection.connect-timeout; data-cassandra spring.data.cassandra.connection.init-query-timeout : no type > spring.cassandra.connection.init-query-timeout; data-cassandra spring.data.cassandra.contact-points : no type > spring.cassandra.contact-points; data-cassandra spring.data.cassandra.controlconnection.timeout : no type > spring.cassandra.controlconnection.timeout; data-cassandra spring.data.cassandra.pool.heartbeat-interval : no type > spring.cassandra.pool.heartbeat-interval; data-cassandra spring.data.cassandra.pool.idle-timeout : no type > spring.cassandra.pool.idle-timeout; data-cassandra spring.data.cassandra.request.page-size : no type > spring.cassandra.request.page-size; data-cassandra spring.data.cassandra.request.throttler.type : no type > spring.cassandra.request.throttler.type; data-cassandra spring.data.cassandra.request.timeout : no type > spring.cassandra.request.timeout; groovy-templates spring.groovy.template.configuration.auto-escape : no type > spring.groovy.template.auto-escape; groovy-templates spring.groovy.template.configuration.auto-indent : no type > spring.groovy.template.auto-indent; groovy-templates spring.groovy.template.configuration.auto-indent-string : no type > spring.groovy.template.auto-indent-string; groovy-templates spring.groovy.template.configuration.auto-new-line : no type > spring.groovy.template.auto-new-line; groovy-templates spring.groovy.template.configuration.base-template-class : no type > spring.groovy.template.base-template-class; groovy-templates spring.groovy.template.configuration.cache-templates : no type > spring.groovy.template.cache; groovy-templates spring.groovy.template.configuration.declaration-encoding : no type > spring.groovy.template.declaration-encoding; groovy-templates spring.groovy.template.configuration.expand-empty-elements : no type > spring.groovy.template.expand-empty-elements; groovy-templates spring.groovy.template.configuration.locale : no type > spring.groovy.template.locale; groovy-templates spring.groovy.template.configuration.new-line-string : no type > spring.groovy.template.new-line-string; groovy-templates spring.groovy.template.configuration.resource-loader-path : no type > spring.groovy.template.resource-loader-path; groovy-templates spring.groovy.template.configuration.use-double-quotes : no type > spring.groovy.template.use-double-quotes; liquibase spring.liquibase.labels : no type > spring.liquibase.label-filter; reactor spring.reactor.stacktrace-mode.enabled : no type > spring.reactor.debug-agent.enabled; web-server server.max-http-header-size : no type > server.max-http-request-header-size"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "30 keys, 30 of them packaged once in the 8 JARs, 30 with a type; the metadata reader agrees on 30: activemq spring.activemq.pool.maximum-active-session-per-connection : java.lang.Integer > spring.activemq.pool.max-sessions-per-connection; actuator-autoconfigure management.trace.http.enabled : java.lang.Boolean > management.httpexchanges.recording.enabled; actuator-autoconfigure management.trace.http.include : java.util.Set<org.springframework.boot.actuate.web.exchanges.Include> > management.httpexchanges.recording.include; actuator-autoconfigure management.trace.include : java.util.Set<org.springframework.boot.actuate.web.exchanges.Include> > management.httpexchanges.recording.include; artemis spring.artemis.pool.maximum-active-session-per-connection : java.lang.Integer > spring.artemis.pool.max-sessions-per-connection; data-cassandra spring.data.cassandra.compression : org.springframework.boot.cassandra.autoconfigure.CassandraProperties$Compression > spring.cassandra.compression; data-cassandra spring.data.cassandra.connection.connect-timeout : java.time.Duration > spring.cassandra.connection.connect-timeout; data-cassandra spring.data.cassandra.connection.init-query-timeout : java.time.Duration > spring.cassandra.connection.init-query-timeout; data-cassandra spring.data.cassandra.contact-points : java.util.List<java.lang.String> > spring.cassandra.contact-points; data-cassandra spring.data.cassandra.controlconnection.timeout : java.time.Duration > spring.cassandra.controlconnection.timeout; data-cassandra spring.data.cassandra.pool.heartbeat-interval : java.time.Duration > spring.cassandra.pool.heartbeat-interval; data-cassandra spring.data.cassandra.pool.idle-timeout : java.time.Duration > spring.cassandra.pool.idle-timeout; data-cassandra spring.data.cassandra.request.page-size : java.lang.Integer > spring.cassandra.request.page-size; data-cassandra spring.data.cassandra.request.throttler.type : org.springframework.boot.cassandra.autoconfigure.CassandraProperties$ThrottlerType > spring.cassandra.request.throttler.type; data-cassandra spring.data.cassandra.request.timeout : java.time.Duration > spring.cassandra.request.timeout; groovy-templates spring.groovy.template.configuration.auto-escape : java.lang.Boolean > spring.groovy.template.auto-escape; groovy-templates spring.groovy.template.configuration.auto-indent : java.lang.Boolean > spring.groovy.template.auto-indent; groovy-templates spring.groovy.template.configuration.auto-indent-string : java.lang.String > spring.groovy.template.auto-indent-string; groovy-templates spring.groovy.template.configuration.auto-new-line : java.lang.Boolean > spring.groovy.template.auto-new-line; groovy-templates spring.groovy.template.configuration.base-template-class : java.lang.Class<? extends groovy.text.markup.BaseTemplate> > spring.groovy.template.base-template-class; groovy-templates spring.groovy.template.configuration.cache-templates : java.lang.Boolean > spring.groovy.template.cache; groovy-templates spring.groovy.template.configuration.declaration-encoding : java.lang.String > spring.groovy.template.declaration-encoding; groovy-templates spring.groovy.template.configuration.expand-empty-elements : java.lang.Boolean > spring.groovy.template.expand-empty-elements; groovy-templates spring.groovy.template.configuration.locale : java.util.Locale > spring.groovy.template.locale; groovy-templates spring.groovy.template.configuration.new-line-string : java.lang.String > spring.groovy.template.new-line-string; groovy-templates spring.groovy.template.configuration.resource-loader-path : java.lang.String > spring.groovy.template.resource-loader-path; groovy-templates spring.groovy.template.configuration.use-double-quotes : java.lang.Boolean > spring.groovy.template.use-double-quotes; liquibase spring.liquibase.labels : java.util.List<java.lang.String> > spring.liquibase.label-filter; reactor spring.reactor.stacktrace-mode.enabled : java.lang.Boolean > spring.reactor.debug-agent.enabled; web-server server.max-http-header-size : org.springframework.util.unit.DataSize > server.max-http-request-header-size"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Control · V09.7

Both define each of the 29 once, with the same type. It is the type the landed entry gives the old key.

On the class path of V09.6, read the packaged type of each of the 29 keys that replace the 30, in whichever Boot JAR defines it.

The replacement types come from the Java properties classes and from core Spring Boot’s own metadata, which the merge does not touch. They were read there, not from the landed entries.

Falsifier — A replacement is missing, defined twice or typed differently between the revisions, or its type is not the one the merge gave the old key.

Alternative implementation — An added type could be packaged and still differ from the replacement’s, and the migrator would refuse the pair.

Distinguishing public observation — On the class path of V09.6, read the packaged type of each of the 29 keys that replace the 30, in whichever Boot JAR defines it. Both define each of the 29 once, with the same type. It is the type the landed entry gives the old key.

Independent control — The replacement types come from the Java properties classes and from core Spring Boot’s own metadata, which the merge does not touch. They were read there, not from the landed entries.

Independent control — V09.7

- **parent** · finite original JVM · matched. {"return": "29 replacement keys, 29 of them packaged once on the class path: management.httpexchanges.recording.enabled : java.lang.Boolean in spring-boot-actuator-autoconfigure; management.httpexchanges.recording.include : java.util.Set<org.springframework.boot.actuate.web.exchanges.Include> in spring-boot-actuator-autoconfigure; server.max-http-request-header-size : org.springframework.util.unit.DataSize in spring-boot-web-server; spring.activemq.pool.max-sessions-per-connection : java.lang.Integer in spring-boot-activemq; spring.artemis.pool.max-sessions-per-connection : java.lang.Integer in spring-boot-artemis; spring.cassandra.compression : org.springframework.boot.cassandra.autoconfigure.CassandraProperties$Compression in spring-boot-cassandra; spring.cassandra.connection.connect-timeout : java.time.Duration in spring-boot-cassandra; spring.cassandra.connection.init-query-timeout : java.time.Duration in spring-boot-cassandra; spring.cassandra.contact-points : java.util.List<java.lang.String> in spring-boot-cassandra; spring.cassandra.controlconnection.timeout : java.time.Duration in spring-boot-cassandra; spring.cassandra.pool.heartbeat-interval : java.time.Duration in spring-boot-cassandra; spring.cassandra.pool.idle-timeout : java.time.Duration in spring-boot-cassandra; spring.cassandra.request.page-size : java.lang.Integer in spring-boot-cassandra; spring.cassandra.request.throttler.type : org.springframework.boot.cassandra.autoconfigure.CassandraProperties$ThrottlerType in spring-boot-cassandra; spring.cassandra.request.timeout : java.time.Duration in spring-boot-cassandra; spring.groovy.template.auto-escape : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.auto-indent : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.auto-indent-string : java.lang.String in spring-boot-groovy-templates; spring.groovy.template.auto-new-line : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.base-template-class : java.lang.Class<? extends groovy.text.markup.BaseTemplate> in spring-boot-groovy-templates; spring.groovy.template.cache : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.declaration-encoding : java.lang.String in spring-boot-groovy-templates; spring.groovy.template.expand-empty-elements : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.locale : java.util.Locale in spring-boot-groovy-templates; spring.groovy.template.new-line-string : java.lang.String in spring-boot-groovy-templates; spring.groovy.template.resource-loader-path : java.lang.String in spring-boot-groovy-templates; spring.groovy.template.use-double-quotes : java.lang.Boolean in spring-boot-groovy-templates; spring.liquibase.label-filter : java.util.List<java.lang.String> in spring-boot-liquibase; spring.reactor.debug-agent.enabled : java.lang.Boolean in spring-boot"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "29 replacement keys, 29 of them packaged once on the class path: management.httpexchanges.recording.enabled : java.lang.Boolean in spring-boot-actuator-autoconfigure; management.httpexchanges.recording.include : java.util.Set<org.springframework.boot.actuate.web.exchanges.Include> in spring-boot-actuator-autoconfigure; server.max-http-request-header-size : org.springframework.util.unit.DataSize in spring-boot-web-server; spring.activemq.pool.max-sessions-per-connection : java.lang.Integer in spring-boot-activemq; spring.artemis.pool.max-sessions-per-connection : java.lang.Integer in spring-boot-artemis; spring.cassandra.compression : org.springframework.boot.cassandra.autoconfigure.CassandraProperties$Compression in spring-boot-cassandra; spring.cassandra.connection.connect-timeout : java.time.Duration in spring-boot-cassandra; spring.cassandra.connection.init-query-timeout : java.time.Duration in spring-boot-cassandra; spring.cassandra.contact-points : java.util.List<java.lang.String> in spring-boot-cassandra; spring.cassandra.controlconnection.timeout : java.time.Duration in spring-boot-cassandra; spring.cassandra.pool.heartbeat-interval : java.time.Duration in spring-boot-cassandra; spring.cassandra.pool.idle-timeout : java.time.Duration in spring-boot-cassandra; spring.cassandra.request.page-size : java.lang.Integer in spring-boot-cassandra; spring.cassandra.request.throttler.type : org.springframework.boot.cassandra.autoconfigure.CassandraProperties$ThrottlerType in spring-boot-cassandra; spring.cassandra.request.timeout : java.time.Duration in spring-boot-cassandra; spring.groovy.template.auto-escape : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.auto-indent : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.auto-indent-string : java.lang.String in spring-boot-groovy-templates; spring.groovy.template.auto-new-line : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.base-template-class : java.lang.Class<? extends groovy.text.markup.BaseTemplate> in spring-boot-groovy-templates; spring.groovy.template.cache : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.declaration-encoding : java.lang.String in spring-boot-groovy-templates; spring.groovy.template.expand-empty-elements : java.lang.Boolean in spring-boot-groovy-templates; spring.groovy.template.locale : java.util.Locale in spring-boot-groovy-templates; spring.groovy.template.new-line-string : java.lang.String in spring-boot-groovy-templates; spring.groovy.template.resource-loader-path : java.lang.String in spring-boot-groovy-templates; spring.groovy.template.use-double-quotes : java.lang.Boolean in spring-boot-groovy-templates; spring.liquibase.label-filter : java.util.List<java.lang.String> in spring-boot-liquibase; spring.reactor.debug-agent.enabled : java.lang.Boolean in spring-boot"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Variation · V09.8

No migration source and no replacement resolves → all 29 resolve from the migration source, each with the value of its old key.

Start one application on the class path of V09.6 plus the migrator with all 30 old keys in one default map. Read the 29 replacements from the environment and from `migrate-defaultProperties`.

The migrator copies a value when the two types are equal. The PR says it adds the replacement’s type to each entry that lacked one, so each of the 30 keys should now be copied.

Falsifier — Any replacement stays unset on the merge, resolves to another key’s value or comes from another source, or the parent copies one.

Alternative implementation — The merge could repair the Liquibase key alone. Reading the JARs shows the types, and only a start shows that the migrator accepts each pair.

Distinguishing public observation — Start one application on the class path of V09.6 plus the migrator with all 30 old keys in one default map. Read the 29 replacements from the environment and from `migrate-defaultProperties`. No migration source and no replacement resolves → all 29 resolve from the migration source, each with the value of its old key.

Independent control — V09.7 — The replacement types come from the Java properties classes and from core Spring Boot’s own metadata, which the merge does not touch. They were read there, not from the landed entries.

Independent control — V09.7

- **parent** · finite original JVM · matched. {"return": "30 old keys set; migrate-defaultProperties is absent; 0 of 29 replacements resolve"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "30 old keys set; migrate-defaultProperties is present; 29 of 29 replacements resolve: {management.httpexchanges.recording.enabled=v01, management.httpexchanges.recording.include=v02, server.max-http-request-header-size=v03, spring.activemq.pool.max-sessions-per-connection=v04, spring.artemis.pool.max-sessions-per-connection=v05, spring.cassandra.compression=v06, spring.cassandra.connection.connect-timeout=v07, spring.cassandra.connection.init-query-timeout=v08, spring.cassandra.contact-points=v09, spring.cassandra.controlconnection.timeout=v10, spring.cassandra.pool.heartbeat-interval=v11, spring.cassandra.pool.idle-timeout=v12, spring.cassandra.request.page-size=v13, spring.cassandra.request.throttler.type=v14, spring.cassandra.request.timeout=v15, spring.groovy.template.auto-escape=v16, spring.groovy.template.auto-indent=v17, spring.groovy.template.auto-indent-string=v18, spring.groovy.template.auto-new-line=v19, spring.groovy.template.base-template-class=v20, spring.groovy.template.cache=v21, spring.groovy.template.declaration-encoding=v22, spring.groovy.template.expand-empty-elements=v23, spring.groovy.template.locale=v24, spring.groovy.template.new-line-string=v25, spring.groovy.template.resource-loader-path=v26, spring.groovy.template.use-double-quotes=v27, spring.liquibase.label-filter=v28, spring.reactor.debug-agent.enabled=v29}"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Variation · V09.9

An error that says the replacement uses an incompatible target type → a warning that names the replacement.

Start the application of V09.1 where the migrator’s report reaches the console. Read its level and its lines.

The PR reports this error. The migrator files a key it cannot copy under unsupported keys, at error level, and a copied key under renamed keys, at warning level.

Falsifier — The merge still reports an error or names no replacement, or the parent reports nothing.

Alternative implementation — The value could be copied and still be reported as unsupported.

Distinguishing public observation — Start the application of V09.1 where the migrator’s report reaches the console. Read its level and its lines. An error that says the replacement uses an incompatible target type → a warning that names the replacement.

Independent control — V09.3 — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "label-filter is null; the migrator reports SEVERE | Property source 'defaultProperties': | Key: spring.liquibase.labels | Reason: Replacement key 'spring.liquibase.label-filter' uses an incompatible target type"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "label-filter is a,b; the migrator reports WARNING | Property source 'defaultProperties': | Key: spring.liquibase.labels | Replacement: spring.liquibase.label-filter"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Remaining defect · V09.10

Both leave the replacement unset and report nothing, although Boot’s own binder reads `[a, b]` under the old key.

Supply the old key as an indexed list, `spring.liquibase.labels[0]=a` and `[1]=b`, which is how a YAML list reaches the environment. Read the replacement and the migrator’s report.

The migrator looks up the exact old key in each source, and descends into child names only for a map type. An indexed list has no value under the exact key.

Falsifier — Either revision migrates the list or mentions the key in its report.

Alternative implementation — The old key could be migrated in each form an application may write it. The input here is a well-formed list to Boot’s own binder.

Distinguishing public observation — Supply the old key as an indexed list, `spring.liquibase.labels[0]=a` and `[1]=b`, which is how a YAML list reaches the environment. Read the replacement and the migrator’s report. Both leave the replacement unset and report nothing, although Boot’s own binder reads `[a, b]` under the old key.

Independent control — V09.3 — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "the binder reads [a, b] under the old key; label-filter is null; the binder gives nothing bound; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent; the migrator reports nothing"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "the binder reads [a, b] under the old key; label-filter is null; the binder gives nothing bound; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo, defaultProperties]; migrate-defaultProperties is absent; the migrator reports nothing"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Variation · V09.11

Null and unbound → `a,b` and `[a, b]`, from `migrate-systemEnvironment` immediately before `systemEnvironment`.

Supply the old key as the environment variable `SPRING_LIQUIBASE_LABELS=a,b` of the JVM, with no default properties.

The migrator reads every source by configuration property name, and the environment source maps the name to the variable. A migrated value stands next to the source it came from.

Falsifier — The merge leaves the replacement unset, or puts the migrated source elsewhere.

Alternative implementation — The migrator could handle default properties alone. A variable has another name form and another source.

Distinguishing public observation — Supply the old key as the environment variable `SPRING_LIQUIBASE_LABELS=a,b` of the JVM, with no default properties. Null and unbound → `a,b` and `[a, b]`, from `migrate-systemEnvironment` immediately before `systemEnvironment`.

Independent control — V09.3 — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "SPRING_LIQUIBASE_LABELS=a,b; label-filter is null; the binder gives nothing bound; sources [configurationProperties, systemProperties, systemEnvironment, random, applicationInfo]; migrate-systemEnvironment is absent"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "SPRING_LIQUIBASE_LABELS=a,b; label-filter is a,b; the binder gives 2 items [a, b]; sources [configurationProperties, systemProperties, migrate-systemEnvironment, systemEnvironment, random, applicationInfo]; migrate-systemEnvironment holds spring.liquibase.label-filter=a,b"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

### Variation · V09.12

`getLabelFilter()` is null → `[a, b]`.

Start the application of V09.1 and bind `spring.liquibase` to the module’s own `LiquibaseProperties`.

This object is what Boot’s Liquibase support reads. It has a property for the new key and none for the old one.

Falsifier — The merge gives null or another order, or the parent gives a list.

Alternative implementation — The environment could hold the value while the object that Liquibase support reads stays empty.

Distinguishing public observation — Start the application of V09.1 and bind `spring.liquibase` to the module’s own `LiquibaseProperties`. `getLabelFilter()` is null → `[a, b]`.

Independent control — V09.3 — The direct spelling needs no migration and gives an independent reference for the intended output.

Independent control — V09.3

- **parent** · finite original JVM · matched. {"return": "getLabelFilter() is null"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)
- **fix** · finite original JVM · matched. {"return": "getLabelFilter() is [a, b]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json)

## Preservation and coverage

Registered controls include V09.3, V09.7.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 19.7 minutes after submission.

Attempt `20261223-074211-boot-v09-v10-liquiba-v09-1c73a9f9` used an earlier registration. [Original execution](runs/20261223-074211-boot-v09-v10-liquiba-v09-1c73a9f9/execution.json)

Attempt `20261223-074211-boot-v09-v10-liquiba-v09-1c73a9f9` ran under the plan as frozen, and is graded against it: none of its 24 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261223-074211-boot-v09-v10-liquiba-v09-1c73a9f9` job specification](../../../../../jobs/2026/12/23/20261223-074211-boot-v09-v10-liquiba-v09-1c73a9f9.json)

[`20261223-074211-boot-v09-v10-liquiba-v09-739d853d` job specification](../../../../../jobs/2026/12/23/20261223-074211-boot-v09-v10-liquiba-v09-739d853d.json)

[Execution record and original classpath](runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/execution.json)

examples/596-boot-migrator-startup-threshold/caller/PublicCaller.java (as of 6b3d80f838e6) starts an empty application with the migrator and reads its report from the console. V09.9 and V09.10 keep that reading of the console and add the level. verification/projects/spring-projects/spring-boot/52368/215ec656c80b8d24852b9b9489226d2bc205b0f3-b4e4837b73228444f6437f50349ea873c1d80b92 (as of 5eed82411f8e) finds the owner of a metadata entry by reading each JAR apart. V09.6 keeps that and adds a JSON parser beside Boot’s reader. No file, observation or verdict of either is reused. The names of the 30 keys come from comparing the eight changed files at the two pins.

[Job states, qualified conclusions and reproduction details](review.json)
