# What broke after handoff

Before changing a component, look up its path with `python3 factory test escapes jobs/setup.py`.
Use `--search "shallow mirror"` to check the symptom or invariant too. An exact guard selector,
VF or record ID works in place of the path. `--changed` uses the working diff, or add `--from REV`
for a series. A path or selector under `engine/` or `core/engine/` finds the records of both places.
`--patterns` groups independent escapes and counts additional sightings separately.
Use `--full` or `--json` for evidence and open work. Link health and past demonstrations are shown separately.
The [VF-150 example](esc-9248288247824aef8feceefd20471776.json) also has a named check, `python3 factory test escapes VF-150`.

## Find a related failure

Add `--related` to a path or a changed scope when a review question might apply to other files.

```sh
python3 factory test escapes verification/experiments/older-proofs-again/again.py --related "home empty generated runner step"
python3 factory test escapes --changed --from "$base" --related esc-9bf6183f0053486bad3b53e1a9b6d3e4
```

The first example finds the [recheck](esc-9bf6183f0053486bad3b53e1a9b6d3e4.json) by path
and suggests the [release match](esc-76957f5e1d654eaa966e70b12e7606eb.json) in another component.
Trace the generated step to the files available under the runner's home. The release match
needed the runner's own mirror. The recheck needed declared inputs in isolation.

Exact results and their follow-ups stay separate from up to three suggestions. The reader uses the
local register. A record ID or VF supplies reference words, symbols, invariant and explicit links.
Links rank first, then shared symbols, then equal invariants. Word matches ignore case, common
words and simple plural endings. Three shared terms qualify. Two qualify if at least one occurs
in at most 2% of the records or at most eight records, whichever is greater. More shared words
rank higher, with rarer words and then record ID breaking ties. The `miss` category adds no weight.

Treat each suggestion as a question for review. Check the classification, first failure, evidence
and fix before comparing support. Explicit copies and corrections stay together, as do records with
the same original revision, evidence and symptom. A later sighting gives no extra vote. Related
failures can need different fixes. If two suggestions share a first-failure revision and evidence,
the reader flags the overlap. Check the original observations before counting independent failures.

Use `--full` for the complete records or `--json` for `records`, `needsWork`, `suggestions` and
`registerIssues`. An incomplete register returns 1 and keeps readable matches. Follow one ID with
`python3 factory test escapes ID --needs-work --full`. Both that view and `--related` use metadata
even for VF-150. Neither runs a guard or a replay.

## Reconcile at handoff

Run `python3 factory test escapes --needs-work --changed --from BASE --full`. Omit
`--changed --from BASE` for the whole collection. The view is read-only, including for VF-150.
The JSON `needsWork` list names outstanding IDs. `followUp` explains each decision, including
settled records. Check `changedIds` even when the review note says `- Escapes none`.
Keep an earlier review comment in the review notes. Count only a confirmed escape after handoff.

After a run, compare the records you care about in one read-only report.

```sh
python3 factory test compare ID ID --run RUN_ID --rev COMMIT
```

Give one or more exact `esc-` IDs, the run's 32 hex digits and at least 12 hex digits of the Git commit.
Each ID appears once, in request order. The first lines count outstanding records and results by
record and selector. Two records sharing a quick test each get its result. Each slower test still needs
its own match. Use `--full` for every condition and selector or `--json` for the resolved revision, tree,
`records`, `needsWork`, `missing` and `withoutGuards`.

One comparison reads the current test inventory at the first eligible test
guard. All requested records use that same input, including a read error.
Each record keeps its own source and marker checks. The inventory at the
requested commit is checked separately. A later call reads current files
again. See the [read counts](../loops/guard-inputs-results.md).

The guard check reads each requested attempt once per assessment and
checks each reference separately. Only the active target's attempts are
kept together. A later call reads the evidence again. The named-test
view still reads attempt details independently. See the
[attempt comparison](../loops/guard-attempts-results.md).

