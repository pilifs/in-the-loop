# Spring Boot V09–V10 · Liquibase label migration and MVC resource customizers

**Both merges did what the brief predicted, on all ten of its rows.** Two callers ran 22 histories on both original revisions: the brief's ten and twelve that this run added and registered with them, before any measurement. All 44 observations matched. Seventeen histories changed and five stayed the same. Three rows show a behavior that an application may not expect, and two of those come with the merges.

| What stands out | Parent | Landing | What it means |
|---|---|---|---|
| [V10.8 · An application's own resolver is dropped](#v10--resource-customizers-in-order-on-both-mappings) | Both handlers hold the caching, own and path resolvers | Both hold the caching and path resolvers | The application marked its customizer as primary, which was the way to start with the chain enabled, and added a resolver. After the merge it starts, its customizer is called, and its resolver is gone without a message. |
| [V09.5 · The old key beats an explicit new one](#v09--a-deprecated-label-list-and-its-replacement) | `live` | `a,b` | One property source sets both keys. The migrator puts its copy in front of the source and does not look for a value already there. |
| [V09.10 · A YAML list is neither migrated nor reported](#v09--a-deprecated-label-list-and-its-replacement) | Unset, no report | The same | The migrator looks up the exact old key, and a list written as a YAML list has no value under it. The merge does not change this. |
| [V09.8 · The 29 replacements of the 30 changed keys now resolve](#v09--a-deprecated-label-list-and-its-replacement) | 0 of 29 replacements resolve | 29 of 29 | The brief follows Liquibase alone. One application that sets every changed key shows that the migrator accepts each new type, Reactor's included. |

The brief asks what a caller can establish about a corrected metadata type and about the order of MVC resource customizers.

- **A corrected type (V09).** The type in the packaged metadata is what lets the migrator act. In each of the eight JARs that changed, the two metadata files differ and nothing else does, so the same migrator code refuses the old key on the parent and copies it on the landing. The order of the list is kept. A value set in a higher source still wins. An explicit value in the same source does not.
- **Ordered customizers (V10).** The landing calls every customizer once for each of the two mappings, in priority order, and the last setting reaches the finished handler and the response. The parent refused to start with two customizers and no primary one. Calling every customizer does not keep what each one set: a call that replaces a setting still replaces it.

Which behavior changed as intended, which stayed and which differed unexpectedly:

- **Changed as intended:** 15 rows. The brief's V09.1, V09.2, V09.4, V09.6, V10.1, V10.2 and V10.4, and the added V09.8, V09.9, V09.11, V09.12, V10.5, V10.6, V10.9 and V10.10. V10.9 starts as intended and then shows the same lost resolver as V10.8.
- **Changed, and registered as a defect:** V09.5, which the brief predicted, and the added V10.8.
- **Stayed the same:** the controls V09.3, V09.7, V10.3 and V10.7, and V09.10, which is registered as a defect that the merge leaves in place.
- **Differed from its prediction:** none.

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made ([why](#no-symbolic-attempt)).
- **Finite JVM observation:** all 22 rows on both sides. Each row is one history on named inputs and says nothing about its neighbors. V09.6 and V09.7 read packaged files and start no application.
- **Source check:** the 30 changed names, their types and the commit that added Reactor's.
- **Open question:** three, one for each defect row. All ask what the maintainers intend ([findings](#findings)).

## V09 · A deprecated label list and its replacement

[#52810 review](../../verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/review.md) · `fbf092964d43` → `94454de26145` · [Plan](../../verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/runs/20261223-074211-boot-v09-v10-liquiba-v09-739d853d/runtime.json)

Except in V09.6 and V09.7, each row starts one application from an empty configuration class, without a web server or auto-configuration. The old key is `spring.liquibase.labels` and the new one `spring.liquibase.label-filter`.

| Row | History | Parent | Landing |
|---|---|---|---|
| V09.1 | Old key `a,b`, with both keys' entries in the built Liquibase JAR | The old key has no type. The new key is null and unbound | The old key has the new key's type, `java.util.List<java.lang.String>`. The new key is `a,b` and binds `[a, b]` |
| V09.2 | Old key `b,a` | Null and unbound | `b,a`, bound as `[b, a]` |
| V09.3 · Control | New key `a,b` | `a,b`, bound as `[a, b]`. No migrated source | The same |
| V09.4 | Old key `a,b`, and `live` for the new key on the command line | `live`. No migrated source | `live`. `migrate-defaultProperties` holds `a,b`, below the command line and immediately before `defaultProperties` |
| V09.5 · Defect | Old key `a,b` and new key `live` in one map | `live`, bound as `[live]` | `a,b`, bound as `[a, b]`. The map still holds `live` |
| V09.6 | The 30 changed keys in each of the eight JARs | Each packaged once, with no type | Each packaged once, with the type of its landed entry |
| V09.7 · Control, added | The 29 keys that replace them | Each defined once, with the type the landing gives the old key | The same |
| V09.8 · added | All 30 old keys in one application | No migrated source. 0 of 29 replacements resolve | 29 of 29 resolve from the migrated source, each with its own value |
| V09.9 · added | V09.1, with the migrator's report | An error: `Replacement key 'spring.liquibase.label-filter' uses an incompatible target type` | A warning: `Replacement: spring.liquibase.label-filter` |
| V09.10 · Defect, added | Old key as `labels[0]=a` and `labels[1]=b` | Null and unbound. The migrator reports nothing | The same |
| V09.11 · added | `SPRING_LIQUIBASE_LABELS=a,b` in the environment | Null and unbound | `a,b`, from `migrate-systemEnvironment` immediately before `systemEnvironment` |
| V09.12 · added | V09.1, bound to the module's `LiquibaseProperties` | `getLabelFilter()` is null | `[a, b]` |

**The type decides.** The migrator copies a value when the old and the new key have equal types. The parent's entry had none, so the value was dropped and reported as an error (V09.9). The landing copies it, keeps the order (V09.2), and the object that Boot's Liquibase support reads receives the list (V09.12). No history runs Liquibase.

**Two values for one key.** V09.4 reads the lower source on its own: on the landing the migration did happen, and the command line outranks it. V09.5 is the same pair of values in one map. The migrated source stands directly before the map, so the old key wins and the explicit value stays in the map unread. By the source, any two keys of equal type behave this way on both revisions, and the merge brings this pair under that rule. The documentation does not say which should win. The brief's precedence question therefore has an observed answer on both pins and no stated intent.

**All 30 keys.** V09.6 looks for every changed key in all eight JARs, with a JSON parser and with the reader the migrator uses, and the two agree. No type had been inferred on the parent. The counts are ActiveMQ 1, Actuator 3, Artemis 1, Cassandra 10, Groovy 12, Liquibase 1, Reactor 1 and web server 1. V09.7 reads the 29 replacements apart, since two Actuator keys share one, and V09.8 shows the migrator fill every replacement. The two Actuator keys got the same value there, so it can't tell which of them was migrated. V09.6 shows that both carry the new type. The values there are markers, so no conversion to a duration or an enum is shown.

**Reactor.** The PR's text says Reactor was left out, and the landed file gives it a Boolean type. Both are right: the contributor's commit `c933bd98e0a` leaves it out, and the committer's `84fad3e4436`, a polish commit in the same merge, adds it. By the source, the only reader of `spring.reactor.debug-agent.enabled` runs before the migrator does, so its value is copied and reported but comes too late for that reader. This was read and not run.

**A list in YAML.** Spring Framework's YAML processor, run alone, turns a list under `spring.liquibase.labels` into the two indexed names of V09.10. Boot's binder reads them as `[a, b]` under the old key. The migrator asks each source for the exact old key and visits child names for map types only.

**Scope and reuse.** [`examples/596-boot-migrator-startup-threshold`](../../examples/596-boot-migrator-startup-threshold/caller/PublicCaller.java), as of `6b3d80f838e6`, starts an empty application with the migrator and reads its report from the console. V09.9 and V09.10 keep that and add the level. The [#52368 case](../../verification/projects/spring-projects/spring-boot/52368/215ec656c80b8d24852b9b9489226d2bc205b0f3-b4e4837b73228444f6437f50349ea873c1d80b92/review.md), as of `5eed82411f8e`, finds the owner of a metadata entry by reading each JAR apart, and V09.6 keeps that. No file, observation or verdict of either was reused. The observations are of 4.0.11-SNAPSHOT with Spring Framework 7.0.11.

## V10 · Resource customizers in order on both mappings

[#52871 review](../../verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/review.md) · `8fd61afa69e2` → `a0d427d4b53e` · [Plan](../../verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/runtime.json)

Each row starts a servlet context with the four auto-configurations of the brief and the mock servlet factory of the pinned test. B sets the timestamp flag to false and A sets it to true. B is always registered first, and A has order 10. A digit after a label says which of the two registrations the call was handed. Flags and resolvers are given for `/webjars/**` and `/**` together, since they were equal in every row.

| Row | History | Parent | Landing |
|---|---|---|---|
| V10.1 | B with order 20, then A | Does not start: `NoUniqueBeanDefinitionException` for the two beans, no call | `[A1, B1, A2, B2]`, flags false |
| V10.2 | B with order 5, then A | The same failure | `[B1, A1, B2, A2]`, flags true |
| V10.3 · Control | B alone | `[B1, B2]`, flags false, the path resolver alone | The same |
| V10.4 | B alone, with the chain property on | Does not start: ambiguous with Boot's own customizer | `[B1, B2]`, flags false, the caching and then the path resolver |
| V10.5 · added | V10.1, with A primary | `[A1, A2]`, flags true. B is never called | `[A1, B1, A2, B2]`, flags false |
| V10.6 · added | V10.4, with B primary | `[B1, B2]` and the path resolver alone. The chain property has no effect | `[B1, B2]`, the caching and then the path resolver |
| V10.7 · Control, added | C alone, which adds a resolver of its own to the chain | `[C1, C2]`, the caching, own and path resolvers | The same |
| V10.8 · Defect, added | V10.7, with C primary and the chain property on | `[C1, C2]`, the caching, own and path resolvers | `[C1, C2]`, the caching and path resolvers |
| V10.9 · added | C without primary and the chain property on, with order 10 and with the lowest precedence | Neither context starts | Both start. The caching and path resolvers, for either order |
| V10.10 · added | One static file under the orders of V10.1 and V10.2 | Neither context starts | B last: no `Last-Modified`, and 200 again on a conditional request. A last: `Last-Modified`, and then 304 |

**Order, and not registration.** The beans are registered in one sequence throughout, and changing B's priority alone reverses the calls on both mappings. Each pair is handed one registration, and the two pairs are handed different ones, which counting calls would not show. V10.10 follows the last setting to the response.

**A primary customizer.** V10.5 and V10.6 start on the parent, because a primary bean settles the lookup for one. The other customizer was then dropped without a message, Boot's own included. On the landing primary has no effect, so an application that relied on it gets the other customizer's settings after the update.

**The chain is replaced.** `ResourceHandlerRegistration.resourceChain` creates a new chain at each call. Boot's customizer calls it and states no order, so it runs after a customizer that states one. An application's beans are registered ahead of auto-configured ones, so the lowest precedence does not help either (V10.9). V10.7 shows that the resolver itself is sound. By their sources, WebFlux and its customizer have worked this way since #43494, which the PR names as its model.

**Scope and reuse.** [`examples/598-boot-fallback-bean-order`](../../examples/598-boot-fallback-bean-order/caller/PublicCaller.java), as of `6b3d80f838e6`, registers configurations in a stated sequence and reads which bean the context selects. That separation of registration from effective order is kept. No file, observation or verdict of it was reused. The observations are of 4.2.1-SNAPSHOT with Spring Framework 7.1.0. Where a start fails, the prediction fixed the last cause, its message and the empty trace. The types of the causes above it are in the record and were not predicted. Version strategies, compressed resources, a chain enabled by `webjars-locator-lite` and WebFlux are outside the rows.

## Findings

Three rows are registered as defects, and each has a prepared assessment. None is called a breach, because no text states the intent.

| Candidate | Claim | Origin | The strongest other reading |
|---|---|---|---|
| `RC-feff4f90fb` | V09.5 | The merge brings this pair under an older rule | The rule is the same for every migrated key, and the report names the old one |
| `RC-413dccbf96` | V09.10 | Older than the merge | The tool is a best effort, and lists in this form were never promised |
| `RC-576af1b270` | V10.8 | The merge | The chain belongs to Boot once the property is on, as in WebFlux |

One web search for each on 23 December 2026 found no upstream report. Issue #27854 was the same gap as V09.10 for map properties and was closed as completed in 2.7.9. The fix of #52871 is in the milestone 4.2.1. That release was not tested.

## Inputs and limits

[Commission](../../briefs/accepted/boot-v09-v10-liquibase-mvc.md) · [Ordered comparisons](../../verification/project-submissions/4b696100d9f4514229fceca82305eeaff87cc46a28392036e678b0f5f41a15ef/e0bbaa85e28ea97b5a302cd1335671bd49a0bb81be3f3e896c2523a0103c024f.json) · [Setup](../../verification/setups/boot-v01-v10-organic/setup-record.md) · [Input lock](../../verification/setups/boot-v01-v10-organic/input-lock.json) · [Caller manifest](../../verification/experiments/boot-v09-v10-liquibase-mvc-observations/observations.manifest.json) · [Job history](../../verification/batches/boot-v09-v10-liquibase-mvc-observations.json)

Registration used `--part` and left V01 to V08 to their own briefs. Both routing decisions match the brief's SHA-256 values. The shared setup folder is unchanged and nothing was built again.

| Case | Deployment | Rows | Launch entries a side | JARs that differ |
|---|---|---|---:|---:|
| V09 | `liquibase` | V09.1 to V09.5, V09.12 | 47 | 1 |
| V09 | `liquibase-variable`, which sets the environment variable | V09.11 | 47 | 1 |
| V09 | `liquibase-console` | V09.9, V09.10 | 45 | 1 |
| V09 | `modules`, the runtime scopes of the eight changed modules and the migrator | V09.6 to V09.8 | 151 | 8 |
| V10 | `webmvc`, the module's `testRuntimeClasspath` | all | 110 | 1 |

**One more JAR is left out than the brief names.** The Liquibase scope also holds the optional `spring-boot-docker-compose`. By its source, its listener refuses to start any application without a compose file, on both revisions, and every row that starts an application would have failed for that reason. That was read and not run. It is a declared exception with this reason, on every V09 class path. `liquibase-console` also leaves out `slf4j-api`, which has no provider here and would discard the migrator's report, and `spring-boot-testcontainers`, which needs it.

In the eight V09 JARs the two metadata files differ and no class does. In the V10 JAR six class files differ, all of `WebMvcAutoConfiguration` and its nested classes. No member was added or removed. The 16 upstream tests that setup ran for V09 pass on the parent too. Of V10's 93 landed tests, two fail on the parent.

The plans and callers at `94d609159d24` precede every measurement. Each caller was compiled once for each deployment, against the landing, and that build ran on both sides. Every history had a new JVM on Temurin 25.0.5+8.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| V09 | `20261223-074211-boot-v09-v10-liquiba-v09-739d853d` | `946b1ff870a520035af17d403db8545325864d25cc8d4a0fb879fdcae3073d4d` | 69.9 s | 35.3 s | 106 s | 335 MiB |
| V10 | `20261223-074211-boot-v09-v10-liquiba-v10-82b5b884` | `3ca103d3e000a8928d0335f8aedddaf65c2717fd1f3f5491d8d29a5731ce4d99` | 33 s | 38.5 s | 73 s | 284 MiB |

The three times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`.

**V09 was measured twice.** The first job, `20261223-074211-boot-v09-v10-liquiba-v09-1c73a9f9`, passed, and its 24 sides equal the predictions. Its review could not be published: V09.6 and V09.7 named the JSON parser, a class of a dependency, which is accepted only beside the class that the case is routed to. V09.6 also named Spring Boot's metadata reader, which is not that class. [Revision 1](../../verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/plan-revisions/1.json) of the plan at `6e9e883c49a1` names that reader alone in both, and V09.7 now asks it too. It was made after the first measurement and changes no prediction, input, class path or control. The second job repeated all 24 sides with the same answers. V10 passed on its first attempt with the plan first registered.

### Checks on the evidence

- **Every side against its prediction.** A script compared each of the 44 outcomes with the registered value twice, once in the collected record and once in the staged review. All agree. It also checked that every prediction, input, control and falsifier of the plans in force is the one first registered. Given an altered prediction, the script reports it.
- **The bytes that ran.** All 800 ordered launch entries have the digests that setup recorded.
- **Predictions from the sources.** Every predicted value was written before registration from the pinned Boot sources and the class files of the dependencies. The replacement types of V09.7 were entered from the Java properties classes and not from the landed entries.
- **Callers that compile on both sides.** Both compiled against each side without a warning. Neither was run on a pinned Boot archive outside the jobs.
- **Checks with third-party code alone.** Commons Logging discards messages when `slf4j-api` has no provider and reaches `java.util.logging` without it. Spring's YAML processor gives the indexed names of V09.10.

### No symbolic attempt

No bounded proof was tried, and that is a judgment and not a stop that a checker reported. V09 changes data that unchanged code reads, and V10 changes which beans a container hands over. A model of either would restate the changed line, while the rows show what the container and the handler do with it.

### State of publication

Both reviews are staged from the collected receipts. Maintenance publishes them beside the plans after this line lands, and the review links above resolve then. The run records of both jobs are on the canonical line, for example at `a706d725174e`, and join this line at the same landing.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| V09 | `aa49a1eed239623d62ccf7a58de7d37bc5dc74090aefc8eab2fff0ff4ab6f8d4` | `7f8488217ee67f32635372d29af98f2602e4c5d6eeec900eae5bc083f4bad84b` |
| V10 | `23f6dbfe28b20c24d90ffce6cd0dd00f9f0ab1b863048b6daba683c15072af7b` | `0f6696d743599ed190727d143f4a483c9226473c603ec41aae4652ce263dc1f8` |

### What waits for the watcher or the user

- **Landing and publication.** This run pushes nothing.
- **Three assessments.** Each is reviewed as an open question for the maintainers. The requests are `preview-V09/request.json` and `preview-V10/request.json` in `/srv/in-the-loop/proof-data/scratch/boot-v09-v10-liquibase-mvc/ab82fd3f366b08d5ba0301b2771c5e28`. The watcher records them after the evidence lands. Whether to ask upstream is the user's choice, and nothing was drafted or sent.
- **The brief's class path for V09.** Its owner may want to add the Docker Compose module to what the shared setup's options leave out.
- **Checks nobody ran.** Liquibase filtering change sets by a migrated label, a request through a lost resolver, the release 4.2.1, and Reactor's late migration with `reactor-tools` present. Each needs a successor assessment.
- **Scratch.** The allocation `ab82fd3f366b08d5ba0301b2771c5e28` is not released. It holds the scripts that wrote the plans and audited the reviews, and no evidence lives only there.

## Stopping point

Reached for both cases and all ten rows of the brief, and for the twelve rows added. Every row has a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt. There are no bounded proofs, no observations that differ from their predictions and no unmet prerequisites. V09's precedence question is answered for both pins. What the maintainers intend is not stated anywhere this run looked, and that part stays open.

No result extends to later revisions, released archives, other JDKs or untested inputs.
