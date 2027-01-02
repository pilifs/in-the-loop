# Durable brief records

A durable brief (`durable-brief/v1`) is one self-contained Markdown file carrying a brief's identity, lineage, instructions, complete effective run settings with origins, embedded multiline prompt templates, runtime bindings, append-only changelog, and runs/results. An ordinary Markdown viewer shows the authored instructions, outcome, run table, runtime bindings, and changelog directly; two collapsed JSON blocks hold the canonical immutable definition and the separately evolving delivery/results ledger.

## Review notes

A reviewer pipes one Markdown section to the delivery writer in the private workspace. Use the
workspace copy of the brief and the exact reviewer run name given in the review prompt.

```sh
python3 llm-dlc/tools/brief_records.py review-notes "$BRIEF" --run "$REVIEW_RUN" <<'NOTES'
## Review & Fixer Notes

- Checked the affected paths and found no fixes to apply.
- Escapes none
NOTES
```

Commit the updated file with the review. The writer appends a delivery annotation and changelog
entry without changing the approved definition. Repeating the same notes under the same run has
no effect. The queue skips a final cycle only if replaying the reviewer's notes accounts for
the whole brief change and any other changed files contain only generated traces. A change elsewhere
in the brief or a substantive fix goes back to the original domain session for one cycle.

For a defect, replace `none` with [record IDs](regressions/README.md), exact guards run and open gaps.
Use a single top-level `- Escapes` line. A substantive change without a fresh disposition surfaces as
`unclassified review change` for the author to check. A skipped or failed review stays unknown.

## Format and digest boundary

Each `durable-brief/v1` file has four parts in order:

