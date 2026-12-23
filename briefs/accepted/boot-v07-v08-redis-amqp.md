---
format: durable-brief/v1
briefId: boot-v07-v08-redis-amqp
revision: 3
definitionSha256: 806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a
predecessor: fcbea6ccf888b6aab7e4f386d2e35545862574c7162e74dd68dda09de0eb87b7
recordKind: runnable
---

# Spring Boot V07–V08 · Redis session timeouts and AMQP virtual hosts

**2 merged pull requests · 8 claims · spring-projects/spring-boot**

## Objective

What can a caller establish about two changes in how Spring Boot configures a messaging or session client? An unchanged value can be the intended result. Check the public result, the state left behind and the closest plausible way a faulty implementation could pass a weaker assertion.

Each before-and-after result below is a prediction unless explicitly identified as an authoring check. Record each side separately.

| Case | Merged UTC | Target | PR | Behavior to check |
|---|---|---|---|---|
| [**V07**](#v07) | 2026-11-26 | `4.0.x` | [#52898](https://github.com/spring-projects/spring-boot/pull/52898) | Keep reactive Redis timeouts when the nested configuration becomes independent |
| [**V08**](#v08) | 2026-11-26 | `main` | [#52819](https://github.com/spring-projects/spring-boot/pull/52819) | Decode the AMQP virtual host once when the port is omitted |

## Setup is finished

Both cases are ready, so this brief has no setup phase. They were prepared on 22 December 2026 in one setup that also covers eight other cases. Nothing needs to be fetched or built again. The setup page is `llm-dlc/loops/boot-v01-v10-organic-setup.md`, and the records are in `verification/setups/boot-v01-v10-organic/`.

Register this brief’s two cases. `--part` leaves the setup’s other cases alone:

```sh
python3 llm-dlc/tools/brief_queue.py project-register verification/setups/boot-v01-v10-organic/request.json --part --json
```

If this is refused, report the check it names. Do not change the index or the check to get past it. Then follow “Register and measure” in [the proof guide](../../llm-dlc/project-proof.md).

| Case | Level | Receipt in `verification/readiness/receipts/` | Upstream tests that fail on the parent |
|---|---|---|---|
| V07 | `builds` | `cd58faa2feda822f2136f81acc4aa84a98a2bf91af26b1f4cd150dfd597d762c.json` | no test was run |
| V08 | `tests-run` | `0ef5c64a8d9a858c99755f89263b2567f0eac385f83f1bdefcb037402cc86a3e.json` | 2 of 33: `ofDecodesEncodedUrisWhenNoPortIsSpecified`, `ofDecodesEncodedDefaultVirtualHostWhenNoPortIsSpecified` |

Write each class path with `python3 jobs/classpath.py write RECEIPT` and these options:

| Case | Options |
|---|---|
| V07 | `--module module/spring-boot-session-data-redis --scope testRuntimeClasspath` |
| V08 | `--module module/spring-boot-amqp-rabbitmq --scope testRuntimeClasspath` |

Know these before you start:

- **V07 is prepared as a build only.** Its module’s only tests start Redis containers, which a job cannot do. No upstream test tells the two sides apart, so the case needs observations of its own. The setup record says `does-not-build` for V07’s landed tests on the parent. That is no finding about the change: both sides built.
- **No server is needed.** Neither case connects to Redis or to a broker. Record any attempted connection.

## Work on its own

This brief stands alone. Other briefs may be working on other cases of the same setup at the same time. Do not wait for them, read their unfinished work or rely on their results.

- Leave `verification/setups/boot-v01-v10-organic/` unchanged. If a case needs a further task, ask for it in a setup request of your own named after this brief. Keep the same case label and pins, and name that request in the plan’s `sourceSetup`.
- Use this brief’s name for what you create: the batch and experiment `boot-v07-v08-redis-amqp-observations`, and the results page `llm-dlc/loops/boot-v07-v08-redis-amqp-results.md`.
- Fix a shared tool only where these two cases need it, and keep the fix small. Another brief may land a change to the same file first. Note other ideas on the results page.

## Evidence

Use the exact parent and merge commits in each section. Both merges have the submitted head as second parent. Keep the submitted head and the recorded target tip as provenance.

Record the compiler and observation JVM, module outputs, ordered class paths, resource origins and artifact digests on both sides. Use a separately compiled caller against each deployment. A changed dependency, overlay or fallback needs a stated evidence limit. A blocked prerequisite in one case should leave the other available.

V07 and V08 can share a small context runner. Create independent contexts and loaders at each pinned version. Keep compilation and artifact discovery separate from runtime assertions.

Register each prediction, domain, falsifier and independent control before measuring. Retain exact callback and value order, exception type and cause, and post-failure state. Distinguish bounded proofs, finite JVM observations, source checks and open questions. A successful test, mock interaction or build supports only the property it observed. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

The [companion package](../../llm-dlc/loops/spring-boot-organic.zip) is optional background. Its `records/boot-v01-v10-organic/` folder has the claim register and the earlier-work lookup for ten cases. Use only the entries of this brief’s two cases. Where they differ, this brief is right.

<a id="v07" name="v07"></a>

## V07 · spring-projects/spring-boot#52898 — Keep reactive Redis timeouts when the nested configuration becomes independent

Boot makes its reactive Redis configuration a static nested class. Spring should report it as independently constructible while preserving repository selection and the timeout a new session receives.

**Merged [#52898](https://github.com/spring-projects/spring-boot/pull/52898)** · 2026-11-26 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/79d3cc26509620e47d9f3db445795b4984b6f567...906029c2a9b33ef5052141a91eac5de8177ede9d) · [Routing](#comparison-index)

Parent `79d3cc26509620e47d9f3db445795b4984b6f567` → landed `906029c2a9b33ef5052141a91eac5de8177ede9d`

**Public scenario.** In `SessionDataRedisAutoConfiguration.class.getDeclaredClasses()` select the member named `ReactiveRedisSessionConfiguration`. Read `AnnotationMetadata.introspect(member).isIndependent()`. Start a fresh `ReactiveWebApplicationContextRunner` with `AutoConfigurations.of(WebSessionIdResolverAutoConfiguration.class, SessionDataRedisAutoConfiguration.class, SessionAutoConfiguration.class)`, one mock `ReactiveRedisConnectionFactory`, `spring.session.timeout=45s` and `server.reactive.session.timeout=2m`. Leave the repository type unset. Look up `ReactiveSessionRepository<?>` by type and record its concrete class. Call `createSession().block(Duration.ofSeconds(5))` on that public interface, then read `Session.getMaxInactiveInterval()`.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V07.1 · Intent | Read independence, then create the first session with the explicit 45-second limit. | `false` → `true` for independence. Both contexts start with exactly one `ReactiveRedisSessionRepository` and return 45 seconds. | A static nested type requires no outer instance. The explicit Spring Session setting takes precedence over the web server fallback. | The merge still requires an outer instance, or either side fails to start, chooses a different repository or gives 120 seconds. |
| V07.2 · Variation | Change only `spring.session.timeout` from `45s` to `1m`. | Independence stays `false` → `true`. Both select the same repository type and return exactly 60 seconds. | One minute is 60 seconds. This distinguishes propagation of the bound property from a fixed 45-second value. | The interval remains 45 seconds or falls back to 120 seconds on either side. |
| V07.3 · Control | Omit only the connection factory from the original context. | Both contexts start with zero `ReactiveSessionRepository` beans. | The reactive branch requires a connection factory even when the Redis classes are present. | A repository is created without a factory or the context tries to instantiate the missing provider. |
| V07.4 · Challenge | Remove only `spring.session.timeout`. After the repository read, call the context’s `WebSessionManager.getSession` on `MockServerWebExchange.from(MockServerHttpRequest.get("/").build())`, block with the same bound and read `WebSession.getMaxIdleTime()`. | Both report 120 seconds through the repository and then 120 seconds through WebFlux. | The explicit fallback is two minutes. A manager that used an unrelated default session store could pass a repository-only check. | Both repositories agree but a web session reports a different interval, or either path fails to supply a session. |

**Alternative to distinguish.** Reflection reports an independent class while the session manager silently uses a different timeout.

**Evidence and limits.** The PR changes one declaration and reports no runtime failure. The existing reactive Docker tests cover each timeout source separately by inspecting the repository setting. These public reads and simultaneous settings are predictions. The class modifier alone cannot show whether the context still installs a usable repository.

**Technical notes.** Use `spring-boot-session-data-redis`, Boot Test, WebFlux, Spring Test and the managed reactive Redis dependencies. The [metadata contract](https://github.com/spring-projects/spring-framework/blob/2670e4282413a8eade2d90aa5c01c6e3b3544b68/spring-core/src/main/java/org/springframework/core/type/ClassMetadata.java) defines independence. [WebFlux configuration](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-webflux/src/main/java/org/springframework/boot/webflux/autoconfigure/WebSessionIdResolverAutoConfiguration.java) enables the server properties consumed by [Boot’s timeout selection](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-session/src/main/java/org/springframework/boot/session/autoconfigure/SessionAutoConfiguration.java). Spring Session 4.0.6 [creates the unsaved session locally](https://github.com/spring-projects/spring-session/blob/69be4b521a3ad9d5e6749c8cec687d71a8ae3457/spring-session-data-redis/src/main/java/org/springframework/session/data/redis/ReactiveRedisSessionRepository.java). Keep the mock request empty, skip save and response commit, and record any attempted Redis connection. No Redis server is needed. The existing test uses a Docker source set. Its environment is unnecessary for this unsaved-session history.

**Earlier work and fixture.** `examples/640-boot-session-timeout-provider` follows competing sources of a session timeout. Add the reactive Redis repository and a WebFlux read of a new unsaved session.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/79d3cc26509620e47d9f3db445795b4984b6f567/module/spring-boot-session-data-redis/src/main/java/org/springframework/boot/session/data/redis/autoconfigure/SessionDataRedisAutoConfiguration.java) · [SessionDataRedisAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-session-data-redis/src/main/java/org/springframework/boot/session/data/redis/autoconfigure/SessionDataRedisAutoConfiguration.java) · [SessionDataRedisReactiveAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-session-data-redis/src/dockerTest/java/org/springframework/boot/session/data/redis/autoconfigure/SessionDataRedisReactiveAutoConfigurationTests.java) · [module/spring-boot-session-data-redis/build.gradle](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-session-data-redis/build.gradle)

**Primary Git blobs.** `52701a9790caf9ada68327e9d023a519bfe60d95` → `4908da285c2be24e734d18971dea0ab7a32d9133`

<a id="v08" name="v08"></a>

## V08 · spring-projects/spring-boot#52819 — Decode the AMQP virtual host once when the port is omitted

A virtual host selected by a URI path should have the same value whether the address contains the default port explicitly or leaves it implicit.

**Merged [#52819](https://github.com/spring-projects/spring-boot/pull/52819)** · 2026-11-26 · `main` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/702af5e07240a15435e07c5ffee42d1103986187...61c339f1b03494b64048c5dc378e8c5bd90b3e5f) · [Routing](#comparison-index)

Parent `702af5e07240a15435e07c5ffee42d1103986187` → landed `61c339f1b03494b64048c5dc378e8c5bd90b3e5f`

**Public scenario.** Run `ApplicationContextRunner` with `AutoConfigurations.of(AmqpRabbitAutoConfiguration.class)`. Provide a mock `com.rabbitmq.client.amqp.Environment` so the real environment builder backs off. Bind `spring.amqp.rabbitmq.virtual-host=fallback` and set `spring.amqp.rabbitmq.address` to the full URI for each row. Obtain the single `AmqpRabbitConnectionDetails` bean. Read `getAddress().host()`, `getAddress().port()` and `getVirtualHost()` twice. Expect `mq.example` and `5672` in every row. The fixture contains only a host and a virtual path.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V08.1 · Intent | Use `amqp://mq.example/shop%2Fwest`. | The virtual host is `shop%2Fwest` → `shop/west` on each read. | The path after the leading separator encodes one slash inside the virtual host. An explicit 5672 selects the same address. | The merge preserves the escape, drops a segment, uses the fallback or changes the address. |
| V08.2 · Variation | Change only the port from implicit to explicit in `amqp://mq.example:5672/shop%2Fwest`. | Both return `shop/west`. The first two histories disagree on the parent and agree on the merge. | An explicit default port affects the parser branch while preserving both the endpoint and raw path. | The explicit form fails on either side, or the merged pair disagrees. |
| V08.3 · Control | Use `amqp://mq.example` with no path at all. | Both return `fallback` on both reads. | The URI contributes no virtual host. The independently configured fallback remains observable. | A null, default slash or empty host replaces the configured fallback. |
| V08.4 · Challenge | Use `amqp://mq.example/team+west%252Fblue`. Compute `URI.create(input).getPath().substring(1)` independently before reading the bean twice. | Parent repeats `team+west%252Fblue` → merge repeats `team+west%2Fblue`. The independent value is `team+west%2Fblue`. | One decoding pass turns the encoded percent into a literal percent and leaves a path plus sign intact. A second decoding would introduce a slash. | The merge introduces a space or slash, leaves the encoded percent intact or changes across reads. |

**Alternative to distinguish.** The reader uses form decoding, converts plus to a space or decodes the path twice.

**Evidence and limits.** Issue #52818 describes differing path decoding. The landed regression exercises the package-local parser and corrects a fallback assertion. These public bean histories and the double-escape check are predictions. Comparing only the address or only a plain path would miss the discrepancy. This covers virtual-host selection alone.

**Technical notes.** Use the AMQP 1.0 module with Spring RabbitMQ AMQP support, its RabbitMQ client, Boot Test and Mockito. Keep the listener infrastructure idle. The public [AmqpRabbitConnectionDetails](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/AmqpRabbitConnectionDetails.java) is supplied by [AmqpRabbitAutoConfiguration](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/AmqpRabbitAutoConfiguration.java). The [PropertiesAmqpRabbitConnectionDetails](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/PropertiesAmqpRabbitConnectionDetails.java) implementation reads [AmqpRabbitProperties](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/AmqpRabbitProperties.java) at lookup. No broker or connection attempt is required.

**Earlier work and fixture.** `examples/616-boot-compose-rabbit-vhost` checks the selected virtual host. Use the AMQP 1.0 connection details bean at these pins, with the URI supplied directly. No Compose lifecycle is needed.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/702af5e07240a15435e07c5ffee42d1103986187/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/RabbitUri.java) · [RabbitUri.java](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/RabbitUri.java) · [RabbitUriTests.java](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/test/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/RabbitUriTests.java) · [module/spring-boot-amqp-rabbitmq/build.gradle](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/build.gradle) · [Issue #52818](https://github.com/spring-projects/spring-boot/issues/52818)

**Primary Git blobs.** `9f03649fdac05cab8e108ed3276ed8f771352360` → `df5ba04ced4bc33705ac8d83f783551a2dda0b2c`

## Comparison index

The subject ID belongs to its own comparison. Both cases target callers of the shipped Java API through `original-jvm`. Tests and documentation supply evidence of intent.

| Case | Subject ID | Route | Changed paths | Decision SHA-256 |
|---|---|---|---:|---|
| V07 | `subject-af0190bfc1b8` | `build-proof` | 1 | `a2b64f075c76957d11bf6f276f2ce14c4f11936082baa705ae4ad6699e38dafb` |
| V08 | `subject-af0190bfc1b8` | `build-proof` | 2 | `7d458e926fb176680d98be32efe10a73451f0144631839c6f663af3d38e3c135` |

## Stopping point

Account for both cases and all 8 rows. For each, state what was expected to change, what should stay fixed, the strongest result on each pin, the exact evidence path and anything unexamined. Preserve unexpected differences and unsuccessful controls. For a withheld case record the first unmet prerequisite, owner and a concrete retry condition.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-v07-v08-redis-amqp",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "fcbea6ccf888b6aab7e4f386d2e35545862574c7162e74dd68dda09de0eb87b7",
    "queueName": "boot-v07-v08-redis-amqp",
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
      "workspace": "stream-4"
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

- **Brief ID:** `boot-v07-v08-redis-amqp` · **Revision:** `3` · **Record kind:** `runnable`
- **Definition SHA-256:** `806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a` · **Predecessor:** `fcbea6ccf888b6aab7e4f386d2e35545862574c7162e74dd68dda09de0eb87b7`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `2ec880ee235f6302834155dc22af3a81185ebd39`

Domain run boot-v07-v08-redis-amqp landed at 2ec880ee235f6302834155dc22af3a81185ebd39.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | claude / claude-opus-5-6 (xhigh) | `bbcd9cee-13c` | $8.93 | `2ec880ee235f` |
| review | 1 | original | established | agy / gemini-4-neon (high) | `ec8df5ad-5c4` | $2.44 | `2ec880ee235f` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `bbcd9cee-13c1-46ea-a4e0-a8247fa00844` | — |
| review | completed | new | phase-start | `ec8df5ad-5c45-418f-a339-ae303810a83b` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-23T02:45:55Z | — → 1 | created | Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962 | definition, body | One of five independent parts of the Boot V01-V10 brief, to try briefs side by side |
| 2026-12-23T07:29:35Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, settings.execution.workspace, settings.origins.workspace | run beside the other four |
| 2026-12-23T07:39:31Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.memory, settings.origins.memory, settings.requestedEnvelope.memory | five runs side by side share the memory |
| 2026-12-23T09:13:54Z | 3 → 3 | review-notes | boot-v07-v08-redis-amqp-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boot-v07-v08-redis-amqp-review |
| 2026-12-23T09:23:19Z | 3 → 3 | result-recorded | brief_queue.py | result-recorded | Landed boot-v07-v08-redis-amqp at 2ec880ee235f6302834155dc22af3a81185ebd39 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-23T09:13:54Z",
      "causalOrder": [
        "2026-12-23T09:13:54Z",
        "review-notes-boot-v07-v08-redis-amqp-review-8ab1e8ad0bc6"
      ],
      "eventId": "review-notes-boot-v07-v08-redis-amqp-review-8ab1e8ad0bc6",
      "kind": "review-notes",
      "reviewRun": "boot-v07-v08-redis-amqp-review",
      "sha256": "8ab1e8ad0bc6bed0eb9842fd23e6bcd47e0c13ac0e6489e4680d59e71f9c5512",
      "text": "## Review & Fixer Notes\n\n- **Fixes applied:** None. Inspected `b1dedc72c398..9d3b47f74665` across all 34 added files (`comparison.json`, `routing.json`, `plan.json`, `handoff.json`, `original-deployment.json`, `public/comparison.json`, `public/runtime.json`, Java callers for V07 and V08 including `AmqpPeer.java`, batch/job manifests, and `llm-dlc/loops/boot-v07-v08-redis-amqp-results.md`). All brief requirements, pins, routing digests, helper copies, pre-registered predictions (36/36 matched on parent and fix), classpath/member counts, receipt timings/memory, and staged `review.md` SHA-256s checked out with no defects found. Verified with:\n  - `python3 lib/tools/test_costs.py run --changed --from b1dedc72c398 --slow` (`14 of 14 passed`, 270 executed, 0 skipped; 63 saved replay cases of 7 components agree)\n  - `python3 lib/tools/replay.py review --from b1dedc72c398` (63 saved cases of 7 components agree)\n  - `python3 llm-dlc/tools/doc_links.py --from b1dedc72c398` (218 guides scanned, 0 unresolved links, 0 prompt errors)\n  - `python3 llm-dlc/tools/project_plan.py check` and `python3 llm-dlc/tools/brief_queue.py project-publish ... --stage` for both `#52898` and `#52819` (`state: reported`, `primaryOutcome: covered`, staged `review.md` SHA-256s match the results page)\n  - `python3 llm-dlc/tools/sync.py scan` (exit 0, no errors or warnings)\n- **Notes / follow-ups:**\n  - `llm-dlc/loops/boot-v07-v08-redis-amqp-results.md`: `RC-7b033464ba` (V08.10, unescaped `@` in AMQP virtual host path) has its prepared assessment request at `~/.cache/in-the-loop/boot-v07-v08/finding-preview/request.json` (verified SHA-256 `4438dacdd91998718f5a116ae1ece1982222b66c3e652e6076f40bd313071d71`) ready for the watcher to record after landing; filing upstream remains a user decision.\n  - `verification/projects/spring-projects/spring-boot/52898/.../public/caller/PublicCaller.java` and `verification/projects/spring-projects/spring-boot/52819/.../public/caller/PublicCaller.java`: Both callers use hand-written JDK-proxy recording doubles rather than Mockito mocks, and V07.6 omits factory-call output from its return string; both deviations are already accurately disclosed in `plan.json` and `llm-dlc/loops/boot-v07-v08-redis-amqp-results.md`."
    }
  ],
  "appliedEvents": {
    "ev-00e9015c0d0df7af": {
      "at": "2026-12-23T07:39:31Z",
      "kind": "settings-change"
    },
    "ev-8ec2f9af70f5d1a0": {
      "at": "2026-12-23T07:29:35Z",
      "kind": "settings-change"
    },
    "ev-b723160f652ee6fc": {
      "at": "2026-12-23T02:45:55Z",
      "kind": "created"
    },
    "land-bind-178a224b888cae": {
      "at": "2026-12-23T09:23:19Z",
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "1-land",
        "178a224b888cae"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-6e60f08a35e84b": {
      "at": "2026-12-23T09:23:19Z",
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "1-land",
        "6e60f08a35e84b"
      ],
      "kind": "runtime-binding"
    },
    "land-res-6e60f08a35e84b": {
      "at": "2026-12-23T09:23:19Z",
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "land-res-6e60f08a35e84b"
      ],
      "kind": "result-recorded"
    },
    "land-run-178a224b888cae": {
      "at": "2026-12-23T09:23:19Z",
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "1-land",
        "178a224b888cae"
      ],
      "kind": "run-recorded"
    },
    "land-run-6e60f08a35e84b": {
      "at": "2026-12-23T09:23:19Z",
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "1-land",
        "6e60f08a35e84b"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-1db79dcea7ed98": {
      "at": "2026-12-23T07:40:45Z",
      "causalOrder": [
        "2026-12-23T07:40:45Z",
        "0-launch",
        "1db79dcea7ed98"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-8ab2fdc077a618": {
      "at": "2026-12-23T09:08:23Z",
      "causalOrder": [
        "2026-12-23T09:08:23Z",
        "0-launch",
        "8ab2fdc077a618"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-1db79dcea7ed98": {
      "at": "2026-12-23T07:40:45Z",
      "causalOrder": [
        "2026-12-23T07:40:45Z",
        "0-launch",
        "1db79dcea7ed98"
      ],
      "kind": "run-recorded"
    },
    "launch-run-8ab2fdc077a618": {
      "at": "2026-12-23T09:08:23Z",
      "causalOrder": [
        "2026-12-23T09:08:23Z",
        "0-launch",
        "8ab2fdc077a618"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boot-v07-v08-redis-amqp-review-8ab1e8ad0bc6": {
      "at": "2026-12-23T09:13:54Z",
      "causalOrder": [
        "2026-12-23T09:13:54Z",
        "review-notes-boot-v07-v08-redis-amqp-review-8ab1e8ad0bc6"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-v07-v08-redis-amqp",
  "changelog": [
    {
      "actor": "Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T02:45:55Z",
      "changes": [],
      "eventId": "ev-b723160f652ee6fc",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "f3a92ac72f5d79a36540ca423f21d0d0170a6201691eec43f6919fb183107e53",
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
      "at": "2026-12-23T07:29:35Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
        {
          "after": "stream-4",
          "before": "foundation-domain-streams",
          "field": "settings.execution.workspace"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.workspace"
        }
      ],
      "eventId": "ev-8ec2f9af70f5d1a0",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "fcbea6ccf888b6aab7e4f386d2e35545862574c7162e74dd68dda09de0eb87b7",
      "newRevision": 2,
      "priorDefinitionSha256": "f3a92ac72f5d79a36540ca423f21d0d0170a6201691eec43f6919fb183107e53",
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
      "at": "2026-12-23T07:39:31Z",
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
      "eventId": "ev-00e9015c0d0df7af",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "newRevision": 3,
      "priorDefinitionSha256": "fcbea6ccf888b6aab7e4f386d2e35545862574c7162e74dd68dda09de0eb87b7",
      "priorRevision": 2,
      "reason": "five runs side by side share the memory"
    },
    {
      "actor": "boot-v07-v08-redis-amqp-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-23T09:13:54Z",
      "causalOrder": [
        "2026-12-23T09:13:54Z",
        "review-notes-boot-v07-v08-redis-amqp-review-8ab1e8ad0bc6"
      ],
      "changes": [],
      "eventId": "review-notes-boot-v07-v08-redis-amqp-review-8ab1e8ad0bc6",
      "eventRef": "boot-v07-v08-redis-amqp-review",
      "kind": "review-notes",
      "newDefinitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "newRevision": 3,
      "priorDefinitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "priorRevision": 3,
      "reason": "Recorded pre-landing review & fixer notes from boot-v07-v08-redis-amqp-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-23T09:23:19Z",
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "land-res-6e60f08a35e84b"
      ],
      "changes": [],
      "eventId": "land-res-6e60f08a35e84b",
      "eventRef": "land-res-6e60f08a35e84b",
      "kind": "result-recorded",
      "newDefinitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "newRevision": 3,
      "priorDefinitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "priorRevision": 3,
      "reason": "Landed boot-v07-v08-redis-amqp at 2ec880ee235f6302834155dc22af3a81185ebd39"
    }
  ],
  "definitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-23T09:23:19Z",
        "land-res-6e60f08a35e84b"
      ],
      "consumedRevision": [
        "2026-12-23T09:23:19Z",
        "land-res-6e60f08a35e84b"
      ],
      "publicationState": [
        "2026-12-23T09:23:19Z",
        "land-res-6e60f08a35e84b"
      ],
      "resultRevision": [
        "2026-12-23T09:23:19Z",
        "land-res-6e60f08a35e84b"
      ],
      "status": [
        "2026-12-23T09:23:19Z",
        "land-res-6e60f08a35e84b"
      ],
      "summary": [
        "2026-12-23T09:23:19Z",
        "land-res-6e60f08a35e84b"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
    "consumedRevision": 3,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "2ec880ee235f6302834155dc22af3a81185ebd39",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boot-v07-v08-redis-amqp landed at 2ec880ee235f6302834155dc22af3a81185ebd39."
  },
  "runs": [
    {
      "at": "2026-12-23T09:23:19Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "1-land",
        "6e60f08a35e84b"
      ],
      "client": "claude",
      "definitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "effort": "xhigh",
      "endedAt": "2026-12-23T08:42:32Z",
      "eventId": "land-run-6e60f08a35e84b",
      "landedRevision": "2ec880ee235f6302834155dc22af3a81185ebd39",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "runId": "boot-v07-v08-redis-amqp",
      "session": "bbcd9cee-13c1-46ea-a4e0-a8247fa00844",
      "startedAt": "2026-12-23T07:40:45Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v07-v08-redis-amqp/turns.jsonl",
        "unknownTurns": 0,
        "usd": 8.9334
      },
      "workspace": "stream-4"
    },
    {
      "at": "2026-12-23T09:23:19Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "krrnwyyqmporwusztlytnsyvtxkwnqws",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "1-land",
        "178a224b888cae"
      ],
      "client": "agy",
      "definitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "effort": "high",
      "endedAt": "2026-12-23T09:19:26Z",
      "eventId": "land-run-178a224b888cae",
      "landedRevision": "2ec880ee235f6302834155dc22af3a81185ebd39",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "boot-v07-v08-redis-amqp-review",
      "session": "ec8df5ad-5c45-418f-a339-ae303810a83b",
      "startedAt": "2026-12-23T09:08:23Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v07-v08-redis-amqp-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 2.444
      },
      "workspace": "stream-4"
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
      "at": "2026-12-23T09:23:19Z",
      "attempt": 1,
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "1-land",
        "6e60f08a35e84b"
      ],
      "client": "claude",
      "definitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "effort": "xhigh",
      "eventId": "land-bind-6e60f08a35e84b",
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
      "landedRevision": "2ec880ee235f6302834155dc22af3a81185ebd39",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "bbcd9cee-13c1-46ea-a4e0-a8247fa00844"
      },
      "revision": 3,
      "run": "boot-v07-v08-redis-amqp",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "stream-4"
    },
    {
      "at": "2026-12-23T09:23:19Z",
      "attempt": 1,
      "baseRevision": "krrnwyyqmporwusztlytnsyvtxkwnqws",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:23:19Z",
        "1-land",
        "178a224b888cae"
      ],
      "client": "agy",
      "definitionSha256": "806593b69fa554f90cea47fba987c83debc1dc3dcd14c77c2e78e1f10622434a",
      "effort": "high",
      "eventId": "land-bind-178a224b888cae",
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
      "landedRevision": "2ec880ee235f6302834155dc22af3a81185ebd39",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "agy",
        "session": "ec8df5ad-5c45-418f-a339-ae303810a83b"
      },
      "revision": 3,
      "run": "boot-v07-v08-redis-amqp-review",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "stream-4"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
