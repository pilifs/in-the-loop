---
format: durable-brief/v1
briefId: durable-brief-records
revision: 3
definitionSha256: c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c
predecessor: null
recordKind: runnable
---

# 16 · Make a brief the durable record of its instructions, run settings and results

**When to run.** Immediately after [17 · Run a whole proof brief in one session per phase](17-one-session-per-brief-phase.md) lands, and before `09-2`, `11`, `18`, `12`, `13`, `14`, and `15`. Runs as the first Antigravity (`agy`) / Gemini 4 Neon `xhigh` product pilot in shared forked session `e8f44f09-b8e5-4866-bcdc-de8b1923af95` on the landed `develop` revision (with opposing-family Codex Astra 6.3 `max` pre-landing review). This is an authored implementation brief with no planning or dedicated setup phase. The header uses settings the existing queue already accepts (`holdAfter: yes` pauses the queue for operator review of the `agy` pilot before `09-2` starts). Incorporate Brief 17’s landed whole-brief phase states, preparation-only admission controls, frozen roster manifests and external-generation provenance receipts, the landed pre-landing review fixer phase (`review*` settings and `sessionHistory.review`, `svnwpprq`), and `agy` client bindings (`agent-sessions/<id>.json`) into the durable brief model, and reconcile with the landed canonical writer custody (`writer_runs.py`, `approvedBrief`, `.git/itl-writer-v1/run-inputs/<64-hex>`, N166 `e5a7f1e3803b`). Use this brief itself for the first live record.

**Outcome.** A maintainer who receives one Markdown file can see what was commissioned, which settings governed each phase, why they changed, and what actually ran. An operator can take a runnable copy to a clean checkout, preview the same plan and see exactly which host prerequisites remain. A completed brief can be passed to a colleague for review without access to the author’s queue database, chat or home directory.

## Start with a real discrepancy between copies

On the reviewed revision, the generated checksum brief explicitly named an Astra max parent session in prose. Its initial queue admission event recorded nine machine-readable settings, including that session, Opus high setup, `proofMode: as-briefed`, and disabled generation (later amended on 2026-12-09 to `proofMode: single-parent` and `prompt: aspirational-product`, and repointed off the VF-061 flagged `abaf5e8b` session on 2026-12-11). The earlier downloaded brief 12 called for a fresh domain session. These are different revisions of the instructions. The admission event establishes what was queued. Establish what actually launched from a start receipt (including per-attempt settings when a later leg overrides a failed leg’s model, as happened when Brief 17’s leg 1 recorded `gpt-6.3-astra` before leg 2 ran `gpt-6.2-astra`). Preserve all three distinctions when converting this case. [Admitted Markdown][generated] · [Admission event][admission] · [Generation handoff][generation]

Recheck the implementation at kickoff. Today, `brief_queue.py` copies the file, merges entry overrides with flat single-line `queue.KEY` fields and resolves the rest from kind, queue and built-in defaults. Family members have a separate precedence and freeze point. Run records capture selected phase fields. The generated-brief check demands a leading H1, and setup notes are written back into visible copies. Trace one authored and one generated brief end to end before choosing the file representation. Build on the existing resolvers, writer and receipts. [Settings and precedence][settings] · [Parser and run receipts][parser] · [Generated-file validation and copying][generator] · [Member settings][members] · [Setup handoff][setup]

## What must travel in the file

| Part of the Markdown record | Required content and behavior |
|---|---|
| Brief identity and instructions | Versioned format, stable brief ID, revision, predecessor, intent or family role, human-editable body and acceptance criteria. Preserve queue and family IDs across renaming, renumbering or moving the file. A generated child, an amendment to the same brief and a newly commissioned run have distinct lineage. A handoff-only document identifies its existing owner. |
| Executable settings | Store the full effective configuration of every applicable phase in the file. Include enabled or disabled phases, client, model, effort, session selection and handover, prompt text, proof mode, workspace, resources, limits, placement and post-run behavior. Cover member defaults, round/position overrides, fork lifetime, worker-view and dependency rules when applicable. Store each choice’s origin. Embed the selected template and inline overrides, preserving multiline text and placeholders. A template name, external sidecar or mutable defaults file alone cannot reproduce the instructions. |
| Runtime bindings | For a value known only at execution, store the selection rule and binding point. Record the actual resolved session or fork, phase, attempt, revision and launch receipt when available. Distinguish an inactive phase, a deferred choice, an unavailable prerequisite and missing historical evidence. Capture the requested budget or resource envelope and the host’s admission decision separately. Machine capacity, source grants, credentials, live budgets and queue holds stay under the receiving host’s authority. |
| Changelog | Start with creation or a documented legacy import. For every material change record the prior and new revision, UTC timestamp, actor or producing workflow, affected field or section, meaningful before/after values or text change, reason and supporting event. Include changes to scope, settings, prompts, setup handoff, child/round policy and result corrections. Preserve earlier entries and correct errors with a new entry. Historical details that cannot be recovered remain unknown. |
| Runs and results | State what was established, failed, stayed open or is still running. Give the scope and caveats, with stable links or identifiers for the run, revision, comparison, review and evidence. Distinguish original attempts, retries, imported results and pending publication. Report observed usage with its source when available. Store large proofs, logs and artifacts through the existing evidence path. |

For a new-format brief, the admitted Markdown revision is authoritative for instructions and configured settings. The queue dispatches that revision and receipts establish what occurred. Rebuilding a queue index or exporting a new copy must preserve those roles. Treat the table as a completeness contract. Derive the inventory from the supported queue settings, phase-launch arguments and member resolver on the landed revision. Add a regression that fails when a new executable setting can affect a launch without being represented in the durable format. Put the instructions and outcome where a person can find them in an ordinary Markdown viewer.

## Implementation and rollout