1. **YAML frontmatter** with six scalar fields: `format: durable-brief/v1`, `briefId`, `revision`, `definitionSha256`, `predecessor` (`null` or 64-hex SHA-256), and `recordKind` (`runnable`, `shareable-result`, or `handoff-only`). The last two are copies for reading, made by [retired commands](retired.md#brief-commands). The queue refuses them.
2. **Authored Markdown body** — human-editable instructions, scope, and acceptance criteria.
3. **Immutable definition block** (`<!-- durable-brief:definition:start -->` … `<!-- durable-brief:definition:end -->`) — canonical JSON covering `identity`, `settings` (all four phases `generate`, `setup`, `domain`, `review`, `execution`, `origins`, `defaultsSnapshot`, `launchArgs`, `requestedEnvelope`), embedded `prompts`, `runtimeRules` and `withheld` labels. The format also keeps `generate`, `members`, `wholeBrief`, `dependencies` and `identity.family`, which belong to [retired workflows](retired.md). A new definition gives them fixed empty values, and an older one keeps its own.
4. **Delivery and results ledger** (`<!-- durable-brief:delivery:start -->` … `<!-- durable-brief:delivery:end -->`, schema `durable-brief-delivery/v1`) — human-readable summary tables plus machine-readable `runtimeBindings`, `changelog`, `runs`, `results`, `annotations`, and `appliedEvents`.

To reproduce `definitionSha256`, hash the concatenation of `durable-brief/v1\n`, the normalized body, `\n\0`, the definition as compact sorted-key JSON, and a final `\n`. Text uses UTF-8, with non-ASCII characters preserved. [The normalizer](../planning/briefs/durable_brief.py) converts line endings to LF, strips surrounding newlines and trailing spaces or tabs on each line, and ends a nonempty body with one LF. The frontmatter and the entire delivery block are outside this digest. Recording a launch or result leaves it unchanged.

## Domain ending

Declare [`queue.ending: open`](../briefs/README.md#open-ended-briefs-north-stars) in a submission or use `--set ending=open` at intake. A replacement body omits queue settings. The definition pins `settings.execution.ending`. An absent field means `bounded`, even after defaults adoption. Only an open domain carries `ending=open` in its launch record. Setup and review retain their limits.

An open domain reports `cycle.direction` from the brief and leaves `cycle.stoppingPoint` null. A results heading that claims a stopping point adds `agent-declared-stop` to `cycle.flags`. The watcher judges progress independently. Verbatim texts remain the author's own, so include the request for progress and a next direction in the brief.

## Verbatim product texts

For an ordinary product brief, add `--set prompt=verbatim` to an intake preview
or update. Supply both `first` and `continue` inline. Each must contain
`{brief}`, which expands to the approved brief path in backticks. The domain
gets the resulting text including whitespace, with no ownership paragraph,
review guidance or extra brief reminder. The loop leaves native subagent tools
at the client's defaults. Proof ownership, review and final phases stay unchanged.
Other launches keep their usual guidance and restrictions.

To replace an interrupted first domain launch, keep the queue held. The
selected `stop --now` receipt must be complete, the workspace clean at its
launch base, and the stopped session free of commits. This option covers
reviewed product entries whose only step was `domain-start`. It preserves
the brief body, previous run and queue position. Read text files directly
because shell command substitution removes trailing newlines.

```bash
args=(intake update NAME --restart-domain --set prompt=verbatim
      --reason "Use the supplied texts and allow native subagents")
for key in first continue; do
  IFS= read -r -d '' text < "$key.txt" || test -n "$text" || exit 1
  args+=(--set "$key=$text")
done
python3 llm-dlc/tools/brief_queue.py "${args[@]}"
```

Inspect `domainRestart.run`, `session=new`, both texts and the new revision.
Repeat the last command with `--confirm PREVIEW`. Confirmation starts nothing.
When authorized, resume the queue and use plain `brief_queue.py next`.
Follow the new run name it returns. Leave the interrupted run stopped.

## Early setup

`settings.execution.earlySetup` records permission to prepare a fully written brief before its turn. New definitions store `yes` or `no` in the digest. Earlier v1 records omit this field and keep their original digest, retained definition and admission metadata. The reader interprets that omission as `no`. No queue default, kind default or defaults adoption can opt a brief in.

For a reviewed entry use `brief_queue.py intake update NAME --set earlySetup=yes --reason "Independent setup"` and confirm its preview. A queued brief can be amended during advance preparation. The queue preserves the original attempt and rechecks whether the handoff still applies. `intake show NAME` reports that attempt separately from the foreground phase. [Early setup](early-setup.md) describes the limits, recovery and handoff rules.

### Adding a review after the domain stops

In the watcher checkout, wait for the domain's completion receipt and keep its
workspace clean. Do this **before** `next --finished`. A queue hold alone can
still allow a brief without review to land.

```sh
python3 llm-dlc/tools/brief_queue.py intake update NAME --set review=auto \
  --set holdAfter=yes --reason "Independent review before landing"
```

Inspect the review client, model, effort and head, then repeat the command
with `--confirm PREVIEW` using the returned preview digest. The watcher can
change review client, model, effort, session, cycles, handover, compaction
threshold and `holdAfter`. The position, authored text, embedded prompts,
definition digest and prior launches stay fixed. If the original definition
lacks a review prompt, the writer retains the default review template selected
at confirmation. The queue records the override and its reason separately.

An interrupted audit commit can be completed with `intake resume NAME`.
Confirmation starts nothing. Once the queue permits a launch,
`next --finished` starts the reviewer. A waiver still requires the separate
`waive-review` decision. Check `intake show NAME` for the effective settings
and their history.

## Commands

| Operation | Command from the repository root |
| --- | --- |
| Read a brief with its settings, revisions, runs and result | `/brief NAME`, or `python3 llm-dlc/tools/brief_queue.py intake show NAME` |
| Queue a durable brief | `python3 llm-dlc/tools/brief_queue.py add FILE` |
| Amend a queued brief's text, settings or position | `python3 llm-dlc/tools/brief_queue.py intake update NAME --set KEY=VALUE --reason "Why"` |
| Change one setting of an admitted entry | `python3 llm-dlc/tools/brief_queue.py set NAME KEY=VALUE --reason "Why"` |
| Compare two revisions of a brief | `jj diff --from REV1 --to REV2 FILE`. The changelog in the file lists each amendment's changes |

## Revisions, deduplication, and ambient defaults

- **Authoritative definition.** When a `durable-brief/v1` file is admitted via `brief_queue.py add`, the queue validates its schema version, all executable keys, and `definitionSha256` before writing anything. An unsupported version, misspelled key, tampered digest, or non-runnable record (`shareable-result` / `handoff-only`) fails with a field-specific error and zero starts.
- **Identity across moves and renames.** Admission preserves `identity.briefId` and `identity.queueName`. Re-admitting a moved or renamed copy with the same `(briefId, revision, definitionSha256)` resolves to the existing queue entry without creating a duplicate; a different payload claiming the same immutable `(briefId, revision)` raises a conflict error.
- **Immunity to ambient defaults drift.** Admitted durable entries set `settingsBy: "durable"` and carry their pinned settings and origins. Changing `llm-dlc/loops/brief-kinds.json` or `queue["defaults"]` never silently alters an admitted durable plan. To take a new default, set it on the entry, which makes a visible new revision.
- **Edits name what they change.** An amendment is made from one digest or revision number (`set --expected`) and is refused when that is no longer the current one.
- **Supported edit paths.** Queue setting updates (`brief_queue.py set`), setup handoff notes (`single_run.py notes` / `brief_queue.py notes`), and review fixer notes (`_mirror_review_notes`) route through the same revision and delivery logic.

## What stays with the machine

A brief file never transfers machine capacity, source grants, credentials, live budgets or queue holds. Every phase launch records the requested envelope and the host's admission decision separately. Intake refuses a brief that names a fixed session which this machine does not have, or one with a recorded policy stop. A late-bound session (`previous` or `new`) is chosen at launch.

## Legacy compatibility and canonical writer custody

Legacy `queue.KEY:` frontmatter briefs and headerless briefs remain fully supported without bulk migration. Running legacy entries keep their existing launch and default-resolution behavior until re-admitted as `durable-brief/v1`. Missing historical facts remain labeled `unknown` or `unknown-historical` rather than fabricated.

When the canonical commit writer (`writer_runs.py` and `single_run.py` N166 `.git/itl-writer-v1/run-inputs/<64-hex>`) is active, brief custody (`freeze_entry`, `brief_at`, `replace_brief`) freezes and verifies the canonical **definition-only** bytes of `durable-brief/v1` files (excluding the `delivery` block) while preserving raw-byte custody for legacy briefs. Appending run receipts, runtime bindings, or delayed results to a durable brief therefore never breaks canonical-writer launch verification, while any tampering with the body or definition fails verification immediately. Event delivery is idempotent by `eventId`, never lets a delayed older event overwrite a newer result, touches only the affected brief file, and keeps remote publication and full-history scans off the commit and dispatch paths.

## Implementation map

- [Format, digest, validation, amendment and delivery](../planning/briefs/durable_brief.py)
- [What a launch, a landing and a reviewer write into a brief](../build/orchestration/runs/brief_records.py)
- [Completeness contract, committed records read back, and canonical writer custody](tools/test_durable_brief.py)
- [Brief 16 results and published records](loops/16-durable-brief-records-results.md)
