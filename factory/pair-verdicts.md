# Verify an ordinary Pairs review

This is an isolated rehearsal. The [review decision](../build/orchestration/pairs/pair-verdicts.toml) lives outside
the active declarations. No live command writes it and no current reader, close rule, hold or
permission depends on it. The [ordinary procedure](pairs.md#review-and-handoff) remains in force.

A reviewer who reports `reviewed` has finished a review. They may have found a blocker.
Only a fresh, unanimous, explicit `clear` lets the watcher **continue checking**. No answer
from this reader permits a landing. The watcher still needs current writer evidence, a preview,
applicable holds and independent authority.

## Supply independent evidence

The trusted reader constructs a [Target](../build/orchestration/pairs/rules/pair_verdicts.py) from a complete assignment
and the principal's immutable work edition. Never copy expected evidence from the decision
being checked. A list of observed responders cannot establish the required roster.

| Input | What it identifies |
|---|---|
| `repository` | 32 hex digits from the ITL identity of the shared Git repository |
| `team`, `round`, `phase` | Exact Pairs names for one ordinary review |
| `assignment`, `reviewers` | The worker's PairAssigned event and a nonempty, sorted tuple of all required reviewer assignment IDs |
| `base`, `revision` | Distinct full Git IDs of the reviewed range |
| `edition` | SHA-256 of the applicable frozen work edition. An unknown edition requires manual review |
| `handoffDigest` | SHA-256 of the worker's final report bytes |
| `series` | SHA-256 of the canonical final series receipt supplied by a trusted check reader |

The shared scope is `factory.base.refs.key(dict(team=team, round=round_name, phase=phase, base=base, edition=edition))`.
The gate supplies `expectedLine` separately. A line move needs a fresh assessment against that line.
It does not change the reviewed revision. The independent check reader must validate the actual
test run, its inputs, limits and completion before supplying the pin. The fixture uses invented
receipts and cannot certify a real run.

Encode these two private files with `factory.base.refs.encoded(value).encode()`, with no added newline.

- The series receipt contains only `version` (integer 1), `repository`, `base`, `revision`, `scope`,
  `run` (32 or 64 hex digits), `status` (`passed` or `failed`) and `complete` (boolean).
- The review details contain only `limitations` and `blockers`, each an array of nonempty strings.
  Keep explanations in these private files and the full review report. A limitation documents
  the extent of the work. Use `conditional` or `changes` for any condition still owed.

## Record the review

Use ordinary worker and reviewer rooms in the **same disposable repository**. The
[examples](test_pair_verdicts.py) exercise ordinary joins and status reporting, with
stand-ins for workspace location and readiness. The actual Git and jj scope check runs.
Here `target` is the independent Target above. `reviewer` and `worker` are Pairs instances.
The optional [adapter](../build/orchestration/pairs/pair_verdicts.py) is an explicit second step for the reviewer.

```python
from factory.services import pair_verdicts

review = reviewer.status("reviewed", target.phase, target.revision, target.base, review_file)
decision = pair_verdicts.record(
    reviewer, target, review, disposition="clear", series=series_file,
    details=details_file, request=operation_id, previous=previous_decision,
)
handoff = worker.status("handoff", target.phase, target.revision, target.base, worker_file)
result = pair_verdicts.read(worker, target, expected_line)
```

Allocate a fresh 64-hex operation ID per intended decision. Retry with the same ID and
inputs after a lost acknowledgment. Use `None` for the first predecessor. To supersede or
withdraw a decision, supply the latest decision ID for this reviewer assignment and a new
operation ID. The predecessor chain follows one reviewer assignment across phases. A retry
can recover a prior ID but cannot promote it above a later decision.
A crash between the two reviewer steps leaves a manual report.

The handoff may come first. Then its exact event ID is an input to the decision. When the
reviewer reports first, the exact worker report digest must already be known. Only the first
matching handoff in that uninterrupted interval can complete the evidence. A different
phase's old handoff cannot fill that role. A replacement of a matching handoff between
the review and the decision requires a new review. Resuming work, replacing an owner, moving a workspace, changing
the phase or changing the submission requires fresh review. An ordinary stop keeps the
report available.

## Read the result

Read at one Pairs head and sequence. Recheck immediately before relying on it. Verify the
current assignments against the independent roster, including owner and workspace generations.
The adapter checks recorders, links and private file contents. It does not interpret approving
words. The projection identifies the applicable handoff, reports, decisions and series by
reference. Responses carry counts and fixed reason codes. For an authorized private review,
`pair_verdicts.inspect(room, decision)` retrieves the report, details and series, including
superseded decisions. The original v1 reports retain their usual access paths.

| Disposition | Evidence | Next step |
|---|---|---|
| `clear` | Every current reviewer cleared the same exact series, complete and passed, with no open blockers | Continue only if `nextCheck` is true |
| `changes` | A reviewer requests correction | Return the finding to the worker |
| `conditional` | A reviewer left a condition open | Ask for a fresh explicit disposition after resolution |
| `withdrawn` | The latest decision explicitly withdrew clearance | Ask the reviewer before proceeding |
| `undecided` | At least one required reviewer has no decision, including v1-only evidence | Read manually or request a decision |
| `missing` | Incomplete roster, unavailable evidence, no current handoff or moving journal | Resolve the gap and read again |
| `stale` | A decision no longer covers the current scope, ownership or report | Request a new review |
| `conflict` | Decisions have incompatible predecessor links | Preserve the history for manual resolution |

For mixed answers inspect every response. All cases have `authorized=false`. Neither a gate
nor a collector should trust a projection supplied by a candidate or reuse one after its
head, series, assignment or writer inputs have changed.

## Proposed adoption sequence

1. Keep this experiment off. Verify the new reader against a copy of the intended forms using
   invented histories, including the v1-only case. A reader unable to read the additional
   kind must withhold an automatic result.
2. Separately, an operator would review the declaration, install it in the intended repository
   and register the kind with ITL. This requires its own authorization. Never migrate an old
   approval by parsing a report.
3. Equip the trusted reader with the complete roster, edition and verified final series.
   Introduce the optional reviewer step only after reader compatibility is established.
   The fixture trusts its local journal and principals. Live identity, custody and independent
   series verification still require integration checks.
4. A later activation decision belongs to the operator. Stopping the optional writer leaves
   the ordinary status and private evidence available. Preserve all earlier facts.

## Independent rehearsals

Review found a dependency on an earlier fixture's temporary directory in the first handoff
`413d671fad4b`. That revision was outside the writer line at `628b1e4b5d50`. A second
rehearsal in the same Python process could fail with a missing directory even when both
its reports were present. The [test](test_pair_verdicts.py) checks the two attachment
paths and repeats the operation with a cached directory that no longer exists.
Run `953a88e3e8c9463db6074091791cb7e9` reproduced both failures. The two decisions
and their four staging paths passed on `201edf1ee45d` in run `cbb18c20f8d9411aa6d584c286b696f7`.
Each validated document is now staged in the same notes folder as the review.
