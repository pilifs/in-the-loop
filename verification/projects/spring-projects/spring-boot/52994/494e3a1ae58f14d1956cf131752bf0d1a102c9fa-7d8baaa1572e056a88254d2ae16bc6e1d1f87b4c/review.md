# Proof Workflow review

Spring Boot #52994 · Preserve resource precedence in the mock servlet context

**Primary intent — the property holds on the parent and on the merge.** Rows V05.1 to V05.6 are the brief’s. Rows V05.7 to V05.9 were added by this run and registered with them, before any measurement. The observations are of `SpringBootMockServletContext`, `GraphQlProperties`, `FreeMarkerProperties`, `Compression` and `WebProperties` in the pinned archives of their five modules (4.0.11-SNAPSHOT), with Spring Framework 7.0.11 on Temurin 25.0.5+8. The class path is the runtime scope of the five modules as setup recorded it, 154 entries a side. **The two sides are the same bytes**: every entry has the same digest at both pins (verification/experiments/boot-v05-v06-servlet-tomcat/source-checks.json). An observation on the two sides runs one program twice, so equal answers cannot show that the rewrite preserved anything. The equal digests show that, for these five modules. The rows say what that one program does, which is what the brief predicts of it. The other ten changed main classes were not built at setup. For them, and for all 45 changed Java files, the same record compares the two source texts token by token. That is a source check and not an observation. `config/checkstyle/checkstyle.xml` is read by Gradle’s Checkstyle tasks and by nothing that runs here. The results page treats it on its own. Plugin and archive handling, Actuator caching, DevTools, Compose support and the changed repository tests are outside the rows, as the brief says. Also outside: the one-argument constructor with its file system loader, archives as roots, and the empty temporary directory that stands in for `/`.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |
| unresolved | unknown |

[Pinned source and consumers](routing.json)

**Parent `494e3a1ae58f`.** The original JVM observation was `{"return": "loader order [P, S, R, M]; /card.txt: URL M/META-INF/resources/card.txt with text M, stream text M"}`.

