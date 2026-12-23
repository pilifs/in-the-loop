> **Retired (2026-12-22, changes `lkvtvkxt`, `workkupu` and `zqpnmsmw`):** this page names `batch_queue.py`, `brief_batch.py` and `proof_line.py`, which are no longer in the repository. See [`llm-dlc/retired.md#whole-brief-mode`](../retired.md#whole-brief-mode) and [`llm-dlc/retired.md#assembly-line`](../retired.md#assembly-line) for what replaced them and the last commit that has them.
>
> **Retired (2026-12-23, the change after `ssrvqnzmukry`):** the commands of `brief_queue.py brief` shown below, except `review-notes`, are no longer in the repository. See [`llm-dlc/retired.md#brief-commands`](../retired.md#brief-commands).

# Durable brief records (`durable-brief/v1`)

**A brief can now travel as one self-contained Markdown record carrying its identity, instructions, complete effective settings and origins, embedded multiline prompt templates, runtime bindings, append-only changelog, and runs/results.** Legacy flat `queue.KEY:` frontmatter and headerless briefs continue to work unchanged without bulk migration. [Operator reference](../durable-briefs.md) · [Published runnable record for Brief 16](records/16-durable-brief-records-runnable.md) · [Published shareable result for Spring Boot #51505 / two-drive pilot](records/in-the-loop-proof-storage-two-drives-shareable.md)

## What landed

1. **Versioned format and definition-only custody (`durable-brief/v1` + `durable-brief-delivery/v1`)** in [`llm-dlc/tools/durable_brief.py`](../tools/durable_brief.py):
   - Six-field YAML frontmatter (`format`, `briefId`, `revision`, `definitionSha256`, `predecessor`, `recordKind`), human-editable Markdown body, collapsed immutable definition JSON (`<!-- durable-brief:definition:start -->` … `end`), and separately evolving human-readable + machine-readable delivery/results ledger (`<!-- durable-brief:delivery:start -->` … `end`).
   - `definitionSha256` hashes canonical `[normalized_body, canonical_definition_payload]`, excluding its own frontmatter field and the entire delivery/results block. Recording launches, runtime bindings, result summaries, or delayed publication events never alters `definitionSha256`.
   - Completeness contract regression in [`llm-dlc/tools/test_durable_brief.py`](../tools/test_durable_brief.py) verifies representation of all 36 `queue_settings.DEFAULTS` keys, `single_run.py` launch flags, `rounds.PHASE_FIELDS` member fields, Brief 17 whole-brief metadata, opposing-family `review*` settings, and `agy` session bindings (`agent-sessions/<id>.json`).
2. **Queue, watcher, and canonical writer integration** across [`brief_queue.py`](../tools/brief_queue.py), [`brief_records.py`](../tools/brief_records.py), [`queue_settings.py`](../tools/queue_settings.py), [`queue_state.py`](../tools/queue_state.py), [`queue.schema.json`](../tools/queue.schema.json), [`single_run.py`](../tools/single_run.py), [`writer_runs.py`](../tools/writer_runs.py), [`proof_line.py`](../tools/proof_line.py), [`brief_batch.py`](../tools/brief_batch.py), and [`batch_queue.py`](../tools/batch_queue.py):
   - Admitted `durable-brief/v1` entries pin settings under `settingsBy: "durable"`, keeping them immune to ambient `brief-kinds.json` or `queue["defaults"]` drift until explicit `brief adopt-defaults --reason "…"`.
   - Admission preserves `briefId`, `queueName`, and `family` across renames/moves; re-adding the same `(briefId, revision, definitionSha256)` resolves to the existing entry while a divergent payload claiming the same immutable revision raises a conflict. Non-runnable records (`shareable-result`, `handoff-only`), unsupported versions, misspelled keys, and tampered digests fail before dispatch with zero starts.
   - `brief_queue.py set`, `single_run.py notes`, `_mirror_review_notes`, and generated-brief handoffs route durable edits through predecessor-checked amendments and O(1) idempotent per-brief delivery hooks (no full-history scans or remote publication on commit/dispatch paths). Generated durable briefs validate their leading H1 and PR coverage against the parsed body.
   - `single_run.py` records per-leg `client`, `model`, `runs`, `effort`, `definitionSha256`, and `briefRevision` for durable briefs and whenever a later leg overrides a prior leg's model/effort/client (preserving the `verification/test_workflow_replay.py` baseline for unchanged legacy legs).
   - `writer_runs.py` (`freeze_entry`, `brief_at`, `replace_brief`) freezes and verifies canonical definition-only bytes for `durable-brief/v1` while keeping raw-byte custody for legacy briefs, verified end-to-end on an isolated staging canonical writer (`Outage`) including `.git/itl-writer-v1/run-inputs/<64-hex>` N166 checks.
3. **Operator CLI and shareable privacy/embargo export** in [`llm-dlc/tools/brief_records.py`](../tools/brief_records.py) (exposed as `brief_queue.py brief …`):
   - `inspect`, `diff`, `preview-migrate`, `export`, `export --shareable`, `amend` (with `--expected` and `--reconcile-base` 3-way reconciliation), `adopt-defaults`, `rebind`, `portability` / `import-preview`, `deliver`, and `sync-entry`.
   - `export --shareable` preserves `sourceDefinitionSha256`, `sourceRevision`, result grades, caveats, outer-job receipts, and approved evidence links while scrubbing executable prompts, fixed host session IDs (across settings, runtime rules, bindings, runs, and historical changelog entries), author home paths (`/home/…`, `~/…`), local traces (`agent-sessions/…`, `.claude/projects/…`), and unsealed `worker_view` `sealed.json` embargoed terms, listing every redaction under `withheld`.

## Published durable records and exact readback commands

| Published record | Brief ID | Revision | Record kind | `definitionSha256` | Source / result revision |
| --- | --- | ---: | --- | --- | --- |
| [`records/16-durable-brief-records-runnable.md`](records/16-durable-brief-records-runnable.md) | `durable-brief-records` | 3 | `runnable` | `c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c` | Base `oowvtvtk` / `da9e9dfdec26` (bootstrap leg 1 running; results page linked, `pending-publication` until landing) |
| [`records/in-the-loop-proof-storage-two-drives-shareable.md`](records/in-the-loop-proof-storage-two-drives-shareable.md) | `in-the-loop-proof-storage-two-drives` | 2 | `shareable-result` | `9554f8f3c804e17920e75cf005e5516f39a5b474eb54bdf9095fb86cbb0ea82c` (`sourceDefinitionSha256`: `33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10`) | Result `qpynomvo`; cold Spring Boot #51505 proof `db79d843d2c9`; 17/17 approved evidence links verified |

Run these exact commands from any clean checkout of the landed revision (all inspect, diff, and import-preview commands have zero launch, release, or spend side effects):

```sh
# 1. Inspect the published runnable record for Brief 16
python3 llm-dlc/tools/brief_queue.py brief inspect \
  llm-dlc/loops/records/16-durable-brief-records-runnable.md

# 2. Preview clean-checkout portability and missing host prerequisites (zero side effects)
clean=$(mktemp -d "${TMPDIR:?}/brief-16-clean-XXXXXX")
python3 llm-dlc/tools/brief_queue.py --root "$clean" brief import-preview \
  llm-dlc/loops/records/16-durable-brief-records-runnable.md

# 3. Inspect and verify the completed shareable Spring Boot #51505 / two-drive pilot copy
python3 llm-dlc/tools/brief_queue.py brief inspect \
  llm-dlc/loops/records/in-the-loop-proof-storage-two-drives-shareable.md
python3 llm-dlc/tools/brief_queue.py brief import-preview \
  llm-dlc/loops/records/in-the-loop-proof-storage-two-drives-shareable.md

# 4. Diff Kafka pre-decision (paired baseline+assisted, 5af6253766) vs assisted-only (3adf934445)
python3 llm-dlc/tools/brief_queue.py brief diff \
  llm-dlc/loops/apache-kafka-30-pr-project-affinity-brief.md \
  --from-rev 5af6253766 --to-rev 3adf934445

# 5. Re-export the shareable two-drives copy from the repository (idempotent logical history)
python3 llm-dlc/tools/brief_queue.py brief export \
  llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief.md \
  --shareable --output "$clean/two-drives-shareable.md"

# 6. Preview an amendment or ambient-defaults adoption without modifying the file
python3 llm-dlc/tools/brief_queue.py brief amend \
  llm-dlc/loops/records/16-durable-brief-records-runnable.md \
  --expected c002332551090558274d5d5a3f40f77996da6663b4a412a53585c19eddc3962c \
  --set effort=max --reason "Example preview amendment" --preview
python3 llm-dlc/tools/brief_queue.py brief adopt-defaults \
  llm-dlc/loops/records/16-durable-brief-records-runnable.md --preview
```

## Acceptance evidence on real work

All five real retained cases, the completeness contract, ordinary watcher dispatch smoke, and isolated staging canonical writer custody are exercised directly in [`llm-dlc/tools/test_durable_brief.py`](../tools/test_durable_brief.py) and via the CLI commands above:

| Case | Verified outcome and evidence |
| --- | --- |
| **Brief 16 itself** | Reconstructed from committed `llm-dlc/loops/16-durable-brief-records.md` (git revisions 1–3) plus watcher checkout queue/journal/run receipts (`durable-brief-records`, leg 1 started `2026-12-13T02:30:47Z` in forked `agy` session `e8f44f09-b8e5-4866-bcdc-de8b1923af95`, `gemini-4-neon` `xhigh`, `holdAfter: yes`, opposing-family `codex` / `gpt-6.3-astra` `max` review fixer, base `oowvtvtk`/`da9e9dfdec26`). Published runnable copy records all 20 chronological changelog entries (including real `before -> after` setting transitions across Dec 9–13) and labels bootstrap evidence recovered after launch (`bootstrapRecovered: true`). Isolated second-checkout readback validates `definitionSha256`, reports missing host `agy` session with exact `brief rebind` hint, amends with reason, and raises `ConflictError` on a conflicting stale edit. Ordinary watcher dispatch smoke (`brief_queue.py add` -> `step` -> `set --reason`) captures `definitionSha256` and `briefRevision` before launch. |
| **Briefs 04, 07 and old 08** | Committed `queue.jsonl` and Dec 9 `queue-journal/` verify 04 (`previous`, `xhigh`), 07 (fixed Fable session `2dca147d-9441-4ae8-ae79-418de6a68614`), and old 08 parked on 07 (`family-parked`, `until.landed: in-the-loop-continuous-merged-pr-verific`). Under altered local defaults (`codex` / `gpt-6.3-astra` / `max`) in an isolated checkout, `import-preview` retains admitted `claude` / `claude-fable-5-2` / `high` settings, distinguishes fixed vs late-bound sessions, flags unavailable host sessions, and preserves an inline multiline prompt verbatim across export/import. |
| **Generated Brief 12 & per-leg override** | Reconstructed from committed `llm-dlc/loops/proof-follow-ups-brief.md` and Dec 9 generation (`2c8a5e85fd04`) + admission (`8ffba565f5d6`) events, preserving distinct sources without fabricating unverified launches. Retained generator-to-child handoff fixture exercises H1 and PR coverage validation against the parsed durable body, setup-note amendment (`setup-handoff`), and idempotent repeated landing (one logical child, one lineage, zero repeat generation jobs). Per-leg model override fixture (`gpt-6.3-astra` leg 1 failed -> `gpt-6.2-astra` leg 2 succeeded, Brief 17 pattern) preserves both attempts distinctly. |
| **Transfer-10 & Kafka (Briefs 14 and 15)** | Round-trips Transfer-10's sealed rounds 1 and 2, withdrawn round 3 containing all three `schedule-cover-2` reassessments, and Brief 14's standalone-family handoff with zero extra families, jobs, or hold releases. Reconstructs Kafka pre-decision snapshot `5af6253766` (all transfer positions `["baseline", "assisted"]`) and resolved `3adf934445` (all transfer positions `["assisted"]`) from Git without mutating study arms; `brief diff --from-rev 5af6253766 --to-rev 3adf934445` displays the exact operator decision diff. |
| **Spring Boot #51505 / two-drive pilot** | Published shareable copy (`in-the-loop-proof-storage-two-drives-shareable.md`) surfaces cold-proof revision `db79d843d2c9`, 8 passing outer jobs, 5 earlier failed attempts, `$41.29` usage (`$41.2903` from `turns.jsonl`), and the open service-account/timer handover (`bash jobs/systemd/handover-proof-storage.sh 4b524250ce92`). All 17/17 approved evidence links verify by SHA-256 (`portable=True`, `runnable=False`, `sideEffects=none`). Leak audit confirms zero `/home/`, `~/`, `agent-sessions/`, or host session UUID strings anywhere in the file (13 explicit `withheld` entries). Duplicate delayed publication redelivery produces byte-identical output, one changelog entry, and zero proof reruns. |
| **Canonical writer custody (staging)** | Verified on an isolated `Outage` staging canonical writer (`writer_runs.freeze_entry`, `brief_at`, `replace_brief` + N166 `.git/itl-writer-v1/run-inputs/<64-hex>`): appending delivery events leaves canonical-writer custody checks passing (`brief_at` succeeds), tampering with body/definition fails immediately, and `replace_brief` advances custody to revision 2. |

## Verification, starts, and historical gaps

- **Automated verification:** `python3 lib/tools/test_costs.py run --changed` (ITL test run `be87102e507f4a5ab2b952a3bc79dd3c`) passed **120 of 120** affected suites (**2,328 tests executed, 0 failures, 0 skips**), including `test_durable_brief.py` (17 tests), `test_architecture.py` (6 tests), `test_brief_queue.py`, `test_brief_batch.py`, `test_review_phase.py`, `test_writer_runs.py`, and `verification/test_workflow_replay.py`. `python3 lib/tools/test_costs.py lint` exited 0 (`the tier tags, the sources and the inventory agree`) and `python3 llm-dlc/tools/retired.py check` exited 0 (0 problems).
- **Actual new starts:** **0** paid runs, model calls, or proof jobs were launched by this session. This work executed within the bootstrap run `durable-brief-records` leg 1 (`agy` / `gemini-4-neon` `xhigh`, session `e8f44f09-b8e5-4866-bcdc-de8b1923af95`, base `oowvtvtk` / `da9e9dfdec26`).
- **Historical gaps (explicitly preserved as unknown rather than fabricated):**
  - The default proof-host checkout has the canonical commit writer inactive (rolled back pre-admission on 2026-12-12); canonical writer integration was therefore verified on an isolated staging writer (`Outage`), as specified in Brief 16.
  - The earlier downloaded pre-git copy of Brief 12 that proposed a fresh domain session is not tracked in Git history; the committed generated brief (`proof-follow-ups-brief.md`) and Dec 9 admission/generation journal events are preserved with their distinct sources, and unverified launch records remain absent/unknown.
  - Four bootstrap launch journal rows and the `single-durable-brief-records` run receipt live in the watcher checkout (`~/code/in-the-loop`, uncommitted until landing); Brief 16's published runnable record explicitly marks this as `bootstrapRecovered: true`.
  - Brief 14 (`14-transfer-10-round-3-handoff.md`) is not yet queued in live `queue.json`, so its reconstructed record has no launch receipts.
  - The two-drive pilot's service-account/timer handover (`handover-proof-storage.sh 4b524250ce92`) was open at Brief 16's source-pilot completion (`qpynomvo`) and closed later in Brief 01; the shareable export truthfully reflects the pilot's completion state.
  - `llm-dlc/loops/16-durable-brief-records.md` itself was intentionally left in legacy frontmatter format in this commit so the running pre-landing watcher (still executing base revision `da9e9dfd` until this commit lands) can run its opposing-family review fixer and mirror `## Review & Fixer Notes` without format mismatch; the published runnable durable record sits at [`llm-dlc/loops/records/16-durable-brief-records-runnable.md`](records/16-durable-brief-records-runnable.md).

## Stopping point

The release gate for Brief 16 is met on this branch: the `durable-brief/v1` format, completeness contract regression, backward-compatible queue/watcher/canonical-writer integration, operator CLI, short operator reference ([`llm-dlc/durable-briefs.md`](../durable-briefs.md)), architecture update ([`ARCHITECTURE.md`](../../ARCHITECTURE.md)), published runnable record for Brief 16, and published shareable completed result for Spring Boot #51505 / two-drive pilot are implemented, verified across 120/120 affected test suites (2,328 tests, 0 skips) and clean-checkout readbacks, and ready for the watcher's pre-landing review and `holdAfter: yes` operator review before `09-2` starts. Live post-landing dispatch of a new durable brief on the host watcher and any future activation of the host canonical commit writer remain ordinary post-landing operations.
