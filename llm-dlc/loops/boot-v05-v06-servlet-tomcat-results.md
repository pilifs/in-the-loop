# Spring Boot V05–V06 · Servlet resource order and Tomcat settings

**Neither cleanup changed what a caller can observe.** The callers ran 18 histories on both original revisions: the brief's 10 rows and eight that this run added and registered with them, before any measurement. All 36 observations matched the registered predictions, and every row gave the same answer on both sides. The stronger evidence is in the archives. For V05 the two sides are the same bytes. For V06 they are the same bytes apart from line numbers.

One value differs from the brief on both revisions: Tomcat reports a keep-alive limit of 1 and not 31 while its connector is unstarted. The configured 31 does arrive.

| What stands out | Result | What it means |
|---|---|---|
| [V06.1 · The tenth value is 1, not 31](#v06--connector-settings-after-the-generic-type-cleanup) | `getMaxKeepAliveRequests()` answers 1 on both revisions | Tomcat's endpoint answers 1 until its socket is bound, whatever is configured. The brief keeps the connector unstarted, so its reading cannot show 31. The endpoint stores 31, and the getter answers 31 once the socket is bound (V06.6). |
| [V06 · One program on both sides](#v06--connector-settings-after-the-generic-type-cleanup) | The changed class file is equal once its line numbers are set to zero | The wildcard in the 11 method references leaves no trace in the class file. The equality covers every configuration, where the rows cover a few. |
| [V05 · The same bytes](#v05--resource-precedence-in-the-mock-servlet-context) | All 154 class path entries have equal digests | A run on the two sides runs one program twice. The digests show that the rewrite preserved these five modules, and the rows say what the program does. |
| [V05 · The new style rule misses generic arrays](#which-build-step-reads-the-checkstyle-file) | The rule does not match `new Class<?>[]` | #52994 rewrote that form in two files and adds a rule to keep it out. The rule's expression is escaped twice in the XML. A source check, not a run of Checkstyle. |
| [V05.9 · One name would not have been enough](#v05--resource-precedence-in-the-mock-servlet-context) | Three of four faulty lookups pass V05.1 | A swapped pair, a missing last location and a result kept after a miss all select the right `card.txt`. The five names of V05.4 tell each of them apart. |

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made ([why](#no-symbolic-attempt)).
- **Finite JVM observation:** all 18 rows on both sides. Each row is one history on named inputs.
- **Archive check:** the equal digests of V05 and the equal class file of V06.
- **Source check:** the 45 changed Java files of V05, the reader of its Checkstyle file and that file's new expression.
- **Open question:** none is left by a row. What lies outside the evidence is under each *Scope and reuse*.

What was expected to change: nothing, in either case. What should stay fixed is each row's answer, and all 18 did. No row differed between the revisions, and no control failed.

## V05 · Resource precedence in the mock servlet context

[#52994 review](../../verification/projects/spring-projects/spring-boot/52994/494e3a1ae58f14d1956cf131752bf0d1a102c9fa-7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/review.md) · `494e3a1ae58f` → `7d8baaa1572e` · [Plan](../../verification/projects/spring-projects/spring-boot/52994/494e3a1ae58f14d1956cf131752bf0d1a102c9fa-7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52994/494e3a1ae58f14d1956cf131752bf0d1a102c9fa-7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52994/494e3a1ae58f14d1956cf131752bf0d1a102c9fa-7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52994/494e3a1ae58f14d1956cf131752bf0d1a102c9fa-7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/runtime.json)

Four directories M, R, S and P each hold one of Boot's locations: `META-INF/resources`, `resources`, `static` and `public`. Each holds a `card.txt` whose text is the directory's letter. A parentless `URLClassLoader` lists them as P, S, R, M, the reverse of Boot's order. Each answer names the selected file by the directory the caller wrote it to, and reads the URL and the stream separately.

| Row | History | Both revisions |
|---|---|---|
| V05.1 | `/card.txt` in all four | `M/META-INF/resources/card.txt`, text `M` from the URL and from the stream |
| V05.2 | The loader's order reversed to M, R, S, P | The same file and text. Each full name is in one directory |
| V05.3 · Control | `site/card.txt` with text `B` added to P | `P/site/card.txt`, text `B` twice |
| V05.4 | `/r.txt`, `/s.txt`, `/p.txt`, `/absent.txt`, `/card.txt` on one receiver | R, S, P, null for both reads, M |
| V05.5 | GraphQL and FreeMarker defaults | `[classpath:graphql/**/]`, `[.graphqls, .gqls]`, `[classpath:/templates/]` |
| V05.6 | Compression and resource chain defaults | The eight MIME types in the brief's order, `[/**]` for fixed paths and `[/**]` for content paths |
| V05.7 · added | `getRealPath` for the five names, `getResourcePaths("/")` | The real paths of V05.4's files and null. The listing is `{/card.txt}` |
| V05.8 · added | Write into the default arrays of one set of instances, read a second set | The second set and the untouched content paths keep every default |
| V05.9 · added | The reads of V05.1 and V05.4 on four faulty lookups | Each faulty lookup differs in V05.4. One differs in V05.1 |

The configured location decides, and the order of the loader's URLs does not (V05.1, V05.2). The servlet base comes before all four (V05.3). With the earlier choices taken away one by one, the fallbacks follow in order, a miss gives null for both reads, and the lookup after it starts again from the top (V05.4).

V05.7 follows the lookup into two other methods. `getRealPath` agrees with `getResource`. `getResourcePaths("/")` lists one directory, the first of the four that exists. So `/r.txt` can be read and is not listed. That holds on both revisions and is no effect of the change.

V05.8 asks for the state left behind. A cleanup that moved a literal into a shared constant would pass V05.5 and V05.6, and a write through one instance would reach every other. Neither revision does that.

V05.9 is the control on the observer. With the order of the loader's URLs as the lookup, the five names give P, P, P, null, P. With `static` before `resources` they start S, S. Without `public` the third is null. With the last hit kept after a miss the fourth is P. The caller's own version of the documented order gives Boot's answers.

**What the rows cannot show.** All 154 entries of the launch class path have equal digests on the two sides, the archives of the five changed modules among them. So no row can show a difference, and equal rows do not add to the case that the rewrite is harmless. The digests carry that case. They come from [setup's receipt](../../verification/readiness/receipts/fc00a6d281e6f0066124cb381aa6f6f1544377cf9158eb63d8b174ffa75d92fc.json), and [the source checks](../../verification/experiments/boot-v05-v06-servlet-tomcat/source-checks.json) opened the archives by them.

**The files outside the setup.** Ten other main classes changed, and setup did not build them. The [source check](../../verification/experiments/boot-v05-v06-servlet-tomcat/source_checks.py) compares both texts of all 45 changed Java files token by token. In every file the only difference is `T[] name = new T[] {` written as `T[] name = {` with the same type, 70 times, 19 of them in the 15 main files. The Java language gives both forms the same meaning, so no literal, order or type changed in the ten either. The check rejects a copy of `SpringBootMockServletContext` in which two locations are swapped. This is a reading of the source. None of the ten was compiled or run.

### Which build step reads the Checkstyle file

The brief leaves `config/checkstyle/checkstyle.xml` open and asks for its consumer first. This is a source check at both pins, apart from the JVM rows.

- **Consumer.** Gradle's Checkstyle tasks, and nothing else in the repository. `JavaConventions.configureSpringJavaFormat` applies the Checkstyle plugin to every project that has Gradle's Java base plugin, and sets its configuration folder to the root's `config/checkstyle`. Those tasks belong to `check`, which the repository's CI runs through `./gradlew build`. The file enters no archive.
- **Not covered.** `buildSrc` and `gradle/plugins` have a `checkstyle.xml` of their own, which the pull request leaves alone, and the NoHttp check reads `config/nohttp`. The rule does not reach `SingleRowTests` in `buildSrc`, which the pull request rewrote.
- **What changed.** One message gained a full stop. One rule is new: it forbids `[] name = new T[]` on one line.
- **What the rule matches.** 68 lines in 43 files on the parent, and none on the landing.
- **What it misses.** The commit message gives the author's own expression, which ends its generic part with `(\<.+\>)?`. It matches 70 lines in 45 files on the parent, which are the 45 files the pull request changed. The committed XML has `(\&amp;lt.+\&amp;gt)?`. After XML decoding that asks for the literal text `&lt`, so `Class<?>[] a = new Class<?>[] {` is not reported. The two files it misses are the two that held this form: `CachingOperationInvoker` and `HibernateMetricsAutoConfigurationTests`.

The landing holds no such array today, so nothing is wrong in the tree. A later one would pass the build unnoticed. The expression was tried with the JDK's own regular expressions and Checkstyle itself was not run.

**Scope and reuse.** [`examples/632-boot-nested-classpath-roots`](../../examples/632-boot-nested-classpath-roots/caller/PublicCaller.java), as of `c679a48e3a`, is the fixture the brief names. It puts marker files into an executable archive and reads which class path roots answer. The idea of a marker that names its root is kept, on four ordinary directories. No file, observation or verdict of it was reused, and the repository held no earlier record of this class. The observations are of the five modules' pinned archives, 4.0.11-SNAPSHOT, with Spring Framework 7.0.11 on Temurin 25.0.5+8. Plugin and archive handling, Actuator caching, DevTools, Compose support, the changed tests, archives as resource roots and the empty directory that stands in for `/` are outside the rows.

## V06 · Connector settings after the generic type cleanup

[#52925 review](../../verification/projects/spring-projects/spring-boot/52925/685e40924f3df4340d4e2e868baa8b39e245e090-891261b19b118605bb91bd5d279c21392ed0beb8/review.md) · `685e40924f3d` → `891261b19b11` · [Plan](../../verification/projects/spring-projects/spring-boot/52925/685e40924f3df4340d4e2e868baa8b39e245e090-891261b19b118605bb91bd5d279c21392ed0beb8/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52925/685e40924f3df4340d4e2e868baa8b39e245e090-891261b19b118605bb91bd5d279c21392ed0beb8/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52925/685e40924f3df4340d4e2e868baa8b39e245e090-891261b19b118605bb91bd5d279c21392ed0beb8/runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52925/685e40924f3df4340d4e2e868baa8b39e245e090-891261b19b118605bb91bd5d279c21392ed0beb8/runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/runtime.json)

Each row builds a factory, runs `TomcatWebServerFactoryCustomizer` on it and applies the factory's connector callbacks, in their order, to a new connector around a new handler. The eleven values are read in the brief's order: request header limit, response header limit, maximum threads, minimum spare threads, queue size, accept count, processor cache, maximum connections, connection timeout, keep-alive requests and swallow size. Beside them each answer gives the keep-alive limit that the endpoint stores.

| Row | History | Both revisions |
|---|---|---|
| V06.1 | The brief's settings, 16 callbacks | `[4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193]`, 31 stored |
| V06.2 | Thread maximum 3 | `(3, 3)` for the threads. The other nine as in V06.1 |
| V06.3 · Control | Response limit zero over a seeded 3333, 15 callbacks | 3333 for the response and 4097 for the request. The other nine as in V06.1 |
| V06.4 | `setMaxThreads(41)` on the capped handler | From `(3, 3)` back to `(41, 5)`, and the whole tuple of V06.1 |
| V06.5 · added | One callback at a time | Eleven callbacks change one setting each, five change none |
| V06.6 · added | Bind the socket, then release it | The tenth getter reads 1, then 31, then 1. The other ten stay |
| V06.7 · added | The callbacks on an AJP handler | Its seven settings change. The stored keep-alive limit stays at Tomcat's 100 |
| V06.8 · added | Zero for the seven guarded settings, −1 for the other four | The seven keep their seeds. The four take −1 |
| V06.9 · added | The readings of V06.1 to V06.4 on four faulty writers | Each fault shows. Boot's readings equal those of the right writes |

**The tenth value.** The brief predicts 31 for keep-alive requests in V06.1 and keeps the connector unstarted. Both cannot hold. Tomcat 11.0.27's `AbstractEndpoint.getMaxKeepAliveRequests()` answers 1 while the socket is not bound, on either revision and for any setting. This was read from Tomcat's class file before registration, and the plans predict 1. The configured 31 is not lost: the endpoint's field holds it, and with the socket bound on a free loopback port the getter answers 31, which completes the brief's tuple exactly (V06.6). No connector was started for it. The upstream tests of this setting pass because they start a server first.

The point matters for the brief's own question. V06.9 leaves the keep-alive setter out, and the eleven getters then read exactly as they do for the right writes. Only the stored number shows the fault, as 100. A caller that reads the eleven getters alone would not notice that this one setting never arrived.

V06.5 applies the callbacks one at a time. Each of the eleven changes its own setting and no other, in the order of `customize`. The five between the swallow size and the connection timeout set connector properties, and change none of the eleven. A wrong write that a later callback repairs would be hidden in the final tuple, and would show here.

The spare thread count of five survives the cap (V06.2, V06.4). A writer that stores the capped number instead reads the same in V06.2 and gives three after the maximum is raised (V06.9). Seven of the eleven references name `AbstractProtocol` and four name `AbstractHttp11Protocol`. On an AJP handler the seven arrive, the four are passed over and nothing is thrown (V06.7).

**One program.** The two module archives have 88 members each, and one class file differs. With the source line numbers in its 242 table entries set to zero, the two versions are equal byte for byte. The instructions, the constant pool, the method references and the types they are bound to are the same. So the equality of the two revisions holds for every configuration and every handler, and not only for the histories above. A stack trace through this class can show other line numbers. The check rejects a copy with one setter name replaced.

**Scope and reuse.** [`examples/606-boot-tomcat-relative-location`](../../examples/606-boot-tomcat-relative-location/caller/PublicCaller.java), as of `c679a48e3a`, is the fixture the brief names. It starts a Boot application on embedded Tomcat and reads a redirect. What is kept is the pinned Tomcat, reached through Boot's own factory. No file, observation or verdict of it was reused, and the repository held no earlier record of this class. The observations are of the two pinned `module/spring-boot-tomcat` archives, 4.0.11-SNAPSHOT, with Tomcat 11.0.27 and Spring Framework 7.0.11 on Temurin 25.0.5+8. The stored limit is read by reflection on a private field of Tomcat. Pool startup, network behaviour, the HTTP/2 upgrade, the APR library and the five connector properties are outside the rows.

## Inputs and limits

[Commission](../../briefs/accepted/boot-v05-v06-servlet-tomcat.md) · [Ordered comparisons](../../verification/project-submissions/90347caa7c80d1da8009a83ec2754867d43e67829ed9f6d3d44a84ee00eddba6/e2467c9360ffbfc103cc622f68fcafd6e144e295e14f7ecb1e9a1331ea6831e0.json) · [Setup](boot-v01-v10-organic-setup.md) · [Input lock](../../verification/setups/boot-v01-v10-organic/input-lock.json) · [Caller manifest](../../verification/experiments/boot-v05-v06-servlet-tomcat/observations.manifest.json) · [Job history](../../verification/batches/boot-v05-v06-servlet-tomcat-observations.json)

Both source decisions match the brief's SHA-256 values. The setup is shared with four other briefs and was finished on 22 December. This run left it unchanged, asked for no further task and used nothing from the other briefs.

| Case | Class path | Launch entries a side | Entries that differ | Upstream tests setup ran | Landed tests that fail on the parent |
|---|---|---:|---:|---:|---|
| V05 | Runtime scope of the five modules | 154 | 0 | 4 | none of 2 |
| V06 | `testRuntimeClasspath` of the module | 133 | 1 | 134 | none of 67 |

No upstream test shows either change, and with one program on both sides none could. Each caller was compiled once against the landing and ran on both sides. The plans and callers at `4893227b5c77` precede measurement. The jobs built nothing. Each row and side had a new JVM with a 256 MB heap and its own temporary folder.

| Case | Observation job | Collected receipt SHA-256 | Requested steps | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| V05 | `20261223-074139-boot-v05-v06-servlet-v05-dd30fea5` | `befe6e664cef7424bb4c76a55153ee6b96e827bd66f80d51ddf1fad9290a941b` | 7.4 s | 48.0 s | 56 s | 296 MiB |
| V06 | `20261223-074139-boot-v05-v06-servlet-v06-c79eb703` | `1dcaa1abaa231d84befe934d3d76e63d7a44ed29be4dd62b39966efb0cc9edbe` | 15.5 s | 43.8 s | 60 s | 274 MiB |

The three times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`, measured on the runner's clock. Both jobs passed on their first attempt.

### Checks on the evidence

- **Every side against its prediction.** A script compared the collected `observations.json`, the rows of `execution.json` and the staged review with the registered plans. All 36 outcomes are equal in all three. Every row is a finite original-JVM observation, and neither review lists a finding.
- **The bytes that ran.** All 574 ordered launch entries of the two jobs have the names and digests setup recorded. The launcher checked from each JVM's class-loading log that every named class came from its registered archive.
- **Controls on the source checks.** Each comparison also runs on an altered copy and rejects it.
- **Before registration.** Both callers compiled against both sides without a warning. Neither was run outside the jobs. A program with the JDK alone checked both regular expressions and how a parentless loader answers for a directory and for a missing name.

### No symbolic attempt

A bounded proof that the two revisions agree would compare a program with itself. The digests already settle that for V05's modules and, line numbers aside, for V06.

### State of publication

Both reviews are staged from the collected receipts, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes the canonical `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The collected records under each `runs/` folder are in the collector's commit `1c368c42a411` on the canonical line and join this line at the same landing.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| V05 | `73f7d38688023968e218c97b4bd8da75ee484e0ae9fdd042b58c887fb5e401cf` | `816e10852470f6937863d5c7b742bf68ce9534d091afa59eb77686ff1ad18095` |
| V06 | `e721191822ef60092301c70c6fbe1fe2f31e4a5ae8c245fbefd484f27430d57b` | `9c3c9cd625c61f96fd9e9894d664699e07af1caf628700d1086d8a3339fbef1c` |

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line after review.
- **The brief's tenth value.** Its owner may want to say 1 for an unstarted connector, or ask for a bound socket. V06.1 to V06.4 share it.
- **A candidate for upstream, for the user to file or not.** The Checkstyle rule of #52994 does not match generic array creation. In `config/checkstyle/checkstyle.xml` the generic part would read `(\&lt;.+\&gt;)?` instead of `(\&amp;lt.+\&amp;gt)?`. Before a report, run Checkstyle 10.12.4 with the landed file on one line, `Class<?>[] a = new Class<?>[] { String.class };`, and expect no violation. That needs a small setup of its own, since Checkstyle is not among this setup's inputs.
- **Checks nobody ran.** The ten main classes outside the setup were compared as source only. A started connector and a request through it stay outside, as the brief asks.
- **Scratch.** The allocation `75e28694d8eb3b71f7ae729a793305a9` under `/srv/in-the-loop/proof-data/scratch/boot-v05-v06-servlet-tomcat/` is not released. It holds the scripts that wrote the plans, checked the compilation and audited the staged reviews. No evidence lives only there.

## Stopping point

Reached for both comparisons and all 10 rows of the brief, and for the eight rows added. Every row has a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt. No row differed between the revisions. There is one disagreement with the brief's predictions, the tenth value of V06.1 to V06.4, and it is the same on both revisions. No row awaits a retry and no prerequisite is unmet.

No result extends to later Spring Boot or Tomcat versions. The archive checks hold for the archives setup built with Temurin 25.0.5+8, and another compiler could write other class files from the same two sources.
