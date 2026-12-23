---
format: durable-brief/v1
briefId: boot-v01-v02-grpc
revision: 2
definitionSha256: e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73
predecessor: c3bbb2a052236f36c765ec5b505c6177ed84adb61c67d3eaa3620e3356cc0daf
recordKind: runnable
---

# Spring Boot V01–V02 · gRPC channel names and server limits

**2 merged pull requests · 9 claims · spring-projects/spring-boot**

## Objective

What can a caller establish about two gRPC changes in Spring Boot, one on the client and one on the server? An unchanged value can be the intended result. Check the public result, the state left behind and the closest plausible way a faulty implementation could pass a weaker assertion.

Each before-and-after result below is a prediction unless explicitly identified as an authoring check. Record each side separately.

| Case | Merged UTC | Target | PR | Behavior to check |
|---|---|---|---|---|
| [**V01**](#v01) | 2026-12-11 | `4.1.x` | [#52984](https://github.com/spring-projects/spring-boot/pull/52984) | Create a named in-process channel with two transports available |
| [**V02**](#v02) | 2026-12-11 | `main` | [#52802](https://github.com/spring-projects/spring-boot/pull/52802) | Apply inbound size limits before Netty builds a gRPC server |

## Setup is finished

Both cases are ready, so this brief has no setup phase. They were prepared on 22 December 2026 in one setup that also covers eight other cases. Nothing needs to be fetched or built again. The setup page is `llm-dlc/loops/boot-v01-v10-organic-setup.md`, and the records are in `verification/setups/boot-v01-v10-organic/`.

Register this brief’s two cases. `--part` leaves the setup’s other cases alone:

```sh
python3 llm-dlc/tools/brief_queue.py project-register verification/setups/boot-v01-v10-organic/request.json --part --json
```

If this is refused, report the check it names. Do not change the index or the check to get past it. Then follow “Register and measure” in [the proof guide](../../llm-dlc/project-proof.md).

| Case | Level | Receipt in `verification/readiness/receipts/` | Upstream tests that fail on the parent |
|---|---|---|---|
| V01 | `tests-run` | `624a81355565288a97dcfaaf137882db2ac06b9e75850f3a6676fa82c06a6039.json` | 1 of 36 landed tests: `namedChannelWithInProcessTargetIsCreated` |
| V02 | `tests-run` | `4442145b60ac075525450e4b936574966e9d74ccc487a3cb1e80f04450e7902f.json` | 6 of 9 landed tests, all `customizeWhenMax…` |

Write each class path with `python3 jobs/classpath.py write RECEIPT` and these options:

| Case | Options |
|---|---|
| V01 | `--module module/spring-boot-grpc-client --scope testRuntimeClasspath --without io.grpc:grpc-netty-shaded --why TEXT` |
| V02 | `--module module/spring-boot-grpc-server --scope testRuntimeClasspath --without io.grpc:grpc-netty-shaded --why TEXT` |

Know these before you start:

- **Snapshot builds.** Both cases stand on snapshot builds of Spring Framework and Micrometer, and V02 also of Spring Security and Reactor Core. Judgment J12 of the setup record names each build. The receipts pin them by digest, and both sides use the same files.
- **Transports.** The test scopes hold both Netty transports. The class path options leave the shaded one out and need a stated reason.

## Work on its own

This brief stands alone. Other briefs may be working on other cases of the same setup at the same time. Do not wait for them, read their unfinished work or rely on their results.

- Leave `verification/setups/boot-v01-v10-organic/` unchanged. If a case needs a further task, ask for it in a setup request of your own named after this brief. Keep the same case label and pins, and name that request in the plan’s `sourceSetup`.
- Use this brief’s name for what you create: the batch and experiment `boot-v01-v02-grpc-observations`, and the results page `llm-dlc/loops/boot-v01-v02-grpc-results.md`.
- Fix a shared tool only where these two cases need it, and keep the fix small. Another brief may land a change to the same file first. Note other ideas on the results page.

## Evidence

Use the exact parent and merge commits in each section. Both merges have the submitted head as second parent. Keep the submitted head and the recorded target tip as provenance.

Record the compiler and observation JVM, module outputs, ordered class paths, resource origins and artifact digests on both sides. Use a separately compiled caller against each deployment. A changed dependency, overlay or fallback needs a stated evidence limit. A blocked prerequisite in one case should leave the other available.

V01 and V02 can share a small context runner and callback recorder. Create independent contexts, transports and loaders at each pinned version. Keep compilation and artifact discovery separate from runtime assertions.

Register each prediction, domain, falsifier and independent control before measuring. Retain exact callback and value order, exception type and cause, and post-failure state. Distinguish bounded proofs, finite JVM observations, source checks and open questions. A successful test, mock interaction or build supports only the property it observed. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

The [companion package](../../llm-dlc/loops/spring-boot-organic.zip) is optional background. Its `records/boot-v01-v10-organic/` folder has the claim register and the earlier-work lookup for ten cases. Use only the entries of this brief’s two cases. Where they differ, this brief is right.

<a id="v01" name="v01"></a>

## V01 · spring-projects/spring-boot#52984 — Create a named in-process channel with two transports available

The in-process factory now resolves a logical channel name before selecting a transport and creating its builder. An application customizer can still replace this mapping.

**Merged [#52984](https://github.com/spring-projects/spring-boot/pull/52984)** · 2026-12-11 · `4.1.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/05c8ed6977e1f6efe40897da09f94992bee503bf...f28642af3ed7ec3480af952a7eda2eb90e54b7e4) · [Routing](#comparison-index)

Parent `05c8ed6977e1f6efe40897da09f94992bee503bf` → landed `f28642af3ed7ec3480af952a7eda2eb90e54b7e4`

**Public scenario.** Start a fresh `ApplicationContextRunner` with `AutoConfigurations.of(GrpcClientAutoConfiguration.class, SslAutoConfiguration.class, CompositeChannelFactoryAutoConfiguration.class)` and `spring.grpc.client.channel.local.target=in-process:test`. Require both Netty and in-process factories and a primary composite. Supply a `GrpcChannelBuilderCustomizer<InProcessChannelBuilder>` bean that appends the target argument to a list. On the selected receiver call `supports(name)`, then `createChannel(name)` even if support was false. Record the boolean, exception or live channel, and callback list. Shut down each returned channel in cleanup.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V01.1 · Intent | Request `local` from `context.getBean(GrpcChannelFactory.class)`. | Parent gives `false`, `IllegalStateException` naming the unsupported target and `[]` → merge gives `true`, an open channel and `[local]`. | The property selects an in-process transport. The composite delegates to the first supporting factory and the builder callback receives the logical name. | A failure, a missing or repeated callback, or a resolved URI in place of `local` on the merge. |
| V01.2 · Variation | Change only the lookup type to `InProcessGrpcChannelFactory.class`. Still request `local`. | Parent gives `false`, `StringIndexOutOfBoundsException` and `[]` → merge gives `true`, an open channel and `[local]`. | Direct creation bypasses the composite. The five-character alias is too short for a factory that assumes it has already received the eleven-character scheme prefix. | The merge fails direct creation, or the parent error occurs only in composite selection. |
| V01.3 · Control | Use the composite and request the direct target `in-process:test`. | Both give `true`, an open channel and exactly `[in-process:test]`. | A literal target supplies its own transport independently of any alias. | Either revision rejects it or passes a different name to the callback. |
| V01.4 · Challenge | Register a `GrpcChannelFactoryCustomizer` that, only on the in-process factory, records `supports("local")` then calls `setVirtualTargets` with a function mapping only `custom` to `in-process:test` and returning every other input unchanged. After refresh, query this factory for `local` then `custom`. Finally call `createChannel("custom")` directly on that in-process factory. | The three booleans are `[false, false, true]` → `[true, false, true]`. Both create the channel and report `[custom]`. | The application must see the Boot mapping before replacing it. Testing before and after replacement distinguishes missing defaults from defaults that overwrite the application’s choice. | The merge lacks the mapping during customization, retains `local` after replacement or loses `custom`. |

**Alternative to distinguish.** A fallback transport accepts the name but bypasses the in-process builder.

**Evidence and limits.** The PR reports distinct failures for composite and standalone creation. The landed tests check composite creation, custom mapping and literal resolution. Direct lookup in a two-factory context and the ordered callback trace are predictions. A non-null channel alone could hide the wrong transport. This does not establish delivery to a particular server.

**Technical notes.** Use `module/spring-boot-grpc-client` with Boot Test, `grpc-stub`, `grpc-inprocess` and unshaded `grpc-netty`. Leave shaded Netty out. No RPC or server is needed. Check the [property mapping](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/module/spring-boot-grpc-client/src/main/java/org/springframework/boot/grpc/client/autoconfigure/PropertiesVirtualTargets.java), [Spring gRPC 1.1.2 pin](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/gradle.properties), [composite dispatch](https://github.com/spring-projects/spring-grpc/blob/47102ca40a90aeb41dba3bb97b1079cebabeb703/spring-grpc-core/src/main/java/org/springframework/grpc/client/CompositeGrpcChannelFactory.java), [prefix handling](https://github.com/spring-projects/spring-grpc/blob/47102ca40a90aeb41dba3bb97b1079cebabeb703/spring-grpc-core/src/main/java/org/springframework/grpc/client/InProcessGrpcChannelFactory.java) and [builder callbacks](https://github.com/spring-projects/spring-grpc/blob/47102ca40a90aeb41dba3bb97b1079cebabeb703/spring-grpc-core/src/main/java/org/springframework/grpc/client/DefaultGrpcChannelFactory.java).

**Earlier work and fixture.** `examples/598-boot-fallback-bean-order` shows how to inspect a context’s selected bean and its alternatives. Add the transport-specific builder callback and shut the channel down after observing it.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/05c8ed6977e1f6efe40897da09f94992bee503bf/module/spring-boot-grpc-client/src/main/java/org/springframework/boot/grpc/client/autoconfigure/InProcessGrpcClientConfiguration.java) · [InProcessGrpcClientConfiguration.java](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/module/spring-boot-grpc-client/src/main/java/org/springframework/boot/grpc/client/autoconfigure/InProcessGrpcClientConfiguration.java) · [GrpcClientAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/module/spring-boot-grpc-client/src/test/java/org/springframework/boot/grpc/client/autoconfigure/GrpcClientAutoConfigurationTests.java) · [module/spring-boot-grpc-client/build.gradle](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/module/spring-boot-grpc-client/build.gradle)

**Primary Git blobs.** `5cbaa0bdd5352a9bb311f9a03713b5f5973c5642` → `18f34b6d7612d28574c8b3b3a5061ff1cec6d21b`

<a id="v02" name="v02"></a>

## V02 · spring-projects/spring-boot#52802 — Apply inbound size limits before Netty builds a gRPC server

Server configuration should map the special value `-1` and counts above the signed 32-bit maximum to `2147483647` bytes for messages and metadata. Other negative sizes should fail during configuration.

**Merged [#52802](https://github.com/spring-projects/spring-boot/pull/52802)** · 2026-12-11 · `main` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/9787e53cbc00107478564624ff1ff08b390f761b...effdb9c2a66597b2e648336a672157aefd3d84e1) · [Routing](#comparison-index)

Parent `9787e53cbc00107478564624ff1ff08b390f761b` → landed `effdb9c2a66597b2e648336a672157aefd3d84e1`

**Public scenario.** Use `ApplicationContextRunner` with `GrpcServerAutoConfiguration` and `SslAutoConfiguration`, a `BindableService` returning `ServerServiceDefinition.builder("probe").build()` and a mock `GrpcServerLifecycle` bean named `nettyGrpcServerLifecycle` to prevent startup. Select only unshaded Netty, set `spring.grpc.server.port=0` and bind the two byte counts at `spring.grpc.server.inbound.message.max-size` and `spring.grpc.server.inbound.metadata.max-size`. Verify the bound `GrpcServerProperties` first. Register a `ServerBuilderCustomizer<NettyServerBuilder>` that counts calls. Invoke the single `GrpcServerFactory.createServer()` once, recording exception type, message and callback count. Shut down any returned server without starting it.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V02.1 · Intent | Set message to `-1` and metadata to `8192`. | Parent throws `IllegalArgumentException` from the message setter with `-1` and zero callbacks → merge builds an unstarted server with one callback. | The documented sentinel means the highest possible limit. Netty rejects negative message sizes before subsequent customizers run. | The merged factory fails or skips the application callback. |
| V02.2 · Variation | Change only the message count to `2147483648`. | Parent throws `IllegalArgumentException` with `-2147483648` and zero callbacks → merge builds with one callback. | The first count above the positive int range has only the sign bit set when narrowed. Saturation should instead allow construction. | The merge still throws, the parent accepts the count, or the callback runs on a failed conversion. |
| V02.3 · Control | Use message `2147483647` and metadata `8192`. | Both build with one callback on the Netty builder. | The largest representable count needs no special conversion and meets the transport’s input check. | An exception or a callback count other than one. |
| V02.4 · Challenge | Set message to `4294967303` and metadata to `-1`. Repeat the factory call on a fresh context with a recording Netty builder substituted at its public factory method. Trace only the message setter, metadata setter, application callback and build. | With a non-validating recorder, `[message(7), metadata(-1), callback, build]` → `[message(2147483647), metadata(2147483647), callback, build]`. | The message count is 4,294,967,296 plus seven. Simply accepting the request could hide a positive truncated value. The second setter checks the independent metadata path. | A successful merge that forwards seven, forwards a negative number, omits a setter or changes the sequence. |
| V02.5 · Boundary | With real Netty, use message `1024` and metadata `-2`. | Parent throws `IllegalArgumentException` at Netty’s metadata setter → merge throws `IllegalStateException` with `Unsupported max size value -2B`. No application callback on either. | Only `-1` is a sentinel. Other negatives must be rejected before the merged configuration calls the transport setter. | Construction succeeds or the merge still relies on Netty to reject the value. |

**Alternative to distinguish.** An overflowing count wraps to seven and still builds successfully.

**Evidence and limits.** The landed tests call a package-local customizer with mocked builders. They support the numeric expectations. The public factory results and callback order extend those examples. Construction alone cannot distinguish a correct maximum from a small positive wraparound. This case makes no claim about traffic or payload enforcement.

**Technical notes.** Use `module/spring-boot-grpc-server`, Boot Test, `grpc-netty` and Mockito. Follow the [context fixture](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/test/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerAutoConfigurationTests.java) and [callback ordering](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerBuilderCustomizers.java). For the challenge only, use a scoped Mockito static stub for `NettyServerBuilder.forPort(int, ServerCredentials)` returning a recording mock with fluent setters and `build()` returning a mock `Server`. Confirm the substitution occurred and close it after the call. Keep genuine Netty for all other rows. See the [Spring gRPC 1.1.2 builder entry](https://github.com/spring-projects/spring-grpc/blob/47102ca40a90aeb41dba3bb97b1079cebabeb703/spring-grpc-core/src/main/java/org/springframework/grpc/server/NettyGrpcServerFactory.java), [gRPC Java version](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/platform/spring-boot-dependencies/build.gradle) and [Netty 1.84.1 setter preconditions](https://github.com/grpc/grpc-java/blob/c0ba89f3492e448c4a9bb5f43832d1d06422a299/netty/src/main/java/io/grpc/netty/NettyServerBuilder.java).

**Earlier work and fixture.** `examples/607-boot-webserver-restart-drain` separates constructing a server from its lifecycle. Here stop at construction. The unstarted Netty object and the independent recording builder answer different questions.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/9787e53cbc00107478564624ff1ff08b390f761b/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/PropertiesServerBuilderCustomizer.java) · [PropertiesServerBuilderCustomizer.java](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/PropertiesServerBuilderCustomizer.java) · [PropertiesServerBuilderCustomizerTests.java](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/test/java/org/springframework/boot/grpc/server/autoconfigure/PropertiesServerBuilderCustomizerTests.java) · [module/spring-boot-grpc-server/build.gradle](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/build.gradle) · [GrpcServerProperties.java](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerProperties.java)

**Primary Git blobs.** `156fc14d5bd600f4fd7016b3d3de6a00a528fe8b` → `f72194e6e783a08acf1773b6671c977db8fcebab`

## Comparison index

The subject ID belongs to its own comparison. Both cases target callers of the shipped Java API through `original-jvm`. Tests and documentation supply evidence of intent.

| Case | Subject ID | Route | Changed paths | Decision SHA-256 |
|---|---|---|---:|---|
| V01 | `subject-af0190bfc1b8` | `build-proof` | 2 | `a6e27e30083ea8650293c16d8e09f95c2e4e57d371f592ec59095b725b5fd1ce` |
| V02 | `subject-af0190bfc1b8` | `build-proof` | 3 | `96ae6f529322b399469a02ed25098a462ef6ee7820dd71249f411cf38c2a9191` |

## Stopping point

Account for both cases and all 9 rows. For each, state what was expected to change, what should stay fixed, the strongest result on each pin, the exact evidence path and anything unexamined. Preserve unexpected differences and unsuccessful controls. For a withheld case record the first unmet prerequisite, owner and a concrete retry condition.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-v01-v02-grpc",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "c3bbb2a052236f36c765ec5b505c6177ed84adb61c67d3eaa3620e3356cc0daf",
    "queueName": "boot-v01-v02-grpc",
    "revision": 2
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
      "workspace": "foundation-domain-streams"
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
      "workspace": "built-in"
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

- **Brief ID:** `boot-v01-v02-grpc` · **Revision:** `2` · **Record kind:** `runnable`
- **Definition SHA-256:** `e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73` · **Predecessor:** `c3bbb2a052236f36c765ec5b505c6177ed84adb61c67d3eaa3620e3356cc0daf`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `3837bb0e2b0ea1947e0e100bc969ef759798f2ba`

Domain run boot-v01-v02-grpc landed at 3837bb0e2b0ea1947e0e100bc969ef759798f2ba.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | claude / claude-opus-5-6 (xhigh) | `e589c618-1e7` | $11.71 | `3837bb0e2b0e` |
| review | 1 | original | established | agy / gemini-4-neon (high) | `b470717c-c5c` | $2.60 | `3837bb0e2b0e` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `e589c618-1e7e-4b6d-9896-5ced6fa2c60e` | — |
| review | completed | new | phase-start | `b470717c-c5c0-4350-93a4-d5be4e40462b` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-23T02:44:44Z | — → 1 | created | Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962 | definition, body | One of five independent parts of the Boot V01-V10 brief, to try briefs side by side |
| 2026-12-23T07:38:45Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, settings.execution.memory, settings.origins.memory, settings.requestedEnvelope.memory | five runs side by side share the memory |
| 2026-12-23T09:18:07Z | 2 → 2 | review-notes | boot-v01-v02-grpc-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boot-v01-v02-grpc-review |
| 2026-12-23T09:25:59Z | 2 → 2 | result-recorded | brief_queue.py | result-recorded | Landed boot-v01-v02-grpc at 3837bb0e2b0ea1947e0e100bc969ef759798f2ba |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-23T09:18:07Z",
      "causalOrder": [
        "2026-12-23T09:18:07Z",
        "review-notes-boot-v01-v02-grpc-review-348fa79655a7"
      ],
      "eventId": "review-notes-boot-v01-v02-grpc-review-348fa79655a7",
      "kind": "review-notes",
      "reviewRun": "boot-v01-v02-grpc-review",
      "sha256": "348fa79655a7d8a74829cc6efa90e50804aeff3b92fabc498d3b35b76b579eb6",
      "text": "## Review & Fixer Notes\n\n- **Fixes applied:** None. Inspected `b1dedc72c398..c037b35ec5d9` (`d1f7a577b9fe`, `b97f288caba5`, `c037b35ec5d9`) against `briefs/accepted/boot-v01-v02-grpc.md`. Verified:\n  - `llm-dlc/tools/brief_queue.py` (`project_status` reading `watcher_root(root)`) and `llm-dlc/tools/test_project_routing.py` (`AsBriefed.test_a_leftover_queue_in_the_workspace_is_not_read`), plus `lib/tests/costs.json` registration (`python3 lib/tools/test_costs.py lint`: agree; `test_project_routing.py` and `test_project_pr.py`: pass; `brief_queue.py status` succeeds on both PRs in this workspace).\n  - Both plans (`project_plan.py check`), both callers, staged review/plan/receipt SHA-256s, job timings and peak memory, all 44/44 collected observations in `e6b5f7b18e42` against registered predictions, `itl/changes/2026/12/boot-grpc-mapped-in-process-name-9f89adcaaeda472d.md` (`change_log.py origin` and `doc_links.py --result`), and `python3 llm-dlc/tools/doc_links.py --changed` (218 guides, 0 unresolved links, 0 prompt errors).\n  - Slow tier and replays from base: `python3 lib/tools/test_costs.py run --changed --from b1dedc72c398 --slow` passed 198 of 200 Python test files (`jobs/test_readiness.py` passed on verified retry) and all replays (`python3 lib/tools/replay.py review --from b1dedc72c398`: 63 saved cases of 7 components agree).\n- **Notes / follow-ups:**\n  - Pre-existing loop-isolation test failures: `llm-dlc/tools/test_machine_budget.py` (`test_the_command_shows_the_limits_and_changes_them_with_a_line_in_the_log`) and `llm-dlc/tools/test_queue_order.py` (`test_a_filter_stop_flags_its_session_and_is_archived_never_released`) fail when invoked inside a loop run because `brief_queue.py machine` and `archive` enforce VF-045 without the tests stubbing `enclosing_loop()`. Unrelated to `b1dedc72c398..c037b35ec5d9` and already noted in `llm-dlc/loops/boot-v01-v02-grpc-results.md`; left untouched to keep review edits in scope.\n  - Watcher/user follow-ups already listed in `llm-dlc/loops/boot-v01-v02-grpc-results.md`: publication of staged reviews for `#52984` and `#52802` at landing, review of the prepared finding-confirmation request for `RC-4f6b74999f` (`~/.cache/in-the-loop/finding-confirmation/boot-v01-v02-grpc/request.json`), and eventual release of scratch allocation `af5238f725e840138e30b8dc1dcc0af7`."
    }
  ],
  "appliedEvents": {
    "ev-19647e5cdaf4b8c5": {
      "at": "2026-12-23T02:44:44Z",
      "kind": "created"
    },
    "ev-6dd45f2d5c4cbb98": {
      "at": "2026-12-23T07:38:45Z",
      "kind": "settings-change"
    },
    "land-bind-3430ea979284a6": {
      "at": "2026-12-23T09:25:59Z",
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "1-land",
        "3430ea979284a6"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-dce7d7f3e5a979": {
      "at": "2026-12-23T09:25:59Z",
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "1-land",
        "dce7d7f3e5a979"
      ],
      "kind": "runtime-binding"
    },
    "land-res-3430ea979284a6": {
      "at": "2026-12-23T09:25:59Z",
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "land-res-3430ea979284a6"
      ],
      "kind": "result-recorded"
    },
    "land-run-3430ea979284a6": {
      "at": "2026-12-23T09:25:59Z",
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "1-land",
        "3430ea979284a6"
      ],
      "kind": "run-recorded"
    },
    "land-run-dce7d7f3e5a979": {
      "at": "2026-12-23T09:25:59Z",
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "1-land",
        "dce7d7f3e5a979"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-24e9ae835c2054": {
      "at": "2026-12-23T07:40:17Z",
      "causalOrder": [
        "2026-12-23T07:40:17Z",
        "0-launch",
        "24e9ae835c2054"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-637d8c35441cda": {
      "at": "2026-12-23T09:08:51Z",
      "causalOrder": [
        "2026-12-23T09:08:51Z",
        "0-launch",
        "637d8c35441cda"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-24e9ae835c2054": {
      "at": "2026-12-23T07:40:17Z",
      "causalOrder": [
        "2026-12-23T07:40:17Z",
        "0-launch",
        "24e9ae835c2054"
      ],
      "kind": "run-recorded"
    },
    "launch-run-637d8c35441cda": {
      "at": "2026-12-23T09:08:51Z",
      "causalOrder": [
        "2026-12-23T09:08:51Z",
        "0-launch",
        "637d8c35441cda"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boot-v01-v02-grpc-review-348fa79655a7": {
      "at": "2026-12-23T09:18:07Z",
      "causalOrder": [
        "2026-12-23T09:18:07Z",
        "review-notes-boot-v01-v02-grpc-review-348fa79655a7"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-v01-v02-grpc",
  "changelog": [
    {
      "actor": "Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T02:44:44Z",
      "changes": [],
      "eventId": "ev-19647e5cdaf4b8c5",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "c3bbb2a052236f36c765ec5b505c6177ed84adb61c67d3eaa3620e3356cc0daf",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "One of five independent parts of the Boot V01-V10 brief, to try briefs side by side"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "identity.lineage.kind",
        "settings.execution.memory",
        "settings.origins.memory",
        "settings.requestedEnvelope.memory"
      ],
      "at": "2026-12-23T07:38:45Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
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
      "eventId": "ev-6dd45f2d5c4cbb98",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "newRevision": 2,
      "priorDefinitionSha256": "c3bbb2a052236f36c765ec5b505c6177ed84adb61c67d3eaa3620e3356cc0daf",
      "priorRevision": 1,
      "reason": "five runs side by side share the memory"
    },
    {
      "actor": "boot-v01-v02-grpc-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-23T09:18:07Z",
      "causalOrder": [
        "2026-12-23T09:18:07Z",
        "review-notes-boot-v01-v02-grpc-review-348fa79655a7"
      ],
      "changes": [],
      "eventId": "review-notes-boot-v01-v02-grpc-review-348fa79655a7",
      "eventRef": "boot-v01-v02-grpc-review",
      "kind": "review-notes",
      "newDefinitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "newRevision": 2,
      "priorDefinitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "priorRevision": 2,
      "reason": "Recorded pre-landing review & fixer notes from boot-v01-v02-grpc-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-23T09:25:59Z",
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "land-res-3430ea979284a6"
      ],
      "changes": [],
      "eventId": "land-res-3430ea979284a6",
      "eventRef": "land-res-3430ea979284a6",
      "kind": "result-recorded",
      "newDefinitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "newRevision": 2,
      "priorDefinitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "priorRevision": 2,
      "reason": "Landed boot-v01-v02-grpc at 3837bb0e2b0ea1947e0e100bc969ef759798f2ba"
    }
  ],
  "definitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-23T09:25:59Z",
        "land-res-3430ea979284a6"
      ],
      "consumedRevision": [
        "2026-12-23T09:25:59Z",
        "land-res-3430ea979284a6"
      ],
      "publicationState": [
        "2026-12-23T09:25:59Z",
        "land-res-3430ea979284a6"
      ],
      "resultRevision": [
        "2026-12-23T09:25:59Z",
        "land-res-3430ea979284a6"
      ],
      "status": [
        "2026-12-23T09:25:59Z",
        "land-res-3430ea979284a6"
      ],
      "summary": [
        "2026-12-23T09:25:59Z",
        "land-res-3430ea979284a6"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
    "consumedRevision": 2,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "3837bb0e2b0ea1947e0e100bc969ef759798f2ba",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boot-v01-v02-grpc landed at 3837bb0e2b0ea1947e0e100bc969ef759798f2ba."
  },
  "runs": [
    {
      "at": "2026-12-23T09:25:59Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "1-land",
        "3430ea979284a6"
      ],
      "client": "claude",
      "definitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "effort": "xhigh",
      "endedAt": "2026-12-23T08:49:31Z",
      "eventId": "land-run-3430ea979284a6",
      "landedRevision": "3837bb0e2b0ea1947e0e100bc969ef759798f2ba",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "runId": "boot-v01-v02-grpc",
      "session": "e589c618-1e7e-4b6d-9896-5ced6fa2c60e",
      "startedAt": "2026-12-23T07:40:17Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v01-v02-grpc/turns.jsonl",
        "unknownTurns": 0,
        "usd": 11.7066
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-23T09:25:59Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "pwkrwkuxrlpuopsztovypmyylmovwkmt",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "1-land",
        "dce7d7f3e5a979"
      ],
      "client": "agy",
      "definitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "effort": "high",
      "endedAt": "2026-12-23T09:20:09Z",
      "eventId": "land-run-dce7d7f3e5a979",
      "landedRevision": "3837bb0e2b0ea1947e0e100bc969ef759798f2ba",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "boot-v01-v02-grpc-review",
      "session": "b470717c-c5c0-4350-93a4-d5be4e40462b",
      "startedAt": "2026-12-23T09:08:51Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v01-v02-grpc-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 2.5987
      },
      "workspace": "foundation-domain-streams"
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
      "at": "2026-12-23T09:25:59Z",
      "attempt": 1,
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "1-land",
        "3430ea979284a6"
      ],
      "client": "claude",
      "definitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "effort": "xhigh",
      "eventId": "land-bind-3430ea979284a6",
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
      "landedRevision": "3837bb0e2b0ea1947e0e100bc969ef759798f2ba",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "e589c618-1e7e-4b6d-9896-5ced6fa2c60e"
      },
      "revision": 2,
      "run": "boot-v01-v02-grpc",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-23T09:25:59Z",
      "attempt": 1,
      "baseRevision": "pwkrwkuxrlpuopsztovypmyylmovwkmt",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:25:59Z",
        "1-land",
        "dce7d7f3e5a979"
      ],
      "client": "agy",
      "definitionSha256": "e61e4386b7aec0481dad1421dba19ab833510c7de4e3de399668fab7100b8e73",
      "effort": "high",
      "eventId": "land-bind-dce7d7f3e5a979",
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
      "landedRevision": "3837bb0e2b0ea1947e0e100bc969ef759798f2ba",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "agy",
        "session": "b470717c-c5c0-4350-93a4-d5be4e40462b"
      },
      "revision": 2,
      "run": "boot-v01-v02-grpc-review",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
