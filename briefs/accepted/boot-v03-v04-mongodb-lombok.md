---
format: durable-brief/v1
briefId: boot-v03-v04-mongodb-lombok
revision: 3
definitionSha256: 6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2
predecessor: 6deb3929908c75d8f3a9880333ac94b31b9a5a82aef2bdd5a808c5fd857d760e
recordKind: runnable
---

# Spring Boot V03–V04 · MongoDB connection text and Lombok metadata

**2 merged pull requests · 8 claims · spring-projects/spring-boot**

## Objective

What can a caller establish about two small corrections in Spring Boot, one in a rendered connection string and one in generated configuration metadata? An unchanged value can be the intended result. Check the public result, the state left behind and the closest plausible way a faulty implementation could pass a weaker assertion.

Each before-and-after result below is a prediction unless explicitly identified as an authoring check. Record each side separately.

| Case | Merged UTC | Target | PR | Behavior to check |
|---|---|---|---|---|
| [**V03**](#v03) | 2026-12-01 | `4.0.x` | [#53003](https://github.com/spring-projects/spring-boot/pull/53003) | Keep empty query options out of MongoDB connection strings |
| [**V04**](#v04) | 2026-12-01 | `4.0.x` | [#53001](https://github.com/spring-projects/spring-boot/pull/53001) | Keep Lombok’s static collections out of configuration metadata |

## Setup is finished

Both cases are ready, so this brief has no setup phase. They were prepared on 22 December 2026 in one setup that also covers eight other cases. Nothing needs to be fetched or built again. The setup page is `llm-dlc/loops/boot-v01-v10-organic-setup.md`, and the records are in `verification/setups/boot-v01-v10-organic/`.

Register this brief’s two cases. `--part` leaves the setup’s other cases alone:

```sh
python3 llm-dlc/tools/brief_queue.py project-register verification/setups/boot-v01-v10-organic/request.json --part --json
```

If this is refused, report the check it names. Do not change the index or the check to get past it. Then follow “Register and measure” in [the proof guide](../../llm-dlc/project-proof.md).

| Case | Level | Receipt in `verification/readiness/receipts/` | Upstream tests that fail on the parent |
|---|---|---|---|
| V03 | `tests-run` | `f3942e6c58a6a97c62a5dda724b260c91e9aae5c3c8fe9202b27a431fb2403ff.json` | 4 of 29: `databaseHasDefaultWhenNotConfigured`, `authenticationDatabaseCanBeConfigured`, `replicaSetCanBeNull`, `replicaSetCanBeBlank` |
| V04 | `tests-run` | `3fc6454a32a270f5c4ff3539723e4e4b4dca99178bfaeeed24473789fbb89b9e.json` | 1 of 10: `lombokDataProperties` |

Write each class path with `python3 jobs/classpath.py write RECEIPT` and these options:

| Case | Options |
|---|---|
| V03 | `--module module/spring-boot-mongodb` |
| V04 | `--module configuration-metadata/spring-boot-configuration-processor --module core/spring-boot`. For Lombok, the processor module with `--scope lombok` |

Know these before you start:

- **V03 leaves one landed test out.** `protocolCanBeConfigured()` needs a DNS query, and a job has no network. It failed the same way on both sides and the change does not touch it. The other 17 methods of the class ran. Say this in the results.
- **V03 changes a second text.** With an authentication database and no replica set, the parent’s option list starts with an empty string, so a separator comes before `authSource`. This is a reading of the source, not an observation. The claims below do not cover it. Add a row for it if it helps.
- **V04 keeps Lombok apart.** Lombok 1.18.48 has a closure of its own, so it can be on the compile class path in every run and alone on the processor path in the challenge.

## Work on its own

This brief stands alone. Other briefs may be working on other cases of the same setup at the same time. Do not wait for them, read their unfinished work or rely on their results.

- Leave `verification/setups/boot-v01-v10-organic/` unchanged. If a case needs a further task, ask for it in a setup request of your own named after this brief. Keep the same case label and pins, and name that request in the plan’s `sourceSetup`.
- Use this brief’s name for what you create: the batch and experiment `boot-v03-v04-mongodb-lombok-observations`, and the results page `llm-dlc/loops/boot-v03-v04-mongodb-lombok-results.md`.
- Fix a shared tool only where these two cases need it, and keep the fix small. Another brief may land a change to the same file first. Note other ideas on the results page.

## Evidence

Use the exact parent and merge commits in each section. Both merges have the submitted head as second parent. Keep the submitted head and the recorded target tip as provenance.

Record the compiler and observation JVM, module outputs, ordered class paths, resource origins and artifact digests on both sides. Use a separately compiled caller against each deployment. A changed dependency, overlay or fallback needs a stated evidence limit. A blocked prerequisite in one case should leave the other available.

V04 needs the Java compiler. The two cases share no fixture. Keep compilation and artifact discovery separate from runtime assertions.

Register each prediction, domain, falsifier and independent control before measuring. Retain exact callback and value order, exception type and cause, and post-failure state. Distinguish bounded proofs, finite JVM observations, source checks and open questions. A successful test, mock interaction or build supports only the property it observed. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

The [companion package](../../llm-dlc/loops/spring-boot-organic.zip) is optional background. Its `records/boot-v01-v10-organic/` folder has the claim register and the earlier-work lookup for ten cases. Use only the entries of this brief’s two cases. Where they differ, this brief is right.

<a id="v03" name="v03"></a>

## V03 · spring-projects/spring-boot#53003 — Keep empty query options out of MongoDB connection strings

With no replica set and no other options, Boot should render the database path without a trailing question mark. The driver can return the same database name for both spellings.

**Merged [#53003](https://github.com/spring-projects/spring-boot/pull/53003)** · 2026-12-01 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/e27cc0d10a1d2ae929429e8c0b690a74c4229078...aaae5bb09c4f38c0038c9390c1f51727cbd9ee04) · [Routing](#comparison-index)

Parent `e27cc0d10a1d2ae929429e8c0b690a74c4229078` → landed `aaae5bb09c4f38c0038c9390c1f51727cbd9ee04`

**Public scenario.** Start with `new MongoProperties()`, set host `db.example` and database `orders` and leave the URI unset. Pass it to `new PropertiesMongoConnectionDetails(properties, null)`. Call `getConnectionString()` on the details, then `getConnectionString()` on the returned MongoDB driver object for the original text. Also read `getDatabase()`, `getHosts()` and `getRequiredReplicaSetName()` in that order. Write `U` for `mongodb://db.example/orders`. Keep other option sources unset.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V03.1 · Intent | Leave the replica set unset. Read the exact string and parsed fields. | `U?` → `U`. Both give `orders`, the one-element host list `[db.example]` and a null replica set. | There are zero option pairs to introduce. Compare against the literal URI assembled from the supplied host and database. | A trailing delimiter on the merge, a missing path or a driver field inconsistent with the fixture. |
| V03.2 · Variation | Set only the replica set name to three ASCII spaces. | `U?` → `U`. The replica set remains null on both. | Whitespace-only text supplies no usable replica set name. The blank input and absence should have the same effect. | A whitespace option or a delimiter survives on the merge, or this input differs from absence. |
| V03.3 · Control | Set the replica set name to `rs0`. | Both give `U?replicaSet=rs0`, database `orders` and required name `rs0`. | One actual option requires a separator and the driver independently exposes the name. | A missing, doubled or misplaced delimiter, or a null or different required name. |
| V03.4 · Challenge | Keep the same details object. Obtain A with `rs0`, clear the name using `setReplicaSetName(null)` and obtain B. Reread A after B. Feed B’s text to `java.net.URI.create(...).getRawQuery()`. | On both, A keeps its first text and `rs0`. B loses the replica set on both. Its raw query is the empty string → null. | An empty query and an absent query have different URI representations. A captured driver object should preserve its earlier values while the next call sees the new properties. | A changes, B retains the old option, or the merged raw query is present even though the parsed replica set is null. |

**Alternative to distinguish.** The driver accepts the URI while the rendered text retains an empty query.

**Evidence and limits.** The report describes the dangling separator. The regression asserts raw text as well as driver fields for default and empty cases. The changed-properties history and the independent URI read are predictions. Checking only the parsed database cannot distinguish the two revisions. This case covers the no-option branch and one genuine option.

**Technical notes.** Use the Boot MongoDB module and its managed `org.mongodb` driver. [MongoProperties](https://github.com/spring-projects/spring-boot/blob/aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/module/spring-boot-mongodb/src/main/java/org/springframework/boot/mongodb/autoconfigure/MongoProperties.java) is mutable. Use the public adapter directly and keep the construction branch separate from an explicit URI. This requires no database connection.

**Earlier work and fixture.** `examples/615-boot-compose-postgres-database` pairs connection detail construction with a second reader. Use the MongoDB driver and a generic URI reader in place of JDBC. Keep the original text as well as parsed values.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/e27cc0d10a1d2ae929429e8c0b690a74c4229078/module/spring-boot-mongodb/src/main/java/org/springframework/boot/mongodb/autoconfigure/PropertiesMongoConnectionDetails.java) · [PropertiesMongoConnectionDetails.java](https://github.com/spring-projects/spring-boot/blob/aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/module/spring-boot-mongodb/src/main/java/org/springframework/boot/mongodb/autoconfigure/PropertiesMongoConnectionDetails.java) · [PropertiesMongoConnectionDetailsTests.java](https://github.com/spring-projects/spring-boot/blob/aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/module/spring-boot-mongodb/src/test/java/org/springframework/boot/mongodb/autoconfigure/PropertiesMongoConnectionDetailsTests.java) · [module/spring-boot-mongodb/build.gradle](https://github.com/spring-projects/spring-boot/blob/aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/module/spring-boot-mongodb/build.gradle)

**Primary Git blobs.** `03c1aabf44f5f7081b9dc7474343f89b6b377a47` → `263017d8bd5ca12194770d99f435a4f7d6da217b`

<a id="v04" name="v04"></a>

## V04 · spring-projects/spring-boot#53001 — Keep Lombok’s static collections out of configuration metadata

An IDE reading generated properties should offer the instance collection and the scalar, while omitting a class-wide default that has no instance getter.

**Merged [#53001](https://github.com/spring-projects/spring-boot/pull/53001)** · 2026-12-01 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2...d93dbb17cbffa7d5e76f27efcb7cd79a009250cd) · [Routing](#comparison-index)

Parent `9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2` → landed `d93dbb17cbffa7d5e76f27efcb7cd79a009250cd`

**Public scenario.** Compile one public `probe.Options` annotated with `@ConfigurationProperties("data")` and `lombok.Data` via `ToolProvider.getSystemJavaCompiler().getTask(...)`. Declare three private fields in order, a static final `List<String> defaults` initialized with `List.of("sample")`, a final `List<String> items` initialized with a fresh `ArrayList<>` and a mutable `String name`. Use a fresh output directory per compilation. Select only Boot’s `ConfigurationMetadataAnnotationProcessor` with `task.setProcessors` so that Boot reads the source annotations directly. Require `task.call()` to succeed. Parse `META-INF/spring-configuration-metadata.json` independently, preserving property array order. Record the `data` group, each full property name, `sourceType` and type. Below, names omit the common `data.` prefix. Each list has type `java.util.List<java.lang.String>` and `name` has type `java.lang.String`.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V04.1 · Intent | Compile the declared fixture and read the generated properties. | `[defaults, items, name]` → `[items, name]`. All entries belong to `probe.Options`. | A static list is shared by the class. The instance list can receive values through its getter and the scalar has a setter. | The merge still advertises `data.defaults`, loses a live property or changes its type. |
| V04.2 · Variation | Reverse only field declaration order to `name, items, defaults`. | Again `[defaults, items, name]` → `[items, name]` with the original types. | The same three fields have the same modifiers. The [metadata writer](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/main/java/org/springframework/boot/configurationprocessor/metadata/JsonConverter.java) sorts these non-deprecated keys by name. | The order follows declaration position or one entry appears twice. |
| V04.3 · Control | Remove only `static` from `defaults`, leaving it a final collection. | Both emit `[defaults, items, name]`, each exactly once. | The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability. | The merge suppresses the instance declaration as well or either list loses its generic argument. |
| V04.4 · Challenge | Compile the original source again in an isolated output directory with Lombok alone processing annotations. Load that class and use `Class.getMethod` for `getDefaults`, `getItems` and `getName` in sequence. Compare their presence with the Boot metadata from the first compilation. | Both Lombok runs give `[absent, present, present]`. The parent advertises one property with no accessor → the merge advertises exactly the two with getters. | The independently generated class establishes which accessors a consumer can actually invoke. | The class supplies `getDefaults`, lacks an expected getter or merged metadata disagrees with its public accessors. |

**Alternative to distinguish.** Disabling processing removes the unwanted entry but drops legitimate properties too.

**Evidence and limits.** Issue #52995 reports the extra entry for a static set. The regression compiles a [sample](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/test/java/org/springframework/boot/configurationsample/lombok/LombokSimpleDataProperties.java) with a test annotation. The public processor, reversed declarations and independent Lombok compilation are predictions. A missing property alone would also pass if processing never ran.

**Technical notes.** Use a full JDK with `jdk.compiler`, the original configuration processor JAR, Boot’s annotations and [managed Lombok 1.18.48](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/platform/spring-boot-dependencies/build.gradle). Put Lombok on the compile classpath in both runs. For the challenge use only its JAR on the processor path with `-proc:full`. Keep the processor path explicit and isolate compiler class loaders between revisions. The [public processor](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/main/java/org/springframework/boot/configurationprocessor/ConfigurationMetadataAnnotationProcessor.java) is invoked in process. No application startup is needed.

**Earlier work and fixture.** `examples/597-boot-gradle-incremental-descriptions` records generated metadata from compilation. Capture compiler inputs and the resulting resource separately. Use fresh outputs and explicit processor selection for this comparison.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2/configuration-metadata/spring-boot-configuration-processor/src/main/java/org/springframework/boot/configurationprocessor/TypeElementMembers.java) · [TypeElementMembers.java](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/main/java/org/springframework/boot/configurationprocessor/TypeElementMembers.java) · [LombokMetadataGenerationTests.java](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/test/java/org/springframework/boot/configurationprocessor/LombokMetadataGenerationTests.java) · [configuration-metadata/spring-boot-configuration-processor/build.gradle](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/build.gradle) · [Issue #52995](https://github.com/spring-projects/spring-boot/issues/52995)

**Primary Git blobs.** `28724d505a2e09b6a7bdfab747256ff08fa5c974` → `8d74d76dd271837de8787f21f2836f5fcba383ee`

## Comparison index

The subject ID belongs to its own comparison. Both cases target callers of the shipped Java API through `original-jvm`. Tests and documentation supply evidence of intent.

| Case | Subject ID | Route | Changed paths | Decision SHA-256 |
|---|---|---|---:|---|
| V03 | `subject-af0190bfc1b8` | `build-proof` | 2 | `69c7d87fa5d1171acda10ccd2b56c5e4dd73861c6eba78ad71cbb78338c0e63d` |
| V04 | `subject-af0190bfc1b8` | `build-proof` | 3 | `1c044211597d1a0051b592bc80899474dc5f71484657d3d70359f81f155d1453` |

## Stopping point

Account for both cases and all 8 rows. For each, state what was expected to change, what should stay fixed, the strongest result on each pin, the exact evidence path and anything unexamined. Preserve unexpected differences and unsuccessful controls. For a withheld case record the first unmet prerequisite, owner and a concrete retry condition.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-v03-v04-mongodb-lombok",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "6deb3929908c75d8f3a9880333ac94b31b9a5a82aef2bdd5a808c5fd857d760e",
    "queueName": "boot-v03-v04-mongodb-lombok",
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
      "workspace": "stream-2"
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

- **Brief ID:** `boot-v03-v04-mongodb-lombok` · **Revision:** `3` · **Record kind:** `runnable`
- **Definition SHA-256:** `6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2` · **Predecessor:** `6deb3929908c75d8f3a9880333ac94b31b9a5a82aef2bdd5a808c5fd857d760e`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `e2e866c5ec75f02cab07731e8e478783e652598c`

Domain run boot-v03-v04-mongodb-lombok landed at e2e866c5ec75f02cab07731e8e478783e652598c.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | claude / claude-opus-5-6 (xhigh) | `40969433-9db` | $7.41 | `e2e866c5ec75` |
| review | 1 | original | established | agy / gemini-4-neon (high) | `f0a94ab1-a23` | $1.97 | `e2e866c5ec75` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `40969433-9db9-4bd2-8687-1762e4da6ac9` | — |
| review | completed | new | phase-start | `f0a94ab1-a237-4ca6-98cc-887751dc3fb1` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-23T02:45:17Z | — → 1 | created | Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962 | definition, body | One of five independent parts of the Boot V01-V10 brief, to try briefs side by side |
| 2026-12-23T07:29:08Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, settings.execution.workspace, settings.origins.workspace | run beside the other four |
| 2026-12-23T07:39:01Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.memory, settings.origins.memory, settings.requestedEnvelope.memory | five runs side by side share the memory |
| 2026-12-23T09:11:44Z | 3 → 3 | review-notes | boot-v03-v04-mongodb-lombok-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boot-v03-v04-mongodb-lombok-review |
| 2026-12-23T09:21:04Z | 3 → 3 | result-recorded | brief_queue.py | result-recorded | Landed boot-v03-v04-mongodb-lombok at e2e866c5ec75f02cab07731e8e478783e652598c |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-23T09:11:44Z",
      "causalOrder": [
        "2026-12-23T09:11:44Z",
        "review-notes-boot-v03-v04-mongodb-lombok-review-9512d0277b97"
      ],
      "eventId": "review-notes-boot-v03-v04-mongodb-lombok-review-9512d0277b97",
      "kind": "review-notes",
      "reviewRun": "boot-v03-v04-mongodb-lombok-review",
      "sha256": "9512d0277b97c7b8e788932e528f926f1891b32207d5e5f16744af7c509b0e3e",
      "text": "## Review & Fixer Notes\n\n- **Fixes applied:** None. Reviewed `b1dedc72c398..97913dc69230` (`uwskrrvl` `59b754cda3da`, `zsxxnoyn` `97913dc69230`) against the brief, both `PublicCaller.java` files, both `plan.json` / `public/comparison.json` / `public/runtime.json` files, the staged reviews in `verification/.state/staged-reviews/`, the job receipts on `9a48eb9b25a2`, and `llm-dlc/loops/boot-v03-v04-mongodb-lombok-results.md`. All 36 original-JVM observations across the 8 brief rows and 10 added rows match their pre-registered predictions, all reported digests, timings, memory figures, and classpath counts match the collected receipts, `verification/setups/boot-v01-v10-organic/` is untouched, and no shared code was modified.\n  - Verification run:\n    - `python3 lib/tools/test_costs.py run --changed --from b1dedc72c398 --slow` — clean pass (14 of 14 test files, 270 executed, 0 skipped; 63 saved replay cases of 7 components agree).\n    - `python3 lib/tools/replay.py review --from b1dedc72c398` — 63 saved cases of 7 components agree (no differing replays, accepted answers, or removed tests).\n    - `python3 llm-dlc/tools/doc_links.py --from b1dedc72c398` — 218 guides scanned, 0 unresolved links, 0 prompt errors.\n- **Notes / follow-ups:**\n  - `llm-dlc/loops/boot-v03-v04-mongodb-lombok-results.md` (V04.8) and `verification/projects/spring-projects/spring-boot/53001/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2-d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/plan.json`: V04.8 observes a genuine side effect of `#53001` (hand-written instance accessors backed by static fields lose their Javadoc description and default value in generated metadata) and is registered as `Challenge` rather than `Remaining defect`, so the generated review does not flag it as a defect candidate. As noted on the results page, whether to report this upstream or re-register under `Remaining defect` in a successor assessment is left to the user.\n  - `verification/projects/spring-projects/spring-boot/53003/e27cc0d10a1d2ae929429e8c0b690a74c4229078-aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/public/caller/Recorder.java`: line 4 retains the Javadoc comment referencing \"U06 to U09 callers (EW-1 and EW-2 of the brief)\" because the file was reused byte-for-byte from Spring Boot `#52179` (`94c1a335194c`). Left untouched to preserve the byte-identical reuse and the registered job input digest."
    }
  ],
  "appliedEvents": {
    "ev-885b971fdfd266a6": {
      "at": "2026-12-23T02:45:17Z",
      "kind": "created"
    },
    "ev-90df825e33c15fc3": {
      "at": "2026-12-23T07:29:08Z",
      "kind": "settings-change"
    },
    "ev-9575838711441835": {
      "at": "2026-12-23T07:39:01Z",
      "kind": "settings-change"
    },
    "land-bind-c459bb963892fe": {
      "at": "2026-12-23T09:21:04Z",
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "1-land",
        "c459bb963892fe"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-d5827f44ea8760": {
      "at": "2026-12-23T09:21:04Z",
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "1-land",
        "d5827f44ea8760"
      ],
      "kind": "runtime-binding"
    },
    "land-res-c459bb963892fe": {
      "at": "2026-12-23T09:21:04Z",
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "land-res-c459bb963892fe"
      ],
      "kind": "result-recorded"
    },
    "land-run-c459bb963892fe": {
      "at": "2026-12-23T09:21:04Z",
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "1-land",
        "c459bb963892fe"
      ],
      "kind": "run-recorded"
    },
    "land-run-d5827f44ea8760": {
      "at": "2026-12-23T09:21:04Z",
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "1-land",
        "d5827f44ea8760"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-5c0bfee68d3892": {
      "at": "2026-12-23T07:40:22Z",
      "causalOrder": [
        "2026-12-23T07:40:22Z",
        "0-launch",
        "5c0bfee68d3892"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-ba6bffe5ae0a1f": {
      "at": "2026-12-23T09:06:53Z",
      "causalOrder": [
        "2026-12-23T09:06:53Z",
        "0-launch",
        "ba6bffe5ae0a1f"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-5c0bfee68d3892": {
      "at": "2026-12-23T07:40:22Z",
      "causalOrder": [
        "2026-12-23T07:40:22Z",
        "0-launch",
        "5c0bfee68d3892"
      ],
      "kind": "run-recorded"
    },
    "launch-run-ba6bffe5ae0a1f": {
      "at": "2026-12-23T09:06:53Z",
      "causalOrder": [
        "2026-12-23T09:06:53Z",
        "0-launch",
        "ba6bffe5ae0a1f"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boot-v03-v04-mongodb-lombok-review-9512d0277b97": {
      "at": "2026-12-23T09:11:44Z",
      "causalOrder": [
        "2026-12-23T09:11:44Z",
        "review-notes-boot-v03-v04-mongodb-lombok-review-9512d0277b97"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-v03-v04-mongodb-lombok",
  "changelog": [
    {
      "actor": "Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T02:45:17Z",
      "changes": [],
      "eventId": "ev-885b971fdfd266a6",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "ab59036424efd9cd0d26379e9fe200929306044d28e665faf59917c5cdf4566b",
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
      "at": "2026-12-23T07:29:08Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
        {
          "after": "stream-2",
          "before": "foundation-domain-streams",
          "field": "settings.execution.workspace"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.workspace"
        }
      ],
      "eventId": "ev-90df825e33c15fc3",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "6deb3929908c75d8f3a9880333ac94b31b9a5a82aef2bdd5a808c5fd857d760e",
      "newRevision": 2,
      "priorDefinitionSha256": "ab59036424efd9cd0d26379e9fe200929306044d28e665faf59917c5cdf4566b",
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
      "at": "2026-12-23T07:39:01Z",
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
      "eventId": "ev-9575838711441835",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "newRevision": 3,
      "priorDefinitionSha256": "6deb3929908c75d8f3a9880333ac94b31b9a5a82aef2bdd5a808c5fd857d760e",
      "priorRevision": 2,
      "reason": "five runs side by side share the memory"
    },
    {
      "actor": "boot-v03-v04-mongodb-lombok-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-23T09:11:44Z",
      "causalOrder": [
        "2026-12-23T09:11:44Z",
        "review-notes-boot-v03-v04-mongodb-lombok-review-9512d0277b97"
      ],
      "changes": [],
      "eventId": "review-notes-boot-v03-v04-mongodb-lombok-review-9512d0277b97",
      "eventRef": "boot-v03-v04-mongodb-lombok-review",
      "kind": "review-notes",
      "newDefinitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "newRevision": 3,
      "priorDefinitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "priorRevision": 3,
      "reason": "Recorded pre-landing review & fixer notes from boot-v03-v04-mongodb-lombok-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-23T09:21:04Z",
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "land-res-c459bb963892fe"
      ],
      "changes": [],
      "eventId": "land-res-c459bb963892fe",
      "eventRef": "land-res-c459bb963892fe",
      "kind": "result-recorded",
      "newDefinitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "newRevision": 3,
      "priorDefinitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "priorRevision": 3,
      "reason": "Landed boot-v03-v04-mongodb-lombok at e2e866c5ec75f02cab07731e8e478783e652598c"
    }
  ],
  "definitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-23T09:21:04Z",
        "land-res-c459bb963892fe"
      ],
      "consumedRevision": [
        "2026-12-23T09:21:04Z",
        "land-res-c459bb963892fe"
      ],
      "publicationState": [
        "2026-12-23T09:21:04Z",
        "land-res-c459bb963892fe"
      ],
      "resultRevision": [
        "2026-12-23T09:21:04Z",
        "land-res-c459bb963892fe"
      ],
      "status": [
        "2026-12-23T09:21:04Z",
        "land-res-c459bb963892fe"
      ],
      "summary": [
        "2026-12-23T09:21:04Z",
        "land-res-c459bb963892fe"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
    "consumedRevision": 3,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "e2e866c5ec75f02cab07731e8e478783e652598c",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boot-v03-v04-mongodb-lombok landed at e2e866c5ec75f02cab07731e8e478783e652598c."
  },
  "runs": [
    {
      "at": "2026-12-23T09:21:04Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "1-land",
        "c459bb963892fe"
      ],
      "client": "claude",
      "definitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "effort": "xhigh",
      "endedAt": "2026-12-23T08:36:24Z",
      "eventId": "land-run-c459bb963892fe",
      "landedRevision": "e2e866c5ec75f02cab07731e8e478783e652598c",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "runId": "boot-v03-v04-mongodb-lombok",
      "session": "40969433-9db9-4bd2-8687-1762e4da6ac9",
      "startedAt": "2026-12-23T07:40:22Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v03-v04-mongodb-lombok/turns.jsonl",
        "unknownTurns": 1,
        "usd": 7.4078
      },
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-23T09:21:04Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "zsxxnoynxkklyyrwmqzqwulukzmzlrtu",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "1-land",
        "d5827f44ea8760"
      ],
      "client": "agy",
      "definitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "effort": "high",
      "endedAt": "2026-12-23T09:17:33Z",
      "eventId": "land-run-d5827f44ea8760",
      "landedRevision": "e2e866c5ec75f02cab07731e8e478783e652598c",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "boot-v03-v04-mongodb-lombok-review",
      "session": "f0a94ab1-a237-4ca6-98cc-887751dc3fb1",
      "startedAt": "2026-12-23T09:06:53Z",
      "status": "established",
      "usage": {
        "source": "single-boot-v03-v04-mongodb-lombok-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 1.9709
      },
      "workspace": "stream-2"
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
      "at": "2026-12-23T09:21:04Z",
      "attempt": 1,
      "baseRevision": "wzqyrzvyywnyxlppuuqyvmvxsrwwkqyw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "1-land",
        "c459bb963892fe"
      ],
      "client": "claude",
      "definitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "effort": "xhigh",
      "eventId": "land-bind-c459bb963892fe",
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
      "landedRevision": "e2e866c5ec75f02cab07731e8e478783e652598c",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "40969433-9db9-4bd2-8687-1762e4da6ac9"
      },
      "revision": 3,
      "run": "boot-v03-v04-mongodb-lombok",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-23T09:21:04Z",
      "attempt": 1,
      "baseRevision": "zsxxnoynxkklyyrwmqzqwulukzmzlrtu",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T09:21:04Z",
        "1-land",
        "d5827f44ea8760"
      ],
      "client": "agy",
      "definitionSha256": "6f48c93a8723c36a5f8683b5408baad4627eb7b57d4b194707ef5c4ae71bb9b2",
      "effort": "high",
      "eventId": "land-bind-d5827f44ea8760",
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
      "landedRevision": "e2e866c5ec75f02cab07731e8e478783e652598c",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "agy",
        "session": "f0a94ab1-a237-4ca6-98cc-887751dc3fb1"
      },
      "revision": 3,
      "run": "boot-v03-v04-mongodb-lombok-review",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "stream-2"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
