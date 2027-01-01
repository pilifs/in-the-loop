# Standard observations, version 1

`itl-standard` owns the [record vocabulary](src/model.rs) and [default view](src/view.rs).
It depends on the journal and serialization. It uses no Git executable, native bridge or client SDK.

## Stable inputs

A repository occupies one stream with revision `itl-observations/v1` and one slot.
Every input is a JSON `Record` with integer `version` 1, a producer-assigned `id`, `source` and tagged `fact`.
For example, the [contract tests](tests/observations.rs) pin the bytes of a session record.

```json
{"version":1,"id":"0000000000000000000000000000000a","source":"Harness","fact":{"Session":{"agent":{"id":"0000000000000000000000000000002a","client":"Codex"}}}}
```

Record IDs have 32 lowercase hex digits. Producers must reuse the full record on retry.
Session, invocation and assertion handles are the record IDs that introduced them.
An agent ID labels a logical participant with a fixed client category. Reuse it deliberately across sessions.
Commit identity is the enclosing stream plus the full lowercase Git object name, 40 digits for SHA-1 or 64 for SHA-256.
Causal references name earlier accepted observations. The zero-based engine offset orders decisions. Wall time is only an observation.

| Fact | Source | Meaning and references |
|---|---|---|
| `Observed` | Git or Jj | Commit and ordered parent IDs, which can extend beyond local history |
| `Session` | Harness | Logical agent and Codex, Claude or Other client category |
| `Started` | Harness | Session, Unix milliseconds, optional observed base commit and optional 32-byte file SHA-256 |
| `Finished` | Harness | Invocation and exit code, signal or launch failure |
| `Gap` | Harness | An invocation has incomplete evidence even if its outcome arrives |
| `Linked` | Operator or Harness | Explicit session-to-commit assertion, many to many |
| `Withdrawn` | Same source as the link | Retraction of one assertion by ID |
| `Extension` | Extension | Integer topic, causal record ID and 32-byte commitment to external data |

A source labels the basis of an assertion. It provides no authentication.
An invocation missing a finish has an unknown outcome. A link is independent of command success.
The first record for an ID remains inspectable. A retry yields `Duplicate`, changed content yields `Conflict`.
Disagreement about ancestry, agent identity or terminal outcome is also a conflict.
Missing causes, invalid version or provenance, conflicts and opaque extension references appear with offset and ID in `View::issues`.
A missing cause must be corrected with a new record after the prerequisite. Replaying a retry cannot reorder history.
Extensions stay opaque and confer no standard conclusions. History never selects executable code.

## Replace a view

[`Archive`](src/lib.rs) journals the typed observations with unit state and no effects.
The archive pin covers the actual input bytes. It stays independent of a chosen reporting policy.
`project(&history, Index)` materializes the standard view with the engine's `Rule` interface.
Supply your own `Rule<Input = Record>` to change a projection, or wrap the existing transition as in [the failure counter](../local/examples/failures.rs).
Only a checked history reaches this call. Replay discards all requests.

Preserve v1 decoding, field order and rule encoding for existing histories.
Use a separate revision and reader for an incompatible change.
An unrecognized encoded variant fails decoding. Use an `Extension` commitment for optional facts that v1 readers can retain.
Test with `cargo test --manifest-path core/engine/Cargo.toml --locked -p itl-standard`.

## Explicit dependencies

The [workflow projection](src/workflow.rs) recognizes these optional invocation extension topics.
The v1 index still treats these as opaque. It can read the same archive without interpreting the declarations.
The extension cause is the invocation ID. The observation and extension must share a committed group.
The projection rejects a misplaced declaration, conflicting observations or multiple selected outputs.
Unrecognized topics stay outside this projection.

| Topic | With | Commitment |
|---|---|---|
| `0x49544c01` | Start | SHA-256 of the prefix, then the producer invocation ID |
| `0x49544c02` | Start | Same input followed by the 32 selected bytes of the producer's output digest |
| `0x49544c03` | Successful finish | Observed file SHA-256 |

The prefix is ASCII `itl-consumes/v1` followed by a zero byte. IDs are 16 bytes in big-endian order.
Only earlier committed completions resolve the first two references.
An unresolved reference leaves the consumer incomplete.
A consumer can depend on both bytes and context, even across different local sessions.
There is no implicit context edge, file ownership assertion or proof of consumption.

## Conversation predecessors