**Landed revision `7d8baaa1572e`.** The original JVM observation was `{"return": "loader order [P, S, R, M]; /card.txt: URL M/META-INF/resources/card.txt with text M, stream text M"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/494e3a1ae58f14d1956cf131752bf0d1a102c9fa...7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52994) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V05.1

Both select M’s `META-INF/resources/card.txt` and read `M` twice.

Look up `/card.txt` with all four roots available and no `site/card.txt`.

The documented Boot locations and the parent’s lookup order put META-INF resources first. Each marker identifies a unique file.

Falsifier — Either reader returns P, another fallback, null or a URL outside the M fixture.

Alternative implementation — Either reader returns P, another fallback, null or a URL outside the M fixture.

Distinguishing public observation — Look up `/card.txt` with all four roots available and no `site/card.txt`. Both select M’s `META-INF/resources/card.txt` and read `M` twice.

Independent control — V05.3 — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "loader order [P, S, R, M]; /card.txt: URL M/META-INF/resources/card.txt with text M, stream text M"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "loader order [P, S, R, M]; /card.txt: URL M/META-INF/resources/card.txt with text M, stream text M"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

### Variation · V05.2

Both still select M and read `M` through both APIs.

Reverse only the class loader URL order to `[M,R,S,P]`.

No two roots provide the same full classpath name. Changing root enumeration cannot change which location has priority.

Falsifier — A different selected file or disagreement between URL and stream after reversal.

Alternative implementation — A different selected file or disagreement between URL and stream after reversal.

Distinguishing public observation — Reverse only the class loader URL order to `[M,R,S,P]`. Both still select M and read `M` through both APIs.

Independent control — V05.3 — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "loader order [M, R, S, P]; roots that hold each full name [1, 1, 1, 1]; /card.txt: URL M/META-INF/resources/card.txt with text M, stream text M"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "loader order [M, R, S, P]; roots that hold each full name [1, 1, 1, 1]; /card.txt: URL M/META-INF/resources/card.txt with text M, stream text M"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

### Control · V05.3

Both select that base file and return `B` twice.

Keep the original four files and add `site/card.txt` with text `B` in P.

The configured servlet base is searched before the default array.

Falsifier — A default masks the explicit file or either read misses it.

Alternative implementation — A default masks the explicit file or either read misses it.

Distinguishing public observation — Keep the original four files and add `site/card.txt` with text `B` in P. Both select that base file and return `B` twice.

Independent control — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "loader order [P, S, R, M]; /card.txt: URL P/site/card.txt with text B, stream text B"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "loader order [P, S, R, M]; /card.txt: URL P/site/card.txt with text B, stream text B"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

### Challenge · V05.4

Both APIs on both pins select `[R,S,P,null,M]` in that order. For the missing name, expect both URL and stream to be null.

Under the original prefixes, add `r.txt` to R, S and P, `s.txt` to S and P, and `p.txt` only to P. Give each copy its root marker. Request `/r.txt`, `/s.txt`, `/p.txt`, `/absent.txt`, then `/card.txt` on one receiver.

Removing earlier choices separately exposes a swapped middle pair, a skipped terminal location or a previous result reused after a miss.

Falsifier — Any wrong marker, a result for the absent name or a final lookup that fails to select M.

Alternative implementation — The first matching class path URL could win even when its configured location has lower priority. The loader lists P first, so that lookup answers P for every name. A swapped middle pair, a missing last location and a result kept after a miss each change one other answer, and V05.9 runs all four on the same files.

Distinguishing public observation — On one receiver over loader order P, S, R, M request `/r.txt`, `/s.txt`, `/p.txt`, `/absent.txt` and `/card.txt`. For each, name the file the URL selects by the root the caller wrote it to, read its text, and read the stream separately.

Independent control — V05.3 — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "loader order [P, S, R, M]; one receiver; /r.txt: URL R/resources/r.txt with text R, stream text R | /s.txt: URL S/static/s.txt with text S, stream text S | /p.txt: URL P/public/p.txt with text P, stream text P | /absent.txt: URL null, stream null | /card.txt: URL M/META-INF/resources/card.txt with text M, stream text M"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "loader order [P, S, R, M]; one receiver; /r.txt: URL R/resources/r.txt with text R, stream text R | /s.txt: URL S/static/s.txt with text S, stream text S | /p.txt: URL P/public/p.txt with text P, stream text P | /absent.txt: URL null, stream null | /card.txt: URL M/META-INF/resources/card.txt with text M, stream text M"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

### Preservation · V05.5

Both pins return `[classpath:graphql/**/]`, `[.graphqls, .gqls]` in that order, then `[classpath:/templates/]`.

Read `new GraphQlProperties().getSchema()` through `getLocations()` and `getFileExtensions()`. Then read `new FreeMarkerProperties().getTemplateLoaderPath()`.

The supplied configuration is empty. Compare the public defaults against the independently recorded original arrays, including trailing slashes.

Falsifier — A missing default, changed location or reversed extension preference.

Alternative implementation — A missing default, changed location or reversed extension preference.

Distinguishing public observation — Read `new GraphQlProperties().getSchema()` through `getLocations()` and `getFileExtensions()`. Then read `new FreeMarkerProperties().getTemplateLoaderPath()`. Both pins return `[classpath:graphql/**/]`, `[.graphqls, .gqls]` in that order, then `[classpath:/templates/]`.

Independent control — V05.3 — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "GraphQL locations 1 [classpath:graphql/**/]; GraphQL file extensions 2 [.graphqls, .gqls]; FreeMarker template loader path 1 [classpath:/templates/]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "GraphQL locations 1 [classpath:graphql/**/]; GraphQL file extensions 2 [.graphqls, .gqls]; FreeMarker template loader path 1 [classpath:/templates/]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

### Preservation · V05.6

Both return `[text/html, text/xml, text/plain, text/css, text/javascript, application/javascript, application/json, application/xml]` and two separate singleton results `[/**]`.

Read `new Compression().getMimeTypes()`. From `new WebProperties().getResources().getChain().getStrategy()` read `getFixed().getPaths()` then `getContent().getPaths()`.

The rewrite preserves all literal values and their declared order. Separate strategy reads guard against an uninitialized branch.

Falsifier — A missing or reordered MIME type, an extra value or either strategy losing its default pattern.

Alternative implementation — A missing or reordered MIME type, an extra value or either strategy losing its default pattern.

Distinguishing public observation — Read `new Compression().getMimeTypes()`. From `new WebProperties().getResources().getChain().getStrategy()` read `getFixed().getPaths()` then `getContent().getPaths()`. Both return `[text/html, text/xml, text/plain, text/css, text/javascript, application/javascript, application/json, application/xml]` and two separate singleton results `[/**]`.

Independent control — V05.3 — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "compressed MIME types 8 [text/html, text/xml, text/plain, text/css, text/javascript, application/javascript, application/json, application/xml]; fixed paths 1 [/**]; content paths 1 [/**]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "compressed MIME types 8 [text/html, text/xml, text/plain, text/css, text/javascript, application/javascript, application/json, application/xml]; fixed paths 1 [/**]; content paths 1 [/**]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

### Variation · V05.7

Both give the real paths of the files that V05.4 selects, null for the missing name, and `{/card.txt}` as the listing.

On the files of V05.4 call `getRealPath` for the same five names, then `getResourcePaths("/")`.

Both methods ask the same overridden lookup for a location. A listing is of one directory, the first of the four that exists, and M holds `card.txt` alone.

Falsifier — A real path that names another file than V05.4 selects, or a listing that joins the four directories or shows another than M’s.

Alternative implementation — The two methods could look at the servlet base alone, or merge the four locations. The listing also shows that a name can be readable and not listed.

Distinguishing public observation — On the files of V05.4 call `getRealPath` for the same five names, then `getResourcePaths("/")`. Both give the real paths of the files that V05.4 selects, null for the missing name, and `{/card.txt}` as the listing.

Independent control — V05.3 — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "getRealPath [R/resources/r.txt, S/static/s.txt, P/public/p.txt, null, M/META-INF/resources/card.txt]; getResourcePaths(/) [/card.txt]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "getRealPath [R/resources/r.txt, S/static/s.txt, P/public/p.txt, null, M/META-INF/resources/card.txt]; getResourcePaths(/) [/card.txt]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

### Preservation · V05.8

On both the first instances show the write, the content paths still read `[/**]`, and the second instances return the defaults of V05.5 and V05.6.

Write `altered` into the first element of each default array of one set of instances: GraphQL locations and extensions, FreeMarker path, MIME types and fixed paths. Then read the content paths beside them and a second set of instances.

An array initializer in a field declaration creates a new array for each instance, as `new String[]` with values does. The getters return that array and not a copy.

Falsifier — A second instance or the content strategy shows `altered`.

Alternative implementation — A cleanup could have moved a literal into one shared constant. Every read of the defaults alone would still pass, and a write through one instance would reach all others.

Distinguishing public observation — Write `altered` into the first element of each default array of one set of instances: GraphQL locations and extensions, FreeMarker path, MIME types and fixed paths. Then read the content paths beside them and a second set of instances. On both the first instances show the write, the content paths still read `[/**]`, and the second instances return the defaults of V05.5 and V05.6.

Independent control — V05.3 — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "first instances after the write [altered, altered, altered, altered, altered]; content paths beside the altered fixed paths 1 [/**]; second instances: GraphQL locations 1 [classpath:graphql/**/]; GraphQL file extensions 2 [.graphqls, .gqls]; FreeMarker template loader path 1 [classpath:/templates/]; compressed MIME types 8 [text/html, text/xml, text/plain, text/css, text/javascript, application/javascript, application/json, application/xml]; fixed paths 1 [/**]; content paths 1 [/**]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "first instances after the write [altered, altered, altered, altered, altered]; content paths beside the altered fixed paths 1 [/**]; second instances: GraphQL locations 1 [classpath:graphql/**/]; GraphQL file extensions 2 [.graphqls, .gqls]; FreeMarker template loader path 1 [classpath:/templates/]; compressed MIME types 8 [text/html, text/xml, text/plain, text/css, text/javascript, application/javascript, application/json, application/xml]; fixed paths 1 [/**]; content paths 1 [/**]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

### Challenge · V05.9

Both give the documented order’s answers for Boot. Each faulty lookup differs in V05.4’s five names. In V05.1’s one name only the order of the loader’s URLs differs.

Run the reads of V05.1 and V05.4 on the same files with Boot’s lookup replaced by four faulty ones and by the documented order, each written by the caller, and with Boot’s own.

The faulty lookups are the caller’s own code in a subclass that overrides `getResourceLocation`. What each must answer follows from the files alone.

Falsifier — A faulty lookup gives Boot’s five answers, or the caller’s documented order differs from Boot’s.

Alternative implementation — The reads could be unable to notice a wrong order. Since both revisions run the same bytes, this row is what shows that the observer would have noticed a difference.

Distinguishing public observation — Run the reads of V05.1 and V05.4 on the same files with Boot’s lookup replaced by four faulty ones and by the documented order, each written by the caller, and with Boot’s own. Both give the documented order’s answers for Boot. Each faulty lookup differs in V05.4’s five names. In V05.1’s one name only the order of the loader’s URLs differs.

Independent control — V05.3 — The configured servlet base is searched before the default array.

Independent control — V05.3

- **parent** · finite original JVM · matched. {"return": "the order of the loader's URLs: one name [P], five names [P, P, P, null, P] | static before resources: one name [M], five names [S, S, P, null, M] | no public: one name [M], five names [R, S, null, null, M] | the last hit after a miss: one name [M], five names [R, S, P, P, M] | the documented order: one name [M], five names [R, S, P, null, M] | Boot: one name [M], five names [R, S, P, null, M]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)
- **fix** · finite original JVM · matched. {"return": "the order of the loader's URLs: one name [P], five names [P, P, P, null, P] | static before resources: one name [M], five names [S, S, P, null, M] | no public: one name [M], five names [R, S, null, null, M] | the last hit after a miss: one name [M], five names [R, S, P, P, M] | the documented order: one name [M], five names [R, S, P, null, M] | Boot: one name [M], five names [R, S, P, null, M]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/observations.json)

## Preservation and coverage

Registered controls include V05.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.0 minutes after submission.

[`20261223-074139-boot-v05-v06-servlet-v05-dd30fea5` job specification](../../../../../jobs/2026/12/23/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5.json)

[Execution record and original classpath](runs/20261223-074139-boot-v05-v06-servlet-v05-dd30fea5/execution.json)

examples/632-boot-nested-classpath-roots/caller (as of c679a48e3a), the fixture the brief names, puts marker files into an executable archive and reads which class path roots answer. What is kept is the marker idea: a file’s text names the root it was written to. The roots here are four ordinary directories behind a parentless `URLClassLoader`, so the servlet context’s own order of locations is what decides. No file, observation or verdict of it is reused, and no earlier record of this repository concerns this class. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
