---
format: durable-brief/v1
briefId: boot-v05-v06-servlet-tomcat
revision: 3
definitionSha256: 64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891
predecessor: 9629b8b4f1f33cc1edbd55d117cde89cf96c8bdda1b472a90ebddb2d5814210e
recordKind: runnable
---

# Spring Boot V05–V06 · Servlet resource order and Tomcat settings

**2 merged pull requests · 10 claims · spring-projects/spring-boot**

## Objective

Do two source cleanups in Spring Boot leave what a caller can observe unchanged? Here an unchanged value is the intended result. Check the public result, the state left behind and the closest plausible way a faulty implementation could pass a weaker assertion.

Each before-and-after result below is a prediction unless explicitly identified as an authoring check. Record each side separately.

| Case | Merged UTC | Target | PR | Behavior to check |
|---|---|---|---|---|
| [**V05**](#v05) | 2026-12-01 | `4.0.x` | [#52994](https://github.com/spring-projects/spring-boot/pull/52994) | Preserve resource precedence in the mock servlet context |
| [**V06**](#v06) | 2026-11-27 | `4.0.x` | [#52925](https://github.com/spring-projects/spring-boot/pull/52925) | Preserve Tomcat connector settings after the generic type cleanup |

## Setup is finished

Both cases are ready, so this brief has no setup phase. They were prepared on 22 December 2026 in one setup that also covers eight other cases. Nothing needs to be fetched or built again. The setup page is `llm-dlc/loops/boot-v01-v10-organic-setup.md`, and the records are in `verification/setups/boot-v01-v10-organic/`.

Register this brief’s two cases. `--part` leaves the setup’s other cases alone:

```sh
python3 llm-dlc/tools/brief_queue.py project-register verification/setups/boot-v01-v10-organic/request.json --part --json
```

If this is refused, report the check it names. Do not change the index or the check to get past it. Then follow “Register and measure” in [the proof guide](../../llm-dlc/project-proof.md).

| Case | Level | Receipt in `verification/readiness/receipts/` | Upstream tests that fail on the parent |
|---|---|---|---|
| V05 | `tests-run` | `fc00a6d281e6f0066124cb381aa6f6f1544377cf9158eb63d8b174ffa75d92fc.json` | none of 2 |
| V06 | `tests-run` | `d5fd21a4541f308b3b8c6e1d7681e67249db47c5d9428530ee9f939bc3d49506.json` | none of 67 |

Write each class path with `python3 jobs/classpath.py write RECEIPT` and these options:

| Case | Options |
|---|---|
| V05 | `--module` for each of its five modules |
| V06 | `--module module/spring-boot-tomcat --scope testRuntimeClasspath` |

Know these before you start:

- **No upstream test shows either change.** The tests that ran pass on the parent too. Each case needs observations of its own, and an independent control that would notice a difference.
- **V05’s two sides are the same bytes.** `javac` made the same class files from both forms, and all 20 kept JARs have equal digests. Comparing those JARs cannot show a change in behavior. The ten other changed main classes are outside this setup.
- **V05’s digest.** The index below has the corrected digest. The companion package still has an older one for V05, which registration refuses.

## Work on its own

This brief stands alone. Other briefs may be working on other cases of the same setup at the same time. Do not wait for them, read their unfinished work or rely on their results.

- Leave `verification/setups/boot-v01-v10-organic/` unchanged. If a case needs a further task, ask for it in a setup request of your own named after this brief. Keep the same case label and pins, and name that request in the plan’s `sourceSetup`.
- Use this brief’s name for what you create: the batch and experiment `boot-v05-v06-servlet-tomcat-observations`, and the results page `llm-dlc/loops/boot-v05-v06-servlet-tomcat-results.md`.
- Fix a shared tool only where these two cases need it, and keep the fix small. Another brief may land a change to the same file first. Note other ideas on the results page.

## Evidence

Use the exact parent and merge commits in each section. Both merges have the submitted head as second parent. Keep the submitted head and the recorded target tip as provenance.

Record the compiler and observation JVM, module outputs, ordered class paths, resource origins and artifact digests on both sides. Use a separately compiled caller against each deployment. A changed dependency, overlay or fallback needs a stated evidence limit. A blocked prerequisite in one case should leave the other available.

The two cases share no fixture. Construct V05’s loader and context directly, and keep V06’s connector unstarted. Keep compilation and artifact discovery separate from runtime assertions.

Register each prediction, domain, falsifier and independent control before measuring. Retain exact callback and value order, exception type and cause, and post-failure state. Distinguish bounded proofs, finite JVM observations, source checks and open questions. A successful test, mock interaction or build supports only the property it observed. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

The [companion package](../../llm-dlc/loops/spring-boot-organic.zip) is optional background. Its `records/boot-v01-v10-organic/` folder has the claim register and the earlier-work lookup for ten cases. Use only the entries of this brief’s two cases. Where they differ, this brief is right.

<a id="v05" name="v05"></a>

## V05 · spring-projects/spring-boot#52994 — Preserve resource precedence in the mock servlet context

The shorthand array rewrite spans 46 files. One shipping array decides which file a web test sees when several locations contain the same name. The question is whether the rewrite preserves the winner and every fallback.

**Merged [#52994](https://github.com/spring-projects/spring-boot/pull/52994)** · 2026-12-01 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/494e3a1ae58f14d1956cf131752bf0d1a102c9fa...7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c) · [Routing](#comparison-index)

Parent `494e3a1ae58f14d1956cf131752bf0d1a102c9fa` → landed `7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c`

**Public scenario.** Prepare four temporary classpath roots M, R, S and P. In each, put `card.txt` under `META-INF/resources/`, `resources/`, `static/` and `public/`, respectively, containing just that root’s letter. Supply a parentless `URLClassLoader` with directory URLs in order `[P,S,R,M]`. Construct `new SpringBootMockServletContext("classpath:site", new DefaultResourceLoader(loader))`. For each path call `getResource(path)`, read the selected URL and independently read `getResourceAsStream(path)`. Compare file paths and UTF-8 text with the files the caller wrote. Close streams and loader.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V05.1 · Intent | Look up `/card.txt` with all four roots available and no `site/card.txt`. | Both select M’s `META-INF/resources/card.txt` and read `M` twice. | The documented Boot locations and the parent’s lookup order put META-INF resources first. Each marker identifies a unique file. | Either reader returns P, another fallback, null or a URL outside the M fixture. |
| V05.2 · Variation | Reverse only the class loader URL order to `[M,R,S,P]`. | Both still select M and read `M` through both APIs. | No two roots provide the same full classpath name. Changing root enumeration cannot change which location has priority. | A different selected file or disagreement between URL and stream after reversal. |
| V05.3 · Control | Keep the original four files and add `site/card.txt` with text `B` in P. | Both select that base file and return `B` twice. | The configured servlet base is searched before the default array. | A default masks the explicit file or either read misses it. |
| V05.4 · Challenge | Under the original prefixes, add `r.txt` to R, S and P, `s.txt` to S and P, and `p.txt` only to P. Give each copy its root marker. Request `/r.txt`, `/s.txt`, `/p.txt`, `/absent.txt`, then `/card.txt` on one receiver. | Both APIs on both pins select `[R,S,P,null,M]` in that order. For the missing name, expect both URL and stream to be null. | Removing earlier choices separately exposes a swapped middle pair, a skipped terminal location or a previous result reused after a miss. | Any wrong marker, a result for the absent name or a final lookup that fails to select M. |
| V05.5 · Preservation | Read `new GraphQlProperties().getSchema()` through `getLocations()` and `getFileExtensions()`. Then read `new FreeMarkerProperties().getTemplateLoaderPath()`. | Both pins return `[classpath:graphql/**/]`, `[.graphqls, .gqls]` in that order, then `[classpath:/templates/]`. | The supplied configuration is empty. Compare the public defaults against the independently recorded original arrays, including trailing slashes. | A missing default, changed location or reversed extension preference. |
| V05.6 · Preservation | Read `new Compression().getMimeTypes()`. From `new WebProperties().getResources().getChain().getStrategy()` read `getFixed().getPaths()` then `getContent().getPaths()`. | Both return `[text/html, text/xml, text/plain, text/css, text/javascript, application/javascript, application/json, application/xml]` and two separate singleton results `[/**]`. | The rewrite preserves all literal values and their declared order. Separate strategy reads guard against an uninitialized branch. | A missing or reordered MIME type, an extra value or either strategy losing its default pattern. |

**Alternative to distinguish.** The first matching classpath URL wins, even when its configured location has lower priority.

**Evidence and limits.** The author describes a mechanical rewrite. The existing servlet test exercises each location individually. The collision and repeated reads are predictions. Finding a non-null URL alone would miss a precedence change. The proposed calls cover five of 15 changed main Java files. Plugin and archive handling, Actuator caching, DevTools, Compose and the 30 repository tests remain outside the claims. The classifier leaves `config/checkstyle/checkstyle.xml` unresolved. Determine which build step consumes it before making any claim about style enforcement. Keep that question separate from the JVM observations.

**Technical notes.** Use `core/spring-boot-test` with Spring Web and the Jakarta Servlet API. The [pinned build versions](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/gradle.properties) select Spring Framework 7.0.11. Its [MockServletContext](https://github.com/spring-projects/spring-framework/blob/2670e4282413a8eade2d90aa5c01c6e3b3544b68/spring-test/src/main/java/org/springframework/mock/web/MockServletContext.java) routes both reads through the Boot location override. Construct the loader and context directly without a servlet container. For the last two checks include the matching modules for [GraphQlProperties](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/module/spring-boot-graphql/src/main/java/org/springframework/boot/graphql/autoconfigure/GraphQlProperties.java), [FreeMarkerProperties](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/module/spring-boot-freemarker/src/main/java/org/springframework/boot/freemarker/autoconfigure/FreeMarkerProperties.java), [Compression](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/module/spring-boot-web-server/src/main/java/org/springframework/boot/web/server/Compression.java), [WebProperties](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/web/WebProperties.java). These are independent object constructions. Record their coverage separately if a module is unavailable.

**Earlier work and fixture.** `examples/632-boot-nested-classpath-roots` observes classpath precedence. Adapt its resource markers to four ordinary directories so the servlet context’s own location order is observable.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/494e3a1ae58f14d1956cf131752bf0d1a102c9fa/core/spring-boot-test/src/main/java/org/springframework/boot/test/mock/web/SpringBootMockServletContext.java) · [SpringBootMockServletContext.java](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/core/spring-boot-test/src/main/java/org/springframework/boot/test/mock/web/SpringBootMockServletContext.java) · [SpringBootMockServletContextTests.java](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/core/spring-boot-test/src/test/java/org/springframework/boot/test/mock/web/SpringBootMockServletContextTests.java) · [core/spring-boot-test/build.gradle](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/core/spring-boot-test/build.gradle)

**Primary Git blobs.** `b58b0256e4367c613a1a466b3dee2e7f56930a62` → `71e94ed58bc10e0d3f261f72c1a6b173c77a7371`

<a id="v06" name="v06"></a>

## V06 · spring-projects/spring-boot#52925 — Preserve Tomcat connector settings after the generic type cleanup

Wildcard method references replace raw references for eleven Tomcat setters. Check whether each configured value reaches the right handler property and whether a temporarily capped thread count can recover.

**Merged [#52925](https://github.com/spring-projects/spring-boot/pull/52925)** · 2026-11-27 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/685e40924f3df4340d4e2e868baa8b39e245e090...891261b19b118605bb91bd5d279c21392ed0beb8) · [Routing](#comparison-index)

Parent `685e40924f3df4340d4e2e868baa8b39e245e090` → landed `891261b19b118605bb91bd5d279c21392ed0beb8`

**Public scenario.** Create `ServerProperties` with a request header limit of 4097 bytes and `TomcatServerProperties` with a response header limit of 6145 bytes. Set the Tomcat thread maximum, minimum spare threads and queue capacity to 41, 5 and 73, accept count to 17, processor cache to 29, maximum connections to 127, connection timeout to 1501 ms, maximum keep-alive requests to 31 and maximum swallow size to 8193 bytes. Construct `TomcatWebServerFactoryCustomizer` with a fresh `MockEnvironment`, those two objects in that order and `new WebProperties()`. Call `customize` on a new `TomcatServletWebServerFactory(0)`. Wrap a fresh `Http11NioProtocol` in `new Connector(handler)` and apply each `factory.getConnectorCustomizers()` callback to it in iteration order. Read the eleven values from the handler in the order above, using `getMaxQueueSize()` for queue capacity.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V06.1 · Intent | Read the complete handler tuple after applying all callbacks once. | Both give `[4097,6145,41,5,73,17,29,127,1501,31,8193]` in the stated order. | The independently chosen settings use distinct values. Header and swallow limits are bytes and the connection timeout uses milliseconds. | Any missing or swapped setter, rounding of the timeout, or a protocol type error on either revision. |
| V06.2 · Variation | Change only the configured thread maximum from 41 to 3 while retaining five requested spare threads. | Both show `(maxThreads,minSpareThreads) = (3,3)`. The other nine values stay fixed. | Tomcat reports the lesser of the requested spare count and the current maximum. | The readback is `(3,5)`, the maximum remains 41 or an unrelated setting changes. |
| V06.3 · Control | With the original positive thread settings, seed the handler’s response header limit to 3333 before applying callbacks and set the requested response limit to zero. | Both preserve 3333 for the response, still set the request limit to 4097 and keep the other nine original results. | The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default. | Zero, a default or the request setting replaces 3333, or the request stops being customized. |
| V06.4 · Challenge | On the same handler as the capped variation, call `setMaxThreads(41)` directly and read all settings again without reapplying Boot. | Both return the complete original tuple, including five spare threads. | The underlying endpoint retains the requested minimum even while its getter caps the displayed value. An implementation storing only three would have passed the variation. | The minimum remains three, reverts to an unrelated default or another property changes. |

**Alternative to distinguish.** A method reference reaches the wrong setter, or the temporary spare-thread cap overwrites the requested value.

**Evidence and limits.** The PR changes one class and adds no tests. Existing tests inspect individual settings, including ignored nonpositive header limits. The combined tuple and recovery sequence are predictions. Successful compilation and callback counts cannot establish that the values reached their intended setters. Actual pool startup and network behavior remain unexamined.

**Technical notes.** Use `module/spring-boot-tomcat`, Spring Test and [Tomcat 11.0.27](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/gradle.properties). Set sizes with `DataSize.ofBytes` and the timeout with `Duration.ofMillis`. Keep the connector unstarted with its own executor settings. The [factory](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/module/spring-boot-tomcat/src/main/java/org/springframework/boot/tomcat/TomcatWebServerFactory.java) exposes the callbacks. Tomcat’s [endpoint](https://github.com/apache/tomcat/blob/52f3b364e5882a5dbcfc42cb8313a7c2ae532c64/java/org/apache/tomcat/util/net/AbstractEndpoint.java) explains the spare-thread cap and [HTTP protocol](https://github.com/apache/tomcat/blob/52f3b364e5882a5dbcfc42cb8313a7c2ae532c64/java/org/apache/coyote/http11/AbstractHttp11Protocol.java) exposes both header limits.

**Earlier work and fixture.** `examples/606-boot-tomcat-relative-location` establishes a Boot-managed Tomcat fixture. Retain the pinned Tomcat dependencies and read the connector configuration before any traffic.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/685e40924f3df4340d4e2e868baa8b39e245e090/module/spring-boot-tomcat/src/main/java/org/springframework/boot/tomcat/autoconfigure/TomcatWebServerFactoryCustomizer.java) · [TomcatWebServerFactoryCustomizer.java](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/module/spring-boot-tomcat/src/main/java/org/springframework/boot/tomcat/autoconfigure/TomcatWebServerFactoryCustomizer.java) · [TomcatWebServerFactoryCustomizerTests.java](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/module/spring-boot-tomcat/src/test/java/org/springframework/boot/tomcat/autoconfigure/TomcatWebServerFactoryCustomizerTests.java) · [module/spring-boot-tomcat/build.gradle](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/module/spring-boot-tomcat/build.gradle)

**Primary Git blobs.** `51bf904964b711877a94d60a50d1bfe840679abb` → `33fd95f6e8b461b379ec9488915836b8328e098e`

## Comparison index

The subject ID belongs to its own comparison. Both cases target callers of the shipped Java API through `original-jvm`. V05’s unresolved Checkstyle consumer remains outside its runtime decision. Tests and documentation supply evidence of intent.

| Case | Subject ID | Route | Changed paths | Decision SHA-256 |
|---|---|---|---:|---|
| V05 | `subject-af0190bfc1b8` | `build-proof` | 46 | `7c6ffab86f0f95f2f6018bd6e81ca600316839c3550fa1d0683c9e9907b02a5b` |
| V06 | `subject-af0190bfc1b8` | `build-proof` | 1 | `d7cb69f608824828f22cf7a324902c620717a6e270b76d0d5bb6463c5fe5b87e` |

## Stopping point

Account for both cases and all 10 rows. For each, state what was expected to change, what should stay fixed, the strongest result on each pin, the exact evidence path and anything unexamined. Preserve unexpected differences and unsuccessful controls. For a withheld case record the first unmet prerequisite, owner and a concrete retry condition.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-v05-v06-servlet-tomcat",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "9629b8b4f1f33cc1edbd55d117cde89cf96c8bdda1b472a90ebddb2d5814210e",
    "queueName": "boot-v05-v06-servlet-tomcat",
    "revision": 3
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. The last few runs have gone quite well, so be aspirational with how you approach the work to maximize quality and efficiency.",
      "continueInline": false,
      "first": "Review and implement {brief}. The last few runs have gone quite well, so be aspirational with how you approach the work to maximize quality and efficiency.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational.md",
      "templateSha256": "0ce72912d22628d4866e9272a4be9cf3327bb3869128f3f9554ecd388486e5bf"
    },
    "review": {
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": false,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the slower tests and all replays once.** The commits were tested only with the quick tests. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --slow`. Fix a failure these commits caused, or note it when the fix is uncertain. Then read `python3 lib/tools/replay.py review --from {base}`. It lists replays that differ, answers that were accepted as right with their reasons, and removed tests. Check each reason.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "base",
        "head",
        "commits",
        "domain_run",
        "section"
      ],
      "templateName": "review-agent",
      "templatePath": "llm-dlc/loops/review-agent-template.md",
      "templateSha256": "8278eecc56b40d0df3a4dd80fbebf4adcfec45cb85b12ec6aaaaf6251bf9aa7a"
    }
  },
  "recordKind": "runnable",
  "runtimeRules": {
    "hostAuthority": [
      "capacity",
      "sourceGrants",
      "credentials",
      "liveBudgets",
      "queueHolds"
    ],
    "phases": {
      "domain": {
        "enabled": true,
        "handover": {
          "bindingPoint": "phase-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude",
            "kind": "pull-requests"
          },
          "value": "new"
        }
      },
      "generate": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "generateClient": "codex",
            "generateKind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "review": {
        "enabled": true,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "explicit"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "reviewClient": "agy"
          },
          "value": "new"
        }
      },
      "setup": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude"
          },
          "value": "new"
        }
      }
    }
  },
  "schema": "durable-brief/v1",
  "settings": {
    "artifacts": {
      "enabled": false
    },
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "751825ae59254307688a69ae552f1141fd76a0e2d0f60e2ddace8564552c43cb"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "earlySetup": "no",
      "ending": "bounded",
      "holdAfter": "no",
      "kind": "pull-requests",
      "memory": "12G",
      "placement": {
        "other": "boot-u36-u40-loading-tests-rerun",
        "position": "before"
      },
      "workspace": "stream-3"
    },
    "launchArgs": {},
    "origins": {
      "client": "review override",
      "continue": "built-in",
      "cycles": "built-in",
      "earlySetup": "built-in",
      "effort": "review override",
      "ending": "built-in",
      "first": "built-in",
      "handover": "kind pull-requests",
      "handoverCompactAt": "kind pull-requests",
      "holdAfter": "built-in",
      "kind": "review override",
      "memory": "amended",
      "model": "review override",
      "prompt": "kind pull-requests",
      "proofMode": "built-in",
      "review": "review override",
      "reviewClient": "review override",
      "reviewCompactAt": "built-in",
      "reviewContinue": "built-in",
      "reviewCycles": "review override",
      "reviewEffort": "review override",
      "reviewFirst": "built-in",
      "reviewHandover": "built-in",
      "reviewSession": "review override",
      "session": "review override",
      "setup": "review override",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind pull-requests",
      "setupFirst": "built-in",
      "workspace": "amended"
    },
    "phases": {
      "domain": {
        "client": "claude",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "claude-opus-5-6",
        "prompt": "aspirational",
        "proofMode": "as-briefed",
        "session": "new"
      },
      "generate": {
        "client": "codex",
        "compactAt": "600k",
        "effort": "ultra",
        "enabled": false,
        "generatedBrief": "next",
        "kind": "pull-requests",
        "model": "none",
        "session": "previous"
      },
      "review": {
        "client": "agy",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "high",
        "enabled": true,
        "handover": "compact",
        "model": "gemini-4-neon",
        "raw": {
          "client": "agy",
          "effort": "high",
          "model": "gemini-4-neon"
        },
        "session": "new"
      },
      "setup": {
        "client": "claude",
        "effort": "high",
        "enabled": false,
        "model": "none"
      }
    },
    "requestedEnvelope": {
      "cycles": 0,
      "memory": "12G",
      "reviewCycles": 1
    }
  },
  "wholeBrief": {},
  "withheld": []
}
```
</details>
<!-- durable-brief:definition:end -->

<!-- durable-brief:delivery:start -->
## Durable Brief Record

- **Brief ID:** `boot-v05-v06-servlet-tomcat` · **Revision:** `3` · **Record kind:** `runnable`
- **Definition SHA-256:** `64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891` · **Predecessor:** `9629b8b4f1f33cc1edbd55d117cde89cf96c8bdda1b472a90ebddb2d5814210e`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7`