`continuation` emits a context dependency followed immediately by a marker with topic `0x49544c07`.
Both name the new start as cause. The marker commits to SHA-256 of ASCII `itl-conversation/v1`, a zero byte,
the context record ID and the previous invocation ID, each ID in big-endian order.
Only an earlier committed exit or signal qualifies. A missing marker leaves an ordinary dependency for replay.
A marker without its matching dependency or a second marker on one start invalidates the projection.
Older readers retain the ordinary edge and count the marker as opaque.

`Step.conversation.previous` appears once in `context`. An additional context declaration for that same ID sets
`also_used`, so a proposed split cannot drop both roles. Neither a session ID nor journal adjacency contributes a predecessor.
A workflow with conversation declarations exports as v4 and a trial with them on either side as v5.

## Bind an experiment at launch

A start can have one extension with topic `0x49544c08` and the SHA-256 of the exact
[experiment request](../cli/src/impact/request.rs). It must accompany its own start.
The v1 request is compact JSON with lexicographically sorted fields. The sorted arrays bind
the attempted replacements, edits, prices, additional files and protected outcomes at one journal head.
The request contains no paths, programs or permission. Keep the original request and its pin separately.
The workflow exports the optional `request` as lowercase hex. A marked step selects workflow v5, trial v6
or fresh comparison v3. Old histories retain their previous formats.

The same topic can bind a [supply request](../cli/src/impact/request/supply.rs).
Its allocation digest identifies the private proposal. The ordered attempts carry ID and file requirements and optional instruction digests.
Both request formats require the start to open its session in that group.
The request reader checks declarations separately from the presence of the marker.

## Revisit an earlier decision

`Workflow::at` rebuilds the observations visible at a committed group head.
`Workflow::at_with_view` returns the standard view of the same prefix with it, for a reader that needs both.
`Trial::read` verifies the parent and later boundary against the same checked history.
It returns the parent and only those later starts needed by the selected alternative, in start order.
`Trial::read_many` accepts several distinct alternatives. Every root must start in the suffix.
It returns the union of their prerequisites once, with the original denominator and excluded start count.
The CLI uses this rule for `impact --export --since PARENT --replace A --replace B` at the selected head.
The v4 export keeps the first root in `alternative` and the rest in `additional`. Single-root formats are unchanged.

The projection reports later updates to previously incomplete invocations separately. A new prerequisite cannot use such an update.
A later choice that still saw a parent candidate pending can use its start. The trial retains the parent's gap and omits that candidate's eventual arrival.
If another selected step requires the late completion, the whole trial is refused.
The projection refuses a later gap on a completed parent invocation.
The caller still checks independence, missing inputs and output equality before reusing any observation.

[Trial::fresh_starts](src/workflow/fresh.rs) checks a proposed correspondence between original turns
and new invocations, in original start order. It requires a separate later invocation for each separable link.
It compares the multiset of remaining context and file dependencies after mapping references between these turns.
Instruction hashes stay in the reader. Only their equality or absence crosses the export boundary.
A gap, failed launch or missing completion prevents a declaration match. File equality is reported independently.

## Decisions over a visible set

The [choice projection](src/workflow/pick.rs) recognizes one complete pick per committed group.
Each entry has topic `0x49544c04` and names a candidate start as its cause, in declaration order.
The seal has topic `0x49544c05` for earliest committed success or `0x49544c06` for first listed success.
Its cause is the first candidate and its record ID names the choice.
All entries and the seal carry SHA-256 of ASCII `itl-pick/v1`, a zero byte and compact serde JSON of the [Pick](src/workflow/pick.rs) in declaration order.
This includes the preceding journal head, the exact outcomes, zero-based finish group numbers, gaps and the selection.
A missing finish is pending at that boundary. Exit zero qualifies. A tie at the earliest rank stays unresolved.
The decision lists zero-based candidate positions. A gap affects support even if the exit code is known.

Use `Workflow::pick` under writer exclusion. Commit its `records` together before returning a decision.
Only already started invocations are candidates. Duplicate terminal deliveries retain their original rank.
A step now has an optional session. A pick step has no session or process outcome, and its context lists all the candidates.
The step's invocation field identifies the pick itself. Its output is the winning invocation's selected digest when available.
A consumer may use the selection value or just these bytes.
Earlier journal records keep their v1 encoding. Workflows and trials with choices export as v2 so an older analysis cannot silently miss a decision.

When a previously pending candidate completes, the workflow additionally exports its first terminal group and eligibility
under `arrivals`. The workflow schema becomes v3, as does a trial whose parent or selected evidence has these observations.
No new journal record is needed. A later projection cannot rewrite the sealed decision.
The [wait rule](../src/selection.rs) applies these observations only to the originally pending positions in the selected choice.
It uses the same zero-based group clock for both rejected and successful arrivals.