Read `followUp` and `demonstrated` as in the current register's `--needs-work` view. Read `execution`
as in [the exact guard check](#link-a-guard) for that record and selector. A broken link can prevent
verification of that record. A changed definition affects the selectors that depend on it. A missing
receipt or uncovered tree gives no guard a match. The summary and JSON `problem` field show a shared
receipt failure even if none of the records has a guard. Exit 0 means every requested record had guards and
all matched. Missing records, records without guards and incomplete matches return 1.
Even a match cannot establish authorization or which branch inside a test ran. The owner still checks
the recorded condition and supplies confirmation. This command starts no test or replay, including for VF-150.

- A minimal report awaits classification. Leave a dispute as `disputed` or `unknown`. For an
  escape, link a guard or record the `gap`, `owner`, `next` and `settledBy` together. Name one
  owner of the first shared failure. Append later sightings to that ID.
- Record the `fix` once committed. For each guard supply its own claim, control and
  [demonstration](#link-a-guard). An overall comparison cannot establish that every test
  detects the fault. Keep operational confirmation separate. Add `confirmedBy` with a public
  Markdown reference once the stated condition has been observed.
- `stage` says where the fault was found. Optional `submitted`, `firstFailure` and `integrated`
  give the submitted commit, the first observed faulty commit and a known integrated revision
  containing the fault. Use full Git IDs. Keep the original `head` and the first failure intact.
  Record `landedAtDetection` as `yes` or `no` only with a `landingEvidence` page and known
  `firstFailure`. A yes also needs `integrated`. A later fix or merge cannot supply this answer.
  A reported faulty version equal to the fix or containing it is unusable. Missing objects,
  failed ancestry checks and unresolved references leave the fact unknown. Use repository-relative
  Markdown paths with current heading fragments. For a whole page omit the `#` too.

## Choose a strategy

For new or substantially changed factory behavior, check `python3 factory test strategy PATH --full`.
Name each claim separately. Save a [replay](../../lib/README.md#replays) or explain the precise
blocker and name the test covering the gap. A tier tells you when the test runs. An unreviewed
test still needs a decision about what it establishes.

1. Read observations once, before the decision. Give the production rule plain inputs including
   time and order. Return the decision and intended effects as data. Only the live caller acts.
2. Save the smallest safe input. If the original record omits a fact, use an explicitly synthetic
   case and name the missing fact. Justify the expected answer independently. Check intermediate
   decisions, effect order and final state, including a duplicate or restart where relevant.
3. Keep a separate check of each effect that replay assumes. For example, [setup waits](strategies/setup-wait.json)
   replay settlement while a client test checks the environment and lock lifetime. A passing proxy
   or saved JVM call leaves a [fresh solver verdict](strategies/checker-conformance.json) unverified.

Keep a small `strategies/ID.json` per behavior with `id`, `behavior`, `paths` and `claims`.
Link an escape with `"strategy": "ID"`. Each claim gives a `strategy`, a `claim` and exact `tests`
using the [selectors below](#link-a-guard). A shared claim can override fields in `exceptions`
keyed by selector. Include a `blocker` on the behavior if it lacks a replay. Every other check
needs a `reason` and a distinct `alternative` selector.

| Strategy | What to include |
|---|---|
| replay | Production `rule` as `path.py::function`, `origin` (observed or synthetic), justification in `expected` |
| extract for replay | Smallest `extraction` and the `missing` observation |
| deterministic test | Independent oracle and what a finite case misses |
| real boundary | Observable effect, why simulation assumes it and how to `shrink` the check |
| live proof | `bounds`, registered default proxy as the alternative and what remains `unverified` |
| measurement | `workload`, `method` and why counting operations cannot answer the question |

To make a deterministic check and its real counterpart selectable together, add
`"fixture": {"id": "submission-dates", "boundary": "job submission and collection"}`
to the claim as in [the pilot](strategies/slow-test-restructure.json). Give one Python
unit or tool test in `tests` and a different one in `alternative`. The ID is unique within
the strategy. A selector may have one role in one pair. Other alternatives and names
beginning with `test_mock_` have no special meaning. State the common observable result
in `claim` and the remaining real effect in `reason`.

Import test helpers normally. The test-only trees `jobs/fixtures/` and
`build/checks/fixtures/` stay outside the production area and interface inventories.
Declare otherwise invisible data files or folders in `paths`. A declaration change or a
non-Python change under a listed path reaches all the pairs. A Python module listed for
lookup reaches its consumers through normal dependency selection. [Focused checks](../../lib/README.md#run-a-fixture-or-its-real-check)
show the two outcomes separately. Keep other guards of the same defect independent.

Check `python3 factory test escapes --patterns` for two independent defects with the same
invariant and missed scenario or check. Ask which shared rule could remove the cause. Record
the proposal, a counterexample and the remaining risk. A second sighting only adds evidence.

## Link a guard

Keep a guard's claim, control and reason in its record. Check the exact selector with
`python3 factory test strategy SELECTOR`. The overview also counts unreviewed inventory tests.
An explicit lookup says `No match` when the records, strategies and test inventory all miss.
A matched scope can have zero unreviewed tests. Neither answer shows that tests ran.

- For Python use `path/to/test_name.py::Class.test_method`. Put `# guards: ID` on the line before the
  method and its decorators. List multiple IDs separated by spaces.
- For Rust use the repository-relative Cargo target source path and the qualified name, such as
  `lib/src/lib.rs::module::tests::name`. Put `// guards: ID` before the attributes in the actual source file.
- For a replay use the saved JSON file as `selector`, the exact JSON ID as `caseId` and the reviewed
  `digest` of the input and effective answer. The metadata check gives the digest. Keep linkage outside
  the case. The stable lookup form is `replay:COMPONENT:ID`. The runner uses `now.answer` when present.
  `known.json` cannot be a guard. Bulk save retains linked cases even after a return to the original answer.

When a guard discriminates, attach a `demonstration` with `kind` (`historical` or `reconstruction`), an
`evidence` reference and, for saved cases, the reviewed digest. When changing the case provide a new
reference and a `reason`. When replacing a guard, name the earlier selector in `replaces`. Otherwise
update the `gap` with an owner, next step and closure condition. Git preserves the earlier evidence.

Both `factory change check` and `test_costs.py run --changed` check metadata even on a dry run.
For actual execution use `python3 factory test guards --run RUN_ID` with an optional `--escape ID`
or `--guard SELECTOR`. The read-only check compares the named private run with the last jj snapshot
or `--rev COMMIT`. It requires complete first attempts for the exact scope. A retry, skipped test,
unavailable history or omitted slow test cannot certify a guard. A narrow pass covers only the listed checks.

## Capture the first failure

A defect counts once the worker has given the **final handoff**. For a pair use the worker's
`pairs status handoff`. Earlier findings on individual commits stay in the review report.
For a brief the review starts on the submitted domain head. A fixer catching the defect before landing counts.
The author's development mistakes stay out. Watchers and agents receiving a later user report use the same log.

Before fixing or retrying, preserve the first failing observation and the implementation revision if known.
Check existing records first. For a new fault, generate an ID once with
`python3 -c 'import uuid; print("esc-" + uuid.uuid4().hex)'`. Save the following six fields in
`llm-dlc/regressions/ID.json`, replacing ID in both places. Use one file per independent fault even
when several share a VF or guard. A small fix needs no VF.

```json
{
  "id": "ID",
  "paths": ["jobs/setup.py"],
  "stage": "review",
  "symptom": "The lock refused the first pin after the mirror became complete.",
  "evidence": "llm-dlc/loops/boot-u06-u10-json-conversion-setup.md#what-was-decided",
  "next": "Pass the first mirror entry to the reader."
}
```

Use short public facts and repository-relative references. Check IDs, original answers, explanations and errors
as carefully as inputs. [Replay](../../lib/README.md#replays) can retain an original answer even when its input
was sanitized. Never copy raw traces, private observations, host paths, job payloads or sensitive material here.
Keep restricted evidence in [private custody](../specification.md#original-outputs).
For a potentially sensitive case use `python3 factory result hold --help` and the private hold procedure.
Only add a safe reference here.

## Reconcile and protect

- Give `date`, `head`, `originalRun`, `detectingRun`, and `vf` or brief where known. Use `unknown` for unsupported
  attribution. Concurrent sessions and trace trailers alone establish no authorship. Add `fix` after its commit.
- Choose `stage` from `review`, `final pass`, `integration`, `automated checks`, `use` and `unknown`.
  Only `classification` set to `escape` counts. Leave `pre-existing`, `suspected flake`, `new requirement` or
  `unknown` visible separately. Missing classification defaults to unknown.
- Add the expected behavior, `invariant`, `component`, `cause`, `miss`, `whyMissed` and one actionable `lesson`.
  Distinguish a missing scenario, weak assertion, missing integration and a test left out.
- Append a repeat observation to `sightings` with its own run, stage and evidence. Preserve the first failure
  even after a passing retry. For a new implementation repeating a verified fix, give it a new ID and set
  `recurrenceOf` to the old one. Keep related IDs and superseded references. Use Git for revision history.
- Save a failing replay and a clean control first where possible. List each guard's exact `selector`, strategy,
  claim and control under `guards`. Record the intended failure on the old revision and a pass on the fix under
  `differential`. Repeat after trimming. If the old revision cannot run, label an isolated targeted reversal
  `reconstruction`. A pending check stays pending. Limit deliberate code changes with
  `python3 lib/tools/experiment.py -- COMMAND` in a fixture.
- For any gap include its reason, `owner`, `next` and `settledBy`. Attach later confirmation from a natural run.
  [Findings](../../verification/findings.md) own issue status and operational closure. A test cannot close a VF.

At handoff report the IDs, exact guards run and remaining gaps in the existing notes. Use
`python3 factory test escapes --changed --from REV` to find new or amended records along with earlier lessons.
