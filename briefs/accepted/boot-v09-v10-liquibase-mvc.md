---
format: durable-brief/v1
briefId: boot-v09-v10-liquibase-mvc
revision: 3
definitionSha256: 492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5
predecessor: 48c59563db8dfa6b923438f91e05ccd0f2c38d4128fc84ca97e0448e4b9dd1aa
recordKind: runnable
---

# Spring Boot V09–V10 · Liquibase label migration and MVC resource customizers

**2 merged pull requests · 10 claims · spring-projects/spring-boot**

## Objective

What can a caller establish about a corrected metadata type and about the order of MVC resource customizers in Spring Boot? An unchanged value can be the intended result. Check the public result, the state left behind and the closest plausible way a faulty implementation could pass a weaker assertion.

Each before-and-after result below is a prediction unless explicitly identified as an authoring check. Record each side separately.

| Case | Merged UTC | Target | PR | Behavior to check |
|---|---|---|---|---|
| [**V09**](#v09) | 2026-11-26 | `4.0.x` | [#52810](https://github.com/spring-projects/spring-boot/pull/52810) | Carry a deprecated Liquibase label list into its replacement key |
| [**V10**](#v10) | 2026-11-21 | `main` | [#52871](https://github.com/spring-projects/spring-boot/pull/52871) | Apply MVC resource customizers in order on both mappings |

## Setup is finished

Both cases are ready, so this brief has no setup phase. They were prepared on 22 December 2026 in one setup that also covers eight other cases. Nothing needs to be fetched or built again. The setup page is `llm-dlc/loops/boot-v01-v10-organic-setup.md`, and the records are in `verification/setups/boot-v01-v10-organic/`.

Register this brief’s two cases. `--part` leaves the setup’s other cases alone:

```sh
python3 llm-dlc/tools/brief_queue.py project-register verification/setups/boot-v01-v10-organic/request.json --part --json
```

If this is refused, report the check it names. Do not change the index or the check to get past it. Then follow “Register and measure” in [the proof guide](../../llm-dlc/project-proof.md).

| Case | Level | Receipt in `verification/readiness/receipts/` | Upstream tests that fail on the parent |
|---|---|---|---|
| V09 | `tests-run` | `7c93186c04ac028ee8e029774c69b32dc808df87bf4a46618e52576d2bb075ac.json` | none of 16 |
| V10 | `tests-run` | `70852c13b0624912d6f13e2ba9eee70aac04b4e2fe21b863b9f28a52198ff48f.json` | 2 of 93: `shouldCustomizeResources`, `shouldCustomizeResourcesWhenResourceChainIsEnabled` |

Write each class path with `python3 jobs/classpath.py write RECEIPT` and these options:

| Case | Options |
|---|---|
| V09 | `--module module/spring-boot-liquibase --module core/spring-boot-properties-migrator --without :module:spring-boot-actuator-autoconfigure --why TEXT` |
| V10 | `--module module/spring-boot-webmvc --scope testRuntimeClasspath` |

Know these before you start:

- **No upstream test shows V09’s change.** The migrator’s 16 tests pass on the parent too. They show that the reader works at both pins. The case needs observations of its own.
- **V09’s class path.** Keep the other six modules’ JARs off it and read each packaged JAR on its own. Liquibase’s scope brings in one other JAR whose metadata changed. The class path options leave it out and need a stated reason.
- **V10’s class path** has no `webjars-locator-lite`, as the case wants.

## Work on its own

This brief stands alone. Other briefs may be working on other cases of the same setup at the same time. Do not wait for them, read their unfinished work or rely on their results.

- Leave `verification/setups/boot-v01-v10-organic/` unchanged. If a case needs a further task, ask for it in a setup request of your own named after this brief. Keep the same case label and pins, and name that request in the plan’s `sourceSetup`.
- Use this brief’s name for what you create: the batch and experiment `boot-v09-v10-liquibase-mvc-observations`, and the results page `llm-dlc/loops/boot-v09-v10-liquibase-mvc-results.md`.
- Fix a shared tool only where these two cases need it, and keep the fix small. Another brief may land a change to the same file first. Note other ideas on the results page.

## Evidence

Use the exact parent and merge commits in each section. Both merges have the submitted head as second parent. Keep the submitted head and the recorded target tip as provenance.

Record the compiler and observation JVM, module outputs, ordered class paths, resource origins and artifact digests on both sides. Use a separately compiled caller against each deployment. A changed dependency, overlay or fallback needs a stated evidence limit. A blocked prerequisite in one case should leave the other available.

V09 consumes generated resources from the packaged modules. V10 needs a small context runner. The two cases share no fixture. Keep compilation and artifact discovery separate from runtime assertions.

Register each prediction, domain, falsifier and independent control before measuring. Retain exact callback and value order, exception type and cause, and post-failure state. Distinguish bounded proofs, finite JVM observations, source checks and open questions. A successful test, mock interaction or build supports only the property it observed. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

The [companion package](../../llm-dlc/loops/spring-boot-organic.zip) is optional background. Its `records/boot-v01-v10-organic/` folder has the claim register and the earlier-work lookup for ten cases, and `metadata-types.json` for V09. Use only the entries of this brief’s two cases. Where they differ, this brief is right.

<a id="v09" name="v09"></a>

## V09 · spring-projects/spring-boot#52810 — Carry a deprecated Liquibase label list into its replacement key

An application using `spring.liquibase.labels` should retain its ordered labels when the properties migrator translates the key to `spring.liquibase.label-filter`. The change supplies the old key’s missing type in packaged metadata.

**Merged [#52810](https://github.com/spring-projects/spring-boot/pull/52810)** · 2026-11-26 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/fbf092964d437bb92ffa7b75c3c6c0f405c8b666...94454de261456c8f81d8f2b14904c3627250f813) · [Routing](#comparison-index)

Parent `fbf092964d437bb92ffa7b75c3c6c0f405c8b666` → landed `94454de261456c8f81d8f2b14904c3627250f813`

**Public scenario.** Open the built `spring-boot-liquibase` JAR. Parse `META-INF/spring-configuration-metadata.json` and locate both keys, the old key’s replacement and their type strings. Run a fresh `SpringApplication` with a plain empty `@Configuration` source, `WebApplicationType.NONE`, no auto-configuration and the properties migrator on the classpath. Supply only the specified application properties via `setDefaultProperties` unless a row specifies command-line input. In the returned context call `getEnvironment().getProperty` for the replacement and `Binder.get(env).bind("spring.liquibase.label-filter", Bindable.listOf(String.class))`. Record presence before reading the list. Close the context. Exclude ambient Liquibase settings and duplicate metadata providers. For the final artifact check derive the 30 names by comparing the two supplemental `properties` arrays by name. The package also includes the checked list in `metadata-types.json`.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V09.1 · Intent | Set only `spring.liquibase.labels=a,b`. | Old type absent → `java.util.List<java.lang.String>`, equal to the replacement type. The new key goes from null and unbound → `a,b` and `[a, b]`. | The replacement is a [list of strings](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-liquibase/src/main/java/org/springframework/boot/liquibase/autoconfigure/LiquibaseProperties.java). A rename should preserve both original values and positions. | The metadata disagrees, no copy reaches the environment or the binder drops or reorders an element. |
| V09.2 · Variation | Reverse only the legacy input to `b,a`. | Null and unbound → `b,a` and `[b, a]`. | The new spelling cannot justify sorting the supplied list. | The merge gives `[a, b]` again or binds a single comma-containing item. |
| V09.3 · Control | Set only the current key `spring.liquibase.label-filter=a,b`. | Both return `a,b` and bind `[a, b]`. | The direct spelling needs no migration and gives an independent reference for the intended output. | Either revision loses the direct value or changes its order. |
| V09.4 · Challenge | Keep the original legacy defaults. Add `--spring.liquibase.label-filter=live` as a command-line argument to `run`. Then inspect the replacement in the environment and separately in `migrate-defaultProperties`. | Both resolve `live` and bind `[live]`. The migration source is absent → present with `a,b` below the command-line source and immediately before `defaultProperties`. | The command line outranks defaults. The [reporter](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/java/org/springframework/boot/context/properties/migrator/PropertiesMigrationReporter.java) inserts a migrated value next to its original source. Reading the lower value distinguishes successful migration from a skipped copy. | The migrated default masks the command line, the merge skips the lower copy, or it changes source order. |
| V09.5 · Remaining defect | Put both spellings in the same default map, legacy `a,b` and explicit replacement `live`. Read the resolved list and the original map entry separately. | Predicted `[live]` → `[a, b]` even though the original source still stores `live` for the current key. | The migrator adds a higher-priority source for compatible old values without checking for a competing explicit replacement in that source. This may override an intentional setting. | The merge keeps `live` effective, or the parent already overrides it. |
| V09.6 · Artifact | Open each module’s generated `META-INF/spring-configuration-metadata.json` individually. For the 30 names whose supplemental metadata gained a type, record the owning JAR, name, type and replacement. In particular inspect `spring.reactor.stacktrace-mode.enabled`. | The parent supplemental entries omit type. On the merge expect all 30 packaged type strings to equal those specified by the landed entries, including `java.lang.Boolean` for Reactor. Record any types already inferred in the parent JAR separately. | An independent JSON comparison of the pinned sources found 30 added type fields and no other parsed changes. The counts are ActiveMQ 1, Actuator 3, Artemis 1, Cassandra 10, Groovy 12, Liquibase 1, Reactor 1 and web server 1. | Any expected key missing from its merged artifact, a conflicting duplicate, a changed replacement or a type that differs from the supplied value. |

**Alternative to distinguish.** The new key resolves from a higher source even though migration never produced a value in the lower one.

**Evidence and limits.** The PR reports the incompatible-type error on 4.0.9 and a successful copy in a reporter probe. No test was added. Exact pinned outcomes and the conflict case are predictions. Same-source precedence is a compatibility question with no explicit promise in the report. Reading only the source JSON would miss packaging or discovery failures. Only Liquibase receives the full migration history. The PR also says Reactor was left unchanged, although the [landed Reactor entry](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-reactor/src/main/resources/META-INF/additional-spring-configuration-metadata.json) gains a Boolean type. The extra artifact check below tests this discrepancy separately.

**Technical notes.** Build `module/spring-boot-liquibase` with its normal metadata processing and include the same revision’s `core/spring-boot-properties-migrator` and runtime dependencies. Verify [listener registration](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/resources/META-INF/spring.factories) and the [metadata lookup](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/java/org/springframework/boot/context/properties/migrator/PropertiesMigrationListener.java). The [compatibility check](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/java/org/springframework/boot/context/properties/migrator/PropertyMigration.java) needs both types. No Liquibase execution, database, web server or direct call to the package-private reporter is required. For the artifact check, build the modules containing the eight changed metadata files. Inspect each JAR separately before any combined classpath lookup. Keep these extra JARs off the Liquibase-only classpath.

**Earlier work and fixture.** `examples/596-boot-migrator-startup-threshold` supplies a migrator startup pattern. Use `verification/projects/spring-projects/spring-boot/52368/215ec656c80b8d24852b9b9489226d2bc205b0f3-b4e4837b73228444f6437f50349ea873c1d80b92/review.md` for per-JAR metadata ownership. Add the ordered list and explicit override checks here.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/fbf092964d437bb92ffa7b75c3c6c0f405c8b666/module/spring-boot-liquibase/src/main/resources/META-INF/additional-spring-configuration-metadata.json) · [additional-spring-configuration-metadata.json](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-liquibase/src/main/resources/META-INF/additional-spring-configuration-metadata.json) · [module/spring-boot-liquibase/build.gradle](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-liquibase/build.gradle)

**Primary Git blobs.** `bc0ba126fbb194d2cd7017723ee37085688a5634` → `584de142f2f96e62dcb212e1331013f3034a194f`

<a id="v10" name="v10"></a>

## V10 · spring-projects/spring-boot#52871 — Apply MVC resource customizers in order on both mappings

An application should be able to register multiple resource customizers or combine one with Boot’s resource chain. The order should determine the settings that reach the finished handlers.

**Merged [#52871](https://github.com/spring-projects/spring-boot/pull/52871)** · 2026-11-21 · `main` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/8fd61afa69e2559a86390f01aff2c17c45f21f52...a0d427d4b53e22dacc61b99efcdedc5243b19366) · [Routing](#comparison-index)

Parent `8fd61afa69e2559a86390f01aff2c17c45f21f52` → landed `a0d427d4b53e22dacc61b99efcdedc5243b19366`

**Public scenario.** Start a fresh `WebApplicationContextRunner` with `AutoConfigurations.of(WebMvcAutoConfiguration.class, DispatcherServletAutoConfiguration.class, HttpMessageConvertersAutoConfiguration.class, PropertyPlaceholderAutoConfiguration.class)` and `spring.web.resources.chain.enabled=false`. Register two named `ResourceHandlerRegistrationCustomizer` beans implementing `Ordered`, neither primary. Register B first with order 20 and A second with order 10. Each records its label and the registration identity, then calls `setUseLastModified` with `false` for B or `true` for A. On failure capture the cause chain. Otherwise fetch `resourceHandlerMapping` as `SimpleUrlHandlerMapping`, look up `/webjars/**` then `/**` in `getHandlerMap()`, and read each `ResourceHttpRequestHandler.isUseLastModified()` and `getResourceResolvers()`. Let 1 and 2 denote the first and second distinct registrations seen.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V10.1 · Intent | Use both customizers with A ordered before B. | Startup fails with `NoUniqueBeanDefinitionException` in the cause chain and no calls → startup succeeds with `[A1, B1, A2, B2]` and flags `[false, false]`. | Boot registers WebJars before static resources. Lower order values run first. B’s final setting should be visible on each handler. | Only one customizer runs, B runs first, the two callbacks in one pair receive different registrations, or either final flag is true. |
| V10.2 · Variation | Reverse only the priority by changing B’s order from 20 to 5. Keep bean registration order fixed. | The same startup failure and empty trace → `[B1, A1, B2, A2]` and `[true, true]`. | The order reversal puts A last. A trace based solely on bean declaration order would be unchanged across the two inputs. | The landed trace fails to reverse for both registrations or either handler retains B’s setting. |
| V10.3 · Control | Keep only B with the chain disabled. | Both start with `[B1, B2]`, flags `[false, false]` and only `PathResourceResolver` on each mapping. | One user bean is unambiguous and plain mappings need only the path resolver. | A callback is skipped or repeated, or a cache resolver appears without an enabled chain. |
| V10.4 · Challenge | Enable `spring.web.resources.chain.enabled=true` in the B-only control. Inspect the ordered resolver classes on both handlers. | Parent startup fails with the same ambiguity and no B calls → merge produces `[B1, B2]`, flags `[false, false]` and `[CachingResourceResolver, PathResourceResolver]` per mapping. | Boot’s chain contributes caching while B controls the timestamp flag. Dropping either customizer could still let startup succeed. | A merged handler loses B’s flag, skips caching or resolves paths before consulting the cache. |

**Alternative to distinguish.** Each bean runs twice, but both callbacks attach to one registration or run in reverse order.

**Evidence and limits.** The author reports ambiguity on the parent. The landed tests count two invocations per user customizer and check resolver membership on the default static mapping when the chain is on. Counts alone would miss reversed order or two visits to the same registration. The priority reversal and final settings test those alternatives.

**Technical notes.** Use `spring-boot-webmvc`, Boot Test, Spring MVC, the servlet API and the pinned test’s mock servlet factory configuration. Keep `webjars-locator-lite` absent, both default patterns enabled, chain caching at its default and version strategies off. No socket is needed. See the public [customizer](https://github.com/spring-projects/spring-boot/blob/a0d427d4b53e22dacc61b99efcdedc5243b19366/module/spring-boot-webmvc/src/main/java/org/springframework/boot/webmvc/autoconfigure/ResourceHandlerRegistrationCustomizer.java), the [handler construction](https://github.com/spring-projects/spring-framework/blob/f2e4863de60e6a20e827a0aa3c524ffb3ae96ad4/spring-webmvc/src/main/java/org/springframework/web/servlet/config/annotation/ResourceHandlerRegistration.java) and the [resolver order](https://github.com/spring-projects/spring-framework/blob/f2e4863de60e6a20e827a0aa3c524ffb3ae96ad4/spring-webmvc/src/main/java/org/springframework/web/servlet/config/annotation/ResourceChainRegistration.java).

**Earlier work and fixture.** `examples/598-boot-fallback-bean-order` shows the difference between candidate beans and the object the context selects. Extend the observation to the sequence of callbacks and to both finished mappings.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/8fd61afa69e2559a86390f01aff2c17c45f21f52/module/spring-boot-webmvc/src/main/java/org/springframework/boot/webmvc/autoconfigure/WebMvcAutoConfiguration.java) · [WebMvcAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/a0d427d4b53e22dacc61b99efcdedc5243b19366/module/spring-boot-webmvc/src/main/java/org/springframework/boot/webmvc/autoconfigure/WebMvcAutoConfiguration.java) · [WebMvcAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/a0d427d4b53e22dacc61b99efcdedc5243b19366/module/spring-boot-webmvc/src/test/java/org/springframework/boot/webmvc/autoconfigure/WebMvcAutoConfigurationTests.java) · [module/spring-boot-webmvc/build.gradle](https://github.com/spring-projects/spring-boot/blob/a0d427d4b53e22dacc61b99efcdedc5243b19366/module/spring-boot-webmvc/build.gradle)

**Primary Git blobs.** `9904076e2d175fc6c2b9b186d0007446b0a6e686` → `53a92eae5822b2e993dfd5d83f869cba1d3adf89`

## Comparison index

The subject ID belongs to its own comparison. V10 targets callers of the shipped Java API through `original-jvm`. V09 uses `artifact-check` for consumers of the packaged resources and requires the original JARs and their reader. Tests and documentation supply evidence of intent.

| Case | Subject ID | Route | Changed paths | Decision SHA-256 |
|---|---|---|---:|---|
| V09 | `subject-0dc5bf881f19` | `focused` | 8 | `97af1c607426f1a0b62a02d37f74dc65f8e7f638194b041a98613ffac3f858e4` |
| V10 | `subject-af0190bfc1b8` | `build-proof` | 2 | `da4eee6cc27d3f4c61f77ba49c42b92d6176208a80f778b53ef57fb8ceb2e48e` |

## Stopping point

Account for both cases and all 10 rows. For each, state what was expected to change, what should stay fixed, the strongest result on each pin, the exact evidence path and anything unexamined. Preserve unexpected differences and unsuccessful controls. Report V09’s same-source precedence question as a prediction until the pinned comparison and intended precedence have been checked. For a withheld case record the first unmet prerequisite, owner and a concrete retry condition.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-v09-v10-liquibase-mvc",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "48c59563db8dfa6b923438f91e05ccd0f2c38d4128fc84ca97e0448e4b9dd1aa",
    "queueName": "boot-v09-v10-liquibase-mvc",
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
      "workspace": "stream-5"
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

- **Brief ID:** `boot-v09-v10-liquibase-mvc` · **Revision:** `3` · **Record kind:** `runnable`
- **Definition SHA-256:** `492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5` · **Predecessor:** `48c59563db8dfa6b923438f91e05ccd0f2c38d4128fc84ca97e0448e4b9dd1aa`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `02a19f630699c9190153401d426d23ee452504e2`

Domain run boot-v09-v10-liquibase-mvc landed at 02a19f630699c9190153401d426d23ee452504e2.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | claude / claude-opus-5-6 (xhigh) | `687ba446-410` | $14.01 | `02a19f630699` |
| review | 1 | original | established | agy / gemini-4-neon (high) | `5b46835f-4a4` | $2.48 | `02a19f630699` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `687ba446-4104-4482-a49f-c54f24079417` | — |
| review | completed | new | phase-start | `5b46835f-4a4f-4a56-8160-d918a4854cb3` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-23T02:46:10Z | — → 1 | created | Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962 | definition, body | One of five independent parts of the Boot V01-V10 brief, to try briefs side by side |
| 2026-12-23T07:29:46Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, settings.execution.workspace, settings.origins.workspace | run beside the other four |
| 2026-12-23T07:39:48Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.memory, settings.origins.memory, settings.requestedEnvelope.memory | five runs side by side share the memory |
| 2026-12-23T09:16:22Z | 3 → 3 | review-notes | boot-v09-v10-liquibase-mvc-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boot-v09-v10-liquibase-mvc-review |
| 2026-12-23T09:27:10Z | 3 → 3 | result-recorded | brief_queue.py | result-recorded | Landed boot-v09-v10-liquibase-mvc at 02a19f630699c9190153401d426d23ee452504e2 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-23T09:16:22Z",
      "causalOrder": [
        "2026-12-23T09:16:22Z",
        "review-notes-boot-v09-v10-liquibase-mvc-review-62b1528909c0"
      ],
      "eventId": "review-notes-boot-v09-v10-liquibase-mvc-review-62b1528909c0",
      "kind": "review-notes",
      "reviewRun": "boot-v09-v10-liquibase-mvc-review",
      "sha256": "62b1528909c0e4ec42fd35d2bae5f28feeeb5596bfea0c8aaeb634c6b836ebcb",
      "text": "## Review & Fixer Notes\n\n- **Fixes applied:** None. All brief requirements, pre-registered predictions (22 rows, 44 original-JVM observations), controls, routing/readiness pins, staged reviews, finding previews, and checks verified cleanly with no defects requiring code or record edits.\n  - Verified with `python3 lib/tools/test_costs.py run --changed --from b1dedc72c398 --slow` (clean pass: 14/14 suites, 270 tests, 0 skipped, run `ad8c80684069460c9bf163896c51e691`), `python3 lib/tools/replay.py review --from b1dedc72c398` (63 saved cases of 7 components agree; 0 diffs, 0 newly accepted answers, 0 removed tests), `python3 lib/tools/test_costs.py lint`, `python3 llm-dlc/tools/project_plan.py check` and `python3 llm-dlc/tools/brief_queue.py project-publish --stage` for both V09 (`#52810`) and V10 (`#52871`), `python3 llm-dlc/tools/doc_links.py --from b1dedc72c398` (0 unresolved links), `python3 llm-dlc/tools/retired.py check` (0 problems), `python3 llm-dlc/tools/change_log.py origin` on `itl/changes/2026/12/boot-mvc-primary-resource-chain-0cb0fa0d1e4d7a2a.md`, `python3 llm-dlc/tools/sync.py scan` (0 errors/warnings), cross-check of all 30 keys against `metadata-types.json` in `llm-dlc/loops/spring-boot-organic.zip`, and `jj diff` confirming `verification/setups/boot-v01-v10-organic/` is untouched.\n- **Notes / follow-ups:**\n  - **V09.8 shared Actuator replacement (`verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/public/caller/PublicCaller.java`):** In `everyKey()`, both `management.trace.http.include` and `management.trace.include` share the replacement `management.httpexchanges.recording.include` and receive the same marker value `v02`. V09.8 therefore demonstrates runtime migration of 29 replacements (and at least one of those two Actuator keys) rather than testing the two Actuator `include` keys separately; V09.6 and V09.7 establish that both packaged entries carry the matching `java.util.Set<org.springframework.boot.actuate.web.exchanges.Include>` type.\n  - **V09 plan revision 1 wording (`llm-dlc/loops/boot-v09-v10-liquibase-mvc-results.md`, `verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/plan-revisions/1.json`):** The narrative states that V09.6 and V09.7 named the dependency JSON parser without a class of the project beside it. In `plan-revisions/frozen.json`, V09.6 already included `ConfigurationMetadataRepositoryJsonBuilder` alongside `JsonMapper`; what `project_review.verify_supporting_providers` (`llm-dlc/tools/project_review.py`) required was `route.provider` (`PropertiesMigrationListener`) on any call naming a dependency provider. Revision 1 properly resolved this by naming `ConfigurationMetadataRepositoryJsonBuilder` alone in both rows and re-measuring V09.\n  - **V09.10 YAML processor phrasing (`verification/projects/spring-projects/spring-boot/52810/fbf092964d437bb92ffa7b75c3c6c0f405c8b666-94454de261456c8f81d8f2b14904c3627250f813/plan.json` vs. `llm-dlc/loops/boot-v09-v10-liquibase-mvc-results.md`):** The frozen `plan.json` limitation (rendered into staged `review.md`) says YAML-to-indexed-key expansion was read in Spring's YAML processor and not run, whereas the later results page and `preview-V09/request.json` note that Spring Framework's YAML processor was run standalone outside Boot to confirm the indexed names. Both agree V09.10 itself passes the indexed keys directly in `defaultProperties`."
    }
  ],
  "appliedEvents": {
    "ev-3851c86746df7311": {
      "at": "2026-12-23T07:29:46Z",
      "kind": "settings-change"
    },
    "ev-9f5bac99034af99c": {
      "at": "2026-12-23T02:46:10Z",
      "kind": "created"
    },
    "ev-e44ca324a391015f": {
      "at": "2026-12-23T07:39:48Z",
      "kind": "settings-change"
    },
    "land-bind-81d302b8cdb465": {
      "at": "2026-12-23T09:27:10Z",
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "1-land",
        "81d302b8cdb465"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-e0bbe1b68ee517": {
      "at": "2026-12-23T09:27:10Z",
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "1-land",
        "e0bbe1b68ee517"
      ],
      "kind": "runtime-binding"
    },
    "land-res-e0bbe1b68ee517": {
      "at": "2026-12-23T09:27:10Z",
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "land-res-e0bbe1b68ee517"
      ],
      "kind": "result-recorded"
    },
    "land-run-81d302b8cdb465": {
      "at": "2026-12-23T09:27:10Z",
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "1-land",
        "81d302b8cdb465"
      ],
      "kind": "run-recorded"
    },
    "land-run-e0bbe1b68ee517": {
      "at": "2026-12-23T09:27:10Z",
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "1-land",
        "e0bbe1b68ee517"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-bbff4e51d179e8": {
      "at": "2026-12-23T07:41:08Z",
      "causalOrder": [
        "2026-12-23T07:41:08Z",
        "0-launch",
        "bbff4e51d179e8"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-e143cabd6ca41c": {
      "at": "2026-12-23T09:09:29Z",
      "causalOrder": [
        "2026-12-23T09:09:29Z",
        "0-launch",
        "e143cabd6ca41c"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-bbff4e51d179e8": {
      "at": "2026-12-23T07:41:08Z",
      "causalOrder": [
        "2026-12-23T07:41:08Z",
        "0-launch",
        "bbff4e51d179e8"
      ],
      "kind": "run-recorded"
    },
    "launch-run-e143cabd6ca41c": {
      "at": "2026-12-23T09:09:29Z",
      "causalOrder": [
        "2026-12-23T09:09:29Z",
        "0-launch",
        "e143cabd6ca41c"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boot-v09-v10-liquibase-mvc-review-62b1528909c0": {
      "at": "2026-12-23T09:16:22Z",
      "causalOrder": [
        "2026-12-23T09:16:22Z",
        "review-notes-boot-v09-v10-liquibase-mvc-review-62b1528909c0"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-v09-v10-liquibase-mvc",
  "changelog": [
    {
      "actor": "Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T02:46:10Z",
      "changes": [],
      "eventId": "ev-9f5bac99034af99c",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "a21243c61c34f34e34e4d6cb483bbe471ef989fe71c08e38cd23a5e63517bc51",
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
      "at": "2026-12-23T07:29:46Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
        {
          "after": "stream-5",
          "before": "foundation-domain-streams",
          "field": "settings.execution.workspace"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.workspace"
        }
      ],
      "eventId": "ev-3851c86746df7311",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "48c59563db8dfa6b923438f91e05ccd0f2c38d4128fc84ca97e0448e4b9dd1aa",
      "newRevision": 2,
      "priorDefinitionSha256": "a21243c61c34f34e34e4d6cb483bbe471ef989fe71c08e38cd23a5e63517bc51",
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
      "at": "2026-12-23T07:39:48Z",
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
      "eventId": "ev-e44ca324a391015f",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "newRevision": 3,
      "priorDefinitionSha256": "48c59563db8dfa6b923438f91e05ccd0f2c38d4128fc84ca97e0448e4b9dd1aa",
      "priorRevision": 2,
      "reason": "five runs side by side share the memory"
    },
    {
      "actor": "boot-v09-v10-liquibase-mvc-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-23T09:16:22Z",
      "causalOrder": [
        "2026-12-23T09:16:22Z",
        "review-notes-boot-v09-v10-liquibase-mvc-review-62b1528909c0"
      ],
      "changes": [],
      "eventId": "review-notes-boot-v09-v10-liquibase-mvc-review-62b1528909c0",
      "eventRef": "boot-v09-v10-liquibase-mvc-review",
      "kind": "review-notes",
      "newDefinitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "newRevision": 3,
      "priorDefinitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "priorRevision": 3,
      "reason": "Recorded pre-landing review & fixer notes from boot-v09-v10-liquibase-mvc-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-23T09:27:10Z",
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "land-res-e0bbe1b68ee517"
      ],
      "changes": [],
      "eventId": "land-res-e0bbe1b68ee517",
      "eventRef": "land-res-e0bbe1b68ee517",
      "kind": "result-recorded",
      "newDefinitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "newRevision": 3,
      "priorDefinitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "priorRevision": 3,
      "reason": "Landed boot-v09-v10-liquibase-mvc at 02a19f630699c9190153401d426d23ee452504e2"
    }
  ],
  "definitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-23T09:27:10Z",
        "land-res-e0bbe1b68ee517"
      ],
      "consumedRevision": [
        "2026-12-23T09:27:10Z",
        "land-res-e0bbe1b68ee517"
      ],
      "publicationState": [
        "2026-12-23T09:27:10Z",
        "land-res-e0bbe1b68ee517"
      ],
      "resultRevision": [
        "2026-12-23T09:27:10Z",
        "land-res-e0bbe1b68ee517"
      ],
      "status": [
        "2026-12-23T09:27:10Z",
        "land-res-e0bbe1b68ee517"
      ],
      "summary": [
        "2026-12-23T09:27:10Z",
        "land-res-e0bbe1b68ee517"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
    "consumedRevision": 3,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "02a19f630699c9190153401d426d23ee452504e2",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boot-v09-v10-liquibase-mvc landed at 02a19f630699c9190153401d426d23ee452504e2."
  },
  "runs": [
    {
      "at": "2026-12-23T09:27:10Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "1-land",
        "e0bbe1b68ee517"
      ],
      "client": "claude",
      "definitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "effort": "xhigh",
      "endedAt": "2026-12-23T08:47:49Z",
      "eventId": "land-run-e0bbe1b68ee517",
      "landedRevision": "02a19f630699c9190153401d426d23ee452504e2",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "runId": "boot-v09-v10-liquibase-mvc",
      "session": "687ba446-4104-4482-a49f-c54f24079417",
      "startedAt": "2026-12-23T07:41:08Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v09-v10-liquibase-mvc/turns.jsonl",
        "unknownTurns": 0,
        "usd": 14.0099
      },
      "workspace": "stream-5"
    },
    {
      "at": "2026-12-23T09:27:10Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "snzumzsmqzsmzwqnmpwlspyvlwquytps",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "1-land",
        "81d302b8cdb465"
      ],
      "client": "agy",
      "definitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "effort": "high",
      "endedAt": "2026-12-23T09:20:04Z",
      "eventId": "land-run-81d302b8cdb465",
      "landedRevision": "02a19f630699c9190153401d426d23ee452504e2",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "boot-v09-v10-liquibase-mvc-review",
      "session": "5b46835f-4a4f-4a56-8160-d918a4854cb3",
      "startedAt": "2026-12-23T09:09:29Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v09-v10-liquibase-mvc-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 2.4828
      },
      "workspace": "stream-5"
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
      "at": "2026-12-23T09:27:10Z",
      "attempt": 1,
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "1-land",
        "e0bbe1b68ee517"
      ],
      "client": "claude",
      "definitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "effort": "xhigh",
      "eventId": "land-bind-e0bbe1b68ee517",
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
      "landedRevision": "02a19f630699c9190153401d426d23ee452504e2",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "687ba446-4104-4482-a49f-c54f24079417"
      },
      "revision": 3,
      "run": "boot-v09-v10-liquibase-mvc",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "stream-5"
    },
    {
      "at": "2026-12-23T09:27:10Z",
      "attempt": 1,
      "baseRevision": "snzumzsmqzsmzwqnmpwlspyvlwquytps",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:27:10Z",
        "1-land",
        "81d302b8cdb465"
      ],
      "client": "agy",
      "definitionSha256": "492f32ad836b56544955a3c3cf3aa689768ef88418d126db8c88c7e497c431e5",
      "effort": "high",
      "eventId": "land-bind-81d302b8cdb465",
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
      "landedRevision": "02a19f630699c9190153401d426d23ee452504e2",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "agy",
        "session": "5b46835f-4a4f-4a56-8160-d918a4854cb3"
      },
      "revision": 3,
      "run": "boot-v09-v10-liquibase-mvc-review",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "stream-5"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