1. **Run one authored brief end to end.** Admit an authored brief, capture its fully resolved plan and provenance, start it through the normal watcher, and export the resulting Markdown. Give each admitted definition an immutable revision. Keep run history and delivery annotations separately identifiable within the file so adding a result does not change the definition an attempt consumed. Define exactly which bytes the digest covers and exclude its own field. A copied file with the same ID, revision and content must resolve to the existing brief. A different payload claiming the same immutable revision must surface a conflict.
2. **Make subsequent edits durable.** Route supported source amendments, queue setting changes, inline prompt changes, setup notes and generated-file handoffs through the same revision logic. An edit supplies its expected predecessor. A stale or concurrent edit must be reconciled without losing either change or the authored prose. Preserve the original digest in sealed views. A running attempt and later retries record the definition they actually used. An intentional settings change for a future attempt gets a visible revision. Changing ambient defaults alone must not silently alter an admitted durable plan. Give operators an explicit way to adopt updated defaults, preview the diff and record the reason.
3. **Support both inputs and operating states.** Handle authored Markdown, PR lists, product-planning handoffs, generated children and delegated rounds. Validate the version and all executable keys before dispatch. An unsupported version or misspelled setting should produce a field-specific error and zero starts. Validate a generated document’s H1 and PR coverage against the actual body after parsing its header. Preserve list-to-child linkage, byte checks, round seals, completed setup and spent generation. Continue to accept legacy flat headers and headerless briefs. Provide a read-only inspection/migration preview, then convert selected records from the evidence available. For legacy entries still running, preserve existing launch and default-resolution behavior until an explicit adoption boundary. Missing old facts are legitimate output. Avoid rewriting historical receipts or requiring the entire archive to migrate before use.
4. **Integrate with the event-driven writer.** Use the accepted commit, stable event IDs, durable custody, retry and publication interfaces delivered earlier in the queue. Explicitly reconcile Brief 16’s in-file delivery/results annotations and definition-only revision digest with `writer_runs.py` (`approvedBrief`, `brief_at`, `brief_file`, `replace_brief`) and `single_run.py`’s `.git/itl-writer-v1/run-inputs/<64-hex>` raw-file custody checks (N166 `e5a7f1e3803b`), so appending results or delivery annotations does not break canonical-writer launch verification when the writer is active; where the default host checkout has the canonical writer inactive, verify this integration on an isolated staging writer. The brief definition consumed at launch must already be durable. A result or log link can become available later. Applying the same event twice must produce one changelog/result entry. Delayed delivery must preserve causal order and any newer correction. An interrupted write must recover from the existing event and receipt. Keep remote publication and full-history scans off the commit and dispatch paths. Updating one brief should touch only that brief and the indexed events it needs.
5. **Make transfer and sharing ordinary operations.** Document the supported entry points for inspecting a file, seeing a revision diff, amending, exporting, checking portability, and explicitly queuing or resuming. Preview, import-for-inspection and opening a shared result have zero launch, release or spend side effects. A recipient with the same prerequisites can preview the pinned plan despite different local defaults. If a named session, tool or permitted artifact is unavailable, show the exact dependency. Record an intentional rebinding as an amendment. Distinguish a full runnable record from a shareable results copy whenever publication policy withholds executable or private fields. Preserve the source revision, result grades, withheld-field labels and approved evidence links in that copy. Enforce the existing worker-view and publication boundaries for private prompts, paths, traces and embargoed evaluator material, including older changelog values. [Round and view contract][workflow]

## Acceptance on real work

Use one fresh live path for the feature and the following retained examples for the other checks. Reconcile newer receipts at kickoff. Reuse paid planning, setup and historical proof work when testing their records.

| Case | Test and expected result |
|---|---|
| **Brief 16 itself** | Record its actual watcher/run identity and bootstrap revision. Through the supported path, amend a future instruction with a reason and exercise a conflicting stale edit in an isolated copy. Exercise at least one ordinary watcher dispatch or continuation after the feature lands and capture the revision it reads before execution. Use the next owed continuation of 16 if available, or one bounded authored smoke brief on the proof host. Publish the results against the consumed revision and label any bootstrap evidence recovered after launch. A second checkout can read its history and validate its settings. |
| **First-attempt evidence and continuous intake, briefs 04 and 07** | Exercise `previous` versus a fixed Fable session, different effort levels, the inherited member rule and 07’s historical family dependency used by old 08 (read from `queue.jsonl` and the December 9 `queue-journal/`, since old 08 was removed and `08-2` ran independently). Change defaults and queue order in an isolated checkout. Preview must retain the admitted settings and show which session is fixed, late-bound or unavailable. Read an earlier launch by its own revision. Repeat with an inline multiline prompt and verify its exact text survives export/import. |
| **Generated checksum follow-up, brief 12** | Use the committed child and its generation/admission events. Reconstruct the earlier fresh-session proposal and the admitted pinned session with their distinct sources. Mark any unverified launch as unknown. Exercise the supported generator-to-child handoff on a retained fixture, including H1 validation, setup notes and a repeated landing. Expect one logical child, one generation lineage and zero repeat generation jobs. |
| **Transfer-10 handoff and Kafka, briefs 14 and 15** | Round-trip the three Transfer-10 `schedule-cover-2` reassessments, sealed round 1/2 predecessors, the historical round-3 withdrawal on the `done` parent, and the subsequent standalone-family commissioning decision. Inspect twice with zero extra families, jobs or hold releases. For Kafka, pull a pre-decision snapshot from git history (`38bd739b89` / `5af6253766`, since `HEAD` already holds the December 9 assisted-only decision `3adf934445`), plus the assisted-only revision, and verify export/import preserves unresolved vs resolved operator choices without mutating study arms. |
| **A completed shareable result** | Use Spring Boot #51505 and the two-drive pilot. From the Markdown alone an independent reader can identify the cold-proof revision, eight passing outer jobs, five earlier failed attempts and the open service-account/timer handover. Resolve approved evidence links from a clean checkout. Delay publication, redeliver an event and rebuild the shared record. Expect the same logical history and result, one copy of each event and zero proof reruns. [Completed pilot][pilot] |

**Release gate.** Land the format, compatibility path, watcher integration and short operator reference on `develop`. Publish the runnable record for this brief and a shareable result for one completed case through the repository’s existing publication process. Include the exact inspect, diff, export and import-preview commands, source and result revisions, applicable evidence links, actual new starts and any historical gaps. A colleague should be able to explain which settings governed a chosen attempt and why its outcome changed using the exported file. That readback is the end-to-end acceptance check.

## Changelog