Domain run boot-v05-v06-servlet-tomcat landed at 0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | claude / claude-opus-5-6 (xhigh) | `8e455ee3-853` | $8.86 | `0230a42a7c5a` |
| review | 1 | original | established | agy / gemini-4-neon (high) | `a2e481a2-02a` | $2.61 | `0230a42a7c5a` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `8e455ee3-8534-4daf-bc02-a211ba141a74` | — |
| review | completed | new | phase-start | `a2e481a2-02a8-4425-b030-d85486b2aa24` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-23T02:45:38Z | — → 1 | created | Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962 | definition, body | One of five independent parts of the Boot V01-V10 brief, to try briefs side by side |
| 2026-12-23T07:29:21Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, settings.execution.workspace, settings.origins.workspace | run beside the other four |
| 2026-12-23T07:39:16Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.memory, settings.origins.memory, settings.requestedEnvelope.memory | five runs side by side share the memory |
| 2026-12-23T09:13:59Z | 3 → 3 | review-notes | boot-v05-v06-servlet-tomcat-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boot-v05-v06-servlet-tomcat-review |
| 2026-12-23T09:24:51Z | 3 → 3 | result-recorded | brief_queue.py | result-recorded | Landed boot-v05-v06-servlet-tomcat at 0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-23T09:13:59Z",
      "causalOrder": [
        "2026-12-23T09:13:59Z",
        "review-notes-boot-v05-v06-servlet-tomcat-review-eba3a6147e2d"
      ],
      "eventId": "review-notes-boot-v05-v06-servlet-tomcat-review-eba3a6147e2d",
      "kind": "review-notes",
      "reviewRun": "boot-v05-v06-servlet-tomcat-review",
      "sha256": "eba3a6147e2d13c5e96acc587c57c006f93577f2fccd6a7728019d74a21794b7",
      "text": "## Review & Fixer Notes\n\n- **Fixes applied:** None. Reviewed commits `b1dedc72c398..bc46457a5396` (`04d98d99caee`, `4893227b5c77`, `bc46457a5396`) against the brief, verified both plans with `project_plan.py check`, confirmed `verification/experiments/boot-v05-v06-servlet-tomcat/source_checks.py` reproduces `source-checks.json` byte for byte, cross-checked all 36 collected observations, receipt digests, timings, peak memory, and staged `review.md` SHA-256 digests against commit `1c368c42a411`, verified `doc_links.py --from b1dedc72c398` (218 guides, 0 unresolved links, 0 prompt errors), ran `python3 lib/tools/test_costs.py run --changed --from b1dedc72c398 --slow` (clean pass, 14 of 14 targets, 270 tests, run `7d35ed4f6b3446b2ab123366dadfe75d`), and checked `python3 lib/tools/replay.py review --from b1dedc72c398` (63 saved cases of 7 components agree).\n- **Notes / follow-ups:**\n  - **V06 tenth value on an unstarted connector** (`llm-dlc/loops/boot-v05-v06-servlet-tomcat-results.md`, `verification/projects/spring-projects/spring-boot/52925/685e40924f3df4340d4e2e868baa8b39e245e090-891261b19b118605bb91bd5d279c21392ed0beb8/public/caller/PublicCaller.java`): Tomcat 11.0.27's `AbstractEndpoint.getMaxKeepAliveRequests()` returns `1` until the socket is bound, so the registered plans accurately predict `1` for V06.1–V06.4 alongside the stored `31` field (via reflection) and confirm `31` from the public getter when bound in V06.6. Worth noting if reusing this brief scenario as a template.\n  - **Upstream Checkstyle regex candidate** (`llm-dlc/loops/boot-v05-v06-servlet-tomcat-results.md`, `verification/experiments/boot-v05-v06-servlet-tomcat/source-checks.json`): Spring Boot `#52994`'s added `RegexpSinglelineJavaCheck` in `config/checkstyle/checkstyle.xml` uses `(\\&amp;lt.+\\&amp;gt)?` and therefore misses generic array creations (`new Class<?>[]`). As noted on the results page, this is a source/regex check only and needs a Checkstyle 10.12.4 run before any upstream report.\n  - **Unreleased scratch allocation** (`llm-dlc/loops/boot-v05-v06-servlet-tomcat-results.md`): scratch allocation `75e28694d8eb3b71f7ae729a793305a9` under `/srv/in-the-loop/proof-data/scratch/boot-v05-v06-servlet-tomcat/` remains unreleased; no evidence depends on it."
    }
  ],
  "appliedEvents": {
    "ev-4c75dc72eeb2ed2d": {
      "at": "2026-12-23T07:29:21Z",
      "kind": "settings-change"
    },
    "ev-a6c5c0506dc68827": {
      "at": "2026-12-23T07:39:16Z",
      "kind": "settings-change"
    },
    "ev-b5a07c3c1be96637": {
      "at": "2026-12-23T02:45:38Z",
      "kind": "created"
    },
    "land-bind-1dafce412f65c2": {
      "at": "2026-12-23T09:24:51Z",
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "1-land",
        "1dafce412f65c2"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-261a59cf318fab": {
      "at": "2026-12-23T09:24:51Z",
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "1-land",
        "261a59cf318fab"
      ],
      "kind": "runtime-binding"
    },
    "land-res-261a59cf318fab": {
      "at": "2026-12-23T09:24:51Z",
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "land-res-261a59cf318fab"
      ],
      "kind": "result-recorded"
    },
    "land-run-1dafce412f65c2": {
      "at": "2026-12-23T09:24:51Z",
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "1-land",
        "1dafce412f65c2"
      ],
      "kind": "run-recorded"
    },
    "land-run-261a59cf318fab": {
      "at": "2026-12-23T09:24:51Z",
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "1-land",
        "261a59cf318fab"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-23f0e340b94130": {
      "at": "2026-12-23T09:07:54Z",
      "causalOrder": [
        "2026-12-23T09:07:54Z",
        "0-launch",
        "23f0e340b94130"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-59acc5cc9a94a1": {
      "at": "2026-12-23T07:40:27Z",
      "causalOrder": [
        "2026-12-23T07:40:27Z",
        "0-launch",
        "59acc5cc9a94a1"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-23f0e340b94130": {
      "at": "2026-12-23T09:07:54Z",
      "causalOrder": [
        "2026-12-23T09:07:54Z",
        "0-launch",
        "23f0e340b94130"
      ],
      "kind": "run-recorded"
    },
    "launch-run-59acc5cc9a94a1": {
      "at": "2026-12-23T07:40:27Z",
      "causalOrder": [
        "2026-12-23T07:40:27Z",
        "0-launch",
        "59acc5cc9a94a1"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boot-v05-v06-servlet-tomcat-review-eba3a6147e2d": {
      "at": "2026-12-23T09:13:59Z",
      "causalOrder": [
        "2026-12-23T09:13:59Z",
        "review-notes-boot-v05-v06-servlet-tomcat-review-eba3a6147e2d"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-v05-v06-servlet-tomcat",
  "changelog": [
    {
      "actor": "Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T02:45:38Z",
      "changes": [],
      "eventId": "ev-b5a07c3c1be96637",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "f934f1b5683a54658c40330b4258f271479f6d1d06826b8a89e806d873193d90",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "One of five independent parts of the Boot V01-V10 brief, to try briefs side by side"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "identity.lineage.kind",
        "settings.execution.workspace",
        "settings.origins.workspace"
      ],
      "at": "2026-12-23T07:29:21Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
        {
          "after": "stream-3",
          "before": "foundation-domain-streams",
          "field": "settings.execution.workspace"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.workspace"
        }
      ],
      "eventId": "ev-4c75dc72eeb2ed2d",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "9629b8b4f1f33cc1edbd55d117cde89cf96c8bdda1b472a90ebddb2d5814210e",
      "newRevision": 2,
      "priorDefinitionSha256": "f934f1b5683a54658c40330b4258f271479f6d1d06826b8a89e806d873193d90",
      "priorRevision": 1,
      "reason": "run beside the other four"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.memory",
        "settings.origins.memory",
        "settings.requestedEnvelope.memory"
      ],
      "at": "2026-12-23T07:39:16Z",
      "changes": [
        {
          "after": "12G",
          "before": "20G",
          "field": "settings.execution.memory"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.memory"
        },
        {
          "after": "12G",
          "before": "20G",
          "field": "settings.requestedEnvelope.memory"
        }
      ],
      "eventId": "ev-a6c5c0506dc68827",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "newRevision": 3,
      "priorDefinitionSha256": "9629b8b4f1f33cc1edbd55d117cde89cf96c8bdda1b472a90ebddb2d5814210e",
      "priorRevision": 2,
      "reason": "five runs side by side share the memory"
    },
    {
      "actor": "boot-v05-v06-servlet-tomcat-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-23T09:13:59Z",
      "causalOrder": [
        "2026-12-23T09:13:59Z",
        "review-notes-boot-v05-v06-servlet-tomcat-review-eba3a6147e2d"
      ],
      "changes": [],
      "eventId": "review-notes-boot-v05-v06-servlet-tomcat-review-eba3a6147e2d",
      "eventRef": "boot-v05-v06-servlet-tomcat-review",
      "kind": "review-notes",
      "newDefinitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "newRevision": 3,
      "priorDefinitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "priorRevision": 3,
      "reason": "Recorded pre-landing review & fixer notes from boot-v05-v06-servlet-tomcat-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-23T09:24:51Z",
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "land-res-261a59cf318fab"
      ],
      "changes": [],
      "eventId": "land-res-261a59cf318fab",
      "eventRef": "land-res-261a59cf318fab",
      "kind": "result-recorded",
      "newDefinitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "newRevision": 3,
      "priorDefinitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "priorRevision": 3,
      "reason": "Landed boot-v05-v06-servlet-tomcat at 0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7"
    }
  ],
  "definitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-23T09:24:51Z",
        "land-res-261a59cf318fab"
      ],
      "consumedRevision": [
        "2026-12-23T09:24:51Z",
        "land-res-261a59cf318fab"
      ],
      "publicationState": [
        "2026-12-23T09:24:51Z",
        "land-res-261a59cf318fab"
      ],
      "resultRevision": [
        "2026-12-23T09:24:51Z",
        "land-res-261a59cf318fab"
      ],
      "status": [
        "2026-12-23T09:24:51Z",
        "land-res-261a59cf318fab"
      ],
      "summary": [
        "2026-12-23T09:24:51Z",
        "land-res-261a59cf318fab"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
    "consumedRevision": 3,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boot-v05-v06-servlet-tomcat landed at 0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7."
  },
  "runs": [
    {
      "at": "2026-12-23T09:24:51Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "1-land",
        "261a59cf318fab"
      ],
      "client": "claude",
      "definitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "effort": "xhigh",
      "endedAt": "2026-12-23T08:47:48Z",
      "eventId": "land-run-261a59cf318fab",
      "landedRevision": "0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "runId": "boot-v05-v06-servlet-tomcat",
      "session": "8e455ee3-8534-4daf-bc02-a211ba141a74",
      "startedAt": "2026-12-23T07:40:27Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v05-v06-servlet-tomcat/turns.jsonl",
        "unknownTurns": 0,
        "usd": 8.8634
      },
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-23T09:24:51Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "yvtukrkrtwvuowwlnytppxylvuvuszss",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "1-land",
        "1dafce412f65c2"
      ],
      "client": "agy",
      "definitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "effort": "high",
      "endedAt": "2026-12-23T09:19:32Z",
      "eventId": "land-run-1dafce412f65c2",
      "landedRevision": "0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "boot-v05-v06-servlet-tomcat-review",
      "session": "a2e481a2-02a8-4425-b030-d85486b2aa24",
      "startedAt": "2026-12-23T09:07:54Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v05-v06-servlet-tomcat-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 2.6141
      },
      "workspace": "stream-3"
    }
  ],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "bindingPoint": "admission",
      "phase": "setup",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-23T09:24:51Z",
      "attempt": 1,
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "1-land",
        "261a59cf318fab"
      ],
      "client": "claude",
      "definitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "effort": "xhigh",
      "eventId": "land-bind-261a59cf318fab",
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "12G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "12G"
        }
      },
      "landedRevision": "0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "8e455ee3-8534-4daf-bc02-a211ba141a74"
      },
      "revision": 3,
      "run": "boot-v05-v06-servlet-tomcat",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-23T09:24:51Z",
      "attempt": 1,
      "baseRevision": "yvtukrkrtwvuowwlnytppxylvuvuszss",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:24:51Z",
        "1-land",
        "1dafce412f65c2"
      ],
      "client": "agy",
      "definitionSha256": "64bea36d3c54d230c7f11289924488db754690ca67429a8cb764f6e8b05e0891",
      "effort": "high",
      "eventId": "land-bind-1dafce412f65c2",
      "hostAdmission": {
        "admitted": {
          "cycles": 1,
          "memory": "12G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "1",
          "memory": "12G"
        }
      },
      "landedRevision": "0230a42a7c5a06f2cc1e858b4c80fd39c52f27f7",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "agy",
        "session": "a2e481a2-02a8-4425-b030-d85486b2aa24"
      },
      "revision": 3,
      "run": "boot-v05-v06-servlet-tomcat-review",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "stream-3"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