| Date (UTC) | Revision | Change |
|---|---|---|
| 2026-12-09 | 1 | Commissioned as post-queue brief 16. Initial scope covers in-file settings, revision history, results, compatibility and clean-checkout readback. |
| 2026-12-09 | 2 | Aligned frontmatter client/model/effort/session (`codex`, `gpt-6.2-astra`, `max`, `abaf5e8b-2258-41fb-b177-52fb6a14dcb7`) with the live queue entry. |
| 2026-12-12 | 3 | Replaced VF-061 flagged `abaf5e8b` frontmatter session, enabled `holdAfter: yes`, updated placement to run immediately after Brief 17 (incorporating 17's phase/external-generation model and reconciling with landed `writer_runs.py` / N166 raw-byte custody), and updated historical acceptance references for 04/07/12/14/15. |
| 2026-12-13 | 4 | Aligned frontmatter with the `agy` / `gemini-4-neon` `xhigh` product pilot (`e8f44f09-b8e5-4866-bcdc-de8b1923af95`) and added coverage of the landed pre-landing review fixer phase (`review*` settings, `svnwpprq`) and `agy` session bindings. |

[settings]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/tools/queue_settings.py#L18-L100
[parser]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/tools/brief_queue.py#L406-L430
[generator]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/tools/brief_queue.py#L2026-L2135
[members]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/tools/round_handoff.py#L482-L543
[setup]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/.claude/skills/orchestrate-run/setup.md#L46-L55
[workflow]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/project-proof.md#L55-L65
[generated]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/loops/proof-follow-ups-brief.md#L1-L9
[admission]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/loops/queue-journal/2026-12-09/20261209T123150.160928Z-8ffba565f5d6.json
[generation]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/loops/queue-journal/2026-12-09/20261209T123150.151086Z-2c8a5e85fd04.json
[pilot]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief-results.md

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {
    "familyParks": [
      {
        "at": "2026-12-09T13:18:19Z",
        "family": "durable-brief-records",
        "historical": true,
        "reason": "The brief's own 'When to run' (the user queued it 2026-12-09 ~13:17Z at the end): after the current 15-brief queue clears, including the transfer-10 handoff and the Kafka campaign's recorded disposition. Kafka is the last of the 15, and it is itself parked until the watcher records turn 14.",
        "until": {
          "landed": "apache-kafka-30-pr-project-affinity"
        }
      },
      {
        "at": "2026-12-11T14:12:34Z",
        "family": "durable-brief-records",
        "historical": true,
        "reason": "The user's queue order of 2026-12-11: 08-2, 17, 16, 09-2, lean-live-hardening-5, proof-follow-ups, proof-backlog-sweep, bau, the transfer-10 round-3 handoff, Kafka. Parked behind the entry before it, so it takes no free family turn early (the admission rule, N136).",
        "until": {
          "landed": "17-one-session-per-brief-phase"
        }
      }
    ]
  },
  "identity": {
    "briefId": "durable-brief-records",
    "family": {
      "key": "durable-brief-records"
    },
    "intent": "product",
    "lineage": {
      "copyPath": "llm-dlc/loops/16-durable-brief-records.md",
      "kind": "legacy-import",
      "sourcePath": "~/code/scripts/analysis/16-durable-brief-records.md"
    },
    "predecessor": null,
    "queueName": "durable-brief-records",
    "revision": 3
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
      "continueInline": false,
      "first": "Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational-product",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational-product.md",
      "templateSha256": "e86aca12b336281e47a37c5adc9fa11758e36fc5bc0355e029b6fd7eebad8229"
    },
    "review": {
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": false,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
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
      "templateSha256": "4d125a455e51c5d4f2b6060c615d0b8892d27cb3ccef7330b13c186abd4d5426"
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
          "bindingPoint": "admission",
          "rule": "fixed",
          "scope": {
            "client": "agy",
            "kind": "product"
          },
          "value": "e8f44f09-b8e5-4866-bcdc-de8b1923af95"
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
          "rule": "previous",
          "scope": {
            "reviewClient": "codex"
          },
          "value": "previous"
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
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "4f94725c16b51519abb505686aa8eb008d7ec67434b64e648050d15fcb77d721"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "holdAfter": "yes",
      "kind": "product",
      "memory": "20G",
      "placement": {
        "other": null,
        "position": "end"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "entry",
      "continue": "built-in",
      "cycles": "entry",
      "effort": "entry",
      "first": "built-in",
      "generate": "entry",
      "generateClient": "built-in",
      "generateCompactAt": "built-in",
      "generateEffort": "built-in",
      "generateKind": "built-in",
      "generateSession": "built-in",
      "generatedBrief": "built-in",
      "handover": "entry",
      "handoverCompactAt": "entry",
      "holdAfter": "entry",
      "kind": "entry",
      "memory": "entry",
      "model": "entry",
      "prompt": "entry",
      "proofMode": "entry",
      "review": "opposing family (kind product)",
      "reviewClient": "opposing family (kind product)",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "kind product",
      "reviewEffort": "opposing family (kind product)",
      "reviewFirst": "built-in",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "entry",
      "setup": "entry",
      "setupContinue": "built-in",
      "setupEffort": "kind product",
      "setupFirst": "built-in",
      "workspace": "entry"
    },
    "phases": {
      "domain": {
        "client": "agy",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "gemini-4-neon",
        "prompt": "aspirational-product",
        "proofMode": "single-parent",
        "session": "e8f44f09-b8e5-4866-bcdc-de8b1923af95"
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
        "client": "codex",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "max",
        "enabled": true,
        "handover": "compact",
        "model": "gpt-6.3-astra",
        "raw": {
          "client": "auto",
          "effort": "auto",
          "model": "auto"
        },
        "session": "previous"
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
      "memory": "20G",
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

- **Brief ID:** `durable-brief-records` · **Revision:** `3` · **Record kind:** `runnable`
- **Definition SHA-256:** `c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c`

### Runs and Results

**Status:** `running` · **Publication:** `pending-publication`

**A brief can now travel as one self-contained Markdown record carrying its identity, instructions, complete effective settings and origins, embedded multiline prompt templates, runtime bindings, append-only changelog, and runs/results.** Legacy flat `queue.KEY:` frontmatter and headerless briefs continue to work unchanged without bulk migration.

**Scope:** llm-dlc/loops/16-durable-brief-records.md

> Note: includes bootstrap evidence recovered after launch (labeled per entry below).

**Caveats and open items:**
- Bootstrap recovery: Bootstrap run durable-brief-records (leg 1 started 2026-12-13T02:30:47Z in forked agy session e8f44f09-b8e5-4866-bcdc-de8b1923af95 at base oowvtvtk/da9e9dfdec26) launched before durable-brief/v1 landed; bootstrap launch receipt and queue-journal start events were recovered from the watcher checkout after kickoff.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | running | agy / gemini-4-neon (xhigh) | `e8f44f09-b8e` | unknown | `oowvtvtkkuvt` |

**Evidence links:**
- [16-durable-brief-records-results.md](llm-dlc/loops/16-durable-brief-records-results.md) (`sha256:e5258466dd42`)
- [Operator reference](llm-dlc/durable-briefs.md) (`sha256:d55c1fe5a892`)
- [`llm-dlc/tools/durable_brief.py`](llm-dlc/tools/durable_brief.py) (`sha256:17ff52adfb1d`)
- [`llm-dlc/tools/test_durable_brief.py`](llm-dlc/tools/test_durable_brief.py) (`sha256:c6dd7da560dd`)
- [`brief_queue.py`](llm-dlc/tools/brief_queue.py) (`sha256:12f60245641b`)
- [`brief_records.py`](llm-dlc/tools/brief_records.py) (`sha256:ae4fd2a30bba`)
- [`queue_settings.py`](llm-dlc/tools/queue_settings.py) (`sha256:55941e344ca3`)
- [`queue_state.py`](llm-dlc/tools/queue_state.py) (`sha256:2ae143be1b18`)
- [`queue.schema.json`](llm-dlc/tools/queue.schema.json) (`sha256:151f6d7f771c`)
- [`single_run.py`](llm-dlc/tools/single_run.py) (`sha256:31763e24ffd3`)
- [`writer_runs.py`](llm-dlc/tools/writer_runs.py) (`sha256:6f40df8435e4`)
- [`proof_line.py`](llm-dlc/tools/proof_line.py) (`sha256:aeb666ff1a63`)
- [`brief_batch.py`](llm-dlc/tools/brief_batch.py) (`sha256:e3d88efde7e5`)
- [`batch_queue.py`](llm-dlc/tools/batch_queue.py) (`sha256:85a7994503f1`)
- [`ARCHITECTURE.md`](ARCHITECTURE.md) (`sha256:f647a1001fac`)

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | running | e8f44f09-b8e5-4866-bcdc-de8b1923af95 | phase-start | `e8f44f09-b8e5-4866-bcdc-de8b1923af95` | llm-dlc/loop-summaries/agent-sessions/attempts/e8f44f09-b8e5-4866-bcdc-de8b1923af95/001-20261213T023048Z-387376.given.json |
| review | deferred | previous | phase-start | `previous` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-09T13:17:24Z | 1 → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.client, settings.cycles, settings.effort, settings.generate, settings.handover, settings.handoverCompactAt, settings.holdAfter, set… | add (durable-brief-records) |
| 2026-12-09T13:17:26Z | — → 1 | created | Filip Stankovic | body, frontmatter | Queue the brief durable-brief-records |
| 2026-12-09T13:18:19Z | 1 → 1 | round-policy-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | family-parked | The brief's own 'When to run' (the user queued it 2026-12-09 ~13:17Z at the end): after the current 15-brief queue clears, including the tra… |
| 2026-12-09T23:58:54Z | 1 → 2 | source-amendment | Filip Stankovic | body, frontmatter | Fix generated product-brief prompt resolution and align pre-flight briefs |
| 2026-12-11T06:46:14Z | 2 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.session | set (durable-brief-records) |
| 2026-12-11T06:51:33Z | 2 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.session | set (durable-brief-records) |
| 2026-12-11T14:10:41Z | 2 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | move | move (durable-brief-records) |
| 2026-12-11T14:12:34Z | 2 → 2 | round-policy-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | family-parked | The user's queue order of 2026-12-11: 08-2, 17, 16, 09-2, lean-live-hardening-5, proof-follow-ups, proof-backlog-sweep, bau, the transfer-10… |
| 2026-12-12T21:51:27Z | 2 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.model | set (durable-brief-records) |
| 2026-12-12T22:26:07Z | 2 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.model | set (durable-brief-records) |
| 2026-12-12T23:54:25Z | 2 → 2 | settings-change | Agy conversation 14a706af-d22f-4639-ac68-c92e3b38a533 | settings.holdAfter, settings.session | set (durable-brief-records) |
| 2026-12-13T00:04:31Z | 2 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.model | set (durable-brief-records) |
| 2026-12-13T00:23:53Z | 2 → 2 | settings-change | Agy conversation 14a706af-d22f-4639-ac68-c92e3b38a533 | settings.client, settings.effort, settings.holdAfter, settings.model, settings.session | set (durable-brief-records) |
| 2026-12-13T01:09:00Z | 2 → 3 | source-amendment | Filip Stankovic | body, frontmatter | Align upcoming briefs and fix four blocking pipeline bugs |
| 2026-12-13T01:47:23Z | 3 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | family-unparked | family-unparked |
| 2026-12-13T01:47:23Z | 3 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | held | held (durable-brief-records) |
| 2026-12-13T02:30:47.520875+00:00 | 3 → 3 | settings-change | queue | transition | transition (durable-brief-records) |
| 2026-12-13T02:30:47Z | 3 → 3 | result-recorded | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | start | start (durable-brief-records) |
| 2026-12-13T03:20:25Z | — → 3 | legacy-import | brief_records.py reconstruct | definition, body | Reconstructed durable record from repository and queue history |
| 2026-12-13T03:20:25Z | 3 → 3 | bootstrap-recovery | Agy conversation e8f44f09-b8e5-4866-bcdc-de8b1923af95 | result-recorded | Bootstrap run durable-brief-records (leg 1 started 2026-12-13T02:30:47Z in forked agy session e8f44f09-b8e5-4866-bcdc-de8b1923af95 at base o… |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "bind-b9aa7e9ff8a027": {
      "at": "2026-12-13T02:30:48Z",
      "causalOrder": [
        "2026-12-13T02:30:48Z",
        "bind-b9aa7e9ff8a027"
      ],
      "kind": "runtime-binding"
    },
    "bootstrap-9dbc2678730c": {
      "at": "2026-12-13T03:20:25Z",
      "causalOrder": [
        "2026-12-13T03:20:25Z",
        "bootstrap-9dbc2678730c"
      ],
      "kind": "result-recorded"
    },
    "ev-32c3430960869c89": {
      "at": "2026-12-13T03:20:25Z",
      "kind": "legacy-import"
    },
    "git-2e21530a4204102a": {
      "at": "2026-12-09T23:58:54Z",
      "causalOrder": [
        "2026-12-09T23:58:54Z",
        "0-git-0002",
        "2e21530a4204"
      ],
      "kind": "changelog"
    },
    "git-538f0c2786a6f810": {
      "at": "2026-12-13T01:09:00Z",
      "causalOrder": [
        "2026-12-13T01:09:00Z",
        "0-git-0003",
        "538f0c2786a6"
      ],
      "kind": "changelog"
    },
    "git-df288f500130492f": {
      "at": "2026-12-09T13:17:26Z",
      "causalOrder": [
        "2026-12-09T13:17:26Z",
        "0-git-0001",
        "df288f500130"
      ],
      "kind": "changelog"
    },
    "jq-001863e7bc3bc2": {
      "at": "2026-12-13T02:30:47Z",
      "causalOrder": [
        "2026-12-13T02:30:47Z",
        "1-jq-0016",
        "jq-001863e7bc3bc2"
      ],
      "kind": "changelog"
    },
    "jq-120c6f5bbbf564": {
      "at": "2026-12-09T13:18:19Z",
      "causalOrder": [
        "2026-12-09T13:18:19Z",
        "1-jq-0003",
        "jq-120c6f5bbbf564"
      ],
      "kind": "changelog"
    },
    "jq-153f1b042104a9": {
      "at": "2026-12-13T02:30:47.520875+00:00",
      "causalOrder": [
        "2026-12-13T02:30:47.520875+00:00",
        "1-jq-0015",
        "jq-153f1b042104a9"
      ],
      "kind": "changelog"
    },
    "jq-3c40865895faba": {
      "at": "2026-12-12T23:54:25Z",
      "causalOrder": [
        "2026-12-12T23:54:25Z",
        "1-jq-0010",
        "jq-3c40865895faba"
      ],
      "kind": "changelog"
    },
    "jq-522353ffcbe25b": {
      "at": "2026-12-11T14:10:41Z",
      "causalOrder": [
        "2026-12-11T14:10:41Z",
        "1-jq-0006",
        "jq-522353ffcbe25b"
      ],
      "kind": "changelog"
    },
    "jq-6ea046cf018e2a": {
      "at": "2026-12-12T22:26:07Z",
      "causalOrder": [
        "2026-12-12T22:26:07Z",
        "1-jq-0009",
        "jq-6ea046cf018e2a"
      ],
      "kind": "changelog"
    },
    "jq-7e038dc2ea93a7": {
      "at": "2026-12-13T01:47:23Z",
      "causalOrder": [
        "2026-12-13T01:47:23Z",
        "1-jq-0013",
        "jq-7e038dc2ea93a7"
      ],
      "kind": "changelog"
    },
    "jq-a7b6afbc11794f": {
      "at": "2026-12-11T06:51:33Z",
      "causalOrder": [
        "2026-12-11T06:51:33Z",
        "1-jq-0005",
        "jq-a7b6afbc11794f"
      ],
      "kind": "changelog"
    },
    "jq-ababbb35488e06": {
      "at": "2026-12-13T00:04:31Z",
      "causalOrder": [
        "2026-12-13T00:04:31Z",
        "1-jq-0011",
        "jq-ababbb35488e06"
      ],
      "kind": "changelog"
    },
    "jq-bb099f7c51c8fe": {
      "at": "2026-12-13T01:47:23Z",
      "causalOrder": [
        "2026-12-13T01:47:23Z",
        "1-jq-0014",
        "jq-bb099f7c51c8fe"
      ],
      "kind": "changelog"
    },
    "jq-bfe04ab4c260d5": {
      "at": "2026-12-09T13:17:24Z",
      "causalOrder": [
        "2026-12-09T13:17:24Z",
        "1-jq-0002",
        "jq-bfe04ab4c260d5"
      ],
      "kind": "changelog"
    },
    "jq-ca2dbc3ca338c7": {
      "at": "2026-12-11T06:46:14Z",
      "causalOrder": [
        "2026-12-11T06:46:14Z",
        "1-jq-0004",
        "jq-ca2dbc3ca338c7"
      ],
      "kind": "changelog"
    },
    "jq-d8b1f3d302d332": {
      "at": "2026-12-11T14:12:34Z",
      "causalOrder": [
        "2026-12-11T14:12:34Z",
        "1-jq-0007",
        "jq-d8b1f3d302d332"
      ],
      "kind": "changelog"
    },
    "jq-e0f1205754b85c": {
      "at": "2026-12-12T21:51:27Z",
      "causalOrder": [
        "2026-12-12T21:51:27Z",
        "1-jq-0008",
        "jq-e0f1205754b85c"
      ],
      "kind": "changelog"
    },
    "jq-f04ce732d07522": {
      "at": "2026-12-13T00:23:53Z",
      "causalOrder": [
        "2026-12-13T00:23:53Z",
        "1-jq-0012",
        "jq-f04ce732d07522"
      ],
      "kind": "changelog"
    },
    "res-durable-brief-records-c00233255109": {
      "at": "2026-12-13T03:20:25Z",
      "causalOrder": [
        "2026-12-13T03:20:25Z",
        "res-durable-brief-records-c00233255109"
      ],
      "kind": "result-recorded"
    },
    "run-a0b945a10919d1": {
      "at": "2026-12-13T02:30:47Z",
      "causalOrder": [
        "2026-12-13T02:30:47Z",
        "run-a0b945a10919d1"
      ],
      "kind": "run-recorded"
    }
  },
  "briefId": "durable-brief-records",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.client",
        "settings.cycles",
        "settings.effort",
        "settings.generate",
        "settings.handover",
        "settings.handoverCompactAt",
        "settings.holdAfter",
        "settings.kind",
        "settings.memory",
        "settings.model",
        "settings.prompt",
        "settings.proofMode",
        "settings.session",
        "settings.setup",
        "settings.workspace"
      ],
      "at": "2026-12-09T13:17:24Z",
      "causalOrder": [
        "2026-12-09T13:17:24Z",
        "1-jq-0002",
        "jq-bfe04ab4c260d5"
      ],
      "changes": [
        {
          "after": "codex",
          "before": null,
          "field": "client"
        },
        {
          "after": "0",
          "before": null,
          "field": "cycles"
        },
        {
          "after": "max",
          "before": null,
          "field": "effort"
        },
        {
          "after": "none",
          "before": null,
          "field": "generate"
        },
        {
          "after": "compact",
          "before": null,
          "field": "handover"
        },
        {
          "after": "450k",
          "before": null,
          "field": "handoverCompactAt"
        },
        {
          "after": "no",
          "before": null,
          "field": "holdAfter"
        },
        {
          "after": "product",
          "before": null,
          "field": "kind"
        },
        {
          "after": "20G",
          "before": null,
          "field": "memory"
        },
        {
          "after": "gpt-6.2-astra",
          "before": null,
          "field": "model"
        },
        {
          "after": "aspirational-product",
          "before": null,
          "field": "prompt"
        },
        {
          "after": "single-parent",
          "before": null,
          "field": "proofMode"
        },
        {
          "after": "abaf5e8b-2258-41fb-b177-52fb6a14dcb7",
          "before": null,
          "field": "session"
        },
        {
          "after": "none",
          "before": null,
          "field": "setup"
        },
        {
          "after": "foundation-domain-streams",
          "before": null,
          "field": "workspace"
        }
      ],
      "eventId": "jq-bfe04ab4c260d5",
      "eventRef": "queue-journal:add:2026-12-09T13:17:24Z",
      "kind": "created",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 1,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 1,
      "reason": "add (durable-brief-records)"
    },
    {
      "actor": "Filip Stankovic",
      "affected": [
        "body",
        "frontmatter"
      ],
      "at": "2026-12-09T13:17:26Z",
      "causalOrder": [
        "2026-12-09T13:17:26Z",
        "0-git-0001",
        "df288f500130"
      ],
      "changes": [],
      "eventId": "git-df288f500130492f",
      "eventRef": "df288f500130492f14b5b2d75624175bc17abc64",
      "kind": "created",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 1,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": null,
      "reason": "Queue the brief durable-brief-records"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "family-parked"
      ],
      "at": "2026-12-09T13:18:19Z",
      "causalOrder": [
        "2026-12-09T13:18:19Z",
        "1-jq-0003",
        "jq-120c6f5bbbf564"
      ],
      "changes": [],
      "eventId": "jq-120c6f5bbbf564",
      "eventRef": "queue-journal:family-parked:2026-12-09T13:18:19Z",
      "kind": "round-policy-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 1,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 1,
      "reason": "The brief's own 'When to run' (the user queued it 2026-12-09 ~13:17Z at the end): after the current 15-brief queue clears, including the transfer-10 handoff and the Kafka campaign's recorded disposition. Kafka is the last of the 15, and it is itself parked until the watcher records turn 14."
    },
    {
      "actor": "Filip Stankovic",
      "affected": [
        "body",
        "frontmatter"
      ],
      "at": "2026-12-09T23:58:54Z",
      "causalOrder": [
        "2026-12-09T23:58:54Z",
        "0-git-0002",
        "2e21530a4204"
      ],
      "changes": [],
      "eventId": "git-2e21530a4204102a",
      "eventRef": "2e21530a4204102ae4b7cff5549fca6ea7ef81bf",
      "kind": "source-amendment",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 1,
      "reason": "Fix generated product-brief prompt resolution and align pre-flight briefs"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.session"
      ],
      "at": "2026-12-11T06:46:14Z",
      "causalOrder": [
        "2026-12-11T06:46:14Z",
        "1-jq-0004",
        "jq-ca2dbc3ca338c7"
      ],
      "changes": [
        {
          "after": "new",
          "before": "abaf5e8b-2258-41fb-b177-52fb6a14dcb7",
          "field": "session"
        }
      ],
      "eventId": "jq-ca2dbc3ca338c7",
      "eventRef": "queue-journal:set:2026-12-11T06:46:14Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "set (durable-brief-records)"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.session"
      ],
      "at": "2026-12-11T06:51:33Z",
      "causalOrder": [
        "2026-12-11T06:51:33Z",
        "1-jq-0005",
        "jq-a7b6afbc11794f"
      ],
      "changes": [
        {
          "after": "d338b519-2940-401f-ae58-7a6af38bc9dc",
          "before": "new",
          "field": "session"
        }
      ],
      "eventId": "jq-a7b6afbc11794f",
      "eventRef": "queue-journal:set:2026-12-11T06:51:33Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "set (durable-brief-records)"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "move"
      ],
      "at": "2026-12-11T14:10:41Z",
      "causalOrder": [
        "2026-12-11T14:10:41Z",
        "1-jq-0006",
        "jq-522353ffcbe25b"
      ],
      "changes": [],
      "eventId": "jq-522353ffcbe25b",
      "eventRef": "queue-journal:move:2026-12-11T14:10:41Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "move (durable-brief-records)"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "family-parked"
      ],
      "at": "2026-12-11T14:12:34Z",
      "causalOrder": [
        "2026-12-11T14:12:34Z",
        "1-jq-0007",
        "jq-d8b1f3d302d332"
      ],
      "changes": [],
      "eventId": "jq-d8b1f3d302d332",
      "eventRef": "queue-journal:family-parked:2026-12-11T14:12:34Z",
      "kind": "round-policy-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "The user's queue order of 2026-12-11: 08-2, 17, 16, 09-2, lean-live-hardening-5, proof-follow-ups, proof-backlog-sweep, bau, the transfer-10 round-3 handoff, Kafka. Parked behind the entry before it, so it takes no free family turn early (the admission rule, N136)."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.model"
      ],
      "at": "2026-12-12T21:51:27Z",
      "causalOrder": [
        "2026-12-12T21:51:27Z",
        "1-jq-0008",
        "jq-e0f1205754b85c"
      ],
      "changes": [
        {
          "after": "gpt-6.3-astra",
          "before": "gpt-6.2-astra",
          "field": "model"
        }
      ],
      "eventId": "jq-e0f1205754b85c",
      "eventRef": "queue-journal:set:2026-12-12T21:51:27Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "set (durable-brief-records)"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.model"
      ],
      "at": "2026-12-12T22:26:07Z",
      "causalOrder": [
        "2026-12-12T22:26:07Z",
        "1-jq-0009",
        "jq-6ea046cf018e2a"
      ],
      "changes": [
        {
          "after": "gpt-6.2-astra",
          "before": "gpt-6.3-astra",
          "field": "model"
        }
      ],
      "eventId": "jq-6ea046cf018e2a",
      "eventRef": "queue-journal:set:2026-12-12T22:26:07Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "set (durable-brief-records)"
    },
    {
      "actor": "Agy conversation 14a706af-d22f-4639-ac68-c92e3b38a533",
      "affected": [
        "settings.holdAfter",
        "settings.session"
      ],
      "at": "2026-12-12T23:54:25Z",
      "causalOrder": [
        "2026-12-12T23:54:25Z",
        "1-jq-0010",
        "jq-3c40865895faba"
      ],
      "changes": [
        {
          "after": "yes",
          "before": "no",
          "field": "holdAfter"
        },
        {
          "after": "previous",
          "before": "d338b519-2940-401f-ae58-7a6af38bc9dc",
          "field": "session"
        }
      ],
      "eventId": "jq-3c40865895faba",
      "eventRef": "queue-journal:set:2026-12-12T23:54:25Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "set (durable-brief-records)"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.model"
      ],
      "at": "2026-12-13T00:04:31Z",
      "causalOrder": [
        "2026-12-13T00:04:31Z",
        "1-jq-0011",
        "jq-ababbb35488e06"
      ],
      "changes": [
        {
          "after": "gpt-6.3-astra",
          "before": "gpt-6.2-astra",
          "field": "model"
        }
      ],
      "eventId": "jq-ababbb35488e06",
      "eventRef": "queue-journal:set:2026-12-13T00:04:31Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "set (durable-brief-records)"
    },
    {
      "actor": "Agy conversation 14a706af-d22f-4639-ac68-c92e3b38a533",
      "affected": [
        "settings.client",
        "settings.effort",
        "settings.holdAfter",
        "settings.model",
        "settings.session"
      ],
      "at": "2026-12-13T00:23:53Z",
      "causalOrder": [
        "2026-12-13T00:23:53Z",
        "1-jq-0012",
        "jq-f04ce732d07522"
      ],
      "changes": [
        {
          "after": "agy",
          "before": "codex",
          "field": "client"
        },
        {
          "after": "xhigh",
          "before": "max",
          "field": "effort"
        },
        {
          "after": "yes",
          "before": "yes",
          "field": "holdAfter"
        },
        {
          "after": "gemini-4-neon",
          "before": "gpt-6.3-astra",
          "field": "model"
        },
        {
          "after": "e8f44f09-b8e5-4866-bcdc-de8b1923af95",
          "before": "previous",
          "field": "session"
        }
      ],
      "eventId": "jq-f04ce732d07522",
      "eventRef": "queue-journal:set:2026-12-13T00:23:53Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 2,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "set (durable-brief-records)"
    },
    {
      "actor": "Filip Stankovic",
      "affected": [
        "body",
        "frontmatter"
      ],
      "at": "2026-12-13T01:09:00Z",
      "causalOrder": [
        "2026-12-13T01:09:00Z",
        "0-git-0003",
        "538f0c2786a6"
      ],
      "changes": [],
      "eventId": "git-538f0c2786a6f810",
      "eventRef": "538f0c2786a6f8100dbe526ecee995772e839e5c",
      "kind": "source-amendment",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 3,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 2,
      "reason": "Align upcoming briefs and fix four blocking pipeline bugs"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "family-unparked"
      ],
      "at": "2026-12-13T01:47:23Z",
      "causalOrder": [
        "2026-12-13T01:47:23Z",
        "1-jq-0013",
        "jq-7e038dc2ea93a7"
      ],
      "changes": [],
      "eventId": "jq-7e038dc2ea93a7",
      "eventRef": "queue-journal:family-unparked:2026-12-13T01:47:23Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 3,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 3,
      "reason": "family-unparked"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "held"
      ],
      "at": "2026-12-13T01:47:23Z",
      "causalOrder": [
        "2026-12-13T01:47:23Z",
        "1-jq-0014",
        "jq-bb099f7c51c8fe"
      ],
      "changes": [],
      "eventId": "jq-bb099f7c51c8fe",
      "eventRef": "queue-journal:held:2026-12-13T01:47:23Z",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 3,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 3,
      "reason": "held (durable-brief-records)"
    },
    {
      "actor": "queue",
      "affected": [
        "transition"
      ],
      "at": "2026-12-13T02:30:47.520875+00:00",
      "causalOrder": [
        "2026-12-13T02:30:47.520875+00:00",
        "1-jq-0015",
        "jq-153f1b042104a9"
      ],
      "changes": [],
      "eventId": "jq-153f1b042104a9",
      "eventRef": "fecb5c2f4d704b96a678a7dea95d7b84/0",
      "kind": "settings-change",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 3,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 3,
      "reason": "transition (durable-brief-records)"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "start"
      ],
      "at": "2026-12-13T02:30:47Z",
      "causalOrder": [
        "2026-12-13T02:30:47Z",
        "1-jq-0016",
        "jq-001863e7bc3bc2"
      ],
      "changes": [],
      "eventId": "jq-001863e7bc3bc2",
      "eventRef": "queue-journal:start:2026-12-13T02:30:47Z",
      "kind": "result-recorded",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 3,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 3,
      "reason": "start (durable-brief-records)"
    },
    {
      "actor": "brief_records.py reconstruct",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-13T03:20:25Z",
      "causalOrder": [
        "2026-12-13T03:20:25Z",
        "9-import"
      ],
      "changes": [],
      "eventId": "ev-32c3430960869c89",
      "eventRef": "llm-dlc/loops/16-durable-brief-records.md",
      "kind": "legacy-import",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 3,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Reconstructed durable record from repository and queue history"
    },
    {
      "actor": "Agy conversation e8f44f09-b8e5-4866-bcdc-de8b1923af95",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-13T03:20:25Z",
      "causalOrder": [
        "2026-12-13T03:20:25Z",
        "bootstrap-9dbc2678730c"
      ],
      "changes": [],
      "eventId": "bootstrap-9dbc2678730c",
      "eventRef": "bootstrap-9dbc2678730c",
      "kind": "bootstrap-recovery",
      "newDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "newRevision": 3,
      "priorDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "priorRevision": 3,
      "reason": "Bootstrap run durable-brief-records (leg 1 started 2026-12-13T02:30:47Z in forked agy session e8f44f09-b8e5-4866-bcdc-de8b1923af95 at base oowvtvtk/da9e9dfdec26) launched before durable-brief/v1 landed; bootstrap launch receipt and queue-journal start events were recovered from the watcher checkout after kickoff."
    }
  ],
  "definitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
  "results": {
    "bootstrapRecovered": true,
    "caveats": [
      "Bootstrap recovery: Bootstrap run durable-brief-records (leg 1 started 2026-12-13T02:30:47Z in forked agy session e8f44f09-b8e5-4866-bcdc-de8b1923af95 at base oowvtvtk/da9e9dfdec26) launched before durable-brief/v1 landed; bootstrap launch receipt and queue-journal start events were recovered from the watcher checkout after kickoff."
    ],
    "consumedDefinitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
    "consumedRevision": 3,
    "evidenceLinks": [
      {
        "approved": true,
        "label": "16-durable-brief-records-results.md",
        "path": "llm-dlc/loops/16-durable-brief-records-results.md",
        "sha256": "e5258466dd42927fcb1a5e4a6efba560414c07f096677179de6c8abdcfb50dfe"
      },
      {
        "approved": true,
        "label": "Operator reference",
        "path": "llm-dlc/durable-briefs.md",
        "sha256": "d55c1fe5a89297d841beeafa6c774460b37f91ce5e424d96b1f27adfc2fdd484"
      },
      {
        "approved": true,
        "label": "`llm-dlc/tools/durable_brief.py`",
        "path": "llm-dlc/tools/durable_brief.py",
        "sha256": "17ff52adfb1d96c12afea5e130e6688401f4146771c79f1b35e4182b589ae996"
      },
      {
        "approved": true,
        "label": "`llm-dlc/tools/test_durable_brief.py`",
        "path": "llm-dlc/tools/test_durable_brief.py",
        "sha256": "c6dd7da560dd373956064463edf447674750674819db062edfc92bb52838a654"
      },
      {
        "approved": true,
        "label": "`brief_queue.py`",
        "path": "llm-dlc/tools/brief_queue.py",
        "sha256": "12f60245641bcbece8e1c1900499f56065efb13906a05d1302ba74e738a1a474"
      },
      {
        "approved": true,
        "label": "`brief_records.py`",
        "path": "llm-dlc/tools/brief_records.py",
        "sha256": "ae4fd2a30bba79ddc90fc41a5f0deb94628e346def03c92d64ad16cc04097475"
      },
      {
        "approved": true,
        "label": "`queue_settings.py`",
        "path": "llm-dlc/tools/queue_settings.py",
        "sha256": "55941e344ca39e445fc6fabf161d705741a9bded45dad56c27ebf3a1cdad8f10"
      },
      {
        "approved": true,
        "label": "`queue_state.py`",
        "path": "llm-dlc/tools/queue_state.py",
        "sha256": "2ae143be1b182be066310819c8e034e2642acd336e4eaef018102a21f354fac7"
      },
      {
        "approved": true,
        "label": "`queue.schema.json`",
        "path": "llm-dlc/tools/queue.schema.json",
        "sha256": "151f6d7f771c7f37bec1b51ce853bbe5931c53fdc1203b0d75e9200731b0f70b"
      },
      {
        "approved": true,
        "label": "`single_run.py`",
        "path": "llm-dlc/tools/single_run.py",
        "sha256": "31763e24ffd302a9de5da6a2fcf34876997e11a3251e6bf6fbdb3dbd383ba51e"
      },
      {
        "approved": true,
        "label": "`writer_runs.py`",
        "path": "llm-dlc/tools/writer_runs.py",
        "sha256": "6f40df8435e4117b4ef4a3aecae246ae0281887c644c2cbf77b21731c3fb6db2"
      },
      {
        "approved": true,
        "label": "`proof_line.py`",
        "path": "llm-dlc/tools/proof_line.py",
        "sha256": "aeb666ff1a63b068ebb629188d55afc7f9eaffb63e08ab1886dcf1e7608bba50"
      },
      {
        "approved": true,
        "label": "`brief_batch.py`",
        "path": "llm-dlc/tools/brief_batch.py",
        "sha256": "e3d88efde7e585651e87ea35db2df7b1e2dbf9d2fe534665d93b73019ac43ae2"
      },
      {
        "approved": true,
        "label": "`batch_queue.py`",
        "path": "llm-dlc/tools/batch_queue.py",
        "sha256": "85a7994503f16446c3af4560d8faaa6ad0a32ba6be4bd32c6a4aa4b081c53516"
      },
      {
        "approved": true,
        "label": "`ARCHITECTURE.md`",
        "path": "ARCHITECTURE.md",
        "sha256": "f647a1001fac89c5bad7f8d4b01ef5deb2804d7dc3a5bf4e0d129e0c47da144c"
      }
    ],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": null,
    "scope": "llm-dlc/loops/16-durable-brief-records.md",
    "status": "running",
    "summary": "**A brief can now travel as one self-contained Markdown record carrying its identity, instructions, complete effective settings and origins, embedded multiline prompt templates, runtime bindings, append-only changelog, and runs/results.** Legacy flat `queue.KEY:` frontmatter and headerless briefs continue to work unchanged without bulk migration."
  },
  "runs": [
    {
      "at": "2026-12-13T02:30:47Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "oowvtvtkkuvtlpmxrqxxsmnlqnpyyqsy",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-13T02:30:47Z",
        "run-a0b945a10919d1"
      ],
      "client": "agy",
      "definitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "effort": "xhigh",
      "endedAt": null,
      "eventId": "run-a0b945a10919d1",
      "exitStatus": null,
      "landedRevision": null,
      "model": "gemini-4-neon",
      "phase": "domain",
      "receipts": [
        "llm-dlc/loop-summaries/agent-sessions/attempts/e8f44f09-b8e5-4866-bcdc-de8b1923af95/001-20261213T023048Z-387376.given.json",
        "llm-dlc/loop-summaries/agent-sessions/e8f44f09-b8e5-4866-bcdc-de8b1923af95.json"
      ],
      "runId": "durable-brief-records",
      "session": "e8f44f09-b8e5-4866-bcdc-de8b1923af95",
      "startedAt": "2026-12-13T02:30:47Z",
      "status": "running",
      "usage": null,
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
      "at": "2026-12-13T02:30:48Z",
      "attempt": 1,
      "baseRevision": "oowvtvtkkuvtlpmxrqxxsmnlqnpyyqsy",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-13T02:30:48Z",
        "bind-b9aa7e9ff8a027"
      ],
      "client": "agy",
      "definitionSha256": "c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c",
      "effort": "xhigh",
      "eventId": "bind-b9aa7e9ff8a027",
      "handover": {
        "basis": "no log of the session e8f44f09-b8e5-4866-bcdc-de8b1923af95 for ~/code/in-the-loop-foundation-domain-streams",
        "contextTokens": null,
        "did": "nothing",
        "session": "e8f44f09-b8e5-4866-bcdc-de8b1923af95",
        "setting": "compact",
        "threshold": 450000,
        "why": "the session's context is unknown"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "landedRevision": null,
      "launchReceipt": {
        "at": "2026-12-13T02:30:48Z",
        "client": "agy",
        "effort": "xhigh",
        "file": "001-20261213T023048Z-387376.given.json",
        "model": "gemini-4-neon",
        "path": "llm-dlc/loop-summaries/agent-sessions/attempts/e8f44f09-b8e5-4866-bcdc-de8b1923af95/001-20261213T023048Z-387376.given.json",
        "workspace": null
      },
      "model": "gemini-4-neon",
      "phase": "domain",
      "providerModel": "gemini-4-neon",
      "requestedSession": "e8f44f09-b8e5-4866-bcdc-de8b1923af95",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/e8f44f09-b8e5-4866-bcdc-de8b1923af95.json",
        "client": "agy",
        "forkOf": {
          "at": "2026-12-12T23:15:07Z",
          "by": "advisor, at the user's word (main:14 effort-policy agy session)",
          "folder": "~/code/in-the-loop",
          "session": "fd6bbba7-3c5e-4b01-941d-956b8a1d7291",
          "thread": "fd6bbba7-3c5e-4b01-941d-956b8a1d7291"
        },
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "e8f44f09-b8e5-4866-bcdc-de8b1923af95",
        "threadOrConversationId": "e8f44f09-b8e5-4866-bcdc-de8b1923af95"
      },
      "revision": 3,
      "run": "durable-brief-records",
      "selectionRule": "e8f44f09-b8e5-4866-bcdc-de8b1923af95",
      "state": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "bindingPoint": "phase-start",
      "client": "codex",
      "effort": "max",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "requestedSession": "previous",
      "selectionRule": "previous",
      "state": "deferred"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
