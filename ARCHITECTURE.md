# Architecture of in-the-loop

> **Migration reference.** Start with [the component guides](README.md#what-is-here) or
> [design principles](docs/architecture.md). This page is retained for reconciliation during the
> [documentation renovation](briefs/accepted/itl-documentation-north-star.md).
> Its commands and rollout notes can be outdated. Leave routine updates with their owners.
>
> **For the renovation run** · Compare [the original page](https://github.com/pilifs/in-the-loop/blob/6732ce7976de146c4e8d32a279917ccccd871311/ARCHITECTURE.md)
> with changes since that revision. Check the [temporary handoff](docs/planning-triage.md) against later evidence.
> Start the remaining local review with factory replay assumptions, project questions and event disclosure.
> The [budget example](llm-dlc/tools/loop_review/paths.md#try-a-proposal) shows how to keep a constraint near its reader.
> Rehearse a frozen continuation and a new start without this page. Check incoming links and plain-text instructions
> again at integration, then remove this file including this note.

[Project questions](engine/cli/README.md#ask-a-project-question) start at [one worktree guide](.itl/README.md).
The [CLI](engine/cli/src/catalog.rs) resolves the current Git root and runs its embedded modules under isolated Python 3.11+.
The [build script](engine/cli/build.rs) also embeds compiled modules when Python is available.
The launcher checks the interpreter version, bytecode format and each embedded source digest.
On a mismatch or a build without Python it compiles the embedded source at startup.
The [catalog](engine/python/itl_catalog.py) owns opt-in initialization, manifest and declaration discovery, argument resolution and saved-answer replay.
It reads only shared questions and those of registered projects, with a qualified ID for each.
The embedded [renderer](engine/python/itl_catalog_render.py) formats text and follow-up commands.
It samples long lists of references after reporting the totals. The catalog retains the complete
occurrences in the JSON response and in saved answers.
Text listings give paths relative to the caller's directory while catalog JSON keeps paths relative to the Git root.
With [`itl init --history`](engine/cli/README.md#ask-about-your-own-runs) the catalog adds
shared declarations for process outcomes, selection order, tracing and direct references.
Only an explicit `--local` on a shared question selects the worktree journal. The launcher
supplies its own executable path. During replay, the [journal](engine/src/journal.rs)
can ask a [rule](engine/src/lib.rs) to read an input directly. The journal
accepts this result only when canonical re-encoding reproduces the recorded bytes.
All other inputs go through the general decoder, which reports invalid records.
The [journal reader](engine/cli/src/inference.rs) exports
one committed prefix with `--json --questions` and optional `--at`. It reuses the native
selection rule to check the opposite order on each pick's original visible candidates.
[Ledger.local](engine/python/inference.md#use-the-same-journal-as-a-catalog-question)
adds record IDs, completion gaps and the change in winner where both choices resolve.
The original inference export remains separate. A local save retains the full projection
privately by digest. Ordinary replay reads only that inventory. An explicit `verify NAME --local`
rebuilds it from the saved head before replay. Received answers cannot request this read.
Comparisons require the same first committed group for invocation identities and separate
citation changes from changed outcomes. No question changes a decision or launches a run.
The [workspace reader](engine/python/itl_workspace.py) checks fixture paths and keeps private bindings, editable copies and answers separate by the existing worktree identity.
It syncs staged projections and binding replacements before renaming them and syncs the containing directory afterward.
New private names use exclusive creation.
The [operations](engine/python/itl_questions.py) count records, trace one observation or compare ordered readings on one verified inventory at a time.
Each project keeps its default inventory and can register additional named inputs under `projects.<id>.inputs`.
All questions and private binding accept `--input`. The catalog resolves one input per target without fallback.
Saved answers identify this selection. Older packets use the default.
[`questions fields`](engine/cli/README.md#start-with-an-inventory) explicitly opens one
checked input or journal prefix. The question reader counts field availability and
direct link occurrences by kind. Explicit `--values KIND FIELD` reads one field
with optional exact filters. It counts observations in first-seen order with one
example ID per value. The catalog can print an inert frequency, pair or support declaration
or create a private draft even before the first definition exists. The draft needs an
explicit name on `ask` and `diff`. Its answer cites a proposed path and omits the
maintained digest until a corresponding definition exists. Only a reviewed addition
to the checkout makes a question discoverable. Listing and inspecting remain inert.
With [an earlier answer](engine/cli/README.md#explore-the-input-behind-an-answer),
the catalog replays first and explores the checked input before case selection.
The launcher needs no worktree for a received packet unless writing a named draft.
Current project notes never enter this path. The [question reader](engine/python/itl_questions.py)
looks up one record by ID and reads each distinct direct source once, preserving
all link positions and the whole-choice boundary. With withdrawals, discovery
offers only group names and [profiles](engine/python/support.md#inspect-a-plan)
on the starting view. The support reader shares the requirements index with replay
and counts withheld IDs separately from visible gaps. The
[word test check](.itl/examples/editions/check.py) compares an alternative
on a received answer with the individual counts and dispositions in the public table.
[`ask --answer` and `ask --file`](engine/cli/README.md#ask-another-question-on-the-same-input)
reuse that replay path in a worktree. The catalog takes the original inventory,
project, input and starting withdrawal into an independent calculation of a
current question or private draft. A withdrawal permits only support questions.
The two calculations share one ledger and matching observation indexes.
The earlier packet digest in `origins.inventory_answer_sha256` records how
the input was selected. Replay never follows the reference. A supplied
inventory remains external. The [character reference check](.itl/examples/entities/check.py)
starts from an overview and tests two measures against the installed Python tables.
With [`questions diff --check CASE`](engine/cli/README.md#keep-examples-that-can-fail) the catalog
can propose inert case expectations alongside a draft. Project fixtures alone qualify.
The catalog advertises checks by filename and reads them only on explicit request.
`questions check` resolves the maintained question or a private draft and checks both the
manifest and example pins on the fixed fixture. The [question reader](engine/python/inference.md#check-selected-cases)
takes expectations from one ordinary calculation and tests them against a new one.
Only exact case readings count. No expected value enters the calculation.
These checks stay separate from answer replay and [source verification](.itl/examples/requests/check.py).
[`questions private`](engine/cli/README.md#return-to-private-work) explicitly lists this
worktree's drafts and saved labels. It reads no evidence or project declarations.
The workspace reader checks ownership and paths. File times can narrow the listing,
but only the inventory pin chooses a replay. `questions resume` requires replay
before writing a fresh private draft from the [effective template](engine/python/inference.md#try-a-different-rule-on-the-same-evidence).
Invocation measures, grouping and path settings travel with the question. A selected
input, journal head and hypothetical view stay with the saved answer. A received
answer requires an explicit destination, pin and inventory. Comparison separates
declaration changes from changes in effective settings for case readings.
The [consumer check](.itl/examples/consumers/check.py) verifies this transfer
against pinned Cargo manifests and a reader's proposed patch.
[Frequency questions](.itl/projects/java/questions/settled.json) name a case key, filters, a measure,
expected outcomes and optional context. The [ledger](engine/python/itl_inference.py) groups cited
readings of the selected kind in one pass. The question reader applies whole-choice limits,
keeps missing or duplicate results unresolved and counts one outcome per resolved case.
For a [combined key](engine/cli/README.md#count-the-same-cases-in-two-inputs)
the catalog emits `itl-frequency/v2`. The ledger uses the same ordered, typed
case IDs as paired studies. V1 retains its single field or observation ID.
The unit can also be the observation ID itself.
With [`--repeats`](engine/cli/README.md#did-repeated-observations-agree),
v2 frequency questions explicitly compare all matching records per case.
The ledger's incremental watch and [repeat_summary](engine/python/itl_inference.py)
share the counter for unordered pairs and the first disagreement in inventory order.
The watch describes measured values. The question reader requires at least two
records and no gaps for agreement. A contradictory pair settles disagreement even
with other values missing. The [lock check](.itl/examples/revisions/check.py)
enumerates each pair from two Git trees, separating changes in reported signature
status from gaps in what a batch checked.
For [two fields on the same record](engine/python/inference.md#compare-two-fields-on-one-record),
`--same-as FIELD` sets `question.same_as` in a v2 frequency declaration.
The ledger compares both typed values in a single visit and records the
available values and separate gaps. The question reader checks whole choices
on either side and requires a unique reading. The catalog summarizes unresolved
cases by reason. For frequency drafts on fixtures it can suggest checks for
an unexpected and an unresolved case. The [Roundtable check](.itl/examples/roundtable/check.py)
reads both supervisor ratings directly from the public scorecard.
With
[`matches`](engine/python/inference.md#compare-a-field-across-a-recorded-link) the ledger
compares the selected field to one earlier field by exact relation and label.
Repeated links retain every position and prevent a unique comparison. Each distinct
linked reading is checked and stored once. The question reader applies whole-choice
limits to both ends. A contextual reference can support a field comparison without
becoming a dependency. The [studio check](.itl/tests/verify_dialogue.py) uses the
rehearsal's schedule and random draws to check pair identities independently of links.
An optional `group_by` or repeated `--group-by` partitions that same roster by declared
context. [The partition](engine/python/inference.md#group-those-cases-again-without-reading-the-inventory)
uses cited observations and existing buckets. Missing or conflicting group values
leave the case unassigned without changing its outcome. Comparisons distinguish
membership changes from reclassification within a group. The [clock check](.itl/examples/clocks/check.py)
checks the timing table against separate job registrations, receipts and archived attempts.
For two saved frequency answers, `questions compare` replays both and distinguishes changes
in expectations, measured values, case membership and coverage. The [batch reader](.itl/examples/batches/check.py)
independently checks receipt bindings and selects the first and current submissions for each row.
[Support studies](engine/python/itl_support.py) reuse the inference requirements index for membership.
A case names its ordered evidence IDs and any policy exclusion. The reader qualifies evidence and owns the cutoff.
The field listing counts group names in case plans, including groups with no observed links.
An explicit [`--support GROUP`](engine/cli/README.md#start-with-a-plan) opens the same
requirements index as a study and profiles distinct IDs before applying any rule.
The catalog can explain the groups with input-specific `group_notes` and draft an
existing rule without recording sampled IDs or project notes in the declaration.
The [npm check](.itl/examples/requests/check.py) follows each projected citation
back to the original request text and checks which cases change after adding peer and development requests.
The Python projection helper adds ordered `cites` links to earlier records for each group,
including recorded gaps. Missing requirements remain in the plan. A citation records context only.
The installed all, agreement and threshold rules see only visible values. A withdrawal pins the original inventory and IDs.
Support result version 2 retains sources for recorded gaps. Agreement considers every legible
contradiction and counts only identified origins toward its minimum. Replay labels older results
and reproduces their original treatment of unidentified values as gaps.
With [`--without-origin`](engine/python/support.md#what-if-a-whole-source-disappears)
the support reader resolves exact projector-supplied origin names to evidence IDs
across the whole selected inventory, including attributed gaps and other groups.
It retains both the names and their ordered expansion in the hypothetical view.
Comparison checks each separately and identifies differing values among cases
supported on both sides. A challenge or crossing shares the raw requirements
for each inventory revision and group within the call. Each rule independently
qualifies its codes. [The jury check](.itl/tests/verify_jury.py) compares the
[condition study](.itl/projects/pelican/jury.md) to the public scorecard reader.
With `--withdraw-each`, a support answer keeps the selected baseline plus an ordered
trial per remaining usable input. Each trial withholds one additional ID.
The [support reader](engine/python/support.md#test-a-further-loss) hashes
the shared prefix of the expanded ordered ID list once. Each trial pin matches
a direct withdrawal of all those IDs plus the trial ID.
[`questions impact`](engine/cli/README.md#what-if-another-record-disappears) replays
a saved support view before testing remaining records or looking up one requirement.
On intact answers [`--group-by` and `--by-link`](engine/cli/README.md#which-vote-would-we-miss-most)
partition those single withdrawals by case facts and ordered direct link labels.
The [support reader](engine/python/support.md#group-single-withdrawals) counts one
pair per case and usable requirement regardless of the number of citations.
It distinguishes lost positive and negative threshold answers.
The grouping reads case context after replay and stays outside the saved calculation.
With [`--by-origin`](engine/cli/README.md#what-if-an-entire-source-disappears)
the [support reader](engine/python/support.md#test-each-origin) tests each named
origin used by the selected cases, keeping the starting withdrawal in place.
It shares counts within each case and checks whether a single record from
that origin could have produced the same loss or gain.
The trial pin covers the expanded ID view, including attributed gaps.
`--case` restricts the trials and citations after full replay.
The [jury check](.itl/tests/verify_jury.py) compares these effects with the
public reader's marks under both agreement requirements.
The catalog can also derive both sets of trials after replay for
`questions compare` with `--withdraw-each` or `--id`.
On a common pinned inventory and roster, identical starting views allow
the reader to distinguish losing one answer from losing the last.
For different views, it compares transitions per record and case, separating
[unpaired trials](.itl/examples/requests/README.md#which-request-matters-now).
A gain can reflect a hidden conflict. No trial changes the evidence.
[`questions recovery`](engine/cli/README.md#which-records-would-restore-a-conclusion) replays a single hypothetical support view before explicitly consulting the intact records.
The [support reader](engine/python/support.md#find-the-smallest-restorations) computes the fewest additional evidence IDs needed for each intact conclusion separately.
It groups alternatives and checks one minimum set under the same rule with all other withdrawals still in effect.
An intact conflict, exclusion or lack of support yields no set.
With [`--restore-each`](engine/cli/README.md#which-one-record-would-help-the-most)
the same replay precedes a separate trial for each withheld ID.
[Study.restorations](engine/python/support.md#return-one-record-across-cases)
counts newly supported answers that match the intact conclusion, provisional
gains and losses separately. It computes each trial from the saved withdrawal,
sharing visible counts across a case. An explicit `--id` visits just that
record's users after replay. The [picker check](.itl/examples/zones/check.py)
recomputes each effect from the two public time-zone tables.
These results can disclose withheld values and give no authority to recover a file.
The [setup history reader](.itl/examples/batches/retries.py) distinguishes a submitted job, its registered batch work ID and the work identity calculated from its specification.
For new batch retries, [resubmit](jobs/pipeline.py) preserves the source pin and [checks](jobs/batch.py)
the old and proposed work against the registration. Under the batch lock it checks the local history
before publishing the job and advances only the row still naming its predecessor.
Use a [changed manifest](jobs/README.md#a-batch-from-a-manifest) to register different work.
The catalog replays both saved support answers for `questions compare`, separating roster, input, withdrawal,
definition and reported implementation changes. `questions verify --show` displays a replayed packet.
For cases [still unresolved or still incomplete](engine/python/support.md#explain-persistent-uncertainty),
the support reader compares stated reasons and gap maps independently.
For two agreement questions it also compares the kinds of disagreement.
Focused readings cite unequal visible values within and between named origins
and distinguish disagreements involving an unattributed record.
These explanations require no new inventory reads and leave saved answers intact.
For [declared thresholds](engine/python/support.md#compare-threshold-results) with identical ordered choices,
the support reader compares meeting each minimum separately from changes to the outcome labels.
Focused readings count visible first choices and allow each gap to add one.
The question reader also checks for agreement between the saved tests that hides a difference on crossing.
These explanations leave the answer format and result pins unchanged.
[Python callers](engine/python/support.md) can export the kit with `itl python --support` and
supply their own policy explicitly. A custom answer has no catalog replay authority.
The trusted [receipt](.itl/tests/verify_receipts.py) and [ballot](.itl/tests/verify_votes.py) checks
rebuild projected evidence and compare each intervention to separate readers.
The references question looks up immediate referrers in the ledger's existing child index.
It returns all matching link occurrences with zero-based positions, including contextual links.
[`questions where`](engine/cli/README.md#start-with-a-record-id) reads one selected
project inventory or an explicit local journal prefix. It indexes the maintained
case studies for that input, or just the named declarations on that inventory.
With [a saved or received answer](engine/cli/README.md#look-up-a-record-in-an-earlier-answer), the catalog replays that study first and passes the freshly calculated readings to the index.
This path needs no current declaration and can run outside Git with an explicit file, independent pin and inventory.
The [panel check](.itl/examples/readers/check.py) distinguishes a candidate on a dependency path from the pitch chosen for review.
[QuestionIndex](engine/python/inference.md#find-the-questions-behind-a-record) shares
selections on a single revision and maps roster readings back to their questions.
The ledger visits children in observation order and extends shortest paths only
along recorded dependencies. A direct reference to a candidate start still
appears alongside the original pick without assigning it a later completion.
The support reader independently checks group membership, including missing
requirements, and evaluates only the cases that name a selected input for the
hypothetical withdrawal.
The index preserves each study's invocation settings and any earlier withdrawals while links still describe the intact inventory.
Lookup writes no answer or index to disk.
Frequency and ordered questions can [follow a source](engine/python/inference.md#follow-one-source-to-a-population)
to each record in the roster. A handoff splits paths into those through it and those avoiding it.
[Ledger.source_paths](engine/python/itl_inference.py) computes both shortest witnesses in observation order.
Only recorded dependencies qualify. A gap or opaque record can be named as the source,
but its own inputs cannot be followed. Route counts concern distinct target records.
They leave case eligibility, outcome values and historical decisions unchanged.
Saved routes share predecessor links. Comparison checks changes to route classes and shortest
paths separately, including changed paths with unchanged outcomes. Only focused display
expands the chains. The [lockfile check](.itl/examples/lockfile/check.py) walks the original
package dependencies independently. The catalog uses the in-process Python calculation.
Python callers can supply a reusable native index. Its `paths` request calls
[Lineage::source_paths](engine/src/inference.rs) on a prefix of the index
and translates dependency offsets back to full link positions. A declaration cannot select a binary.
The comparison's `--case` display names the records to trace or follow forward.
With [`--upstream`](engine/cli/README.md#did-the-inputs-behind-this-case-change),
both inventories stay available after replay. The question reader selects the
case records or visible requirements and recorded gaps for each side.
The ledger compares ordered starts in shared cases, counting additions and
removals separately from a change in the order of retained IDs.
It scans the retained starts even when the lists differ and records the
nearest change once per observation, reusing that result for other paths and cases.
An unchanged link list allows a shared traversal. A changed record ends that
branch. Cases with different starts have their own results under `target_changes`.
A [lockfile check](.itl/examples/lockfile/check.py) verifies that an added dependency
leaves a change under a retained dependency visible.
The [catalog check](.itl/examples/glossary/check.py) independently identifies
the cases that use a revised definition in the original Git trees.
Adding `--case ID` requests both full paths for that case.
The [ledger comparison](engine/python/inference.md#compare-a-case-across-inventories)
walks dependencies backwards from these starts, skipping withheld IDs and
stopping at gaps and opaque records. It stores one shortest step toward a
start per reached ID. It separates newly reached records from new inventory
members and changed fields or ordered links from a new source citation alone.
Only an explicit `--values-for RECORD` adds the changed facts and gap values
of one record reached in both views to the path comparison.
The result is a focused inspection. It neither changes the saved packets nor
infers that a changed input caused a decision. The [panel check](.itl/examples/readers/check.py)
changes a later candidate's mark while the first disagreement still decides the assignment.
The ledger groups ordered readings by case and arm. An alternate measure shares
the default's scan when both apply the same preview checks. Its incremental
patterns watch separately maintains statistics for Python investigators following new rows.
For two saved studies `questions compare` aligns exact ordered pairs by case ID after checking
the project, kind, key and arm field. It separates changed agreement, gained or lost
resolution, a revised roster and newly requested pairs. A focused case cites sources
from each replay's inventory. The original v1 results and packet format are unchanged.
[Pair templates](engine/cli/README.md#compare-two-arms-on-your-own-cases)
produce `itl-inference-study/v2`. Each declaration carries assumptions and
exact observation filters. The [question reader](engine/python/itl_questions.py)
checks for unknown keys, duplicates and missing partners before saving a
new draft. The ledger keeps a single string ID or encodes multiple case
fields as a canonical JSON array string in declared order. The answer records
the effective selection. Comparisons check that selection, align only equal
key definitions and show the cases where both studies found a disagreement.
The [Access check](.itl/examples/readers/check.py) uses the public ratings and
menu assignment. The [clock check](.itl/examples/clocks/check.py) pairs tasks
within one method using trial labels in the original registrations.
A v2 study can [select whole cases](engine/cli/README.md#select-cases-by-one-arm)
with top-level `when`. The ledger collects extra fields only on the named
arms. After observation filtering and grouping, the question reader checks
the unique readings, preserving unknown and excluded membership separately
from the eligible pairs. All roster records remain addressable. Replay checks
the conditions and cited fields. Comparison distinguishes eligibility
transitions from resolution changes. An outcome condition may select cases
on the first arm common to every ordered comparison. The template preview
counts missing partners for that subset separately. Observation filters,
keys and partner conditions cannot name a measured outcome. Changing the
measure keeps the original reference condition. The [deadline check](.itl/examples/clocks/check.py)
reads first-trial job receipts to distinguish a change in elapsed time
from meeting a deadline. The [test inventory example](.itl/examples/suite/README.md)
checks both snapshots against Rust annotations. Per-input `field_notes` in the
project manifest provide inert vocabulary for field discovery and previews.
They have no part in calculation, saved answers or replay.
Either side of a support, frequency or ordered comparison can be a received packet with
an independent answer pin and explicit inventory. Two received packets need no Git root
or private state. The CLI never installs either packet or trusts it to select a source path.
With one answer, [`questions challenge`](engine/cli/README.md#challenge-a-single-answer)
requires that same replay before printing a template or evaluating an explicit
JSON proposal or named private draft. The template folds measure, grouping and route overrides into the editable
declaration. Input selection and support withdrawals remain with the saved view.
The [Python comparison](engine/python/inference.md#try-a-different-rule-on-the-same-evidence)
uses one checked ledger and shares identical selections within the call. It distinguishes
changed calculation fields from description edits. A focused challenge displays
the requested case or trial with pins for the full calculation. Only an explicit
`--draft SCOPE/NAME TRIAL --save NEW` writes a private alternative. The launcher
then locates the worktree even for a received answer. The catalog saves the
full draft calculation with the original evidence identity, the draft bytes
and a reference to the earlier answer digest. Replay checks the new answer
independently and never follows that reference. The catalog copies no inventory,
changes no binding and installs no question. A hypothetical withdrawal still
requires permission to read the intact inventory.
With [`questions compare --cross`](engine/cli/README.md#what-if-both-the-rule-and-the-evidence-changed),
the catalog replays each saved answer before passing its verified result, resolved
question and checked ledger to the [question reader](engine/python/itl_questions.py).
It computes the remaining combinations with the same installed implementation.
A withdrawal stays with the evidence view. Measure, grouping and route overrides stay with
the question. Within this call, identical inventory, selection and context share
a scan before classification. No received result supplies missing observations.
The four-way comparison keeps roster changes, unresolved readings, changes of
classification, raw measurements and route changes distinct. It writes no packet.
For frequency studies, it counts cases meeting each expectation on both inputs
from the existing classification groups. Among those meeting the left expectation
twice it reports the right outcomes separately, including gaps and roster changes.
The [Witness check](.itl/examples/ballots/check.py) verifies all four classifications
from an independent selection of reports and the earlier Duet ballots.
An explicitly declared roster can include wholly absent cases.
The whole-choice comparison treats missing or limited previews as gaps even when the display matches a full value.
An explicit `questions bind --replace` checks the new inventory at the configured pin before switching a private location.
The [domain checks](.itl/tests/verify_fixtures.py) separately reconstruct allowed Java and Pelican evidence, including case membership.
Neither listing nor answering loads these checks, a provider or any other project code.
A saved `itl-question-answer/v1` carries the definition, resolved settings, evidence and calculation identities, result and execution metadata for replay with a trusted reader.
It grants no execution, adoption or publication authority.
Only an explicit [`questions verify NAME --export FILE`](engine/cli/README.md#prepare-an-answer-for-review) copies a named answer after replay.
The catalog writes the same checked bytes to a new owner-only file outside the worktree, preserving the original pin.
A received answer cannot request a copy.
The inventory stays separate and replay always requires the intact input, including records withheld from a calculation.
[`verify --case`](engine/cli/README.md#inspect-one-case-in-a-saved-answer) replays the entire answer before displaying a single case with the same citations used by comparisons and challenges.
The [Python reader](engine/python/inference.md#inspect-several-cases-together) accepts several case IDs in order.
For a measure override it reuses the default's grouped records with their original preview checks.
The case display is separate from the saved format and cannot narrow an export.
After full replay, [`--roster` and `--members`](engine/cli/README.md#find-cases-by-result-or-reason) on verify, compare and challenge group the starting readings of one or two studies.
The [question reader](engine/python/inference.md#find-every-case-with-the-same-reading) partitions the union of ordered case IDs by typed outcome and reason, or by eligibility, joint pair states and unresolved arms.
The catalog checks compatible identities before comparing and limits the displayed memberships without changing a saved answer.
[Reader tests](engine/python/test_catalog.py) · [Installed CLI checks](engine/cli/tests/adoption.rs)

[Inference review](engine/cli/README.md#why-did-todays-run-differ) projects the verified local
journal at one committed head. The wrapper observes invocations, declarations and file hashes.
Only an observer of a request can describe its contents. The [lineage index](engine/src/inference.rs)
follows explicit refresh dependencies up to the first external, missing or opaque observation on each path.
It accepts edits and deliberate stale inputs and never dispatches work. A targeted explanation
retrieves one shortest dependency path to a reached observation under the same cuts.
A routes query returns a shared tree of such paths to many targets in one traversal.
The [origins comparison](engine/python/inference.md#which-inputs-differ) follows recorded dependencies backward through external results, stopping at missing, opaque or explicitly held inputs.
It separates inputs unique to either action from shared inputs and keeps one shortest route per side.
An [alignment](engine/python/inference.md#did-the-input-order-change) pairs direct dependency occurrences in order, preserving repeated inputs and missing positions.
The [occurrence query](engine/python/inference.md#where-does-a-source-appear-directly) counts selected sources in visible direct dependencies and reports matching positions and evidence labels. The CLI uses it for `itl inference --source ID` to follow a source through later attempts in the journal.
The [frontier query](engine/python/inference.md#which-earlier-results-fed-each-request) walks back through derived steps for many targets, keeping the first external, missing, opaque, held or parentless input on each path.
The [consumers query](engine/python/inference.md#which-decisions-would-need-new-evidence) walks forward from each proposed replacement independently to the first decisions, gaps, opaque steps or held records that each would reach.
The [prefix query](engine/python/inference.md#where-do-the-shared-inputs-end) counts the initial run of equal input IDs and the run with matching evidence labels in the same native index.
The [input change counts](engine/python/inference.md#what-changed-across-two-sets-of-requests) compare two lists in native blocks. They keep the first witness of each kind of change across the product.
For [specified pairs](engine/python/inference.md#where-is-the-first-changed-input), the index trims shared labeled occurrences from both ends, returning each interval’s width and first changed source and label.
A [handoff query](engine/python/inference.md#could-this-information-also-arrive-another-way)
separates paths through one representation from paths that avoid it.
An input can reach a target both ways.
The [batch handoff comparison](engine/python/inference.md#which-sources-can-bypass-a-handoff) checks both routes for each specified source, handoff and target without expanding the full ancestry of each decision.
Its optional [witnesses](engine/python/inference.md#how-did-the-source-get-there) give a shortest path and the recorded label of each hop for every route found, sharing a search across sources for the same handoff and target.
A [handoff summary](engine/python/inference.md#how-many-sources-reach-each-target-both-ways) counts the same routes across one source list, keeping the first example per group and sharing a backward traversal across up to 64 distinct handoff and target pairs at a time.
The [journal reader](engine/cli/README.md#can-a-source-reach-the-same-decision-two-ways) uses those paths for `itl inference --bypass SOURCE HANDOFF TARGET`, labeling each hop by its declared role at the selected revision.
For ancestry queries the [Python reader](engine/python/inference.md#which-paths-depend-on-a-particular-label) maps each dependency's evidence label to a number and the native index skips caller-selected labels at every hop.
These exclusions apply only to that question and leave the full refresh dependencies intact.
The journal comparison reports one example of a shared source arriving in different roles or
by different first hops when at least one route is direct. Picks count as single observations.
Conversation predecessors retain any additional independent use in the Python projection.
The [Python inference reader](engine/python/inference.md), installed with `itl python --inference DIR`,
checks spans and references, projects journal records, and binds versioned field queries and paths to an
explicit inventory. With [`--spool DIR`](engine/python/inference.md#inspect-a-large-inventory-with-less-memory)
the reader validates the same rows into a private temporary file, retaining indexes in memory.
Historical comparisons share that file within the reader's lifetime.
[Excerpts](engine/python/inference.md#send-a-smaller-history) preserve selected observations and ordered links, inserting explicit gap records for omitted parents. A checked span requires the source text in the selection.
Paired comparisons retain exclusions, missing values and ambiguous joins alongside
the cases matched on the caller's key. Observations are indexed by kind. [Patterns](engine/python/inference.md#compare-a-change-with-an-unchanged-repeat) retain the joint measurements of several named conditions for each case.
A [pairwise comparison](engine/python/inference.md#how-often-did-two-readers-disagree)
uses the same roster for each requested pair and retains comparisons between
observed slots even when another slot is missing.
A [crossed comparison](engine/python/inference.md#did-the-question-matter-more-than-the-presentation-order) varies one binary factor at a time in the supplied slot order.
Use ordered field and level arrays for portable designs. Legacy maps retain their iteration order with a warning when ambiguous.
The Python reader counts transitions among observed pairs and gives a cited example of each, including in partial cases.
Optional [bounds per factor](engine/python/inference.md#which-factors-could-the-missing-replies-reverse) use the same ordered outcomes and the paired calculation. Each factor holds the other levels fixed and retains an example of every combination of measured and uncertain sides.
The [interaction comparison](engine/python/inference.md#did-the-menu-change-both-models-choices-equally) compares one factor’s gain at two levels of another on matched groups of four slots, giving the observed difference on complete groups and its range across all groups.
The [shortlist comparison](engine/python/inference.md#what-did-a-narrower-shortlist-leave-out) counts cases with any matching outcome in each of two sets of slots. It bounds the change while resolving each shared unknown only once.
A [threshold comparison](engine/python/inference.md#do-both-workers-have-to-ask) applies a caller's minimum count of matches per case to both lists. The Python reader indexes the separate and shared counts so a changed minimum can reuse them.
For [selections that vary by case](engine/python/inference.md#what-if-each-case-has-its-own-shortlist) two boolean fields per slot describe membership. The watch tracks the possible pairs of outcomes and updates their counts and examples as new records arrive.
The [agreement summary](engine/python/inference.md#which-answers-stayed-together)
groups complete cases by which measured values agree and retains a case key
for inspection even when a later duplicate disqualifies an earlier example.
The [coverage summary](engine/python/inference.md#why-is-a-comparison-unresolved) shows which measurements are absent, ambiguous or unavailable in each combination of conditions and gives an example of each.
A [joint comparison](engine/python/inference.md#did-the-two-fields-change-together) groups the same cases by agreement on two fields. It keeps a gap in either field visible and updates the example when a late record changes the group.
The [sensitivity summary](engine/python/inference.md#would-another-measurement-reverse-the-comparison) counts the actual outcomes across several fields on that same roster. It distinguishes reversals from repeated agreement, retaining examples of incomplete cases.
Both pairs and patterns can [group outcomes by another observation field](engine/python/inference.md#which-cases-accounted-for-the-change) after matching. The reader preserves conflicts and missing values alongside unresolved cases.
The [requirements query](engine/python/inference.md#which-groups-have-all-their-inputs) tracks named groups against caller-selected observation IDs, modes and fields. It distinguishes missing inputs from recorded gaps and exclusions, updating each affected group when a shared input arrives. Applications retain dispatch authority.
The [overlap query](engine/python/inference.md#did-two-rules-select-the-same-records) applies two searches to one population. Per case it distinguishes identical selections, equal counts on different records, different counts and unresolved evidence. The installed reader exposes it through `--overlap` and review drafts.
The [bounds for a paired comparison](engine/python/inference.md#could-missing-observations-reverse-the-comparison) count a chosen outcome on complete pairs and give the range of right minus left counts when unresolved sides could take either outcome. The reader keeps each observed partner fixed.
A [repeat query](engine/python/inference.md#did-the-same-input-get-different-answers) groups any number of observations by caller-selected fields. It counts equal, conflicting and unresolved pairs from value frequencies and returns the first disagreement without enumerating the pairs.
A running comparison
updates the affected cases as rows arrive, retaining earlier snapshots. Its optional
direction counts keep the two observed values for each transition and retract ambiguous pairs. Reviewer returns have separate pins. The reader checks both at their
original observation counts and repeats the earlier search at the later count to isolate a changed filter
from new evidence. The [draft comparison](engine/python/inference.md#compare-drafts-that-cite-overlapping-paths) streams overlapping evidence paths into the same assessment hashes for `--review-pin` and `--discuss-drafts`. The caller supplies both expected hashes for discussion. Applications supply observation sources, request
boundaries and domain checks. Only an explicit new input carries an interpretation into later work.

[Decision review](loops/discovery/README.md) rechecks the portable observations and independent returns
before writing an offline view. [Commons Pool](loops/java-formal-verification/pool_discovery.py)
joins public session and handoff records to the registered assessment and collector hashes.
Its [menu trial](loops/java-formal-verification/pool-trial.md) records which projection a reviewer
requested and compares the reported observation and parent disposition separately.
The [status reader](loops/java-formal-verification/pool_status.py) contrasts each retrieved record with an unchanged repeat and a reading with the rule and source supplied if missing.
It keeps every planned slot including those never dispatched.
The [Pelican adapter](loops/pelican-swarm-benchmark/press_history.py) reads client event metadata,
separating retries from selected contributions. Verified mode checks the source fields against
the private input bytes, seed assignments and frozen submission. Neither reader treats a prepared input as provider delivery.

[Applications](loops/README.md) own domain questions and evidence.
[Java protection](loops/java-formal-verification/README.md) compares pinned budget and attempt citations by question identity.
[Pelican](loops/pelican-swarm-benchmark/README.md) owns a private picture book experiment.
Its [press](loops/pelican-swarm-benchmark/press.py) freezes the contract and book, its [studio](loops/pelican-swarm-benchmark/production.py) directs low-effort [CLI calls](loops/pelican-swarm-benchmark/providers.py), and its [packet reader](loops/pelican-swarm-benchmark/packet.py) supplies pinned local extracts.
In the [live workshop](loops/pelican-swarm-benchmark/README.md#run-the-live-workshop), the studio
assigns peer readers and handoff variants from the contract seed. Each chair controls its own follow-ups
within the round cap. Events name the selected fields, earlier failure and task digest for each client turn.
The [workshop reader](loops/pelican-swarm-benchmark/workshop.py) compares response labels with wording
and builds a private offline review. [Revisit](loops/pelican-swarm-benchmark/revisit.py) owns the matched
response experiment. [Serial review](loops/pelican-swarm-benchmark/serial_review.py) branches from a frozen
book, checks each lookup and retains the decisions that reached the next spread. Only an explicit run
of either experiment can spend model quota. Neither changes the published book.
A separate [roundtable](loops/pelican-swarm-benchmark/roundtable.py) crosses reader and writer
assignments, interleaves repeated handoffs and asks supervisors for blind assessments. The
[desk](loops/pelican-swarm-benchmark/desk.py) rechecks the decisions that triggered additional
reads as well as the prepared requests. A [scorecard](loops/pelican-swarm-benchmark/scorecard.py)
lets another reviewer repeat the comparisons without creative content. Its source boundary is
the shared table. The private files are needed to check what was sent to the clients.
The [jury](loops/pelican-swarm-benchmark/jury.md) reuses those checked rewrites in independent
single-text readings and conditional panel discussions. A [live watch](loops/pelican-swarm-benchmark/jury_watch.py)
counts reported ratings on a complete prefix of the first stage. The [verifier](loops/pelican-swarm-benchmark/jury_review.py)
rebuilds the combined history, including the panel sample and question routes. The [portable reader](loops/pelican-swarm-benchmark/jury_card.py)
requires both score tables and keeps the old score inventory as a prefix.
The [access trial](loops/pelican-swarm-benchmark/access.md) separates choosing evidence from scoring a rewrite.
Its [reader](loops/pelican-swarm-benchmark/access_review.py) checks dispatch and byte-matched controls, withholds private text on export and keeps unsampled pitches visible.
The [two-edition trial](loops/pelican-swarm-benchmark/edition.md) lets a peer return a line for repair.
Its [reader](loops/pelican-swarm-benchmark/edition_review.py) checks each stage against its own
wording card and keeps separate paths for what reached the writer and the peer.
The [writing rooms](loops/pelican-swarm-benchmark/rooms.md) order worker debates and branch whole
story revisions before review. A [live reader](loops/pelican-swarm-benchmark/room_watch.py) tracks
provisional changes. The [private verifier](loops/pelican-swarm-benchmark/room_check.py) replays
the schedule and checks the prepared inputs. Its [portable projection](loops/pelican-swarm-benchmark/room_review.py)
distinguishes prompt fields, dispatch choices and retrospective checks. The [policy comparison](loops/pelican-swarm-benchmark/room-study/policies.py)
stops before a changed story would need a new election.
The [continuation](loops/pelican-swarm-benchmark/council.md) branches before the election.
Authors request an earlier debate. Workers read both ballot orders, revise the shortlist
and can clarify a vote to extend discussion. The [verifier](loops/pelican-swarm-benchmark/council_check.py)
binds both runs and checks identical control inputs. The [reader](loops/pelican-swarm-benchmark/council_review.py)
keeps the earlier ledger intact and the [policy replay](loops/pelican-swarm-benchmark/council_policy.py)
identifies the first elections that need new votes.
The [revision clinic](loops/pelican-swarm-benchmark/clinic.md) reopens the forward vote and
delivers version-specific checks during worker debate. The [verifier](loops/pelican-swarm-benchmark/clinic_check.py)
recomputes each report and checks its position in the client input. The [reader](loops/pelican-swarm-benchmark/clinic_review.py)
replays the three schedules and separates reports sent to workers from tests used for routing.
The [editorial board](loops/pelican-swarm-benchmark/board-study/plan.md) compares a decision memo with the same memo plus its source arguments. Its [verifier](loops/pelican-swarm-benchmark/board_check.py) checks the four nested runs. Its [reader](loops/pelican-swarm-benchmark/board_review.py) keeps demands, spread changes and blind choices separate. The [policy replay](loops/pelican-swarm-benchmark/board_policy.py) stops where a new edit selection would need fresh reactions.
The [hearing](loops/pelican-swarm-benchmark/hearing-study/plan.md) compares optional retrieval with both fixed routes. Its [scheduler](loops/pelican-swarm-benchmark/hearing.py) can request longer manuscripts. Independent calls rate the unchanged story and each edit before escalation. The [verifier](loops/pelican-swarm-benchmark/hearing_check.py) checks which initial inputs matched. The [reader](loops/pelican-swarm-benchmark/hearing_review.py) separates the ballot, version checks and blind judgments.
The [offline hearing review](loops/pelican-swarm-benchmark/hearing.md) compares interpretations and [replays](loops/pelican-swarm-benchmark/hearing_policy.py) retrieval and debate rules until the first missing response on each path.
The [appeal](loops/pelican-swarm-benchmark/appeal-study/plan.md) assigns access to one or four repeated judgments before another worker debate.
Its [reader](loops/pelican-swarm-benchmark/appeal_review.py) can also verify an interrupted first rereading against a separate snapshot.
The [barrier](loops/pelican-swarm-benchmark/appeal_check.py) retains completed calls without letting an incomplete wave enter later worker inputs.
The [disclosure replay](loops/pelican-swarm-benchmark/appeal_policy.py) reports what dissent would be visible and which crews would need new arguments.
The [forum](loops/pelican-swarm-benchmark/forum-study/plan.md) forks the last closed worker edit into two separate debates.
Its [verifier](loops/pelican-swarm-benchmark/forum_check.py) checks repeated and reversed anonymous ballots.
The [reader](loops/pelican-swarm-benchmark/forum_review.py) distinguishes those diagnostic votes from the three-way selection that sent a version to a supervisor.
The [replay](loops/pelican-swarm-benchmark/forum_policy.py) identifies missing debates, ballots and hearings when the continuation or selection rule changes.
A [focused replay](loops/pelican-swarm-benchmark/forum-study/focus.md) repeats the decisions that controlled a fourth round and contrasts them with a shorter handoff.
The [checker](loops/pelican-swarm-benchmark/focus.py) compares the original and repeated client bytes.
The [reader](loops/pelican-swarm-benchmark/focus_review.py) keeps both later answers outside the original dispatch.
In the [next debate](loops/pelican-swarm-benchmark/recall-study/plan.md), mediators may request earlier sources.
The [scheduler](loops/pelican-swarm-benchmark/recall.py) brings the shorter reactions into a new decision and keeps the two control votes outside the worker ledger.
The [reader](loops/pelican-swarm-benchmark/recall_review.py) verifies those inputs and compares worker phrases with subsequent edits.
The [replay](loops/pelican-swarm-benchmark/recall_policy.py) varies which votes govern dispatch, the stopping rule and the round cap. It stops at the first new argument or ballot.
A [second trial](loops/pelican-swarm-benchmark/recall-study/placement.md) varies the position of a decision reminder while keeping the evidence fixed.
The [press adapter](loops/pelican-swarm-benchmark/production.py) renders the allowed codes and preserves replies outside that vocabulary. The [verifier](loops/pelican-swarm-benchmark/placement.py) checks every original input against the new control.
The [Exchange](loops/pelican-swarm-benchmark/exchange-study/plan.md) reopens one of those requests per crew.
Its [scheduler](loops/pelican-swarm-benchmark/exchange.py) keeps blind tests of the objection separate from the reader ballot and preassigns the votes the crew will see.
The [reader](loops/pelican-swarm-benchmark/exchange_review.py) checks the repeated inputs and the anonymous manuscript identities and reconstructs the decisions from public tables.
An [incremental monitor](loops/pelican-swarm-benchmark/exchange_watch.py) compares the recorded inputs of successful attempts before the run closes. The reader reconciles these counts against the verified history, including retries.
The version two Exchange table also retains relative start times, durations and available client token counts per attempt. Missing usage remains unknown.
The [offline replay](loops/pelican-swarm-benchmark/exchange_policy.py) changes which votes govern dispatch and whether to disclose them, stopping at the first new argument, ballot or supervisor question.
The [Treaty comparison](loops/pelican-swarm-benchmark/treaty-study/plan.md) reopens the ledger before that ballot.
Its [scheduler](loops/pelican-swarm-benchmark/treaty.py) supplies one earlier outside assessment to only one branch. New readings stay outside both debates.
The [reader](loops/pelican-swarm-benchmark/treaty_review.py) checks the original and repeated client inputs and separates second-round comparisons from the endpoints selected by the workers.
The Treaty table retains anonymous three-word matches against the earlier reason. The [viewer](loops/pelican-swarm-benchmark/treaty.html) can export a pinned comparison and a citation as a review draft. The [offline replay](loops/pelican-swarm-benchmark/treaty_policy.py) changes three conditions for a further debate and keeps unsupported ballots open.
The [Petition comparison](loops/pelican-swarm-benchmark/petition-study/plan.md) resumes the unaided debate. The [scheduler](loops/pelican-swarm-benchmark/petition.py) lets workers negotiate whether to open two earlier readings. The [reader](loops/pelican-swarm-benchmark/petition_review.py) checks disclosure against each request and preserves three blind readings per text alongside the preference ballot.
The [offline page](loops/pelican-swarm-benchmark/petition.html) groups repeated votes by manuscript and shows the messages that reached each decision. Its [replay](loops/pelican-swarm-benchmark/petition_policy.py) varies access and stopping rules and reports where each branch first needs new evidence.
The [Accord comparison](loops/pelican-swarm-benchmark/accord-study/plan.md) shares the first proposal and worker votes across two continuations. Its [scheduler](loops/pelican-swarm-benchmark/accord.py) decides which book advances on each path. The [reader](loops/pelican-swarm-benchmark/accord_review.py) distinguishes a workers’ veto from an identical rewrite and links the book advanced to its original and repeated blind readings.
The [offline reader](loops/pelican-swarm-benchmark/accord.html) compares aligned worker inputs and replies using equality indicators from the private check. The [policy replay](loops/pelican-swarm-benchmark/accord_policy.py) stops at each changed handoff and keeps unsupported readings, ballots and rulings open.
The [Charter scheduler](loops/pelican-swarm-benchmark/charter.py) reopens that second vote and supplies either six verdicts or six full reviews to one mediator. Its [reader](loops/pelican-swarm-benchmark/charter_review.py) checks the handoff, matches phrases and preserves two blind readings of every submission. Its [replay](loops/pelican-swarm-benchmark/charter_policy.py) identifies missing worker decisions before senior review.
The [workshop viewer](loops/pelican-swarm-benchmark/charter.html) lets reviewers pin two views in a question. The [question reader](loops/pelican-swarm-benchmark/charter_question.py) checks both turns against the inventory and recomputes the selected comparisons and policy decisions. The examples filter is navigation within the viewer.
The [Caucus schedule](loops/pelican-swarm-benchmark/caucus.py) holds a memo fixed, varies direct access for two peers and separates their initial advice from a binding vote after cross-examination. The [reader](loops/pelican-swarm-benchmark/caucus_review.py) checks the unchanged client requests against Charter, records each worker's vote across the three conditions and identifies where a second blind reading is absent. The [replay](loops/pelican-swarm-benchmark/caucus_policy.py) applies the shared advancement rules to the binding votes.
In the [Caucus viewer](loops/pelican-swarm-benchmark/caucus.html) each selected scope can also distinguish stories with a binding vote retry. Both workshops use the [same reader](loops/pelican-swarm-benchmark/paired_question.py) to check paired questions and replay scope. The [Caucus adapter](loops/pelican-swarm-benchmark/caucus_question.py) selects the reports to check for direct occurrences in the pinned requests.
An interrupted first Caucus review has a separate snapshot pin. Its [reader](loops/pelican-swarm-benchmark/caucus_review.py) checks every recorded attempt and puts missing posts at the open barrier. The [projection](loops/pelican-swarm-benchmark/paired_review.py) uses references alone for planned inputs without attempts. Stage one now describes proposals on that snapshot. Only a completed schedule has a terminal selection.
The [Quorum schedule](loops/pelican-swarm-benchmark/quorum.py) starts at two completed rewrites and varies whether the defender sees the critic before answering. Each debate advances after its own required replies. The [reader](loops/pelican-swarm-benchmark/quorum_review.py) visits interleaved paths in seed order, preserves recording line numbers and checks the times of each handoff and the final join. A [policy comparison](loops/pelican-swarm-benchmark/quorum_policy.py) stops at the first missing decision on each path.
The [Quorum reader](loops/pelican-swarm-benchmark/quorum_scenes.py) compares words at the same spread without exporting them. The [viewer](loops/pelican-swarm-benchmark/quorum.html) can rewind the replies and follow a rejected version through later drafts. The [question adapter](loops/pelican-swarm-benchmark/quorum_question.py) also returns agreement on an unchanged repeat and recalculates policy totals within the saved scope.
The [Crossing schedule](loops/pelican-swarm-benchmark/crossing.py) continues one path per crew where both peers asked for another round at the cap. Only one writer receives the dispute behind the shared summary. Its [reader](loops/pelican-swarm-benchmark/crossing_review.py) checks the unchanged repeat and the two active paths. It records whole spread matches and counts phrases in the rejected manuscript absent from the shared handoff fields.
The [Crossing viewer](loops/pelican-swarm-benchmark/crossing.html) follows each proposal, veto and submission. A [saved question](loops/pelican-swarm-benchmark/crossing_question.py) can compare two turns and trace the rejected manuscript with and without scheduling dependencies or the incumbent’s history. The [shared policy replay](loops/pelican-swarm-benchmark/charter_policy.py) accounts for required rounds before a peer poll becomes binding.
The [Duet scheduler](loops/pelican-swarm-benchmark/duet.py) crosses two questions, both manuscript orders and two attempts on each pair. Worker votes select a starting book. Before each full revision, the author can request the original eight readings. The [reader](loops/pelican-swarm-benchmark/duet_review.py) verifies the requests, preserves repeated votes and resolves positions to manuscript slots. The later panel stays hidden.
The [Duet reader](loops/pelican-swarm-benchmark/duet.html) keeps the two earlier books and the new turns for each crew in one portable file. The [question adapter](loops/pelican-swarm-benchmark/duet_question.py) checks each saved view against the inventory and stops alternative disclosure, voting and continuation policies at the first unsupported requests.
The [Recount scheduler](loops/pelican-swarm-benchmark/recount.py) attaches an ordered list of manuscript names to one pair of otherwise repeated requests. Only one report enters the worker debate. The [verifier](loops/pelican-swarm-benchmark/recount_review.py) reproduces the supplied list, traces each lookup and checks the votes that admit up to seven whole-book revisions before senior review.
The [Recount viewer](loops/pelican-swarm-benchmark/recount.html) follows individual ballots, the report that reached the crew and their revisions. Its [question reader](loops/pelican-swarm-benchmark/recount_question.py) recomputes a shared comparison and stops changed editorial policies at the first missing replies.
The [Witness scheduler](loops/pelican-swarm-benchmark/witness.py) varies when a checked total reaches two peers. The [reader](loops/pelican-swarm-benchmark/witness_review.py) verifies the ordered ballot labels and identifies possible substitutions behind an unchanged count. Its [replay](loops/pelican-swarm-benchmark/witness_question.py) stops at the author when a different pair would enter the debate.
The offline [Witness viewer](loops/pelican-swarm-benchmark/witness.html) compares repeated reports against each ballot, shows how missing replies affect a conclusion and exports paired questions at a pinned inventory.
The [Witness question reader](loops/pelican-swarm-benchmark/witness_question.py) shares up to eight recent comparisons within a batch of questions. Each answer belongs to the same inventory and is independent of changes to earlier answers.
The [Inquest crews](loops/pelican-swarm-benchmark/inquest.py) choose individual ballots to open. The [verifier](loops/pelican-swarm-benchmark/inquest_review.py) checks each selected reference against its original order. The [question reader](loops/pelican-swarm-benchmark/inquest_question.py) distinguishes a ballot from the checked name a peer saw and stops a changed handoff at the two unanswered challenges.
The offline [Inquest viewer](loops/pelican-swarm-benchmark/inquest.html) compares each selected vote with its repeat, shows overlooked mistakes and reopens a saved pair of turns on the same inventory.
The [Pact workers](loops/pelican-swarm-benchmark/pact.py) negotiate which demands still stand before each full rewrite. Their [verifier](loops/pelican-swarm-benchmark/pact_review.py) checks the spread comparison against the two manuscripts, then tracks word sequences through the proposal, vote, final revision and blind selection.
The [offline reader](loops/pelican-swarm-benchmark/pact.html) and [saved questions](loops/pelican-swarm-benchmark/pact_question.py) compare votes across displays and repeats, follow a concession and identify the first missing reply under changed rules.
Each saved Pact view can carry its own evidence choice, veto threshold, continuation rule and round limit. The reader computes support across the selected crews and stops each changed path at the first unanswered request.
The [press adapter](loops/pelican-swarm-benchmark/production.py) declares whether the choice displayed in a new event is complete, clipped, a book title or unavailable. The [private verifier](loops/pelican-swarm-benchmark/press_history.py) checks that declaration when present against the recorded answer. Older events leave it unspecified.
The [Rivals schedule](loops/pelican-swarm-benchmark/rivals.py) lets both workers write complete alternatives under each priority. Its [reader](loops/pelican-swarm-benchmark/rivals_review.py) separates the two shared books from the six withheld drafts, tracks words matching a rejected book and checks labels for up to sixteen texts per story. The [question adapter](loops/pelican-swarm-benchmark/debate_question.py) shares evidence selection and replay across Pact and Rivals. Each workshop supplies its own readings and questions.
The [Reserve schedule](loops/pelican-swarm-benchmark/reserve.py) lets each worker privately inspect and replace a nomination before a debate. [Its verifier](loops/pelican-swarm-benchmark/reserve_review.py) separates selection controls from the manuscripts supplied, keeps assignment changes visible and checks the three openings and blind readings. The [shared comparison code](loops/pelican-swarm-benchmark/paired_review.py) releases equality of client inputs, choices and projected reasons only within each group. The [reader](loops/pelican-swarm-benchmark/reserve_question.py) can replay any opening and stops at the first missing continuation. The [offline study](loops/pelican-swarm-benchmark/reserve-study/rebuild.py) rechecks both reviewers against the same inventory and verifies the smaller [story reader](loops/pelican-swarm-benchmark/reserve-study/quick.py).
The [Recess scheduler](loops/pelican-swarm-benchmark/recess.py) selects the first early agreement to stop and keeps a retrospective blind ballot separate from worker reconsideration. The [verifier](loops/pelican-swarm-benchmark/recess_review.py) reconstructs the selection and both ballot orders. [Shared questions](loops/pelican-swarm-benchmark/recess_question.py) and the [viewer](loops/pelican-swarm-benchmark/recess.html) compare revised choices, voting thresholds and the first unsupported step of a different debate. The [offline export](loops/pelican-swarm-benchmark/recess-study/rebuild.py) checks [the compact reader](loops/pelican-swarm-benchmark/recess-study/quick.py) and a [blind ballot excerpt](loops/pelican-swarm-benchmark/recess-study/ballots.py) against the complete history.
The offline [studio rehearsal](loops/pelican-swarm-benchmark/dialogue.py) records stochastic draft
exchanges and replays alternative ballot rules on fixed replies. It retains first occurrences and
group counts so `--ballots` can check eight settings in a pinned report without the full graph.
The [ballot page](loops/pelican-swarm-benchmark/ballot.html) displays those eight recounts by spread.
Its simulations confer no provider or reader evidence.
The [renderer](loops/pelican-swarm-benchmark/art.py) draws the screens from scene directions.
The [replay](loops/pelican-swarm-benchmark/replay.py) checks a cover change through the public client, compares PDF bytes against a cold build and can verify retained runs without model access.
The [pilot](loops/pelican-swarm-benchmark/pilot.py) schedules production before [blind synthetic comparisons](loops/pelican-swarm-benchmark/panel.py).
Its [resource report](loops/pelican-swarm-benchmark/meter.py) reads measured local costs separately from the simulations of reader choices.
The [gallery](loops/pelican-swarm-benchmark/gallery.py) links the private books and matches comparisons to their submission digests.
Neither application registers a dispatcher or changes who publishes results.
The [Java packet reader](loops/java-formal-verification/job_packet.py) verifies explicitly shared Git inputs and collected evidence per question under a separate manifest pin.
A checked reconstruction cannot replace original source identity.
[The loop checks](loops/README.md#check-a-change) include a disposable submission and offline recipient.

[Run review](loops/README.md#review-a-run) belongs to each application under `runs/`.
The [shared reader](loops/run_review.py) provides list, show and compare with loop-scoped JSON and writes a private offline page only on an explicit browse request.
The [Java reader](loops/java-formal-verification/runs/README.md) relates reports to exact admission occurrences, distinguishes phase names from repeated starts, and compares the two sweep rosters with the later review.
The [Pelican reader](loops/pelican-swarm-benchmark/runs/README.md) compares recorded storyboard decisions without launching the studio.
Only visible files contribute. The watcher, queue, landing rules, evidence writers and publication paths retain their existing authority.

[Generation admission](llm-dlc/tools/proof_line.py) and [the forecast](llm-dlc/tools/upcoming_work.py) group cases by upstream repository from the pinned comparison, with a path resolver for older cases.
A held poll leaves the high and low watermark state unchanged.
[Single-job submission](jobs/pipeline.py) validates the assembled request and checks ID conflicts before writing readiness operations and then the job under the submission lock.
Dry runs publish neither.
[Runner recognition](llm-dlc/tools/loop_review/capacity.md#recognize-a-runner-after-a-collector-change) pins the revised submission body separately and retains the original clock contract.
[Review inputs](llm-dlc/tools/loop_review/__init__.py) use canonical byte identity for histories, bundles and receipts.
The [witness](llm-dlc/tools/loop_review/witness.md) limits nesting to 128 containers in the native and standalone readers.

Given a Java change, what should a caller see on the new revision, and what must it still see on both? A domain agent turns those questions into claims. The repository binds each claim to executable bytecode, runs the appropriate checks, and records what the evidence establishes, what it refutes, and where it stops. A watcher carries the work from a brief to a landed change. The next run can use the resulting evidence, caller, adapter or verifier improvement. [Reproduce a first example](README.md#explore-it-or-reproduce-a-result).

Setup tool selection belongs to [the task template](jobs/template.py). The pin job reads wrapper URLs and checksums at the declared revisions, and the case step launches the pinned tool for each side. [Readiness](jobs/readiness.py) classifies the failing step’s build diagnostic and preserves dedicated fetch outcomes.

[Resolution](jobs/pipeline.py) selects the newest active consumer that carries the operation and preserves
that source on resubmission. [Setup](jobs/setup.py) scopes aggregate promises to the final step, carries
unanswered pin proposals forward and validates `profile-proposal.json` for product review. Setup phases
write proposals within their case or setup folder. Only product work changes shared build profiles.
[Release matching](jobs/jdk.py) is shared by the planner, task and project gates. The queue checks a reused
handoff before launching setup. A passing handoff writes the member’s setup page and advances through a
`reuse-setup` event without a session. A refusal retains the ordinary setup path. The narrowed view includes
the original batch maps and the routing index by digest. Reassessment judgments stay beside the comparison.
[Setup commands and sandbox inputs](jobs/README.md#setup-as-a-tool)

Both `setup.py check` and `tasks` validate the effective case and rebuild template spec pins against
the sorted JSON in the checkout before publishing operations. The executor repeats the check on the frozen source.
[Receipt reuse](jobs/setup.py) is explicit. A request names the source receipt, repository, role, commit,
JDK and tool digest. Lock composition and the handoff reopen the original operation and its job. A rebuild
shares a resolution only for the same input revisions, recipe, tools and access. The consumer checks the
retained tree. The pin job can resolve dated branches and release tags, and installs a verified JDK distribution
under its tree digest. [The template](jobs/template.py) fingerprints the selected build mode.
For standard Gradle layouts it adds modules named in the runtime request to the changed modules
when the case has no explicit JAR list. Its
[worker](jobs/case_task.py) records the requested classifiers and class paths. [Classpath selection](jobs/classpath.py)
can choose a named scope and attached artifacts.

The [door](jobs/door.py) coalesces concurrent reads of the same file. The [resolver](jobs/readiness.py)
bounds external requests per host across workspaces (up to `cdnPerHost=6` concurrent requests with `cdnGap=0`
for known CDNs, `perHost=1` with `gap=0.2s` for other hosts, per-host overrides, and shared dynamic backoff on
HTTP 429/503), scopes assembly download slots strictly to active external fetch phases (`download_phase`,
released before offline builds/tests; default `downloads=5` in `proof_line.py`), caches confirmed HTTP 404/410
misses for immutable outside URLs (`absent/`) and routes `-SNAPSHOT` and immutable release paths away from
incompatible repositories, records all refused paths seen in a round and retains the original source URL for
every file needing a digest. It can carry verified Gradle distributions and isolated build-logic cache entries
across the fetch boundary, and retains setup's closed-door built `artifacts/` tree by digest (`Store.produce`,
mounted read-only as `ITL_RETAINED_JARS`) so domain workers (`project_worker.py`) can verify and reuse setup JARs
without rebuilding from source while `task-job` preserves its independent offline check. Project outputs still
require a closed-door run.

A [whole-brief setup](llm-dlc/tools/batch_commands.py) can submit one shared request with
`brief_queue.py batch submit ENTRY setup all FILE`. Each position retains its own source allowance,
job identities and elapsed execution intervals. Generation includes the sources of the pinned build
profile. `setupClient` selects the setup provider. Handoff checks are scoped to each case and its role
inputs. The setup planner records equivalent task names as checked mappings. The original pin output
remains available by job ID and digest. [Setup contract](jobs/README.md#one-setup-across-a-whole-brief)

## Record a native terminal client

The [launcher and passive hooks](llm-dlc/tools/native_session.py) bind an
interactive client to one guarded invocation. [Native projections](llm-dlc/tools/native_events.py)
use explicit session, turn and tool identities. Command attribution requires
a declared marker, a one-use guarded claim and the exact tool reference.
The [shell opt-in](llm-dlc/tools/native-session.sh) is limited to the selected worktree.
[Project hooks for Claude](.claude/settings.json), [Codex](.codex/hooks.json) and
[agy](.agents/hooks.json) leave the existing permission and archive commands in place.
[Usage and evidence limits](llm-dlc/native-sessions.md) cover client differences
and the separate native view. Brief-scoped reports omit unrelated sessions.

## Watch a factory through local ITL events

The [walkthrough](llm-dlc/factory-events.md) uses one private worktree journal.
[Factory adapters](llm-dlc/tools/factory_events.py) connect discovery, reviewed intake, supplied context,
the agent binding and sealed capture, collector outputs, plan registrations and Java side conclusions.
`factory_events.py import-java` checks retained case records and `import-writer` consumes a bounded writer scan and delivery snapshot.
The [coverage report](llm-dlc/evidence-coverage.md) verifies explicit private
snapshots and a pinned independent export. Its [projection](llm-dlc/tools/evidence_projection.py)
selects controller-bound turns, checks plan facts and follows each execution into
judgments, accepted revisions and separate acknowledgments. The
[command](llm-dlc/tools/evidence_coverage.py) compares two cuts offline and
preserves the earlier answer. A managed export with `--integration` selects the observed
jobs, reads their files from one admitted tree and pins the independent receipts.
The [brief reader](llm-dlc/tools/brief_evidence.py) keeps direct writer outcomes, Git
ancestry and active invocation assertions separate. The receipt summary counts
each execution status once and reports withheld readiness separately.
With `--integration --java`, the [Java reader](llm-dlc/tools/java_readback.py)
reconstructs judgments from a matching review at that same admitted revision.
It verifies the job, receipt, source, handoff, plan and outputs before retaining
a separate digest-bound exhibit. No journal entry, acceptance or delivery is implied.
The [managed Claude launch](llm-dlc/tools/claude_events.py) records the requested
permission mode. The [loop observer](llm-dlc/tools/loop_events.py) coalesces
provisional counts in a single background writer. Only the foreground recorder's
verified stdout supplies tool pairs. A progress mismatch remains visible in the report.
Loop tags use the same decision and compaction vocabulary as the observer. Only a uniquely attributed write
or resubmission can attach a matched receipt to a client turn. Tags have no role in evidence matching.

Before publication, the [optional attempt observer](jobs/job_attempt_events.py)
records a validated direct, resubmission or batch attempt outside the publication lock.
The [private roster](jobs/attempt_roster.py) can preserve a separate per-call receipt.
For an opted-in managed leg, [activity receipts](llm-dlc/tools/observation_roster.py)
preserve the exact client selection before the journal observer runs, and each
eligible plan check or applied revision before its corresponding history write.
Export filters by worker identity, leg, session and cutoff. Repeated calls can
share a plan fact. A legacy prompt receipt in a mixed roster cannot count
a selection already identified by an exact dispatch. A private receipt alone
never proves a successful launch.
A failed private receipt write can mark the dispatch selection, physical
plan outcome or submission intent with `rosterError`. The coverage reader
counts these diagnostics separately from absent matches. No extra journal
append or change of worker permissions is needed.
Both stores are optional. A start alone says nothing about publication.
Confirmed submissions cite their exact start. The [evidence reader](llm-dlc/tools/evidence_match.py)
marks a return as disputed when it cites a rejected start, even across a saved
read position. Its collector receipt can still establish the result independently.
An uncertain append permits one exact readback of the whole group, never a
repeat of the side effect.

Readiness resolution uses the same request and return path for actual job writes.
The [collector adapter](jobs/job_events.py) pins receipt bytes while collecting and
checks retained outputs against the same bytes after releasing the collection locks.
The [runner observer](jobs/attempt_observer.py) imports selected local attempt
records by job ID. An opted-in runner also records completion and the staged
result digest after it releases the job. The jobs view keeps these finishes
separate from collector receipts and joins them by job, attempt, source,
reported outcome and exact staging digest. A reported start, outcome or capture state does not verify
any individual step or confirm delivery to the archive.

The [plan operation observer](llm-dlc/tools/plan_attempts.py) records individual
checks and revision requests under the attempt opt-in. The projection joins
outcomes to their exact starts within a stream. Repeated checks can share a
recorded plan fact. A command that fails while printing its result can still
have checked a plan or applied a revision. The action and the command outcome
remain separate. The independent roster remains the source of known calls.

The [offline reconciliation reader](llm-dlc/tools/evidence_match.py) counts physical
submission attempts independently of resolutions. It uses the same direct
specification and batch work keys as [job progress](jobs/job_events.py).
A verified receipt supports an association with each exact request. Only a unique
write with an explicit turn input can identify an originating turn. The
[write and reuse control](llm-dlc/tools/evidence_demo.py) records a separate
two-call roster and checks repeat imports in a disposable integration checkout.

The factory reports, `test_costs.py history` and the `--history` views of merge discovery,
rounds, brief intake and writer status all accept the same `--at HEAD`. Each reader
selects the verified journal prefix before applying its own filters. A discovery or
writer `--cut ID` must identify a source observation in that prefix. The demo saves
its journal heads under `heads/` alongside one final snapshot.
Discovery status, round and intake inspection, and writer status accept `--itl` only
with `--history`. The standalone factory and test-cost readers also work on local journals.
All six reject an empty `--itl` argument before opening a reader. Omitting the option
selects `itl` on `PATH`. Writer status requires an absolute path for an explicit reader.

The intake and round adapters specify the event sources and kinds shared
by the factory reports and their respective `--history` views. The round
selection includes phase checks, Java registrations and collector receipts.
A missing or mistyped claim in a linked registration still stops a round
report. A separate merge link with mismatched pins can be reported as a gap.
The discovery reader includes all enrollment controls for its repository
and follows subsequent intake and round handoffs through the selected head.
It checks the subscription and enrollment before opening a selected merge.
Release history keeps every kind from its sources so a wrong receipt at a
known ID still fails validation. Capture import reads the client, stream,
submission and capture records. Writer import selects collector, Java and
writer sources when matching prior evidence. All these reads finish the
selected stream before using the results.

The [factory launch adapter](engine/python/factory_launch.py) keeps observations in
the target worktree. On a refusal of the exact start revision it drops the inherited
invocation and context together. A `LaunchUnconfirmed` observation links to the
local job request, admission, writer submission, cost request, plan registration
or discovery cut. This recovery submits only event data. It cannot repeat a
command, redirect records to the launcher or activate a reaction. Unrelated
append errors do not authorize this fallback.

The factory gives each optional Python call to the ITL executable five
seconds. An expired call reports a gap. The write may have committed, so a
timeout cannot authorize a second append without launch checks or a repeat
of the observed action. A failed client selection drops the inherited input
before dispatch. The loop also limits the recorder's help check before a
turn. This limit leaves the foreground command and its client untouched.
Explicit imports and reports use the Python client's default of no timeout.

With `ITL_EVENT_CLI` configured, the discovery command takes an ordered copy of each
affected repository's journal under its source lock. After release the
[discovery adapter](llm-dlc/tools/discovery_events.py) records the enrollment, poll and
reconciliation starts and outcomes, merge observations and operator actions.
`factory_events.py import-discovery DIRECTORY --digest PIN` verifies a saved export
through the ordinary restore reader in memory and records the same facts.
Each `DiscoveryObserved` identifies the exact source order. A v1 cut lists
the receipts directly. A v2 cut names the last complete `DiscoveryPage`
and the remaining receipts. Each page binds 64 normalized observations
and the preceding page. The adapter reuses a matching prefix and writes
the cut and any export or command receipt together at the end.
`merge_discovery.py status --history DIRECTORY`
runs the roster calculation on that order alone. The longest compatible prefix wins.
Diverging enrollments or cuts require an explicit `--cut ID`. The status view can
follow a PR by the same ID selected by a workflow. Its `--at HEAD` bounds the ITL
observations, including downstream decisions. `--cut ID` selects the source journal.
A declared merge input on a brief admission appears separately from the factory's
selection for a round. The operational gate still reads the discovery journal.

With `ITL_EVENT_CLI` configured, [round handoff](llm-dlc/tools/round_handoff.py) records
merge rounds after committing membership records and again after committing results.
The [round adapter](llm-dlc/tools/round_events.py) also reads a trusted local copy
through `factory_events.py import-round PARENT ROUND`. Each position selects the exact
merge through the frozen registration and recorded provider reads. `RoundDeclared`
names those selections. Each available membership records an admission, a link to
an existing owner, an observation request or a refusal. The case importer uses the
same identities. For a linked source review the round reader checks the complete
case in the supplied copy. If it no longer matches, the reader retries the same
Java checks on regular files from the membership's exact local publication commit.
An explicit Java import stays bound to the supplied case throughout.
The adapter reproduces the results with `rounds.results` before
appending `RoundSealed`. A seal records the queue's dispositions and review references.
The separate Java importer checks the actual assessment. `factory_events.py rounds`
matches its membership, case and review digest. `rounds.py show --history DIRECTORY`
rebuilds the merge round inventory without consulting the checkout or queue.
The queue still owns release, settlement and resumption.

The [run list](llm-dlc/tools/round_work.py) in `RoundWorkReported` names the
result entry separately from the admission. It can name a generated brief.
The full results file digest pins this metadata, which lies outside the
round seal calculation. `import-round --runs` checks the reported runs using
the [project view's launch checks](llm-dlc/tools/merge_wave_view.py), the phase
journal and the original effort receipts. `RoundRunChecked` references the
report and the same `PhaseStarted` that a case import records. A matching
`PhaseFinished` can appear independently. These checks require neither a
Java verdict nor a session log.

With `ITL_EVENT_CLI` configured, a `project_plan.py check` that returns questions and
the durable revision writer use the [claim adapter](llm-dlc/tools/claim_events.py).
`import-java CASE --plan-only` reopens those registrations before setup. A revision records the
plan's position, including any return to previous bytes. A worker identifies the bytes it ran.
`--job JOB` reads one collected execution independently of the review. The execution binds
setup, collector and worker output. The Java reviewer owns qualification. A later caller
qualification links its collected target and the earlier native JVM observation. The
`claims` projection reads this history offline, including attempts with no recorded judgment.
The registration adapter records a declared blocker separately as `PlanBlockerRecorded`
with the blocker digest. Only the check command can report `PlanCheckBlocked`
when the plan returned questions and a first blocker before completing validation.
It references the blocker for that exact registration. A plain import cannot
establish that the check ran. Each `PlanChecked`, `PlanCheckBlocked` or
`PlanRevisionApplied` identifies the registration position and a wrapper invocation
or an explicitly selected local client attempt with an unconfirmed launch.
If the combined append fails, the adapter saves the registration without
attributing an action to an unavailable invocation. The action key distinguishes declared inputs
within a wrapper. An earlier key remains valid for its original inputs.
`factory_events.py turns --invocation ID` selects the attempts under one local
start. The claim adapter joins a plan operation to a client only through
the action's explicit `ContextSelected` input. Where a wrapper is recorded
it must match on both records. The turns and legs views
share the claim and review projections for the selected plans. Executions
matching the plan bytes stay separate from submissions by the client.
Reuse of a session or plan cannot identify a requester.
`turns --commit REV` selects client attempts under active invocation assertions.
It reads the links first and pins the factory view to that journal head.
The factory session, ITL session and provider binding keep their own identities.
When a review also grades a pair of caller histories, the claim adapter checks the
selected job's change plan, registration and independent observations through
`project_review.paired_claims`. `PairedClaimReviewed` names the registration and both
finite worker outputs from that job. The individual side judgments can cite a different job.
The review file selects which pairs belong to this assessment.
The [attempt adapter](llm-dlc/tools/attempt_events.py) checks finite judgments against
the collector's runtime and observations using the JVM and selector readers.
`SelectorsChecked` links each aggregate side to its worker observations in registered
selector order and to its independent control. The claims reader follows those
links to show the predicted and measured property under the registered guard.
For single-job reviews of a sibling's retained evidence, it resolves the exact
numbered registration, verifies the copied outputs and checks the original schedule
records. `AttemptRetained` refers to the original execution. A job that reuses
an earlier JVM measurement instead links its finite rows to `MeasurementReused`
through the [worker's reuse check](llm-dlc/tools/project_reuse.py).
`AdmissionWithheld` identifies the particular admission receipt for a blocked
side. The claims reader can also display these links after reimport of earlier history.
A pending job or an unavailable execution belongs to the review. Its position cannot
identify which side it blocked. The importer keeps an open side's own reason and
registration. For an older side that cited the last such job, the claims reader
reports the link as unconfirmed. A retry preserves the original inputs only when
they match the older rule for those exact review bytes.
For a `reviewed-evidence` plan, [the reassessment adapter](llm-dlc/tools/reassessment_events.py)
reads the prior review at the selected local commit. Registration and import both use
[`project_assessment.reviewed_plan`](llm-dlc/tools/project_assessment.py) to assign claims
to subjects. The adapter verifies the full registration and handoff, reuses the normal case importer for the original claims and checks cited
collector readbacks. `ClaimReassessed` links the new registration to those exact
earlier sides and any enumerated pair. A fresh measurement and a replacement
cold-start check have separate inputs. The Java assessment, measurement and
cold-start readers own the judgments. The claims view keeps every edition.
With `import-java CASE --workflow`, [the assessment adapter](llm-dlc/tools/workflow_events.py)
reopens the registered merge using only the pinned export and provider tapes. It checks the
delegated membership against the round declaration, uses the phase reader on the case's assembly
records and links setup receipts and reviewed sides in an `AssessmentObserved` event.
The `cases` view reads these observations offline. It describes the recorded launch choices and
gaps without inferring context delivery or a provider binding. With `--history-rev COMMIT`,
the adapter uses the local pinned Git reader to find the exact handoff selected at launch.
A new input check leaves earlier checks and the controller start intact.
`show --from ID` uses the same input traversal as `itl events`. No reader dispatches work.

For a newly delegated comparison, `--workflow` also combines with `--plan-only`
or `--job JOB` before review. The assessment adapter checks the routed comparison,
frozen selection and admission, then links each retained `PlanRecorded` to its
membership through `RoundPlanLinked`. A live plan check or revision with event
recording enabled saves the registration first so a missing discovery export
only prevents the link. The [plan reader](llm-dlc/tools/round_plans.py) connects
`claims`, `rounds` and `jobs` by case and Java plan digest. An execution names
the bytes it ran. A return to those bytes gives another registration position
and keeps the same execution count. Only a seal supplies a round outcome.
An existing source handoff still needs its full review.

With `ITL_EVENT_CLI` configured, [intake delivery](llm-dlc/tools/intake_delivery.py) observes a new
confirmation after saving the queue and releasing both locks. The [intake adapter](llm-dlc/tools/intake_events.py)
reads the selected Git commit and only the journal files reserved for the decision.
`factory_events.py import-brief NAME --receipt FILE` recovers that observation from a trusted completion receipt.
With `--rev COMMIT` it records the decision and matching controller starts visible at that revision.
Only a receipt supplies the confirmation commit. `factory_events.py briefs` and
`brief_queue.py intake show NAME --history DIRECTORY` read these events without opening queue state.
The ordinary live inspection still reads the queue, lifecycle and preparation records.

With `ITL_EVENT_LEGS` set to an absolute ITL executable, [single_run](llm-dlc/tools/single_run.py)
observes the writer controller in the agent worktree. The [run adapter](llm-dlc/tools/run_events.py)
reads the exact `ContinueRun`, reservation and start by native ID. It verifies the launch intent,
parent, generation and queue selection before recording `AgentLegBound` with the factory session.
The binding links an earlier matching admission and prerequisite when available.
The loop checks for `itl run --events-if-available` before each Codex, Claude Code or agy
text turn. If supported, it wraps the turn and the selected context names the binding.
The loop never retries a client on an observation failure.
After the writer commits the controller exit, the adapter records `AgentLegEnded` separately.
These targeted reads share the writer scan encoding and never advance the delivery snapshot.
`factory_events.py legs [RUN]` joins only explicit bindings to client attempts.
The writer still owns controller state and any subsequent wake.

For the [Java recording pilot](llm-dlc/factory-events.md#temporary-worktree-access-for-the-java-pilot),
the launcher can opt a managed Codex or agy workspace-write turn into write access to its own
existing worktree journal. The [client adapter](llm-dlc/tools/agent_client.py) checks the pinned
recorder, controller binding, recorded selection and store location before finalizing the command.
Read-only turns retain their original sandbox. A worker with write access can alter its journal.
Independent receipts remain authoritative for job results and published reviews.

Under `itl run --events`, the [client observer](llm-dlc/tools/client_events.py) on
`agent_client.py run` records the selected prompt digest, successful argument delivery or failed launch,
confirmed thread binding, tool observations and adapter result. Codex and agy have distinct event sources.
When a start belongs to a different history, these two clients can record a
local `ContextSelected` with a null invocation and `launch` set to `unconfirmed`.
The child receives that selection without the wrapper ID or revision. Its
plan operations and jobs remain visible through the selection. Neither
invocation nor commit filters include this turn. The fallback excludes
controller bindings and Claude's stdout confirmation.
The [agy adapter](llm-dlc/tools/agy_client.py) observes provider steps before translating them
for display. It accepts a binding at initialization or on a result that first names the conversation.
When the Codex or agy observer cannot confirm a consistent provider ID,
it appends the tools observed so far and `TurnObservationInterrupted` together.
The interruption cites the confirmed binding or the argument delivery alone.
It ends observation of that attempt without establishing a client result or
authorizing a capture link. The client keeps running. A failed journal call
can still leave an incomplete turn without an interruption record.
For Claude Code, [the loop](llm-dlc/tools/feature-loop.sh) adds `--tools claude` and allocates
one invocation per cycle, manual compaction or summary. The [Claude observer](llm-dlc/tools/claude_events.py)
records the selection, returns its invocation ID through a fresh private file for this
turn and replaces itself with the client. After the pipeline closes,
it matches the loop's temporary stream to that invocation's observed stdout digest
and checks the top-level initialization against the requested session. Only then
does it confirm argument delivery, binding and result together. The reader follows
the referenced stream's tool events. A background notification can resume the
same Claude process. Its confirmed attempt keeps one selection and lists the
individual outcomes under `result.providerTurns`. The loop retains its own process status and
turn handling. A declared import cannot confirm this binding.
The child can reference the selection from its submissions. `factory_events.py turns` follows these references without a binding file or transcript.
For the original `agent` adapter, conflicting `agent-client` results for one supplied prompt
leave its binding, result and dependent captures unknown. The CLI reports those results as
gaps. Strict readers refuse the conflict.
For `import-capture RESULT --receipt FILE --store DIRECTORY`, the adapter matches a saved writer capture
receipt to the result's confirmed provider ID. A client result closes the
attempt. Only a result referencing its own binding can support this link.
The CLI reports skipped observations, including any second result or late
binding for that attempt, and can still import an independently verified cut.
[CaptureStore](llm-dlc/tools/capture_store.py)
verifies the exact redacted cut without joining its segments into a log. A `SessionCaptured`
observation identifies the version. A separate `CaptureLinked` assertion names the result that
the caller chose. Neither the asynchronous capture hook nor a resumed thread attributes turns.
The agent client still owns dispatch and resumption.

With `ITL_EVENT_CLI` set, [job observations](jobs/job_events.py) record outcomes from
`batch.submit`, direct submission, resubmission and collection. The collector reads receipt
identities under lock and appends after releasing both locks. `factory_events.py import-job` and
retained Java comparisons use the same receipt adapter. On an occurrence conflict
both importers check the original collector citations against the returned job IDs.
The [claim adapter](llm-dlc/tools/claim_events.py) also recognizes earlier Java
input lists. They look up the affected kinds in the batch and their cited
resolutions or setup. Only known older inputs can be carried forward. The
writer checks the whole revised group again before adding anything.
An unresolved conflict stops the factory import with exit 5 and a command
to inspect the ID locally. Earlier groups may already have committed.
The `jobs` view matches returned batch work
or a normalized direct specification to the job and receipt. On direct reuse the request keeps
the current run and the resolution names the existing file's run. Older direct reuse records
identify only the stored run. A direct batch retry also records whether the map advanced.
It still requires the exact normalized specification. A late request leaves earlier facts intact.
The factory's `job_activity` joins the `jobs`, `turns` and `legs` views at one journal revision.
Only an explicit input referencing a turn's context or binding links a submission to that turn.
Each resolution displays its own matches, including reuse of earlier results.
The three CLI views report unreadable v1 client and submission observations
on stderr by ID, source and kind. A rejected resolution supplies no job link.
The controller view checks a whole binding before attaching the session or
its turns. A rejected binding leaves the controller receipts visible. Both
historical intake commands apply the same gap reporting to decisions, starts
and confirmations. A receipt citing a rejected decision cannot stand alone
as an older admission. These readers have no effect on controller or queue state.
The same convention covers supplemental merge links, worker observations,
measurement reuse, judgments and published reviews wherever those links
appear in the six activity, round, claim and submission reports. Conflicting
admissions for the same plan bytes leave those bytes unlinked. Python callers
must supply `on_gap` to request partial results. The journal, controller,
collector, setup and plan registration checks still apply.
The original job files, scheduler and delivery leases remain authoritative.

The [job evidence reader](llm-dlc/tools/job_evidence.py) follows each Java
worker observation to its exact collector and registration. It uses the same
plan and setup checks with or without a merge admission. Only explicit review
inputs associate a result with an individual side, a pair or a later caller
qualification. Retained assessments identify the original execution. A fresh
measurement or replacement inspection belongs to the later reassessment.
The job reader also checks that every selector and the independent control
used the aggregate side's collector result. It follows `MeasurementReused`
between the consuming execution and the original receipt in both directions.
The original job keeps its own judgments. The job and turn projections share
one checked evidence index per combined read. A rejection excludes the
whole judgment, including earlier roles in the same observation. The claims
and submission reports use the same checks. A scoped read follows the
selected plans' earlier inputs through prior assessments.
The writer adapter resolves accepted review editions at the requested cutoff
by case and digest of `review.json`. It matches selected collector inputs
separately by job, source commit and receipt digest. The `jobs`, `claims`
and `submissions` views can pick up those matches after either import order
without adding dependencies to a writer event already recorded.

The [job input adapter](jobs/job_input_events.py) records requested result pins
at submission. After `result_inputs.export` returns, the runner marks
`runnerRoles.preparation.resultInputsExported` in its result even with event
recording disabled. This receipt field confirms only that the selected results
were exported. An absent field leaves export unknown. Collection and import
append `JobInputsRecorded` alongside the original receipt. The jobs view joins
each selected job and receipt digest to its producer in either import order.
Scheduling prerequisites alone establish no such link. For preparation bundles
the view matches resolver job, operation key and bundle digest against
`ReadinessReported`. Where the resolver reported no verdict, collection and
`import-job` separately verify the step's output through `JobOutput` and add
`ReadinessReceiptChecked`. The collector pins the original receipt bytes under
both locks and verifies the exact edition and output after release. Both
observations remain visible. Publishing a new resolver job through
`pipeline.py resolve` follows the normal submission observer.
When a historical retry added a source pin, both adapters require
both job files and their adjacent batch history entries. It keeps the two
work identities separate and excludes the result from batch request matching.
Live resubmission and admission still require unchanged work.

With `ITL_EVENT_CLI` set, [commit requests](llm-dlc/tools/commit_writer.py) observe a new
`SubmissionRecorded` after the ledger transaction. Only the first insert supplies a sequence
and can bind the invocation and declared input. The same adapter reads a saved writer scan.
`factory_events.py submissions` groups requests and outcomes by repository, attempt, logical
submission, expected commit, candidate and tree. It follows the receipt versions read by
`notify` on that landing and matches review publications by submission and revision.
A satisfied submission can support a review without having landed new work.

With `ITL_EVENT_CLI` set, the [cost adapter](lib/tools/cost_events.py) observes immutable
test timings after collection and when the estimator considers them. Both paths use
the native timing identity. [The cost tool](lib/tools/test_costs.py) records each
`CostEstimateRequested` separately and emits `CostsEstimated` only after replacing
the inventory. The estimator looks up at most 4,096 timing IDs at once and
skips writing only exact matches of the complete event. Collection, missing
timings and uncertain matches use the Python client's byte and count limits
for appends. The journal still checks for conflicting measurements.
For more than 4,096 timings, `TimingInputs` groups the ordered references
in bounded events. The result gives the original count.
The `history` command requests just the `test-costs` and `test-costs/timing` sources
from a local or saved journal, checks application kinds and versions, and prints its report only after the last page.
The ordinary tier runner and the writer's separate cost renderer isolate their children
from this option. A local estimate cannot settle a writer projection.
With the attempt opt-in, the outer test runner records a request before waiting
for the lock and a result after unlocking. The result pins the private run
document and reports aggregate counts. The single-file Python command isolates
the environment before importing tests. Its optional `--out` appends measurements
without enabling application observers inside the suite.

The [writer observer](llm-dlc/tools/writer_observe.py) reads one stable private ledger
copy, scans every source page and uses the existing importer to preserve
first-observation inputs. [Writer details](llm-dlc/tools/writer_details.py)
add checked pins and causal references under a separate source. Command,
submission and delivery state observations are selected by a complete scan.
For explicitly selected jobs the [execution observer](llm-dlc/tools/execution_observer.py)
checks the landed collector bytes and reads the registered Java inputs at the
recorded job source. It can recover a pre-review execution without assigning
a judgment or inventing a plan check.
The [maintenance service](llm-dlc/tools/writer_service.py) can sample writer
states with a separate worker when the operator opts in. No observation
takes a lease, reconciles the writer, authorizes a delivery or dispatches a handler.
The [operator guide](llm-dlc/writer-observation.md) distinguishes recorded
states from transitions between scans. The optional
[queue reader](llm-dlc/tools/queue_events.py) validates committed audit shards
on accepted revisions. With `ITL_EVENT_WRITER_QUEUE=1` alongside the writer opt-in,
the same maintenance sampler rechecks queue observations, retaining preparation
state separately from phase transitions and global holds. A cache hit requires the
same immutable shard inventory and destination projection. The [review reader](llm-dlc/tools/review_observer.py)
reopens exact accepted editions and their collector receipts, using the Java
adapter only for supported qualification routes. A Boolean selector judgment
requires the registered qualifier to reproduce the entire side from the pinned
sources, setup and collected outputs. Its separate `SelectorQualification`
links that review to the exact worker row. An old publisher's ungraded
selector stays open. Only a separate `SelectorRechecked` reports the local
reconstruction. The review command identity now includes the selector reader
and handler version, so a new registration can qualify the same retained
evidence. A late landing receipt can confirm its exact publication in a
subsequent observation without changing earlier inputs. Missing or disputed evidence
cannot turn a publication into a verified judgment.

[Writer observations](llm-dlc/tools/writer_events.py) project the outstanding deliveries, select viewer invalidations
and bind disclosure decisions to local delivery receipts. On a guard-backed scan the adapter
matches the finding confirmation by revision, checks the decision history against writer facts
and verifies the receipt's signed authorization and exact selection. `factory_events.py releases`
reads those events alone. It distinguishes the initial boundary, a fresh selection and a
selection carried through a checkpoint. Its exact match requires equality of the complete output manifests.
For `PrepareReview` the adapter matches a unique recorded plan by case and plan digest.
It takes an earlier evidence link from a completed review intake delivery only when the command,
source, case, generation and selected job agree. Later coverage confers no such link.
The accepted `ViewPublished` selects reviewed sides, paired judgments and reassessments by case and exact review bytes.
The adapter's `flush_scan` writes a large scan in bounded groups. If the delivery snapshot
exceeds one payload, `DeliveriesObserved` v2 references a checked list of `DeliveryPage`
events. Each page binds its own delivery rows to the corresponding writer events.
Progress advances only with the final observation. Smaller snapshots keep their v1 identities.
The optional live consumer refreshes a private file. With `backlog=True` it
attaches a second handler to the completion. That handler checks the digest
and cutoff of the file it reads back and records outstanding delivery counts.
Neither handler can settle a writer delivery.
`sync.py writer status --history DIRECTORY` uses only the recorded cut for progress and viewer invalidations.
The live refresh and the saved view share `writer_events.read_progress`. They
request the `writer-progress` source and the `writer/` prefix in one traversal.
A live refresh considers scans through its trigger, including earlier settlements.
Both readers require a complete stream before returning a view.
Within one traversal, the reader checks each referenced delivery page once.
Writer sequences must increase within and across pages, and each delivery
must refer to an event on its page. This lets the reader count events,
deliveries and settlements from the page summaries and compare the winning
scan with their unions. Inline observations count as single pages.
The reader selects the highest writer sequence with all previously observed events, deliveries
and settlements. When these agree, arrival order breaks ties for transient states.
If no whole scan covers that evidence, select a specific `DeliveriesObserved` event with
`--cut ID`. The reader skips authority discovery and the writer database. Ordinary status retains the live writer.
[Viewer invalidation rules](llm-dlc/tools/viewer_invalidations.py) classify the same paths and
coalesce the same events for both the ledger reader and ITL. Rebuilding that part of status
needs neither the viewer exporter nor its site policy. The viewer snapshot pins the shared rules.
The [disposable demonstration](llm-dlc/tools/event_demo.py) owns its fixtures, client stand-in and local destination.

## The path the project is built around

```mermaid
flowchart TD
    I["Submit Markdown and optional supporting files"] --> A["Review settings, content and order"]
    A -->|confirm or delegate to watcher| Q["Brief queue · brief_queue.py"] --> W["Watcher · single_run.py"]
    W -->|start setup| S["Setup agent · pin both revisions"]
    S -->|fan out| B["Build and test jobs · jobs/pipeline.py"]
    B -->|artifacts and test evidence| D
    W -.->|start domain run and review cycles| D
    subgraph proof["Verification · one domain agent"]
        D["Register change and preservation claims"] --> P["Bind entry, caller and inputs · examples/tools/targets"]
        P -->|queue a proof job| X["Execute task · build.py and route.run"]
        X --> C["jvmcontract · native engine or JBMC"]
        X --> J["Original JVM replay or TLC model check"]
        C --> R["Qualify evidence against the claim"]
        J --> R
    end
    R -->|open obligation or disputed witness| D
    R -->|results and remaining gaps| L["Watcher lands the work · landing.py"]
    L -.->|reusable evidence and capabilities for later briefs| Q
```

The diagram follows a queued brief that needs setup. A list of PRs first goes through brief generation, whose author first looks up what the tree already holds on each repository of the list and which of its cases could share a fixture ([earlier work lookup](llm-dlc/tools/earlier_work.py)). A handoff that is not a list of PRs (research notes, a product question) can go through the same phase as a planning generation (`generateKind=product-planning`): a planner on the same model, in a session of its own kind, writes a brief that is queued as product work ([planning texts](llm-dlc/loops/product-planning-template.md)). A prepared brief can skip setup. Both kinds of job in the diagram use the same runner. A single task may use a checker **and** an original-JVM control. The arrow back into verification is the agent’s decision about what to try next. The watcher can also land a useful result that leaves a claim open. The final arrow means the next brief starts from a tree with more evidence and better tools. A recurring gap can give a brief author a new question.

The **Proof Workflow** starts with `brief_queue.py prove` and a public PR URL or list. Each PR has its own revision-bound comparison under `verification/projects/`. Generation carries the pair and setup request into a project-scoped domain run. The **Brief Workflow** starts with `brief_queue.py add` and the supplied product brief. Its PR examples do not change its objective. Both workflows use the watcher, setup jobs and verification routes above. [Maintainer quickstart](llm-dlc/project-proof.md) A domain leg admitted with `proofMode=single-parent` registers its cases in its own workspace. Its queue entry records their paths so another entry cannot take the same case while the parent owns it. The parent runs jobs across cycles and summarizes its results and blockers. The watcher uses its ordinary continue-or-stop verdict.

[Brief intake](briefs/README.md) separates local submissions from the execution queue. [brief_inbox.py](llm-dlc/tools/brief_inbox.py) notifies an existing watcher. A user reviews the plan unless they submitted into the auto folder, which delegates the decision to the watcher. [brief_intake.py](llm-dlc/tools/brief_intake.py) uses the same queue resolver for preview and admission. [intake_delivery.py](llm-dlc/tools/intake_delivery.py) reserves a reviewed request and its precise journal files through the queue store. The dispatcher and writer wait for matching committed content and input selection before launching. An interrupted admission resumes without a new queue entry. [brief_artifacts.py](llm-dlc/tools/brief_artifacts.py) binds an optional supporting file router and inventory to the definition and checks the worker's copies. Inbox notes stay local.

For a stopped domain, [a review amendment](llm-dlc/durable-briefs.md#adding-a-review-after-the-domain-stops)
confirms only future review settings and the post-landing hold. The queue and writer
recheck the current completion receipt, clean unlanded head and absence of a competing launch.
The accepted definition, earlier launch settings and placement stay fixed.
If the definition omitted a review prompt, the confirmation pins the default template separately.
The handover waits for publication of the settings decision.

[brief_lifecycle.py](llm-dlc/tools/brief_lifecycle.py) joins the queue journal with individual runs, legs and their own cost records. This supplies the local `intake show` command, the frozen viewer snapshot and incremental case exports. Private notes, host bindings, executable prompts and attachment bodies stay out of the projection. Missing evidence is reported on the relevant leg. The viewer accepts earlier cases without the optional lifecycle.

A **durable brief record** carries the admitted Markdown body and settings in `durable-brief/v1`. [durable_brief.py](llm-dlc/tools/durable_brief.py) validates and hashes that definition, reconciles amendments, compares defaults and produces shareable results. The `durable-brief-delivery/v1` ledger holds attempts, results and history outside the definition digest. [brief_records.py](llm-dlc/tools/brief_records.py) implements the [operator commands](llm-dlc/durable-briefs.md), reconstructs legacy history from the queue, journal, run receipts and Git, and updates the affected file on watcher events. For ordinary durable entries, [brief_queue.py](llm-dlc/tools/brief_queue.py) and [single_run.py](llm-dlc/tools/single_run.py) check the admitted digest and use embedded prompt sections. [writer_runs.py](llm-dlc/tools/writer_runs.py) retains the canonical definition separately from delivery annotations when the writer is active. Legacy flat headers and headerless briefs keep their existing resolution and raw-byte custody.

An operator enrolls a numeric GitHub repository with [merge discovery](llm-dlc/tools/merge_discovery.py). Its private writer ledger records each observation under the repository and PR number before a consumer can read it. An inclusive update poll rereads the original PR and invokes the project resolver. A separate merge-time search compares identities and timestamps against those observations. Its contiguous confirmed intervals own the coverage frontier. A change of pin links back to the previous receipt. An export binds the enrollment, per-PR records, cursors, collector revision and review catalog in a digest-verified snapshot. Pause, resume and prospective reservations govern what a consumer may take. Discovery creates zero paid legs or proof jobs. [Operator commands](llm-dlc/merge-discovery.md)

Merge intake reopens a registered wave against its frozen export and the poll that resolved each pair. Its writer command leases delivery of the declaration to the ordinary watcher. The membership binds the subscription, observation, pinned comparison, question, allowance and wave. At release, the watcher submits that resolved pair through the manual Proof Workflow. It links existing work under its original owner. The dispatcher checks the enrollment again at a launch boundary, charges the phase to its allocated share and still applies the family and machine limits. The project view reads the pinned source classifier, the earlier-work index at its cutoff and historical publications by digest. A prospective reservation keeps the row out of assessment. [Intake and reports](llm-dlc/merge-discovery.md#bounded-verification-waves)

The discovery operator can record a change of enrollment mode separately from a pause, resume or prospective reservation. A mode change preserves the original enrollment receipt and both discovery cursors. The active project view reads each admitted comparison's published state, recorded phase launches and queue transitions at a selected Git revision. Settlement supplies the final costs and grades. The portfolio reader counts all indexed registrations at the pre-generation cutoff, retains historical releases, components, build profiles and JDKs, and prices a shadow operation only when a comparable operation has a settled observation. [Portfolio reader](llm-dlc/tools/merge_portfolio.py) · [Operating instructions](llm-dlc/merge-discovery.md#inspect-an-active-wave)

Project intake classifies the complete difference between pinned Git trees before creating a build request. Each subject records its consumer, method, route, and source blob identities. An Antora page or partial carries its component descriptor blob from the same tree. The queue directly publishes a validated source disposition with an empty behavioral plan. Executable assessments use the existing stages. A named reassessment owns its own directory, plan and receipt identities under the original pair. An explicitly selected baseline can supply evidence after classification. The publisher reopens its original collector receipts and records prior attempts separately. Role-specific toolchains and artifacts gate admission. The submission rollup counts qualified claims, sides and generations. [Classification](llm-dlc/tools/project_routing.py) · [Reassessment and lookup](llm-dlc/project-proof.md#classify-and-reassess-a-pinned-change)

The aggregate setup launch carries the frozen routing index to the task planner. The project domain gate can withhold questions whose JDK, artifact or independent control is unavailable and admit the remaining questions. Publication verifies supplemental observations against their registration at the job revision and the collector’s digests. A shared linkage failure on the unchanged control leaves that deployment open. A concrete return can refute its revision’s registered value or text-fragment prediction when the same independent control passes on both revisions. Each side retains its verdict and receipt, including when the prediction anticipated a difference. A completed caller target supersedes its earlier checker blocker in the list of open operations. A stale collector view cannot replace a published receipt. [Setup planner](jobs/setup.py) · [Environment admission](llm-dlc/tools/project_environment.py) · [Observation qualification](llm-dlc/tools/project_observations.py)

`jobs/setup.py wait` identifies the setup leg's current batch in its working folder and reads verified pin outputs across workspaces. When a later job pins different inputs at the same path, setup reads the superseded pin from its own collector receipt and original output, including after both jobs land in the same checkout. An earlier job contributes a pin only if its inventory names that output and records its digest. The current pin still checks the applied file against its job. The watcher collects completed jobs and watches that batch through `queue_keeping.py`. An unfinished setup resumes in its existing run. Before integration, `landing.py` checks for a merge in progress and commits the run's appended watcher decisions with their generated view.

An exact observation requirement can select an installed JDK from the caller task’s verified inputs by runtime build, vendor and optional tree digest. The build JDK takes precedence when it matches. A unique alternative becomes the worker’s launcher, and the handoff records the build JDK separately for compile and upstream-test roles. Admission checks the alternate tree against each executing role’s own readiness receipt. An ambiguous selection needs a registered tool ID or tree digest. The project job requests a checker when an admitted claim needs it. If the checker environment withholds a strict attempt, the original JVM can still measure independent caller histories in a test job. Publication rechecks the admission decision for numbered targets and public callers, and links each withheld side to the execution that recorded its reason. [Job admission](llm-dlc/tools/project_evidence.py) · [Qualification](llm-dlc/tools/project_review.py)

A brief author can run the queue’s generation check with `project_plan.py check`. It verifies the routed control references and opens each pinned public runtime at its registered path before the queue admits setup. A narrowed assessment can receive a previous setup’s routing index as an explicitly allocated asset. Admission checks the launch manifest’s digest again. A history may select one of its named deployments. The publisher checks that selection against the execution. A dependency failure wrapped in another JVM exception can identify the missing class on an independent control. The worker and publisher compare the executed classpath order, provider positions, JDK and dependency digests with that manifest on both revisions. A fresh project archive can take its registered slot through a same-revision build attestation. The route also requires the observation environment for each executed caller and the checker environment for each strict target. [Runtime binding](llm-dlc/tools/project_evidence.py) · [Role admission](llm-dlc/tools/project_environment.py)

The setup handover checks the input lock, offline receipts and original artifact inventories. A supplemental source build must match the original PR and both locked revisions. Its handoff retains the original lock digest and setup record. The project worker binds the recorded caller order and JDK to these inputs. A fresh build with different packaging must record the full hashes actually executed and check its changed classes. The report reads the collector's output digests, the target's qualified receipt and original JVM control, or the finite comparison. A registered strict-native obligation can reuse the change plan’s receipt-bound JDK and ordered archives. The project worker retains the first checker result on each side with the separate JVM readbacks. A public comparison can bind exact stdout bytes, the final state of named files and the exception chain to the same JVM invocation. A later review job of one comparison takes an earlier attempt's observations when the measurement key the worker computes from the records is the same and the earlier attempt's collected receipt vouches for them by digest; the attempt records what it took, and anything different is measured again. A case's own Python helpers are loaded by path, and an import by a name several files carry is refused before the job measures. [Reuse of observations](llm-dlc/tools/project_reuse.py) · [Helpers by path](llm-dlc/tools/case_helpers.py) The review checks each registered field. The queue's checkpoint step checks that a project has a review for its pinned pair. [Worker handoff](llm-dlc/project-proof.md#worker-handoff)

The watcher admits resolution jobs on the consumer revision that contains the verified operation. Its scripts therefore travel with the request. A prepared verification step receives the runner-selected checker binary read-only. The repository door uses the configured upstreams for mutable module version indexes and propagates its init script into an older Gradle build's nested build logic. [Setup as a tool](jobs/README.md#setup-as-a-tool)

A public caller can return to the standard target route with a larger loop unwind limit. The registration records the earlier checker receipts, both limits and the reason for the retry. The publisher checks the original caller and JAR bytes, array bound, predicate and JVM controls before assigning either revision a strict verdict. Admission, execution and publication resolve a receipt-selected module with the same archive order. A pinned caller target qualifies its actual launch against the selected product archives and the dependencies in the task’s collector-backed bundle. Admission detects a native predicate sharing a verdict ID with a finite caller before the job runs. [Caller target qualification](llm-dlc/tools/project_caller_qualification.py)

The pinned-tree classifier distinguishes a Maven deployment change from changes confined to the build. Changes to direct runtime dependencies or the shade plugin's service merger select a downstream JVM consumer. Its proposed observation checks the defining archive and an independent control. [Classifier](llm-dlc/tools/project_routing.py)

The runner stamps readiness and explicitly selected test-reader capabilities at submission. Each attempt and collected result binds the job's source to its actual preparation and interpretation code. The status and report commands expose these identities and the stage and redacted frames of an infrastructure error. [Job results](jobs/README.md)

For a merge-intake case the complexity-to-effort mapping lives in [effort-policy.json](llm-dlc/effort-policy.json) and is validated and resolved by [the effort policy loader](llm-dlc/tools/effort_policy.py) (with optional client/model overrides falling back to [brief-kinds.json](llm-dlc/loops/brief-kinds.json), plus wave-level and per-work operator overrides). Under `merged-subject-effort/v2`, [merge_project.py](llm-dlc/tools/merge_project.py) rates each classified subject using proof fit, cutoff-bound earlier proofs and stopped attempts from [earlier_work.py](llm-dlc/tools/earlier_work.py) and [merge_portfolio.py](llm-dlc/tools/merge_portfolio.py), project-experience counts, confidence, and consequence — assigning `routine` when a qualified earlier review matches the subject's module, release family, component, setup, caller, and readback, and `novel` from structural subjects, unresolved obligations, or earlier stops rather than diff keywords. Before launch, [merge_intake.py](llm-dlc/tools/merge_intake.py) freezes each phase decision with its policy version, config digest, invocation, recorded operator overrides, and available evidence. Under `merged-subject-effort/v2`, an automatic effort increase is counted only against the first frozen decision for the same phase and requires a new verified setup handoff; two automatic increases consume the subject’s automatic allowance (historical `merged-subject-effort/v1` waves remain readable as recorded). The watcher’s actual launch and usage receipts remain the source of execution and cost.

When a merge submission publishes a source-only review before the round can assign a worker, the round follows that submission in its original family. It checks the landed review digest against the completed source handoff before reporting the member. Redelivering the same membership reopens that receipt with zero paid starts. [Round settlement](llm-dlc/tools/rounds.py)

The project view joins a sealed round to the original discovery census by enrollment, observation and comparison. Before replaying a round, its reader checks the full set of registered repositories, each population and each confirmed frontier against the frozen exports. Historical windows can end at a different UTC instant for each repository. It checks the registered declaration, seal, committed review, phase starts and effort decisions. Each merge keeps its first round disposition alongside any review that the ordinary project writer published. Active and settled views keep a provider policy hold as its own terminal disposition and exclude it from the retry backlog. A narrowed merge-intake checkout withholds its wave registration and the evaluator’s experiment files, apart from assets allocated to the member or its declared writes. If landing rewrote the release of an entirely synchronous source round, the reader opens the parent of the committed seal. It verifies the exact review digest, original manual owner, admission, plan, handoff and completed queue generation. The queue's completion time bounds publication even when the later Git commit has a new timestamp. Paid execution evidence still requires the sealed execution line. The view attributes usage by execution and leaves the discovery watermark fixed as later rounds return. Its yield report counts open checker obligations on each revision even when the original JVM supplied finite observations for the same claim. An unresolved numbered target counts as an open check on its revision, with the operation where it stopped. It counts a merge with a receipt-backed fix-side proof of a non-control claim even when the parent refutes it. An independently qualified target removes its claim from the finite-only count. The JVM measurement reuse reader requires a nonempty registered population and one observed result for each requested deployment, side and question. [Project view](llm-dlc/tools/merge_project.py) · [Sealed evidence reader](llm-dlc/tools/merge_wave_view.py)

Brief 09 uses the [frozen study protocol](verification/experiments/merged-pr-effort/protocol.md) to evaluate those effort decisions. Its [sampler](verification/experiments/merged-pr-effort/cohort.py) orders the eligible identities and exclusion audits. Its [cost comparison](verification/experiments/merged-pr-effort/spend.py) checks case-local turn coverage through the final turn and keeps later attempts and audit costs separately. [Reproduction commands](llm-dlc/merge-discovery.md#compare-merged-pr-effort)

### Publication in a protected rehearsal

The [publication guard](llm-dlc/publication-guard.md) keeps admission on the existing writer line. Private receipts still drive jobs, continuations and completion. The [review adapter](llm-dlc/tools/finding_disclosure.py) uses the producer's existing [confirmation worklist](llm-dlc/tools/finding_workflow.py) and final assessment. A domain session can supply its own disclosure answer with `review_candidates.py disclose`. Only a person can use `worklist --disclosure` and [disclosure.py](llm-dlc/tools/disclosure.py) to inspect or resolve a hold.

[Writer maintenance](llm-dlc/tools/writer_effects.py) advances an [independent public Git projection](llm-dlc/tools/publication_guard/projection.py) from the last verified public boundary. The [private ledger](llm-dlc/tools/publication_guard/__init__.py) owns exact package decisions and exposure receipts. A [private renderer](llm-dlc/tools/publication_guard/vault.py) seals the releasable copy. Its keys stay outside the ledger. [Transport checks](llm-dlc/tools/publication_guard/gates.py) constrain checkpoints, promotion and trace publication. [Viewer records and seeds](llm-dlc/tools/viewer_export/disclosure.py) consume this projection. [Neutral activity](llm-dlc/tools/viewer_export/activity.py) is derived before a proof can identify itself publicly. A decision changes visibility independently of any remote Git movement. Production remains off.

## How a change is proven

Generated project jobs carry the ordered worker key and the digest of each registered input. The runner and queue view reopen those files from the job's selected Git commit before allocating an attempt. A changed adapter, missing input or newly added caller file identifies the stale registration. The proof worker repeats the check in its exported checkout. [Project inputs](jobs/project_inputs.py)

The planner can look up a case-owned Lean recipe by exact algorithm and behavior. A generic offline job runs the locked compiler in a private module directory. The inspector compares each expected proposition with the actual theorem type and reads transitive axioms. The Java correspondence procedure owns its separate per-revision application assessment. The existing project collector and writer own publication. The writer retains a content-addressed, validated model before making an application review current. A new binding can select that model by its immutable review and collector receipts and run the Java correspondence procedure alone. A prior first-attempt plan that pins a published qualifier reopens the exact registered implementation from its repository revision. [Lean proof step](jobs/lean.md)

The [Lean publisher and reader](llm-dlc/tools/project_lean.py) keep a missing control import distinct from a rejected false proposition. The publisher verifies the retained module sources even when the control fails. Shared foundational 32-bit word and byte lemmas live in [`lib/lean/WordLemmas.lean`](lib/lean/WordLemmas.lean), allowing multi-module `lean-kernel-recipe/v1` recipes to separate shared bit-vector algebra from each algorithm's transition equations without native Boolean evaluation (`bv_decide`). A verified Java wrapper with outstanding correspondence obligations stays open, and a changed Lean module requires fresh matching archive evidence (`lean_application.py`). The reader checks the visible control, both Java sides and the reported counts against the retained receipts.

### 1. Register an observable claim

Start from the diff, upstream tests, documentation and the public behavior that motivated the change. The brief author may supply predictions. The domain agent identifies the public operation, how to construct the inputs, which call or sequence to make, and what to read afterward. For an intended difference, say where the revisions should disagree. For preservation, say which other inputs, outputs or side effects should agree. A later read from the same object can expose a difference that the method’s return value hides.

Record the prediction, independent control, domain, assumptions and bounds before scoring the result. A generated caller implements that registration. A competing interpretation of intent is a question for review. For a numbered target, the task lives in `target.json` and refers to a typed claim. `workflow.plan_task` freezes the question so a retry can be compared with it. [Claim format](examples/schema/target-claim.schema.json) · [Target plan](examples/tools/targets/workflow.py) · [Caller generation](examples/tools/targets/observer_generation.py)

### 2. Bind the question to the code that actually runs

Setup pins the source revisions, obtains or builds their artifacts, and records the JDK, dependency order and relevant tests.
It is a request and jobs, not a session’s own work: `jobs/setup.py` writes the manifests of a pin job and of one job a task, composes the input lock from what the pin job found (each revision by commit ID with the state of its signature, each tool by digest), and writes the setup record in five fixed sections from the lock and the readiness receipts.
The lock is what the jobs’ outputs give and nothing else: an output is held to the digest its job’s result recorded, a lock on file that differs is refused, and a request whose inputs changed is pinned again by another job.
The `/run-setup` skill is how an agent runs it, for a brief’s setup phase and again mid-proof; it submits jobs and starts no session or run.
The agent keeps the judgment calls and records each with its reason.
A merged pull request's two pins use the task template: `setup.py expand` writes the case's tools, task and spec from the mirror at the pins, the repository's build profile (`jobs/profiles/`) and the machine's JDKs.
It also reads what the case's plan pins of each role's runtime into the request, makes a release that is pinned exactly one of the case's tools, and `setup.py record` fails while the JDK a role would run on is not the pinned one.
A request that a later assessment of the same comparison reuses is read for that assessment (its own comparison and plan, its own copy of the routing index), is never rewritten with what it was read as, and its own record stays as its setup wrote it; when a single-PR assessment reuses a multi-case batch request, `setup.py record` (or `--case`) scopes the output to that case without overwriting the shared batch record.
The template's step (`jobs/case_task.py`) owns the checkout, the choice of the landed test classes, a parent side that is build-only, the preload of Byte Buddy's agent and which profile settings apply to a tree, and records each decision where the setup record repeats it.
A JDK the machine lacks is a tool pinned by its publisher's checksum and fetched by a resolution, and one is offered to a build as another version only by a judgment call on record.
A build profile owns what its repository needs beyond its build's own files: the settings, the memory a task needs, how the build names its projects, and the files a task of the build fetches by itself (`prepared`), which are pinned like a tool and answered for on loopback by the step, so that the task runs behind a door.
A setting that made a task ready belongs to the profile: `setup.py record` flags each case-level setting, and each resolution given more memory than its task states, that no profile holds.
An input a pin takes from its project's own unreleased builds is rebuilt before that ladder: the case lists it (`rebuild`), the pin job chooses its revision by one rule (the last commit on the input's branch at or before the case's fix that states the version) and the lock records the choice, `jobs/rebuild.py` builds it as the task `rebuilt-inputs`, the resolver's store keeps the tree by its digest, and the case's other tasks read it at their door, where it answers alone for the folders it has.
`setup.py fallback` takes the steps of the ladder for a SNAPSHOT parent that has gone: the module from its exact sources first, released inputs after, or `--rebuild CASE` to emit an on-demand `rebuild` entry from the repository profile's `inputRepositories` and the case's declared `-SNAPSHOT` dependencies; readiness receipts and setup records also report structured `snapshotDrift` ages for resolved timestamped snapshots.
The door owns what vouches for a staged file: the repository's checksum beside it (`.sha1`, else `.sha256` or `.sha512`), a digest the profile pins for a file its repository serves with none, and nothing for a detached signature, which is the build's own check; an Ivy repository the profile names is asked for its own paths alone.
It also owns which repository is asked for a path: every one the operation names, unless the profile says what a repository holds (`content`, the build's own content filter), and then that repository is asked for those groups alone and the statuses it lists read as a file it lacks.
A setup does not turn a project's verification off or edit its build to get past a door, and where a setting does either, or an input is a reconstruction, the step records the fact, the setup record carries it on the task's row (`conditions`), and the review that uses the setup says it.
The resolver owns how long a resolution goes on: it ends when a round asks its door for nothing new, fails fast when a failing fetch run was refused by a repository with an HTTP status (a 401, a 503 twice) or met a deterministic build/environment error without dependency misses (a dropped connection, and a fetch-run step that ran out of time, go on to the rounds), and its receipt says how it ended.
A template case can scope its own repositories with `repositories` or `excludeRepositories` so a batch repository does not affect unrelated cases.
[Setup as a tool](jobs/README.md#setup-as-a-tool) · [Build profiles](jobs/profiles/README.md) · [Setup skill](.claude/skills/run-setup/SKILL.md) · [Setup handoff](llm-dlc/loops/setup-agent-template.md)

For an application or library upgrade, `change_plan.compare` inventories the two deployments. Entry discovery ranks public callers of changed bodies. The JVM’s observed class selection and the checker’s selection must agree for a result that depends on that binding. Dispatch through a public entry may require evidence from an original test. An unresolved binding stays visible. [Change plan](examples/tools/targets/change_plan.py) · [Entry discovery](examples/tools/targets/entry_discovery.py) · [Class binding](examples/tools/targets/class_binding.py) · [Original-test traces](examples/tools/targets/approved_test_trace.py)

A domain run can reach a task that the initial setup never built. Its consumer declares the operation it needs. The watcher can admit a resolution job and the runner checks that operation offline with its declared inputs. Where the operation gives its tool a door, the task first runs once with a repository door on loopback as the one thing it can reach, which fetches and verifies what the tool asks for; the offline check then runs behind the same door with no upstream. Nothing of that first run reaches the check but the verified files: what the task wrote, its work tree included, is discarded, and whatever it started has ended. The readiness receipt specifies what ran. For a promise that tests ran, the runner requires evidence of executed tests. Other eligible jobs can proceed during the wait. [Task-level setup](jobs/README.md#setup-a-running-case-asks-for) · [Setup handoff](llm-dlc/loops/setup-agent-template.md)

A caller's runtime class path is the receipt's to give, not a list written by hand. A template task that is asked for its runtime closure keeps each changed module's sibling jars at the same pin and records the module's resolved runtime scope, which its readiness receipt repeats. `jobs/classpath.py` writes the class path from that receipt, and the project worker reads a deployment that names a module the same way (resolving rebuilt-input dependencies with `"bundle": null` from `operation.door.held` trees via `lay --held` / `held_trees`); a jar beside the receipt's scope is a declared exception with its reason, and must be a file of the receipt's bundle. [A caller's class path](jobs/README.md#setup-as-a-tool)

For a routed readiness receipt, [classpath selection](jobs/classpath.py) opens the metadata through the assigned storage view and checks its identity against the Git reference. The [project handoff](llm-dlc/tools/project_evidence.py) includes a `workerReceipt` with the last offline result, role inputs, archive identities, runtime scopes and relevant dependency paths. The isolated worker reads this subset under the job's input digest. Host admission and publication rederive it from the verified receipt and use the full bundle for provider checks. The worker needs no access to the private metadata store.

For a local file dependency generated by the build, `jobs/case_task.py` keeps the bytes under the producing side's `runtime/` directory by digest. The project worker and `classpath.py lay` check the retained bytes against the original scope before placing each file in its recorded position.

For a public caller, [the publisher](llm-dlc/tools/project_review.py) can also verify the origin of a class supplied by a dependency. The same history must check the original project provider. The publisher resolves the supporting class through the pinned deployment’s receipt, checks its bundle path and digest (or, for a rebuilt-input dependency with `"bundle": null`, verifies the file digest inside an `operation.door.held` tree whose digest matches both the readiness receipt and the observation job's `reads`), and matches the recomputed bundle digest to the observation job’s collected readiness record.

An archive is recorded at two levels, its bytes and its entries (`jobs/archives.py`), in a readiness receipt and in a setup task's inventory. A receipt lists a short archive's entries and names a long one's list by its digest: the list is a record of its own in the readiness store, read the same way, and reported as missing when it is not on the machine. `jobs/readiness.py slim` brings an earlier receipt that is too large to commit to that form, after keeping its original whole in the store, and `entries` checks every list a receipt names. [An archive at two levels](jobs/README.md#setup-a-running-case-asks-for) A fresh project build whose JAR has the entries setup recorded is bound to setup's archive at that level, and the review says which level bound it. Otherwise the PR worker ties the executed JAR digest to the build receipt, and when setup recorded a complete ZIP member inventory, the review also identifies which class or resource bytes changed. [Project evidence](llm-dlc/project-proof.md)

### 3. Run the controls and the checker

[ClassPath](lib/src/classpath.rs) resolves boot definitions from the selected modular image or JDK 8 archive. The [class binding report](lib/src/class_bindings.rs) identifies the legacy archive and release by digest. [Proof identity](lib/src/proof_cache.rs) binds both. The [recorder cache](lib/src/observed/helper.rs) checks each class against the embedded [Java 17 bundle](lib/models/observer.zip).
[Observation](lib/src/observed.rs) starts a fresh JVM per independent capture, checks even concurrent comparisons
in the requested order and writes timing diagnostics separately from the startup evidence. The
[loop checker](lib/src/bmc/loops.rs) limits the extra execution of concrete initialization to 1,024 back edges
per entry and records exhaustion before a late symbolic branch. [Class binding](lib/src/classpath.rs)
selects the bootstrap classes for charset names, JDK 8 literal text operations and fresh atomic reference arrays. The [native checker](lib/README.md#the-tools-own-checker) handles bounded array operations, symbolic byte slices and the solver work budget.

For a numbered target, `build.py --plan N --task T` explains the task without executing it. A committed job for `build.py N --task T` reaches `route.run`. It opens a new execution record, prepares the named revisions, runs the independent controls, and checks that an adapter corresponds to the original behavior when one is used. A property or equivalence task then invokes the verifier. A replay task uses the observations directly. Constructed examples and public-comparison cases have their own paths through the same build entry. [Build dispatcher](examples/tools/build.py) · [Target execution](examples/tools/targets/route.py) · [Preparation and controls](examples/tools/targets/runtime.py)

| Question | Route and meaning of its answer |
|---|---|
| Does a method satisfy a property? | `jvmcontract prove` builds a bytecode harness for the inputs, precondition and assertion. The native engine symbolically executes it and uses CaDiCaL to search for a violation. JBMC is another backend. Read the checked statement, bounds and modeled operations with the outcome. [Property proofs](lib/README.md#how-a-property-proof-works) · [Native engine](lib/src/bmc/mod.rs) |
| Are the old and new methods equivalent where behavior should be preserved? | `jvmcontract equivalence` compares the two implementations on related inputs. The relation defines what may differ and which returns, exceptions or post-state are observed. [Regression proofs](lib/README.md#how-a-regression-proof-works) · [Implementation](lib/src/equivalence.rs) |
| What does an original caller experience? | Execute the registered histories on the pinned JVM deployments. A finite observation supports the inputs, history and environment recorded. Exhaustive execution of a declared finite domain can establish that domain. [Public observations](examples/tools/observe.py) · [Finite evidence and reuse](examples/tools/targets/change_evidence.py) · [Behavioral contracts](lib/README.md#how-a-behavioural-contract-is-proved) |
| Does a protocol admit a bad sequence of events? | For a protocol example, TLC explores the specified TLA+ model and reports a property violation or the result of its exploration. Relating the model’s actions to an implementation is a separate obligation. [Protocol models](lib/src/tla.rs) · [Example approaches](examples/approaches.md#level-d-distributed-systems) |

A symbolic integer interval can restrict the guard at the original compiled entry. The interval qualifier checks signed bounds, the complete independent selector partition and a deployment binding for each leaf. It retains the first open interval when a leaf has no qualified proof. The numbered handoff reopens the original collector, deployed classpath and raw leaf statements. A target can disable HotSpot performance counters for its JVM control. The source lock and invocation record the flag, so independent JVMs sharing a temporary directory keep their diagnostics out of the observed stream. A released receiver certificate retains its checked instructions, assumptions, solver queries and first remaining public obligation. [Interval qualification](examples/tools/targets/interval_cover.py) · [Stream evidence](examples/tools/targets/stream_evidence.py)

[Proof cache identities](lib/README.md#native-costs-and-identity) include the full executable digest. [file_cache.rs](lib/src/file_cache.rs) checks open-file identity before and after a read and can reuse a checked digest record in an explicitly selected proof cache. The live deployment index asks for call graph detail alone when its consumer does not need per-instruction sites.

[Array induction](lib/README.md#array-induction) reads the selected method and its initializer chain. [induction.rs](lib/src/induction.rs) owns the all-length obligations and the optional two-root caller frame. [The live adapter](examples/tools/targets/array_induction_native.py) binds the target and compares solver evidence. Historical proof inputs stay with their original readers.

[Native SAT evidence](lib/README.md#native-sat-evidence) uses [deadline.rs](lib/src/deadline.rs) and native statistics to name each recorded solver pass in the proof wire. [lrat.rs](lib/src/bmc/lrat.rs) creates and checks evidence in separate invocations against an independently retained request and boundary. [The target adapter](examples/tools/targets/lrat_verdict.py) still decides which ordinary evidence can be submitted. [Portable finite-word solving](lib/src/bmc/finite_words.rs) exposes bounded word decision diagrams through [`JVMCONTRACT_SOLVER`](lib/src/bmc/sat.rs) without requiring Bitwuzla: `finite-words` stops with an explicit unresolved limit refusal when input-bit or node limits are reached, while `cadical-finite` reconstructs the full query from the original inputs, gate and word definitions, permanent assertions and assumptions into bit-blasted CaDiCaL clauses under the remaining deadline, recording strategy, limits, query counts and solver/cache identity while keeping clause transcripts unavailable for term solvers. [TLC state dumps](lib/README.md#tlc-state-dumps) supply raw output and a bound dump to the protocol consumer. Independent state and successor checks remain with the project reader.

[Structured inspection](lib/README.md#structured-bytecode-inspection) shares the Rust class reader, descriptor parser and instruction decoder. [class_inspect.rs](lib/src/class_inspect.rs) resolves a member only at an instruction boundary. [deploy_diff.rs](lib/src/deploy_diff.rs) indexes physical and effective classes, body changes and direct calls. [The adapter](examples/tools/targets/jvm_inspect.py) feeds live inventory and discovery while pinned readers and compatibility records keep their original interpretation. Equivalence uses the original archives when the selected checker advertises that capability and the binding is unambiguous.

[Archive identity and classpath resources](lib/README.md#archive-identity-and-classpath-resources) use [zip.rs](lib/src/zip.rs) and [archive_id.rs](lib/src/archive_id.rs) for member digests and [class_bindings.rs](lib/src/class_bindings.rs) for ordered resources. [archives.py](jobs/archives.py) owns receipt storage, comparison policy and the standard-library fallback. [relocate.rs](lib/src/relocate.rs) takes the previous application directly from its directory or JAR. The all-methods gap scan includes concrete method bodies declared by the primary inputs.

[Scoped native properties](lib/README.md#scoped-native-properties) state prefix cuts, abstract calls and the output sink as explicit premises. [boundary.rs](lib/src/bmc/boundary.rs) owns invocation semantics. [property.rs](lib/src/property.rs) requires JVM confirmation of a scoped counterexample. [proof_wire.rs](lib/src/proof_wire.rs) keeps these results outside the whole-method wire and [reuse.rs](lib/src/reuse.rs) excludes them from caching. [discovery.rs](lib/src/discovery.rs) checks declared access and places opt-in histories in the receiver package.

[Native batch proving](lib/README.md#independent-native-batches) uses [batch.rs](lib/src/batch.rs) for selector bytecode, partition completeness, initializer sharing and ordered per-item proof output. [Selector qualification](examples/tools/targets/native_selectors.py) checks the generated call site and guard, each original claim and any refutation on the JVM. [Interval qualification](examples/tools/targets/interval_cover.py) independently verifies the original half-open cover and each restriction. Historical receipts retain their original admission-source check.

### 4. Qualify, refine and report

The project publisher freezes the evidence for a review and renders its JSON, Markdown and referenced outputs in a private directory. `review_preparation.prepare` reopens the frozen input, qualifies the rows and returns a manifest of the prepared files. The publisher installs them after their checks pass. A corrected renderer can reuse the original collector receipt. [Review preparation](llm-dlc/project-proof.md#what-a-review-says-first)

The same publisher reopens finite selector populations, checked method rules and public caller controls through `project_first_evidence.py`. The plan pins the source, collector, qualifier, deployment and remaining dimensions. An observed selector has one revision and one deployed caller. Checker and original-JVM grades remain individually addressable. Reuse of a native verdict depends on its producing checker and applicable soundness fixes. A public launch can pin the classes reached by one call and the independently compiled caller. [Qualification](llm-dlc/tools/project_first_evidence.py)

A new public comparison can declare its finite guard directly in `plan.json`. The ordinary worker supplies the original observations and the publisher checks the actual argument for each selector, deployment, caller and separate control. A complete selector population keeps symbolic and schedule obligations visible. The plan author records the plausible alternative before dispatch. [New public comparison contract](llm-dlc/project-proof.md#finite-domains-and-observer-controls)

A checked nested-search rule can register independent bounded JVM witnesses under `certificateDetails`. The publisher reopens each caller's registration and source at the producing revision, verifies both ordered deployments and readbacks, and renders the checked provider, method, guard and assumptions alongside those witnesses. The writer includes the witness receipts and reader version in the generation identity. [Certificate details](llm-dlc/tools/certificate_details.py)

Setup resolves a member's role requirements against its family's immutable lock and records the result beside the member. A named test scope keeps the actual report, executed cases, changed members and skips for its own step. A re-pin retains earlier collected source proposals, with the current human grant read separately. [Setup records](jobs/README.md#setup-as-a-tool)

A separate public-comparison assessment can register one retained attempt. The collector checks the original job owner, receipt digest, numbered registration, setup handoff and claim scope. Both publication paths freeze the original outputs and qualify them under the receiving assessment. The new review records which registration the job executed. [Retained attempt registration](llm-dlc/project-proof.md#what-a-review-says-first)

A numbered target or project caller using the strict native checker can bind an individual strong comparison, exchange or volatile read to the JDK reference-array factory and its exact access descriptor. The native engine owns the coordinate, reference identity, return cast and exception effects for one executing thread. A concurrent schedule or Java memory-model claim needs its own evidence. [Reference-array access](lib/src/bmc/reference_handles.rs) · [Bounded concurrency methods](lib/README.md#bounded-schedule-coverage)

A numbered negative control can freeze the exact diagnostic it predicts in `expectedRefusal`. Ingestion matches one native strict outcome against that diagnostic, assertion and assumption. A stop at a different operation retains its own unresolved result and misses the prediction. [Target claim schema](examples/schema/target-claim.schema.json) · [Receipt ingestion](examples/tools/targets/workflow_ingest.py)

For an `(I)Z` selector refutation, [the selector reader](examples/tools/targets/native_selectors.py) checks the reported input against the original JVM's Boolean return, interface flag, caller class digest, JDK version and ordered dependencies at execution and on archived readback. It checks the original guard and exact admitted set independently of the emitted admission methods. The project publisher and example reader use the same check for each saved batch item's wire version, target, exit, assumptions and verdict. A partial sample or a proof relying on an assumed or contracted gap cannot establish strict coverage.

A checker can answer the harness it received while the original question remains open. The target route preserves the raw candidate, replays supported witnesses independently, and calls `workflow.ingest` to bind the claim, artifacts, controls and execution records into a receipt. Qualification can refuse an incorrect binding, an adapter mismatch or evidence that covers a weaker statement. The Rust proof wire reports the engine outcome, direct `(I)Z` predicate replay (`jvmcontract-predicate-replay/v1`) and batch envelopes (`jvmcontract-batch-result/v1`). Its Python reader decodes and checks those envelopes for consumers, including `(I)I` and `(I)Z` selector specialization, interval covers and preregistered project controls (`project_formal_predicate.py`). [Proof wire](lib/src/proof_wire.rs) · [Wire reader](lib/python/jvmcontract_io.py) · [Direct JVM replay](lib/src/jvm_witness.rs) · [Native batch](lib/src/batch.rs) · [Project predicate qualifier](llm-dlc/tools/project_formal_predicate.py) · [Qualification](examples/tools/targets/qualification.py) · [Receipt ingestion](examples/tools/targets/workflow_ingest.py)

When a task stops, the agent follows the first unsupported operation or missing observation. It can repair preparation, supply a caller, extend an adapter or improve the proof library, then rerun the frozen claim. A change to the claim, bounds or startup assumptions gets its own scope. Keep the original outcome beside the new one. A reader should be able to tell whether the process ran, the promised work was delivered, the prediction matched, and the evidence answers the source claim. Passing the selected claims leaves other behavior unexamined. [Startup qualifications](examples/tools/targets/startup_facts.py) · [Execution history](examples/tools/targets/executions.py) · [Job result fields](jobs/README.md#what-its-result-says)

The change plan carries preservation questions alongside the original claim outcomes. Its review joins named observations to changed methods on the effective deployment pair, keeping static reach, executed bodies and measured effects separate. The same review appears in planning, in the run watcher's summary, and beside the final plan. Read a saved plan with `examples/tools/build.py --change-plan review FILE` or `llm-dlc/tools/single_run.py summary NAME --change-plan FILE`. Start a watcher with `--change-plan FILE` to follow a plan in its workspace. [Review projection](examples/tools/targets/preservation_review.py) · [Change planner](examples/tools/targets/change_plan.py)

For an admitted public input shape, `--preserve-domain FILE` asks the planner to rank bytecode sites and generate additional finite observations. The recorded caller runs with both deployments and repeats each measurement in a fresh JVM. A caller-owned view, callback, or separate durable readback identifies a distinct observation. An independent invariant is checked on each side to distinguish a pre-existing failure from a regression or repair. [Candidate selection](examples/tools/targets/preservation_candidates.py) · [Finite measurements](examples/tools/targets/preservation_experiment.py)

The live plan publishes generated questions before measurement starts. The watcher can show an unchecked method while its caller is running and the qualified observation once the receipt arrives. Fresh inventories record decoded instruction counts separately for the old and new bodies of localized methods. The review sums those sizes over methods still lacking a tied check. Its physical-change lists also identify resources, provider moves, shadowed definitions and class-level uncertainty. [Bytecode inventory](examples/tools/targets/entry_discovery.py) · [Independent Log4j disassembly](verification/preservation/log4j-method-sizes.json)

Stage 2 can also keep typed preservation obligations with their original source, domain and intent. The application planner accepts direct checker receipts when both deployment graphs and class digests match. A reviewer can rescore a named field on one measured input with `--change-plan assess-fields`. Opening that assessment verifies the source plan and its measurement again. The watcher retains the original deployment pair, method inventory, cohorts and findings, and links each reviewed comparison to its original question. [Statement qualification](examples/tools/targets/preservation_routes.py) · [Field decisions](examples/tools/targets/preservation_scope.py)

A generated comparison can start from just the registered input domain and return question. The deployed method signature and changed operation determine the additional readbacks. Predicate-only decisions can reuse retained fields. Changed receiver, history, provider, model or fixture identities require new evidence or a named refusal. [Planning, execution and resume on the same question](verification/preservation/entrypoint.json)

A changed transactional JDBC write or Kafka send can nominate an external readback. The planner resolves a public method and a supported virtual self-call on its concrete receiver. A separate physical database connection can qualify committed rows. Recording a send at the modeled boundary qualifies an attempt and its payload. [Boundary selection](examples/tools/targets/preservation_boundaries.py) · [Independent readbacks](verification/preservation/external-boundaries.json)

**Follow one claim.** Apache Commons IO’s byte-order-mark stream can read ahead of its delegate. After a reset, which bytes remain? Example 338 specifies 36 histories over payload, byte-order mark, inclusion policy and reset mode. The parent receipt records the native checker finding `code=13` and a JVM run confirming the violation. The fixed revision establishes the projected claim over all 36 selectors. Both receipts match their expectations. [Frozen claim](examples/338-commons-io-bom-reset/claims/bytes.json) · [Independent expectations](examples/338-commons-io-bom-reset/controls/table.json) · [Parent receipt](examples/338-commons-io-bom-reset/receipts/bytes-parent/20261120T195050Z-e78d3bc3/result.json) · [Fix receipt](examples/338-commons-io-bom-reset/receipts/bytes-fix/20261120T195057Z-abe53116/result.json)

The ordinary project publisher also qualifies retained consumer observations. The case names the observer,
frozen question and independent control. The shared reader checks the producing command and source revision,
assessment, ordered deployment and collector digests. Both review formats use its qualified records.
A replayed counterexample and bounded proof can answer a change question while the uniform property keeps its
separate side verdicts. [Qualification and records](llm-dlc/tools/project_consumer.py)

## How execution changes the next plan

The numbered field-order route binds both actor methods to one original class from the prepared replay task and checks its serial JVM controls. Its shared reader enumerates SC accesses, rechecks every enabled prefix, and computes program-order and volatile happens-before edges. A separate enumeration over ordinary read sources and synchronization orders checks the return bound. The receipt identifies each open Java claim independently of the SC result. The plan exposes the frozen question under its binding task. [Field-order semantics](examples/tools/targets/field_order.py) · [Publication and store-buffer controls](examples/651-volatile-publication/memory-order.json)

A protocol registration can request the shared `one-slot-permission/v1` successor check. Each scalar TLC row identifies a source state, an actor action and its target. The library rederives the enabled steps from the initial state, checks the target and tracks a distinguished installation through callback entry. The project publisher reopens the complete dump for an assessment with fresh or reused caller evidence. Its Markdown and JSON report the checked model scope, including the retained actor bound. The original JVM and strict bytecode questions retain their own evidence. [Protocol publication](llm-dlc/tools/project_protocol.py) · [Permission checker](lib/python/slot_permission.py)

Landing puts the example, its evidence and any implementation changes on the line from which later work starts. There are two forms of reuse. A later run can reuse a receipt when the proof inputs and bindings still match. It can also apply a landed recipe, adapter or checker feature to a *different* change, which needs evidence of its own. A reproducible gap can become a finding and supply the next brief with a failing fixture and an independent control. That brief can then test whether the next real consumer succeeds. [Proof identities and reuse](lib/README.md#who-owns-which-decision) · [Findings and closure evidence](verification/findings.md)

**A transfer that happened.** The team froze the shared plan and helper-proof code after ThreeTenBP #77, then used it on Apache POI #1420. On a retained formatter, the US-English currency output changed from `0.001` to `0.001000000тг.`. Ordinary number and date formatting stayed stable across the registered locale histories. Three of the four claim-and-revision combinations reused evidence when the plan ran again. The stronger strict public attempt still stopped at `Locale.equals`. The next project gained a working capability with a recorded limit. [Frozen implementation](lib/benchmark/organic-composition/freeze.json) · [POI registration](lib/benchmark/organic-composition/poi/registration.json) · [Landed results](llm-dlc/loops/organic-java-pr-capability-composition-fast-follow-results.md#apache-poi-1420)

The trace CLI binds five checkout-specific services for each command. The repository service supplies guarded jj and Git reads. Local state supplies redaction and caches. Traces owns manifests and publication. Decisions owns review and allow-list changes. Operations contains the commands that workflows call. Checkpoint, release, rehearsal and delegation take these records through their entry points. The guarded jj dispatcher also observes a read-only scope entered after binding. [Contracts](llm-dlc/tools/sync_interfaces.py) · [Composition](llm-dlc/tools/sync.py) The [uploader](llm-dlc/tools/trace_uploader.py) owns CDN transport and verified uploads. The [publisher](llm-dlc/tools/trace_publisher.py) owns the summary, index, run projections and publication gate. The [literal reader](llm-dlc/tools/trace_literals.py) reads storage and OAuth credentials for redaction. The private archive owns its separate credential reader. The log scanner records a boolean for hash-shaped URL query values. The uploader uses it to reseal older pending logs and checks the successor before publication. This transformation has no review decision.

The repository context owns checkout paths, guarded atomic writes and jj execution. The Git reader owns paged and streaming object reads, whole-batch failure and the trace check's jj fallback. [Repository context](llm-dlc/tools/repo_context.py) · [Git objects](llm-dlc/tools/git_objects.py)

Served-log verification hashes the decompressed response from the CDN or the validated rehearsal stand-in. The trace store owns manifest views, recorded publication overlays and durable upload receipts. The decisions store owns finding aggregation, masking, terminal checks and decision documents. Command handlers and the delegated watcher retain their authorization and confirmation steps. [Served logs](llm-dlc/tools/served_logs.py) · [Trace store](llm-dlc/tools/trace_store.py) · [Decisions store](llm-dlc/tools/decisions_store.py)

Before adopting a queue writer, [the history comparison](llm-dlc/tools/queue_history.py) replays recorded commands and resolves the proof dispatcher’s separately recorded finishes against one Git commit. It reports missing evidence and differences.

Standalone diagnostics ask the trace CLI for its configured policy. The [policy client](llm-dlc/tools/policy_client.py) sends a question on standard input and receives masked findings. Detection-store administration and profiling use the configured redactor in the CLI process.

The [review qualifier registry](llm-dlc/tools/project_qualifiers.py) names attach and render operations for each supported shape. The [frame entry registry](llm-dlc/tools/frame_qualifiers.py) adds coverage selection for callback and exchange entry. Collectors depend on these registrations; qualifiers consume pinned evidence directly.

The [transfer budget](llm-dlc/tools/transfer_budget.py) owns host request slots and measurements. The archive and [reporting commands](llm-dlc/tools/transfers.py) use that primitive.

The [queue state store](llm-dlc/tools/queue_state.py) owns the [versioned queue format](llm-dlc/tools/queue.schema.json), migration, lifecycle and hold transitions, the queue lock and concurrent saves. A prepared transition audit is reconciled with the state actually saved before the next write. The [settings reader](llm-dlc/tools/queue_settings.py) resolves per-entry settings across kinds and defaults.

The [dispatch workflow](llm-dlc/tools/queue_dispatch.py) advances the queue under its handover lock. An independent run watcher uses a nonblocking `next --poll` in a separate process so a code handover can restart the dispatcher safely. The [phase rules](llm-dlc/tools/phase_rules.py) read run endings and setup obligations. The [project submission workflow](llm-dlc/tools/project_submission.py) pins and queues comparisons.
For an active as-briefed pull-request domain, [`project-register REQUEST`](llm-dlc/tools/project_register.py)
checks the admitted comparison index against the ordered setup, collector-backed lock
and local mirror. It reserves the parent's cases and writes comparison, routing and
batch files in the worker. It creates no new queue entry and starts no jobs.
New comparisons pin the owning `parentRun` and `parentPhase`. For these
domain registrations the [manifest generator](llm-dlc/tools/project_evidence.py)
copies the run into the submission header and each row's `projectParent`.
[Batch expansion](jobs/batch.py) checks that all rows agree. The forecast
uses the declared run to identify a live owner. Existing comparisons without
a phase remain unchanged. The [blocker workflow](llm-dlc/tools/queue_blockers.py) checks the landed evidence before returning a set-aside entry.

The [architecture test](llm-dlc/tools/test_architecture.py) checks two boundaries against the tools on disk: only the queue state store writes the queue file and an entry's lifecycle fields, and only the transport, archive and redaction modules read the storage credentials. Until 2026-12-08 it also held the tools to a recorded map of import layers, cycles and deferred imports, and to size budgets, each of which could only shrink; the user removed them, preferring a refactor when one is needed to limits on agents.

The run controller, worker view and admission workflow read the same [run record](llm-dlc/tools/run_record.py). Its helpers also read command text and write run messages atomically. The [queue settings](llm-dlc/tools/queue_settings.py) supply entry names and insertion order. The queue controller records a stopped phase’s landing, and the [queue keeper](llm-dlc/tools/queue_keeping.py) reports a settled setup batch once.

The [standalone product](engine/cli/README.md) composes replaceable [Rust packages](engine/guide.md).
The [CLI](engine/cli/src/main.rs) owns demo, log, id, run, pick, link, withdraw, why, compare, impact, path, snapshot, replay and the optional swarm simulation.
[Session views](engine/cli/src/sessions.rs) own `itl sessions`, `show` and the invocation scope of `link --invocation`, `why` and `withdraw`.
Repeating `--invocation` selects steps across sessions for one commit.
The command resolves the revision once, checks the selected steps under
one writer lock and records new assertions together with any new commit
observation in one journal group. Each step retains its own assertion ID
and withdrawal history. Later steps require a separate assertion.
`itl sessions --json` and Python's `Events.sessions` return the journal
head, sessions ordered by their latest start, the steps within each and
the distinct commits with active links. The index reads session details
without opening application packs. The commit view owns link scope.
`itl show INVOCATION` selects an applied start from the [standard view](engine/standard/src/view.rs).
A standalone turn import, a single-step contribution and an application input
that cites a start all lead to this view. It includes the step's input handoffs,
tool results, direct references and their downstream reactions. The full session
view adds later consumers, choices, other steps and whole-session assertions.
Declared uses through a pick follow its recorded winner. A full observed commit ID
can still open the recorded assertions when Git no longer has the object.
`itl why REV --json` and Python's `Events.contributions` return the resolved
commit, journal head, assertions with withdrawal IDs and the invocations
covered by active links in start order. Each assertion retains its original
scope. A session assertion covers later steps without creating new assertions.
The default projection reads standard observations and session details
without opening application packs. With `itl why REV --tools` or
`Events.contributions(tools=True)`, the same set of covered invocations
selects turns in one pass over the application packs. The
[turn reader](engine/cli/src/events/turns.rs) supplies the same capture
failures and tool calls as `show --tools`. Missing application data
withholds the entire tool list in text and stops the combined JSON report.
For `itl why REV --file PATH` the [Git adapter](engine/adapters/src/git.rs) reads one bounded regular blob
at that revision. For `itl why REV --changed`, the adapter compares each parent
tree with the resolved commit, fingerprints distinct bounded blobs once and
retains each changed path's parent for the duration of the query. The view
suggests steps with matching output fingerprints on the corresponding immediate parent.
Existing links and withdrawals suppress suggestions. Only the operator can confirm a contribution.
[Private attachments](engine/local/src/payload.rs) bind an optional label, a single-step assertion or its withdrawal to an invocation by a v1 extension (topic 0x49544c09).
With `run --file-names` the harness also records the last UTF-8 path component for
each captured fingerprint. Instruction and matched input names accompany the start in
declaration order. A successful output name accompanies the finish. The session reader
uses these details as labels only. Older readers of the detail topic can reject
unfamiliar variants. A v1 Linked assertion continues to cover the whole session.
The local store distinguishes a missing attachment from invalid permissions
or a digest mismatch. With a missing detail, the text views of `sessions`,
`show`, `why` and `log` keep process history and withhold step links and
suggestions for the affected invocation. A missing application pack makes
`show` omit application activity. Replay and JSON views require every
attachment in their projection. Scoped links and withdrawals check all
details of the target invocation. Whole-session withdrawals use the standard index.
[Application events](engine/cli/src/events.rs) own `itl events`, checked batch append and occurrence deduplication on that same journal.
Topic 0x49544c0a commits to the retained JSON. An initial Git observation anchors general appends and declared imports.
The foreground harness binds its tool observations directly to the invocation. Application inputs name earlier records.
The event decoder treats object keys literally and rejects duplicates at every depth.
The CLI distinguishes JSON and byte limit refusals on append (exit 3) from journal
errors. A refused handler result lets the Python client record failure and continue
with the next subscription. An ambiguous write still stops dispatch.
An ID already used incompatibly in the journal or in the same group causes
`events append` to exit 5 before writing that group. The Python client exposes
the ID through `OccurrenceConflict.ident`. A conflict while recording a
reaction request or outcome stops dispatch.
The [Python client](engine/python/itl_events.py) splits ordered imports with
`Events.append_batches`. Each group commits independently. Closing records
share the last group. The discovery and writer adapters use this to advance
their views only after importing all inputs. Import never dispatches a reaction.
`itl events --from ID` follows inputs backwards and results forwards independently in journal order.
`itl events --session NUMBER_OR_ID` and `itl events --commit REV` share
their starting observations with the reaction reader below. Python exposes
these selections through `Events.read(session=...)` and `Events.read(commit=...)`.
Session numbers use the order of `itl sessions` at the selected revision.
The reader follows application inputs forward in one pass. A result reached
from several steps appears once and retains every input ID. An independent
input to that result stays outside the trace unless reached separately.
The same workflow replay supplies both session membership and printed
links to the recorded winners of picks.
`itl events` and `events changes` share the same source and kind filters.
The [evidence tag reader](llm-dlc/tools/evidence_tags.py) advances a private projection
over complete verified pages. Applications can declare labels in `data.itlTags`.
Built-in rules, an explicit rules file and versioned Python callbacks can add
labels as each observation arrives. An optional classifier receives fixed categories only.
Each label retains the source stream, occurrence and origin. The tag file pins
the policy and all cursors together. No label changes the source event,
confirms an attribution or triggers a handler.
The [live reader](llm-dlc/tools/evidence_follow.py) polls explicitly selected
worktrees. File identity and modification times can skip an idle poll. Only
verified pages advance the cursor. A replacement of the journal, worktree
or tagging policy stops the reader before it can reuse a stale cursor.
The trace keeps the edges of hidden rows for traversal in both directions.
A source or kind filter affects only the output. A matching row keeps its
original input IDs even when the corresponding events are hidden.
`itl events inspect ID` and Python's `Events.inspect` check the journal and open
the one committed pack containing the named event. The CLI links direct inputs
to other events, sessions, contribution assertions or the recorded winner of a pick.
For an assertion the text reader checks the standard claim or opens the cited
detail attachment. The link leads to `why`, where withdrawals remain visible.
`itl events inputs ID` and Python's `Events.inputs` use the same link
resolution as text inspection. The typed references keep their declared
order and multiplicity at one journal head. The reader checks the selected
event and any cited detail attachments. Classifying an application input
uses its journal record alone. Looking up its data checks the pack.
`itl show` lists up to
three direct references per session, invocation or selected pick and keeps each
count and trace link separate. These views reuse the journal verified at open.
Only the workflow projection interprets the choice at its original cutoff.
`itl events lookup` reads a set of application IDs at one head. It selects
attachments before decoding and returns existing occurrences in journal order.
Intake uses this path to preserve the original caller when a receipt is imported.
The Python client's `reaction` checks one trigger, request and optional outcome
together. The word-count example and the factory progress demonstration use
this read without installing a handler.
The [reaction reader](engine/cli/src/events/reactions.rs) discovers v1 requests
in journal order. `itl events reactions --from ID` restricts the triggering
events to that ID and its application descendants. `itl events reactions --session NUMBER_OR_ID`
and Python `Events.reactions(session=...)` use the same selection as the
`itl show` preview. They include the session, its invocations and picks won
by those invocations at the recorded decision.
`itl events reactions --commit REV` and Python `Events.reactions(commit=...)`
resolve the revision through the same reader as `why`. At one verified head,
each active assertion selects its own ID and either a whole session as above
or the exact invocation. Without an active assertion the query fails.
A shared request appears once. All views check the source, keys, versions and exact
inputs. An occupied but mismatched outcome stays distinct from an absent one.
The [Codex](engine/cli/src/events/codex.rs), [Claude Code](engine/cli/src/events/claude.rs)
and [agy](engine/cli/src/events/agy.rs) adapters each consume one authorized JSON stream
on standard input with `itl events import-codex INVOCATION`, `import-claude` or `import-agy`.
The Claude adapter records top-level tool blocks by line and block position, skipping
subagent messages. An unambiguous result inherits its category from the matching
start. A background dispatch result covers only the dispatch.
The Claude parser accepts rate-limit notices before initialization. A new init
after a result must name the same session and follow a notification for a task
started on this stream. Each result closes its tool matching scope. For a
multi-turn stream, the root's `turns` lists init and result lines with each
outcome. A failure takes precedence over an unknown outcome, which takes
precedence over success. The tool reader splits the turns at those lines.
For agy a named init fixes the conversation. Both the declared and foreground
readers then count foreign tool updates in `skippedForeignSteps` when present,
excluding them from tool matching. With no named init, the result must name
the conversation and every explicit ID must agree. Neither reader stores those IDs.
The [shared stream reader](engine/cli/src/events/stream.rs) pairs explicit tool IDs and records
a declared association with bounded metadata. A full input digest pins one edition.
With `itl run --tools codex|claude|agy` the [foreground harness](engine/adapters/src/harness.rs)
relays stdout, retains bounded bytes in memory and reports relay errors separately from child status.
[Capture](engine/cli/src/capture.rs) applies the same parser outside the lock, verifies the original
start under the writer lock and commits `TurnObserved` and its tool rows alongside the exit.
The JSON reader derives the top-level `stdout` field from each extension's invocation cause.
Only rows bound to that invocation enter the observed turn in `show`. A failed relay or parse
leaves `ToolCaptureFailed` without changing pick eligibility or file evidence.
An identical declared import can check a recorded stream without replacing it.
The append checks for a competing provider under the writer lock. The
[turn reader](engine/cli/src/events/turns.rs) follows the Codex and agy observers'
selection, supply and binding references in the same session scan. It checks the
event source and attempt at each step. `itl show --tools` expands each preview. A finish can only
close an explicit matching start in the same turn. Process status and commit
assertions remain independent of both sources.
`itl show --tools --json` and Python's `Events.tools` use the same turn reader
and selection at one journal head. The tool report skips session details
and reaction indexing. It returns the process and turn outcomes, call links
and finish offsets so an application can recover completion order even for
overlapping calls. The [checklist](engine/python/events.md#build-a-check-from-one-recorded-turn)
selects observed stdout failures through this report.
`itl events changes` selects complete groups after an optional cursor and up to
an optional journal head. The local store exposes the group boundaries verified
while opening the view. Its ordered extension index restricts payload reads to
the selected offsets.
With `--stream` the command verifies the captured journal once, closes the file and emits one complete JSON page per line from the verified index.
The Python `pages` iterator uses that stream, pins the first page's head and waits for a clean exit before returning the final page.
Each page checks the referenced payloads against the verified index, even if a writer has since appended more groups.
Repeatable `--source` and `--source-prefix` options select a union of sources.
Repeatable `--kind` options restrict that selection to the named kinds.
Page boundaries, offsets and references stay unchanged. Python's `changes`
and `pages` apply the same selection locally when an older CLI rejects
the options before returning any data. A filtered `Events.read` collects
those pages unless a focus requires the CLI's dependency traversal.
The [journal](engine/src/journal.rs) can consume a verified full history with
`History::into_revision`, keeping the original groups and receipts through an
exact head and rebuilding the owner there. The [local reader](engine/local/src/lib.rs)
uses this in `read_at` and `offline_at`. It checks the whole file against the physical
tip first. The selected history, standard view and attachment index stop together.
The local writer uses `LocalResume` for a clean existing journal. One replay
provides the history for the view and the verified owner for a possible append.
Before writing an intent, the writer locks the journal file and checks the header,
each frame digest and the end of the file again. Pending intents still use
`Journal::resolve`.
`sessions`, `show`, `why COMMIT`, the event trace, inspection and lookup accept
`--at HEAD`. Printed links keep that revision and any snapshot directory.
Historical commit views take a full Git object ID. Live file suggestions remain
separate. Python event and reaction reads accept the same revision. Factory
reports including `show --from` use one read to reconstruct their inputs at that head.
Session detail counts direct references from applications. The same session, contribution and application
views can read a private snapshot with `--offline DIR`. Commit lookup there requires a full object ID.
The [local store](engine/local/README.md#storage-contract) uses a shared
directory lock for readers and an exclusive one for writers. When waiting
for that lock, both keep the same access mode on `writer.lock` if present.
Readers capture a clean head, open journal and physical length together,
then release the directory lock before verifying the captured bytes.
Each recheck reads that same extent with an independent offset. Only a
fully verified history can be narrowed to an earlier revision.
The [report writer](engine/cli/src/report.rs) closes the journal file
and renders from the selected index. It checks each private attachment
against its recorded digest. An append during verification or rendering
leaves the report at its original revision.
The writer buffers the report until rendering succeeds. A warning about
a missing live Git object also runs outside the lock.
Navigation commands
in an offline report carry the snapshot directory through subsequent reads.
The exported [Python interface](engine/python/itl_events.py) owns explicit live subscriptions, request recording and outcome capture.
`emit_many` commits one source batch, then requests reactions only for newly recorded IDs.
It checks subscription selectors before installing handlers. By default the client
saves each outcome separately. With `reaction_batch_size` it groups independent
requests and outcomes at each level of the chain. Only definite payload refusals
permit splitting a write of frozen results. An unknown outcome stops dispatch.
The subscription's `then` method attaches a handler to that step. The client
freezes the tree at the start of the emit and uses a fresh completion as
the next trigger. A separately supplied event with the same shape cannot
start a follow-up. `Events.reactions` reads the CLI's request summaries.
Each subscription receives its own input copy. Callback exceptions propagate after the
other handlers run. A recording failure stops dispatch.
Import, offline replay and projection have no dispatch step. The application supplies all executable handlers.
For `itl demo DIRECTORY` the [example](engine/cli/src/impact/request/demo.rs) builds a synthetic standard journal in memory.
The local store verifies and saves it to a new offline directory. The ordinary request and budget readers render three pinned stages from that recording.
The proposed selections never change the simulation or authorize work.
For `itl snapshot DIRECTORY` the [local store](engine/local/src/snapshot.rs) captures the clean head,
open journal file and byte length under the shared directory lock. An optional
`--at HEAD` requires that exact head at capture. Writers can append during the copy.
The store verifies the copied prefix against the captured head and uses its standard
index to copy and check referenced payloads before publishing the offline directory.
The [local adapters](engine/adapters/README.md) read Git or saved jj revisions and forward explicitly launched commands.
The [harness](engine/cli/src/capture.rs) records start and outcome separately and by default runs the foreground command even when recording fails.
`itl id` supplies a fresh candidate handle. With `run --once ID`, the local writer checks for prior use and commits a new start under the same lock before launch.
With `run --events`, the child receives this executable, the invocation ID and
its start revision in the environment. The child chooses which facts cite the start.
When the revision is present, Python's `Events.launched()` uses
`events append --launch INVOCATION HEAD` for every batch. The writer checks that
the named group contains that start under the append lock. A missing launch
exits 4 before staging the batch. This keeps a reused invocation ID in another
worktree from satisfying the check. Plain imports remain independent of the environment.
A prior reservation or uncertain commit blocks this launch. With `run --events-if-available`
the caller explicitly allows dispatch when the recorder cannot confirm a start.
In that case the wrapper removes inherited `ITL_EVENT_*` variables and replaces itself with
the command, skipping any stdout observation. This mode excludes `--once`, `--request` and
`--context-from`. Recovery never dispatches the child. The completion must find the full committed start group on the original stream, including every dependency.
This applies to one intact local history. Reconciliation of external effects remains the destination's responsibility.
The [standard library](engine/standard/README.md) owns v1 observations, duplicate and conflict handling, and causal references.
The [workflow projection](engine/standard/src/workflow.rs) resolves explicit context and file dependencies from the same journal groups as the observed starts and finishes.
For `run --context-from ID` the harness requires a committed start and records a conversation marker beside an ordinary dependency.
Replay checks both against an earlier exit or signal and retains any separate use of the same result.
The workflow exports these roles as v4 and the trial as v5 when present on either side.
It reconstructs a trial at two committed heads, keeping the original outcomes separate from later alternatives and the union of their new prerequisites.
Without conversation markers, multiple roots in `impact --export --since` use the v4 trial. Every root must be new at the selected head.
The [selection rule](engine/src/selection.rs) decides by earliest rank or declared list priority, retaining ties, pending candidates and missing observations.
The [standard projection](engine/standard/src/workflow/pick.rs) binds the candidates, rule, visible journal prefix and decision to one group.
The [pick command](engine/cli/src/pick.rs) holds the writer lock through selection and append. A stable ID reconciles retries against the original decision.
The impact reader compares the value of each selection under a different order, transferring bytes only from an independent observed winner.
For `impact --wait PICK ID` or `--wait-all`, the same Rust rule includes every arrival through a requested candidate or the last pending completion.
An unobserved boundary leaves the choice unresolved. The v3 projection records later completions separately from the original pick.
Python checks each window independently, adds receipt edges to a separate graph and binds the windows and the comparison to the original inventory.
The scenario holds observed completions fixed and makes no scheduling prediction.
The [sparse fork index](engine/src/dependencies/forks.rs) follows dependent occurrences, keeps missing evidence independent of changes and permits transfer at matched bytes-only observations.
For dependent replacements the index follows the proposed sources in dependency order, requiring a path to complete evidence outside the changes.
An automatic match also requires all inputs of its deciding choice. Python checks the restored graph independently, retaining the earlier independent-only rule for selection receipts v1 and v2.
A scoped review follows nested sources and propagates missing openings across proposed replacements.
For an experiment proposal it uses a [minimum cut](engine/src/dependencies/closure.rs) to price matching outputs once across shared paths.
The Python client checks coverage and a flow of equal value before reporting a conditional minimum. Only a separate observed match can restore support.
For a returned branch, `Forks::plan_after` rechecks the replacements and gives verified transfers zero capacity.
Python's `Impact.plan_matches` rejects a price charged twice or a lower bound that still crosses a verified match.
For a shared study the [single-match index](engine/src/dependencies/forks/singles.rs) identifies which offered outputs occur on every edited path to a claim.
Python checks the gains using independent forward simulations and prices a joint cut over the union of edits for the same protected set.
The study receipt binds every named forecast, the prices, scope and budget. A local update checks the observed source separately under each proposal and keeps unavailable results visible.
For a multi-file update the same index follows both original prerequisites and optional matches, starting only from complete evidence.
It drops redundant offers but retains a match that another source would otherwise need to justify itself. Python removes each such match in turn to check its necessity.
The v2 update binds the complete file mapping and the status of each offer under each proposal.
For a shared budget the [fork index](engine/src/dependencies/forks/allocation.rs) rechecks transfers separately per proposal.
It derives alternative sufficient file sets for each reopened, complete claim and sends them to the shared cost solver.
The solver prices a file once across all the claims and proposals it could help. It refuses on search exhaustion.
Python checks every improvement independently and propagates the selected matches over each forecast.
The v1 allocation receipt binds the inventory, named edits, omissions, replacements, prices, budget and selected claims.
Only previously verified transfers carry forward. A hypothetical matching file confers no support.
With named procedures the v2 allocation binds the proposed output, price and inputs of each method.
The fork index admits a procedure only where every declared input is already supported.
Two methods for one file can reach different proposals. A pair covered by both earns credit once.
The Python reader checks each procedure's scope against the same verified forecast before combining prices.
For a local allocation return, the client compares each submitted start's direct graph inputs with the chosen procedure.
The [Rust return comparison](engine/src/dependencies/forks/returns.rs) checks each eligible source against the incoming forecast.
It prefers the first supported match per file, then recomputes which old and new transfers are still needed.
Python checks eligibility from the declared inputs and independently replays the resulting graph and conditional gains.
The v1 allocation return binds the allocation, later head, attempts, observed inputs, outcomes and remaining gaps.
Successive trials use the Rust window at the preceding head with the client's retained projection.
Excluded starts and late updates to frozen gaps cannot silently enter that projection.
An offline history retains its source directory for subsequent local trials. No path is part of the study identity.
For a selected allocation, Python's `Allocation.prepare` replays the whole proposal and binds the selected methods in name order to new local attempt IDs.
The [supply request](engine/cli/src/impact/request/supply.rs) carries the allocation digest, parent head, targets, inputs and any required instruction digests.
For both supply and fresh requests the [launch guard](engine/cli/src/impact/request/guard.rs) checks the reservation under writer exclusion and the declared roles before launch.
Replay checks each recorded attempt's session, input roles and instruction observations against the pinned request.
The CLI treats the supply allocation digest as a reference and reports launch status at a chosen boundary.
Python's `SupplyRequest.progress` checks the recorded starts and recomputes the consequences with the original allocation.
The v1 supply progress receipt binds the request, head, state per method and any resulting allocation return.
For a local journal review, Python records each earlier parent head, inventory digest and selected trial roots.
`History.replay` reads a caller-selected snapshot at those boundaries and checks the resulting inventory and question against an independent question pin.
The v1 supply review wraps a journal review of the allocation, its request and one progress receipt.
`SupplyProgress.replay` requires an independent request pin and later head before checking that receipt and rebuilding the returned branch.
These packets describe how to recover the question and evidence without choosing a path or an executable for the reader.
For another intervention, `Forks::reuse` accepts several permitted matching sources per file.
It follows original inputs and alternatives to a fixed point, retaining the first supplier that justified each restored value.
The [dependency check](engine/src/dependencies/forks/grounding.rs) tests whether dropping a transfer would leave circular evidence, revisiting just its ancestors.
Python checks every selected substitution and rejects any remaining permitted pair that could extend support.
The v1 reuse receipt binds all offered pairs, the edit, omissions and the resulting witness.
`AllocationReview.reuse` offers the union of transfers used in its incoming and returned comparisons.
The [reopening limit solver](engine/src/dependencies/limits.rs) maximizes the number of proposed edits retained under a cap on distinct affected claims.
The caller defines which edits must travel together. Python excludes groups conflicting with protections, checks the attainable counts independently and replays the selected groups.
The [impact reader](engine/cli/src/impact.rs) translates local IDs, exports the private workflow and accepts a dense graph for repeated read-only comparisons over standard input.
The [focused view](engine/cli/src/impact/protect.rs) follows each `--protect ID` to first changes and missing evidence.
Without edits it projects the selected ancestry, exposing digests on file edges and keeping pending starts separate from later receipts.
For plain ID and instruction edits it offers complete affected invocation outputs at unit cost and asks the fork index for individual gains and a joint minimum.
The [file budget](engine/cli/src/impact/files.rs) uses the same eligible outputs for `impact --file-budget N`, including after verified returns.
It maximizes additional support for the protected IDs or all original outcomes and checks the chosen files in dependency order.
Only the original prefix can contribute goals and offers. The request budget separately prices outstanding launches.
Its instruction query edits all starts with matching prelaunch bytes at the selected journal head. It counts unobserved starts separately and keeps the fingerprints out of the workflow export.
For explicit `--match PRODUCER OTHER` pairs it resolves the edits, instruction matches and original producers against the parent.
It attaches the union of prerequisites for distinct later sources, then checks all proposed file transfers on the same branch.
Its `--since` comparison counts regained support only for original claims with complete evidence, including indirect consumers.
The [Python client](engine/python/README.md) binds names and claim roles to that inventory, proposes exceptions over caller-defined groups and checks comparison receipts by full topological replay.
The CLI embeds the client and optional scoped reader. `itl python DIRECTORY` creates a new `itl.py` there.
`itl python --share DIRECTORY` adds only `itl_share.py`. Neither command imports Python, reads a project or overwrites files.
An optional question pin requires the intended intervention on that inventory.
The [scoped reader](engine/python/itl_share.py) rechecks a numbered projection of selected claims, including the ancestry of replacement sources.
It binds the graph and proposal independently of each opening. The recipient checks the selected commitments and treats hidden observations as gaps.
The sender replays returned exceptions against both the disclosed view and the original inventory. Only the sender holds the private recipe.
An inventory with choices includes the ordered candidates and their eligibility in its v2 digest.
The v4 inventory binds named selected files to their respective candidate artifacts. A known late receipt must support its file.
The client rejects files depending on observations beyond their decision or arrival boundary.
The fork index checks the shared inputs of each changed choice once and compares each file independently.
For `require_match`, the Rust selection rule filters eligible candidates by the original winner's named files before ranking.
The proposed graph depends on every inspected file, including those that exclude an alternative.
Python replays the filter and checks the v4 selection receipt against the original inventory and intended requirements.
The client checks each Rust selection independently before comparing selection values, conditional byte transfers and dependent claims under the proposed ranks.
Its selection explanation includes both file origins, visible inputs, file requirements and excluded candidates.
The effective value trace follows only the supplying file at each transfer.
For a local trial it checks both forecasts against the same original claims. A finding binds the selected experiment, the two comparisons and the outcomes that regained support or became unknown.
For a [context partition](engine/src/dependencies/partition.rs) the caller identifies a chain of direct context dependencies and marks any overlapping roles to retain.
In a v5 Python inventory `conversation` recovers declared predecessors. A partition checks them and always retains overlapping uses.
A turn seen pending by a pick has a distinct completion. Rust checks that completion against the start and redirects the result edge when splitting.
The Rust graph assigns each turn its last earlier input in the proposed group and computes both exposure matrices in batches of 64 edits.
Python checks all pairs independently, preserving original gaps and measuring adoption separately as an ordinary fork at the changed turns.
The v1 partition receipt binds the ordered grouping, scenarios, original history, withheld inputs, migration comparison and both matrices.
Future reachability conveys no support for the new answers.
For declared conversations, the [isolation solver](engine/src/dependencies/closure/isolation.rs) minimizes the cost of removing individual predecessor edges.
It returns a flow on original dependencies or an unavoidable path after removing every offer.
The focused CLI prices each separable context once for direct edit forecasts.
When a minimum would retain a changed input, the solver checks the residual graph for an equal-cost alternative and reports the initial conflict.
The request guard still validates every retained dependency.
Python's `isolate` accepts a restricted set and prices, verifies the lower bound and future reach independently, and checks adoption on the parent.
The v1 isolation receipt binds this question and the outcome, including historical gaps.
For `impact --fresh TURN ATTEMPT --since PARENT`, the [standard trial](engine/standard/src/workflow/fresh.rs) checks the declared split.
It removes one separable predecessor per turn, redirects retained inputs between mapped turns and compares the remaining roles and instruction observations.
The v1 fresh export includes these comparisons and the selected trial, omitting instruction hashes.
The [impact reader](engine/cli/src/impact/fresh.rs) evaluates the union of the original edits and adoption.
Only independent, complete attempts with matching declarations and qualifying prerequisites offer files.
The CLI checks the supplied correspondence. Python's `Isolation.observe` also replays the chosen minimum, requires exactly its starts and independently checks the declared edges.
The v1 fresh review receipt binds the plan, both heads, the mapping, trial inventory, per-attempt findings and both impact comparisons.
No observation of command identity or actual provider context follows from this comparison.
For a named file handoff, `Isolation.handoffs` checks the Rust graph's required inputs against a separate Python traversal from the removed predecessor.
Only additional file observations unaffected by both the edit and migration, with complete evidence, can enter a v2 isolation question through `with_inputs`.
The v2 fresh export compares declarations with the additional required file IDs. It performs no impact assessment.
The focused CLI counts available file handoffs in batches of 64 starts, retaining one example per turn.
The CLI impact comparison with `--handoff TURN PRODUCER` also checks file ancestry and availability under the supplied edits and starts.
The v2 fresh review receipt binds the same handoffs to the new evidence. Unchanged questions retain their v1 identities.
For `impact --prepare FILE` and Python's `Isolation.prepare`, the [experiment request](engine/cli/src/impact/request.rs) binds a parent head, edit IDs, protections, priced offers, handoffs and attempt IDs in canonical JSON.
Python's `History.request` replays the proposal against a separate pin. `FreshRequest.command` constructs arguments for a worker-selected command.
For `run --request FILE SHA256 --once ID` the harness repeats the minimum and handoff checks under the writer lock.
It requires matching dependencies and instruction observations, a new session and a previously absent path for any output.
The standard projection keeps the request commitment in the start group. Marked steps select workflow v5, trial v6 and fresh export v3.
`impact --request FILE SHA256 --status` reports reservations and outstanding prerequisite IDs at the selected boundary.
The read-only `--request-stdin SHA256` variant accepts the same pinned bytes. Python uses it to preflight the entire record ID namespace
at the parent during preparation without exporting unrelated IDs. A recorded consumer missing a required new attempt conflicts with the request.
The [trial window](engine/standard/src/workflow.rs) keeps both verified prefixes available for selecting recorded attempts.
Status also computes interim support under the full proposed edit and adoption. Conflicting attempts suppress this comparison.
Python's `FreshRequest.progress` checks the interim result against independent replay at that same boundary.
Its v1 progress receipt binds the request, head, outstanding and unconfirmed turns, recorded attempts and both comparisons.
A v2 progress receipt also names consumers blocked by failed prerequisites.
The explicit [successor](engine/cli/src/impact/request/recovery.rs) command binds a new v2 request to its v1 predecessor and a checked head.
It reuses independent successes, replaces confirmed failed prerequisites and blocked consumers with deterministic new attempt IDs, and refuses unsettled work.
The original remains independently replayable.
With `--budget N`, the [request planner](engine/cli/src/impact/request/budget.rs) separates required matches from launch prerequisites.
Each planned start is a direct edit. Its file is a mandatory match on each path reaching that file, while a path reaching the decision itself stays blocked.
A second set of edges tracks the launches still needed, including producers of files that may differ.
The [shared cost solver](engine/src/dependencies/limits.rs) maximizes the number of additional protected outcomes within the remaining budget.
It charges each launch once, returns each improvement in ascending cost order and refuses to certify an incomplete search.
Python's `FreshRequest.plan_next` reconstructs the requirements from the checked branch, replays the curve and checks the selection.
The v1 next-experiments receipt binds those findings, the interim receipt, head and budget. No launch follows from this query.
The [offline budget review](engine/cli/src/impact/request/budget/report.rs) renders the calculated requirements and selected IDs with `--html FILE`.
Optional `--labels FILE` annotations stay in the private page. The [browser](engine/cli/src/impact/request/budget/review.html)
and Python's `NextExperiments.choose` can return a different set of goals. The v1 experiment choice distinguishes required matches,
conditional gains and gains requiring further matches among the same launches.
`--choice FILE` and Python's `check_choice` use only the proposed goals as input, recompute every field under an independently
selected request, head and budget, and require the exact canonical bytes. Neither authenticates a sender.
The full comparison and Python's `FreshRequest.check` require the request commitment on every selected attempt.
The v3 fresh review receipt includes each observed request pin. Neither a proposal nor a recorded start authorizes a command.
The [factory demonstration](engine/python/factory_review.py) uses the existing checked path importer and tests the proposed rule against the entire recorded job cohort.
Its [private review page](engine/python/factory_page.py) uses the shared offline document renderer to display verified paths, gaps and alternatives.
The same export pins the publication inventory, session order, candidate effort edits, earlier citation and return positions in `session.json`.
The [session reader](engine/python/session_review.py) replays the shared comparison and every two-session partition by repository, minimizing exposure within the requested adoption limit and citation constraint.
For `--fresh`, the reader marks reconstructed conversation roles and checks minimum fresh starts against an independent partition of the original timeline into contiguous segments.
It compares the returned edit set and both receipts against the selected question. The export saves all questions in `starts.json`.
The browser filters those checked results. Reconstructing the proposal references from source requires the factory importer.
The optional `--handoff` export reads separate Git snapshots for the pre-edit review, returned observation and final review.
The [citation rule](engine/python/citation_handoff.py) drafts receipt substitutions from the earlier questions and returned evidence.
Only the checker compares against final qualified rows. `citations.json` binds the session, snapshot, three packets and expected comparison.
For each improvement under a reopening limit the export checks the rule on the full cohort and saves the proposed guard and plan.
The [standalone limit reader](engine/python/replay_limits.py) pins the inventory and repeats the grouped optimization and graph comparison without executing draft source.
The [attempt order example](engine/python/review_order.py) builds choices from project reports and checked receipts. It compares elapsed times separately from the output files cited by qualified refutations.
The inventory revision binds the displayed clocks, metrics, references and counts of excluded reports. Offline replay rechecks the two intended questions and the derived rows.
The first-completion comparison reconstructs the started set at the first worker finish or collection and checks both list and latest-start priorities.
Its `waits.json` binds the waiting decisions and compares normalized execution rows separately from whole execution files. The original citation links stay independent.
With `--files` the [attempt file reader](engine/python/review_files.py) rechecks the eligible executions against their pins, derives six file interfaces and compares two list priorities under seven requirements.
The private export adds the eligible execution contents in `executions.json` and the checked selections and first row differences in `files.json`.
The [offline page](engine/python/order_page.py) presents the checked rules and single-attempt omissions.
The browser filters these results without running policies or checking the historical sources.
A committed assertion associates a session with a commit until a matching withdrawal.
The [private store](engine/local/README.md) owns worktree scoping, writer exclusion, the local head, interrupted append resolution and verified reconstruction.
The [swarm rule](engine/swarm/README.md) handles simulated acknowledgements and retries through the same public execution API.
None of these commands changes factory authority.

The [Rust event engine](engine/README.md) owns local execution of typed event batches and in-memory forks.
A [sparse branch](engine/src/branch.rs) borrows a fixed parent, copies slots on first use and compares two equal-length suffixes across the union of their touched slots.
It uses the same input validation and transitions as a full copy. Neither kind of fork can dispatch work.
The [engine journal](engine/src/journal.rs) releases receipts after group commit, verifies outcomes during recovery and can restore a pinned history for review.
It retains the original head and effect positions together. Callers borrow the committed head, receipts and requests.
A [snapshot](engine/src/journal/snapshot.rs) pins the rule, stream, ordered slot states and committed byte position.
An independent snapshot pin authorizes a read-only view to skip the earlier journal bytes.
The reader checks the boundary and every later frame against the requested head.
For [single-file writable restart](engine/README.md#restart-a-writer-at-a-snapshot), the engine also authenticates every earlier frame and parent link under the file lock.
An opt-in [segmented store](engine/src/journal/segments.rs) holds one directory lock across rotations and checks each outgoing segment before sealing it.
The host retains the generation pin separately from the event head. [Activation](engine/README.md#bound-writable-restart-by-rotating-segments) switches the selector only after the tracked checkpoint and next segment are durable.
Restart checks the pinned active generation and its suffix. A full audit follows the earlier segments and replays the original journal independent of the snapshots.
It can resolve one uncertain append after the requested head with the same checks as full recovery.
A [version series](engine/README.md#keep-several-versions-without-replaying-the-earlier-ones) transfers exact files and cuts of growing streams.
The [writer](engine/src/series.rs) reuses identical blocks across versions and continues the [digest](engine/src/digest/sha256.rs) on suffixes.
The reader checks the pinned transport, validates every range and restores a requested version directly from literals under its own digest.
A separate audit checks all member hashes. The journal and witness readers still own sequence, signatures and replay.
The [journal timeline](engine/README.md#inspect-pending-requests-across-copies) checks a series of binary journals against each member's independent head.
It uses the same copy planner, frame verifier and settlement rule as the individual readers.
Its [read-only index](engine/src/journal/timeline.rs) preserves the outstanding requests at each batch on every supplied branch without exposing a writer.
The [writer handoff](engine/src/journal/handoff.rs) recovers a separate ownership generation even when its last grant reply was lost.
The host saves one record across restarts and supplies a fenced read and an exclusive conditional swap.
Only the connection winning that swap can append, subject to the store checking its generation on every write.
[Snapshot-backed history](engine/README.md#fork-inside-the-verified-tail) retains that tail for offline edits, with the original batch heads and request offsets.
[Journal comparison](engine/src/journal/comparison.rs) validates all edited positions before restoring the prefix.
It keeps the original slots and compares the complete suffix from the first edit, including unchanged decisions and proposed effects.
It returns an in-memory owner without a store. Only the original receipts have committed request IDs.
[Incremental review](engine/README.md#follow-a-growing-journal) advances either kind of history from its verified head through complete successor frames.
The reader stages touched slots and new groups privately until replay, the independent destination pin and the end of the update all agree.
The [evidence index](engine/src/evidence.rs) commits to labelled records in partition order.
A [selection](engine/README.md#check-a-selection-against-a-growing-journal) authenticates positions and hidden labels against a separately pinned root.
The [first difference check](engine/README.md#verify-the-first-difference) skips equal aligned subtrees, then reconstructs both preceding prefixes from two membership paths.
[Ordered comparisons](llm-dlc/tools/loop_review/corpus.py) bind exact JSON observations to an experiment and checkpoint names. The reader checks both paths against separately supplied roots.
The [journal example](engine/examples/evidence.rs) checks a prefix across an append and audits the selection against full replay.
[Incremental disclosure](engine/src/evidence/disclosure.rs) checks the earlier and latest roots together and requires every newly matching label.
It retains earlier openings and rejects a changed prefix before updating the sparse view.
The [bridge](engine/bridge/src/evidence.rs) locks one such view per cursor and checks the previous count on updates.
The [revision operation](engine/src/evidence/revision.rs) derives a hypothetical root and label counts from replacements at known positions without changing the authenticated view.
The [same traversal](engine/README.md#find-the-next-match-after-edits) can select the first or all matches after those edits, opening the edits and answers under both roots.
The application remains responsible for determining all affected positions and replaying their decisions.
For [coordinated edits](engine/README.md#change-several-inputs-together), the [replay index](engine/src/indexed.rs) rebuilds each affected slot once.
It starts from the initial or snapshot state, or from a [local checkpoint](engine/README.md#retain-state-for-late-edits) no later than that slot’s first edit.
Only the index can produce those checkpoints by replaying the original events. They have no storage or recovery authority.
It observes each affected slot from its first edit in original partition order. The [lease experiment](engine/examples/edits.rs) compares the result with a complete run.
The adapter must group all shared context in one slot and keep routing fixed. The [storage comparison](engine/examples/storage.rs) checks these edits against full replay.
An audit of earlier decisions still replays the complete journal.
For rules with one outstanding group per slot, the [pending projection](engine/src/journal/pending.rs) retains the original issuing positions and payloads under the writer lock.
A [tracked writer](engine/README.md#recover-pending-effects) checks each settlement before persistence and snapshots unresolved groups beside the slot states.
On restart the snapshot pin vouches for both projections. The engine authenticates the entire prefix and advances both through the tail, including a resolved append.
A [read-only replica](engine/README.md#share-a-checkpoint-and-only-later-frames) can receive a tracked snapshot and just the successor frames.
It derives the header commitment from the supplied identity and rule, verifies the independently pinned snapshot and final head, then exposes the original pending effect IDs.
The state-only counterpart retains the verified suffix for forks. Neither import authorizes writing or establishes that earlier events were available.
The clock settles only an accepted sample. Delivery settles only an exact acknowledgement and verifies the whole sink inventory before selecting missing committed requests.
The [comparison](engine/examples/pending.rs) checks the projected sample requests against a retained history.
After a lost append acknowledgement, the writer can [resolve a single batch](engine/README.md#resolve-an-uncertain-append) under its file lock.
It checks the prior head, accepts either that exact prefix or its one matching successor and syncs before releasing receipts.
[Tracked file recovery](engine/src/journal/pending.rs) can resolve the same uncertainty while reconstructing pending requests in one pass under the same lock.
For a store that confirms an append separately, the [conditional writer](engine/src/journal/conditional.rs) builds the identical frame over a sparse copy of the touched slots.
It checks every issue and settlement in batch order. Confirmation installs all changes together.
A fenced read can establish that the exact proposal committed. An empty suffix leaves the proposal in flight.
[Streaming restart](engine/README.md#restart-a-conditional-writer-from-a-record-stream) checks one complete store record at a time, starting at registration or an independently pinned pending snapshot.
Only the authenticated final head unlocks the recovered writer. The store must also check the requested snapshot boundary and exclude earlier writers. An audit of skipped records requires full replay.
The host owns conditional storage, writer exclusion and durability. External delivery still needs separate evidence from the sink.
The [interruption simulator](engine/src/journal/simulation.rs) runs the same writer and recovery checks against an in-memory store that can fail before, during or after a frame write.
A [simulation checkpoint](engine/README.md#interrupt-a-continuation) captures committed state and outstanding effects from a tracked writer.
Trials verify their own successor frames through the same recovery path, preserving absolute byte positions when the trial takes another snapshot.
The checkpoint stays in process and confers no permission to dispatch work.
The [turn experiment](engine/examples/turns.rs) compares recovered decisions and request identities with the uninterrupted prompt edit.
The [turn rule](engine/src/turns.rs) checks historical reply reuse on request commitments from the [Python verifier](llm-dlc/tools/loop_review/turns.py).
[One writer](engine/src/lib.rs) applies the same rule at each partition offset and exposes proposed effects for comparison.
The [timeout transition](engine/src/timeout.rs) shadows [the runner policy](jobs/timeout_policy.py).
Its [history reader](engine/src/timeout/history.rs) reconstructs sample requests and terminal polls from compressed journals.
Given a complete poll sequence, the [timeline](engine/src/timeout/timeline.rs) checks both arms on every applicable poll and indexes measurements by occurrence.
For a changed threshold or sampling window it skips idle polls and stops at the first unmeasured request or proposed stop.
The [script adapter](llm-dlc/tools/loop_review/rules.py) checks projected input types and applies the same transition to live and preview observations on their shared clock.
[Raw imports, capture and disclosure](llm-dlc/tools/loop_review/progress.md#check-the-original-clock) share its checks on recorded decisions and poll bounds.
[Receipt replay](llm-dlc/tools/loop_review/files.py) also checks the recordings inside a gate review.
An optional [time assessment](llm-dlc/tools/loop_review/assessment.py) on `diff` and `verify` binds the current interpretation and v1 receipt after scalar comparison.
It evaluates consistency, declared intent, input coverage, outstanding worker outcomes and preservation separately for time requests and warnings.
The portable reader can reproduce this record. Its scope excludes execution authority and the original author's unrecorded adapter version.
[Embedded pages](llm-dlc/tools/loop_review/scope_exchange.py) check their full time history before opening the question selection.
The [worker projection](llm-dlc/tools/loop_review/projection.py) checks normalized job and step times, worker status and Boolean evidence flags before raw import, receipt replay, disclosure and fresh test comparison.
The script adapter requires distinct positive integer positions in recorded order, allowing gaps for skipped steps.
A phase fork checks worker results even for an unowned setup receipt. A joint review requires the proof and time records to agree on the JSON types of their shared fields.
Capture and disclosure batch the standalone journals of each job. Complete previews cover both arms together.
With [optional poll recording](jobs/README.md#observe-an-earlier-threshold), the worker keeps the common clock even after a preview stops.
The [time review](llm-dlc/tools/loop_review/progress.md#open-the-first-missing-measurement) reports the first unsupported request and blocks later changed steps of that job.
The runner reads queue timing separately from `Runner.finish_result`, which derives usage, attention and outcome from supplied observations.
A recorded zero-second string bypasses the raw step rule as it does in the runner. The generated numeric-zero control still calls that raw rule.
The [canonical JSON reader](engine/src/canonical.rs) checks complete record bytes while selecting exact values by object path.
It keeps the original number types, checks decoded key order and bounds nesting before returning borrowed spans.
The [Python adapter](llm-dlc/tools/loop_review/native.py) loads the checkout's [in-process bridge](engine/bridge/src/lib.rs) and checks its source fingerprint before using it.
Automatic discovery stays checkout-local. Explicit Rust selection also accepts a trusted Cargo target directory and the [rehearsal](llm-dlc/tools/loop_review/quorum/rehearse.py) mounts that build for a second check.
The bridge bounds each borrowed input and callback transfer before crossing the interface.
The optional turn observer and the offline verifier use the same [stream transition](engine/src/stream.rs).
The factory retains live scheduling, process control and all external actions.
The portable zipapp carries a source-only implementation for independent replay.
The [command parser](llm-dlc/tools/loop.py) binds an adapter's options and handler together for a single invocation.
It keeps static imports, the offline guard and the checkout-only command boundary. General help and the script parser load all available interfaces.
The [tiered runner](lib/tools/test_costs.py) builds the engine workspace separately from the verifier and checks its [contract tests](engine/tests/event_engine.rs), package tests and [adoption scenarios](engine/cli/tests/adoption.rs).
For a change to a bridge fingerprint input or the Python binding, the ordinary changed-test run builds a locked release library in a separate test target.
It runs the engine, reservation, recorder and inventory reader contracts in distinct Python and Rust modes. Explicit Rust mode must load a matching library.
The [inventory](lib/tools/cost_inventory.py) reads both source trees, including when [rendered from a commit](llm-dlc/tools/writer_projections.py).
The [replay benchmark](engine/examples/throughput.rs) measures predecoded histories on one or more independent owners.

[Factory policy review](llm-dlc/tools/loop_review/README.md) applies the runner’s time rules to committed inputs.
The [offline document renderer](llm-dlc/tools/loop_review/document.py) owns the shared stylesheet, exact script and style hashes, inert JSON encoding and framing of each review.
Individual page modules supply a trusted body, local program and a projection of the observations.
For [page-backed references](llm-dlc/tools/loop_review/reference.md#use-the-original-review-page), the [Rust adapter](engine/bridge/src/observations.rs) locates the two detached objects inside the pinned input.
The [reference reader](llm-dlc/tools/loop_review/review_reference.py) checks every surrounding field and the restored journal digest before witness verification checks the signature, inner inputs and regenerated page.
The [offline tour](llm-dlc/tools/loop_review/tour.py) regenerates four examples from this reader’s pinned inputs.
Its [stall comparison](llm-dlc/tools/loop_review/progress.md#follow-the-whole-comparison-offline) pairs the historical search with a signed import from a separate runner experiment and a fork of that import.
The [combined page](llm-dlc/tools/loop_review/tour_page.py) opens each original review in its own frame.
Verification compares the received bytes with a fresh build without interpreting the received file.
[Capture](llm-dlc/tools/loop_review/capture.py) consumes the viewer’s reconciled jobs before rendering and joins explicit run identities to the queue journal.
The [launcher](llm-dlc/tools/feature-loop.sh) marks work cycles for [job attribution](jobs/README.md#which-turn-submitted-a-job).
The pipeline checks the scope and checkout before recording the leg and cycle in the job and its receipt.
The [family gate](jobs/family_gate.py) discards a turn when changing its run.
The [version reader](llm-dlc/tools/loop_review/capacity.md#recognize-a-runner-after-a-collector-change) can recognize the same admission and clock rules across changes to submission metadata while retaining each exact code digest.
The [job reader](llm-dlc/tools/viewer_snapshot/job_history.py) checks typed agreement with the embedded spec and shares the turn projection between private inventory and time capture.
For marked jobs with a session, the private capture also computes a thread commitment comparable with a local signed turn.
The [turn comparison](llm-dlc/tools/loop_review/turns.md#which-jobs-came-from-the-affected-turns) accepts an independently pinned job capture with `turns --jobs HISTORY SHA256`.
[Lineage](llm-dlc/tools/loop_review/lineage.py) binds work cycles by exact run, leg and cycle, excluding summaries.
Where both job-session and thread commitments are supplied, each must correspond to just one value of the other across the capture.
The [Rust matcher](engine/src/bindings.rs) rejects competing source coordinates before comparing thread commitments.
For a growing selection, `turns --stream-sweep --jobs` holds the same capture fixed. The script assigns coordinates only for cycles named by this capture.
[Watch](engine/src/turns/watch.rs) binds each coordinate to the thread observed on the admitted receipt. The reference projection revises support, losses and tagged passes as new work attempts arrive.
The parent sweep pin includes the capture digest and unlinked positions by reason. Restart from the original selection to replace the capture.
The [graph](engine/src/dependencies.rs) counts downstream jobs and passes over the same paths as the reply survey, excluding unsupported original replies.
The report identifies local submission claims by capture position and records missing results separately. Neither the turn signature nor a matching thread authenticates a job.
The public viewer wire format and signed numbered projection omit the turn.
The [journal reader](llm-dlc/tools/viewer_snapshot/watcher_history.py) binds each event to its position, source locator and exact byte digest before projecting job lineage, session starts and round launches.
The viewer reports partial evidence when a listed file is missing or malformed.
The three review projections refuse that journal because a gap can change the meaning of every later position.
Job imports from trees without any journal files carry no launch links.
The [Rust budget index](engine/src/budget/sweep.rs) checks original limits, stages and thresholds before a policy or source comparison.
It returns individual decisions for ordinary replay and counts for [time policy sweeps](llm-dlc/tools/loop_review/README.md#compare-many-time-policies) from the same comparison.
The [adapter](llm-dlc/tools/loop_review/timing.py) binds recorded clocks, purpose groups, exceptions and links to inbox flags.
It restores the selected numeric types and request commitments in each v1 report.
The [source reader](llm-dlc/tools/loop_review/engine.py) supplies legacy diagnostics, independent replay for sampled choices and exact comparisons outside the index's numeric range.
Its original bytes remain the reference identified by v1 receipts.
The adapter also checks complete stop decisions before the v1 fallback when the job estimate or timeout is absent.
A missing budget and a missing warning are independent. A changed request leaves its worker outcome and warning open.
The [runner](jobs/pipeline.py) supplies the job purpose to its [budget and warning functions](jobs/runner_time.py).
Its `step_timeout` projects the step specification to the same duration inputs as the review and handles an explicit zero ceiling directly.
The reader preserves the [version 1 time rules](llm-dlc/tools/loop_review/time_v1.py) by their original source bytes so the baseline stays fixed across runner edits.
The [live rule](jobs/timeout_policy.py) exports detached samples and checks the types, ranges and order of replay inputs.
The [source comparison](llm-dlc/tools/loop_review/impact.md#what-the-reader-checks) recognizes both observation implementations as complete revisions, keeping candidate code identity separate from compatibility.
When a [draft](llm-dlc/tools/loop_review/proposal.md) retains the newer journal on an older witnessed edit, the writer rechecks the typed answers with that local program and identifies both versions.
The [checkout check](llm-dlc/tools/loop_review/scope_case.py) reproduces the old case with the original module and checks all three rounds against the new answers before sharing the local report.
[Stall threshold search](llm-dlc/tools/loop_review/window.md) finds a range of multipliers from the recorded step times.
The [Rust budget index](engine/src/budget/sweep/window.rs) searches for restorations, step crossings and the last multiplier that leaves room on a recorded clock.
It retains count changes and step boundaries. The [reader](llm-dlc/tools/loop_review/window.py) rechecks both sides of each reported boundary with the pinned rules and compares the selected policy by full replay.
The standalone reader locates boundaries independently and caches only tick numbers.
The [browser](llm-dlc/tools/loop_review/window_page.py) returns a choice bound to the first history so later jobs can challenge it without changing it.
With `--progress`, a separate choice tests whether a full stall window fits after an earlier threshold on each recorded step clock.
The reader can draft inactive observation settings for a disputed choice while withholding a runner edit.
The [portable example](llm-dlc/tools/loop_review/window_example.py) retains each December timing observation once, with membership in the earlier cohort.
It can return the same proposal and draft from those inputs. Only the original histories can supply worker request identities for full review receipts.
[Project evidence review](llm-dlc/tools/loop_review/claims.md) follows a time proposal through the observation and setup jobs cited by published JVM comparisons.
The [importer](llm-dlc/tools/loop_review/claim_capture.py) checks the plan, handoff, worker inventories and both measured values against the same Git revision as the time history.
The [reader](llm-dlc/tools/loop_review/claims.py) checks each cited receipt, withholds the link after any changed request and derives named or purpose exceptions.
With [earlier evidence](llm-dlc/tools/loop_review/claims.md#challenge-the-exceptions-with-earlier-evidence), the [origin checks](llm-dlc/tools/loop_review/claim_origins.py) bind copied results to the original assessment and reused measurements to both worker receipts.
The [browser](llm-dlc/tools/loop_review/claims_page.py) returns an ordinary time receipt for the selected alternative.
[Dependency review](llm-dlc/tools/loop_review/paths.md) follows changes upstream of these citations.
The [importer](llm-dlc/tools/loop_review/path_capture.py) takes worker prerequisites, proof launch links and [readiness inputs](llm-dlc/tools/loop_review/supply_capture.py) from one job reconciliation.
It identifies the job that supplied the actual bundle and can check a collected output when the runner recorded no readiness verdict.
The [readiness importer](llm-dlc/tools/loop_review/supply_capture.py) compares a literal resolver invocation with its recorded step, operation, output and working directory.
The [Rust handoff check](engine/src/precedence/handoffs.rs) binds a single result to each producing occurrence and checks receipt availability separately from worker completion.
Missing times leave a gap only when all known times are consistent.
The [reader](llm-dlc/tools/loop_review/path_graph.py) validates the entire inventory before adding readiness edges to the proof fork’s checked launch graph and worker prerequisites.
The [dependency index](llm-dlc/tools/loop_review/dependencies.py) maps these occurrences to dense vertices.
The [Rust graph](engine/src/dependencies.rs) propagates changes and gaps, finds required inputs and shortest explanations, and checks many proposed changes against the same graph.
The [impact study](engine/src/dependencies/impact.rs) distinguishes the primary inputs of an observation from its later context.
[Published claims](llm-dlc/tools/loop_review/claims.py) bind each question to its own worker, any original measuring job and the recorded setup tasks.
The same graph finds required exceptions and projects the four alternatives. The [budget fork index](llm-dlc/tools/loop_review/budget_forks.py) reuses verified parent rows when the policy only adds eligible exceptions.
The ordinary review and [paths --sweep](llm-dlc/tools/loop_review/paths.md#compare-many-time-policies) use the same projection.
The [budget index](engine/src/budget/sweep.rs) supplies changed and unavailable requests in occurrence order for each alternative.
The adapter binds the occurrences to vertices, keeps the fixed launch proposal and publishes each question's state alongside the coverage gaps.
The source reader independently checks the first, last, every 64th and selected projections.
For repeated comparisons the engine retains one projection per ordered output inventory. Each owns its scratch space and shares the immutable graph.
The same projection reverses dependencies for scope checks. Empty input sets leave observations unknown.
The [expanded path review](llm-dlc/tools/loop_review/paths.md#check-the-other-finite-measurements) checks the publisher's inventory at the worker revision and appends verified non-JVM paths after the original JVM positions.
The [registration reader](llm-dlc/tools/loop_review/finite_paths.py) binds both that view and the combined publisher review to the same measurement and setup receipts.
An original signed scope keeps its original inputs and positions. The expanded selection requires its own evidence digest.
A pinned v2 file selects its full question and launch inventory on import, including for a command saved by the browser. Explicit requests for wider coverage reject narrower files.
The [closure optimizer](engine/README.md#price-a-shared-consequence-once) takes weighted vertices and implications.
It finds every distinct maximal selection supported by a linear price and charges shared consequences once.
The adapter owns the weights, evidence and interpretation of the selected positions.
The group planner checks forward sweeps against reverse reachability.
The [comparison](llm-dlc/tools/loop_review/paths.py) accepts time proposals, the same implemented answers as a working-tree review and an optional proof fork.
With [round evidence](llm-dlc/tools/loop_review/rounds.md), each shared continuation requires the prior session context and the returned worker observation.
A job already committed before a change can keep its worker inputs while the final review loses support.
The [browser](llm-dlc/tools/loop_review/paths_page.py) can return a proposal preserving the named upstream jobs or their entire purposes.
[Question scope](llm-dlc/tools/loop_review/scope.md) makes the set of linked observations that need new evidence an explicit target.
The [reader](llm-dlc/tools/loop_review/question_scope.py) traces every changed input to its downstream questions and derives the largest compatible subset of budget changes by job or by purpose and estimate.
The [Rust planner](engine/src/dependencies/scope.rs) restricts eligible groups to each target and tests which assessments can reopen alone.
[Tradeoffs](llm-dlc/tools/loop_review/scope.md#find-the-tradeoffs-before-choosing-a-target) use the same groups for `paths --tradeoffs` and the signed review pipe.
The planner charges only reachable outputs and separates fixed losses. The script checks each alternative against the forward graph before reporting it.
Selecting a price replays the complete scope and checks the worker identities and historical crossings.
The [standalone reader](llm-dlc/tools/loop_review/dependencies.py) computes the same cuts with shortest augmenting paths.
A phase fork stays fixed. The [offline preview](llm-dlc/tools/loop_review/scope_page.py) can return a new target and selection.
Forward replay checks the preview, reports missed and unexpected dependencies and can compare a runner draft against the same target.
The [minimum search](llm-dlc/tools/loop_review/scope_minimum.py) can instead find the fewest changed requests under the same estimate guards.
It protects exposed passes and their inputs and can require time for a stall check on each qualifying failed job.
The [Rust optimizer](engine/src/cover.rs) solves a weighted set cover with separate priorities for overlapping effects.
The script supplies eligible groups and costs, then checks the selected requests on the full dependency graph.
The portable reader retains an independent recursive solver for the same objective.
The [fixed selection](llm-dlc/tools/loop_review/scope.md#change-the-fewest-requests) binds that objective and the draft digest.
Witnessed implementations must meet the protection goals as well as the question target.
A [shared page](llm-dlc/tools/loop_review/scope.md#send-one-private-file) can include the full time history, dependency projection, selection and optional implementation answers.
A [shared price comparison](llm-dlc/tools/loop_review/scope.md#try-another-choice-offline) adds the sweep digest to the starting page.
The reader recomputes the schedule and checks membership of the initial scope before accepting any returned choice.
The [reader](llm-dlc/tools/loop_review/scope_exchange.py) checks the independent file digest, decodes the data section and compares the entire page with a fresh rendering after replay.
The verifier never executes the supplied page. A returned selection can change the target and protection method on a verified proposal.
It retains the original budget and phase edits and cannot inherit implementation answers.
[Witnessed question reviews](llm-dlc/tools/loop_review/scope.md#compare-implementations-with-a-local-witness) bind the original private page and the returned selection before the first candidate runs.
The [reader](llm-dlc/tools/loop_review/scope_review.py) regenerates the page, reproduces each signed exchange and propagates the resulting requests through the same dependencies.
The [browser](llm-dlc/tools/loop_review/scope_review_page.py) switches between the returned edits, their source diffs, failed controls and affected questions.
The witness reports local process exchanges. The historical inputs remain unsigned.
A [question review reference](llm-dlc/tools/loop_review/reference.md) separates the signed comparison from its two reusable inputs.
With [review --basis-page](llm-dlc/tools/loop_review/reference.md#use-the-original-review-page), the original private page can supply both inputs.
Its independent digest must match the registration. The reader checks the full regenerated page, including the price comparison when present.
The [reader](llm-dlc/tools/loop_review/review_reference.py) restores the complete journal under its original digest before checking any witness claims.
The [bridge](engine/bridge/src/lib.rs) reads the envelope of each pinned input without building a second object tree.
The verifier still decodes the entire assembled registration and checks canonical encoding, both inner digests and the signature.
The [shared input reader](llm-dlc/tools/loop_review/paths.py) can rebuild the original or expanded December inputs from local Git and [recorded matches](llm-dlc/tools/loop_review/examples/december-sources.json) for files from other lines.
The [importer](llm-dlc/tools/loop_review/path_capture.py) confines those matches to the pinned December projections and checks the resulting digests.
Ordinary capture still uses the original commits. The example’s test counts come from a separately pinned worker observation.
[Interactive forks](llm-dlc/tools/loop_review/forks.md) keep the verified history, time proposal and phase fork fixed while accepting new question targets.
The [reader](llm-dlc/tools/loop_review/scope_forks.py) checks every supported limit, replays retained worker changes and propagates them through the full dependency graph.
It checks the original selection and periodically compares the resulting choices with ordinary replay.
The minimum search can suggest a separate target with the fewest additional questions. No earlier implementation answers follow a fork.
The reader can restore the original page for a separate witnessed implementation.
The [native budget index](engine/src/budget.rs) checks each supported baseline once and groups the reviewed alternatives by exact input class.
For a narrower edit, the [Rust fork index](engine/src/budget/forks.rs) checks job and step limits under both policies, then computes restored requests, remaining differences and measured crossings in observation order.
The [adapter](llm-dlc/tools/loop_review/budget_forks.py) keeps the canonical decisions from one verified parent, formats each restored occurrence with the v1 rule and streams the full ordered result into the receipt digest.
Wider proposals, changes of terms or intent, inbox histories and unsupported numbers go through full replay.
[Interactive replay](llm-dlc/tools/loop_review/scope_forks.py) rechecks retained changes with the original time rules and regularly compares the complete result against full replay.
[The benchmark](engine/review_benchmark.py) times question forks and checks their answers on a signed history.
The [budget planner](llm-dlc/tools/loop_review/precision.md) compares three ways to narrow a proposal with launch choices held fixed.
It groups changes by purpose and estimate, by those fields plus declared readiness keys and replacement status, or by individual job.
The [reader](llm-dlc/tools/loop_review/precision.py) recomputes a returned selection against the parent journal, replays the per-job policy and checks the exact additional questions and changed requests.
The [private page](llm-dlc/tools/loop_review/precision_page.py) and interactive reader offer the same choices. Each is an unsigned proposal on that history.
[Fitting an earlier stall rule](llm-dlc/tools/loop_review/fit.md) protects the inputs to linked questions and passing jobs exposed by the proposed change.
The [search](llm-dlc/tools/loop_review/stall_fit.py) selects an estimate range per purpose and checks it against a job-by-job projection.
The browser returns a plan binding the original declaration, evidence, selected ranges, dependent results and proposed source.
The reader can check a runner edit against those ranges, including probes immediately outside their boundaries.
[Checking a saved rule against later work](llm-dlc/tools/loop_review/fit.md#does-a-rule-still-work-on-later-jobs) reproduces the earlier plan and evaluates its ranges on a second import.
The [transfer comparison](llm-dlc/tools/loop_review/stall_transfer.py) checks for lost inputs, distinguishes blocked paths through earlier and added jobs and limits repairs to the original ranges.
These choices affect replay alone.
[Working-tree review](llm-dlc/tools/loop_review/impact.md) compares two candidate source files against a pinned history and optional declaration of intent.
The [impact reader](llm-dlc/tools/loop_review/impact.py) asks for budgets, step limits under those budgets and supported warnings in separate local processes.
The [Rust planner](engine/src/conditional.rs) groups equal input keys, constructs follow-up calls from the current candidate’s exact answers and gates reuse of each observation on the entire effective request.
The [bridge](engine/bridge/src/limits.rs) preserves canonical JSON call identities and compares effective limits by their binary64 bits.
The [script adapter](llm-dlc/tools/loop_review/conditional.py) matches these batches to the signed question order and checks eligibility against the original worker commitments. The standalone reader derives each call directly.
It builds the same three-file candidate as a signed source review.
It reconstructs those questions and their effects from saved answers offline.
A changed step alone can invalidate the recorded worker response.
With [project evidence](llm-dlc/tools/loop_review/impact.md#check-published-jvm-observations), the source review checks the actual job and step limits along each linked measurement, qualification and setup path.
The optional check requires all linked requests to match, including requests that the time proposal allowed to change.
The runner and publisher use one [regression reducer](engine/src/cover/regression.rs) through the [corpus adapter](llm-dlc/tools/loop_review/corpus.py).
Each supplies indivisible groups, protected positions, interchangeable typed inputs and ordered observations as applicable.
The engine fixes each category's first witness before covering rare inputs and pruning. It shares the coverage index with the exact optimizer.
The runner orders groups by job ID. The publisher keeps the complete input behind a failed omission and records its original call position.
The [regression selector](llm-dlc/tools/loop_review/runner_case.py) reopens a subset of local receipts and requires that they reproduce all three rounds of rule questions before saving a case.
For [earlier stall checks](llm-dlc/tools/loop_review/impact.md#retain-the-steps-behind-an-earlier-stall-check), that selection also retains every in-scope job newly over the 1× threshold.
The case reader recomputes the multiplier bounds and checks which measured steps cross with the selected runner.
The [runner regression](llm-dlc/tools/test_runner_history.py) checks the selected bytes and typed decisions as well as planning and warning generation on the recorded time inputs.
A [source comparison](llm-dlc/tools/loop_review/implementation.md) can draft those functions from a review and challenge a separate implementation on the same inputs.
The [reader](llm-dlc/tools/loop_review/implementation.py) compares the reported decisions with the reproduced proposal and checks generated boundaries separately.
An implementation mismatch can withhold downstream comparisons even when the proposal kept the original worker request.
The comparison uses the canonical argument bytes to distinguish integer and floating-point calls.
The [time adapter](llm-dlc/tools/loop_review/rules.py) compares effective worker limits as exact binary64 seconds across the implementation, source review, collected receipt and repair readers.
A warning checked without a worker plan cannot support a claim about the inbox. Offline audits also check typed receipt flags and the reported count of skipped steps.
When [an earlier exchange](llm-dlc/tools/loop_review/witness.md#older-exchanges) omitted the required argument type, the reader withholds the comparison and any dependent warning or inbox decision.
The checkout’s [local witness](llm-dlc/tools/loop_review/exchange.py) signs the requested candidate order, starts and responses under a separate ephemeral key.
The [offline verifier](llm-dlc/tools/loop_review/witness.py) checks the [exchange journal](llm-dlc/tools/loop_review/witness.md) against the exact review and leaves interrupted attempts unresolved.
The [Rust bridge](engine/bridge/src/record.rs) checks the record shape, unsigned timestamp, exact sequence and previous digest with the [canonical reader](engine/src/canonical.rs).
The host freezes mutable buffers before pinning and authenticates the original signed byte range with Ed25519.
For projected turns the stream codec checks the omitted array and the projector receives a separate copy of the authenticated registration.
The standalone reader checks canonical encoding in Python and rejects the same over-depth records as the native reader.
The [question review reader](llm-dlc/tools/loop_review/scope_exchange.py) consumes the signed registration and its page and input spans together.
It hashes the original values, validates the history and regenerates the page. For JSON output the [replay adapter](llm-dlc/tools/loop_review/proposal.py) keeps the selected confirmed report bytes until the last record has been checked.
It reports the selected match separately from acceptance, which requires a complete registration.
An absent answer and an oversized or malformed one have distinct outcomes.
This is a local observation without independent host or provider attribution.
[One-file source review](llm-dlc/tools/loop_review/proposal.md) registers a sequence of edits before asking each implementation its own follow-up questions.
The [writer](llm-dlc/tools/loop_review/proposal_writer.py) records the numbered import, declaration, source bytes, program identities and signed exchanges with the [answer adapter](llm-dlc/tools/loop_review/answer_v1.py).
The [reader](llm-dlc/tools/loop_review/proposal.py) rebuilds the program bytes, questions and consequences for every registered attempt without executing incoming code.
The [exchange rule](engine/src/exchange.rs) advances one request at a time through the registered attempts for both live local comparisons and historical replay.
The [adapter](llm-dlc/tools/loop_review/witness.py) authenticates the signed chain, binds responses to their programs and projects exact question commitments.
A [Rust feed](engine/src/journal/feed.rs) owns ordered positions, per-slot exchange state and outstanding effects.
It consumes one authenticated external record at a time, starting from the registration digest.
For external conditional writes, the feed stages one successor privately. It checks the parent, offset, decision and settlement before exposing any new request.
The [exchange writer](llm-dlc/tools/loop_review/exchange.py) binds the exact signed line to this stage before writing and confirms that link after file sync.
An uncertain write fences further appends. Only the host can establish durable acknowledgement or definitive absence.
The offline reader validates each signature and event before staging and confirming them together. A rejected exchange input preserves the committed cursor.
Both paths identify an outstanding request by the original signed start, sequence and ordinal.
[Paired replay](llm-dlc/tools/loop_review/proposal.md#compare-signed-implementations) compares two explicitly pinned attempts with `review --compare` or a reference supplied to `review --forks`.
For a [shared page](llm-dlc/tools/loop_review/scope_review.py), the reader requires the same canonical page and regenerated digest, then checks each selection separately.
The [Rust index](engine/src/conditional/replay.rs) maps a program and its authenticated response prefix to the next question or completed projection within one selection.
A different response resumes ordinary replay with that journal's own replies.
The reader checks all starts, replies, report commitments and signatures in both journals, including unselected attempts.
The [comparison](engine/src/conditional/difference.rs) aligns typed inputs in call order and distinguishes missing support from changed values at fixed positions.
The [script adapter](llm-dlc/tools/loop_review/contrast.py) resolves the first changed worker request and the first affected question to their signed calls.
Neither witness can authorize a new action or supply a missing answer for the other.
[Streaming review](llm-dlc/tools/loop_review/proposal.md#follow-a-review-as-records-arrive) reuses the active comparison and emits provisional progress after each checked frame.
Acceptance waits for the end of the input, any final file pin and every registered attempt. A new reader can replay a pinned prefix and consume only the new records from its pipe.
With [`--save-series`](llm-dlc/tools/loop_review/proposal.md#reopen-the-review-at-a-signed-request), the [Rust cursor](engine/bridge/src/series.rs) derives the progress digest for each signed prefix.
The follower writes the series after the final checks, including on a verified interruption.
The [series adapter](llm-dlc/tools/loop_review/series.py) also packs whole files or writes an extension against a pinned base.
Both readers restore an independently pinned member for review or restart. Only the ordinary verifier can accept the signed exchange.
For [overlapping copies](llm-dlc/tools/loop_review/proposal.md#reconcile-copies-from-different-readers), the adapter first hashes every file or audits every series member.
The [Rust planner](engine/src/journal/copies.rs) asks for one replay per maximal copy and matches submitted digests only at verified record boundaries.
It maps every copy to a position and reports each fork within one authenticated registration.
The witness adapter distinguishes the signed envelope from the event using its canonical byte span.
The [review reader](llm-dlc/tools/loop_review/proposal.py) withholds acceptance on any split and releases the comparison only after all paths verify.
The [browser](llm-dlc/tools/loop_review/page.py) switches between the verified reports and their source diffs.
The [combined review](llm-dlc/tools/loop_review/combine.md) checks one budget edit and one warning edit on the same observations.
Its [reader](llm-dlc/tools/loop_review/combination.py) regenerates both rules from their declarations and identifies changed warnings that lose their supporting worker response.
The writer registers the joint rule and any derived exceptions together before starting the local comparisons.
The warning import supplies the numbered job identities and openings.
The [patch writer](llm-dlc/tools/loop_review/review_patch.py) restores a selected edit to the original receipt identities and reproduces it with generated or explicitly trusted local source.
It writes a [patch for inspection](llm-dlc/tools/loop_review/proposal.md#return-to-the-checkout) containing the rule and its matching regression case.
For a [question selection](llm-dlc/tools/loop_review/scope.md#bring-the-selection-into-the-checkout), the [case reader](llm-dlc/tools/loop_review/scope_case.py) retains every linked worker input and every changed request.
The ordinary test checks their identities against a frozen map to the affected questions.
`paths --source --checkout` reconstructs the full comparison and receipt selection from the original pinned history and local source.
This check accepts the original case and worker-only question cases. A phase fork needs a separate change.
For a [combined edit](llm-dlc/tools/loop_review/combine.md#apply-the-second-change) it reconciles both imports and can start from either exact generated parent and its case.
The combined regression retains the receipts for the protected warning changes even when other jobs exercise the same calls.
No incoming code runs and the checkout remains unchanged.
The [runner audit](llm-dlc/tools/loop_review/audit.md) checks collected time decisions against a selected signed review.
The [collector import](llm-dlc/tools/loop_review/audit_capture.py), admission importer and capacity review use one [runner inventory reader](llm-dlc/tools/loop_review/runner_inventory.py).
It reconstructs the original and expanded file sets at the commit each worker reported, verifies the Git objects before reuse and computes the same ordered digest as the runner.
Each review selects its own source checks from those inventories. A matching inventory alone cannot establish which rules a worker used.
The [reader](llm-dlc/tools/loop_review/audit_runner.py) checks the caller and both rule digests, verifies the decisions and distinguishes calls seen on reviewed jobs from new inputs.
A [single-call regression](llm-dlc/tools/loop_review/call_case.py) can retain a conflicting input for a trusted local runner to repeat.
[Repair review](llm-dlc/tools/loop_review/repair.md) brings the whole pinned collection back to the original declaration and history.
The [repair reader](llm-dlc/tools/loop_review/repair.py) derives the conflicting and preserved calls from the parent review and audit, then checks each correction in the same three conditional rounds.
The patch writer also reimports that collection from Git and includes the later calls and receipt bindings in the checkout regression.
For a repair, the [subsequent audit](llm-dlc/tools/loop_review/repair.md#check-the-next-collection) requires the earlier checked receipts to remain intact and a distinct new observation of each corrected input.
The browser shows those separately pinned observations only for the audited attempt.
The [offline example](llm-dlc/tools/loop_review/repair.md#the-eight-job-example) uses the same readers on eight disposable jobs.
Both the checkout and the standalone reader include the [demo command](llm-dlc/tools/loop_review/demo.py), signed journal and two collection snapshots.
The reader [groups conflicting calls](llm-dlc/tools/loop_review/implementation.md#when-identical-inputs-need-different-answers) and bounds unavoidable differences for a deterministic rule.
The [proposal reader](llm-dlc/tools/loop_review/edits.py) can replace named exceptions with their purposes after comparing the broader rule on the same jobs.
[Admission review](llm-dlc/tools/loop_review/admissions.md) checks the explicit job prerequisite gate at recorded admissions.
The [importer](llm-dlc/tools/loop_review/admission_capture.py) retains the worker assignment and [rebuilds the runner digest](llm-dlc/tools/loop_review/worker_version.py) from the reported revision.
The [admission adapter](llm-dlc/tools/loop_review/gates.py) supplies the same resolved providers to the admission and worker dependency reviews.
The [Rust precedence rule](engine/src/precedence.rs) resolves replacement lines, excludes the consumer itself and propagates blocked or uncertain inputs in recorded order.
The [baseline projection](engine/src/precedence/baseline.rs) checks order across decision, execution and publication and distinguishes a declared input from a reproduced decision.
Admission and worker paths share that projection. The adapter checks runner identity, converts exact clocks and uses the dependency graph to find required exceptions.
The adapter and portable reader use the same [factory layout](verification/layout.py) to check each imported declaration and reconcile receipt and index counts, including a claimed zero.
An [attributed gap](llm-dlc/tools/loop_review/admissions.md#review-an-incomplete-import) leaves every affected substitution line uncertain. A partial report cannot pass `--check` or protect a time change.
The [capacity reader](llm-dlc/tools/loop_review/occupancy.py) checks retained source pairs and typed runner inventories before projection.
[Coverage](llm-dlc/tools/loop_review/reservations.py) replays the selected policy before accepting report rows.
The worker path review requires the whole inventory. A declaration can supply a direct dependency only before the start and any known admission.
`admissions --cutovers` [compares all recorded start times](llm-dlc/tools/loop_review/admissions.md#compare-all-start-times) in [batches of 64](engine/src/precedence/rollout.rs) with periodic reference comparisons.
`admissions --losses` [simulates a missing result or shared index](llm-dlc/tools/loop_review/admissions.md#which-missing-evidence-could-hide-a-surprise).
The adapter groups corroborating sources and binds each simulation to the original report. The same Rust sweep propagates losses up replacement lines and through subsequent decisions.
The [source-only reference](llm-dlc/tools/loop_review/admission.py) applies the [runner’s prerequisite rule](jobs/scheduling.py) to earlier passes, follows replacements and tests a proposal to wait for collection.
It can derive per-job exceptions needed to preserve a reviewed time change and checks them together.
The [private export](llm-dlc/tools/loop_review/admissions.py) includes the same inputs and reader as the [browser comparison](llm-dlc/tools/loop_review/admission_page.py).
[The local CLI](llm-dlc/tools/loop.py) can capture, replay, diff and verify a review, including its preceding proposal.
[Branching a changed request](llm-dlc/tools/loop_review/branch.md) rebuilds a review from Git and drafts one independently submitted test with its original script, pinned source, proposed threshold and a new job ID.
[The branch reader](llm-dlc/tools/loop_review/branch.py) checks the job against that selection and rebuilds the test count from a digest-matched, collected step log.
[The portable observation](llm-dlc/tools/loop_review/observation.py) binds a separate attempt to a changed request and leaves the original outcome open.
Its step check validates isolated network mode, index, wall time, process exit and stop evidence for generic, prepared JUnit, JVM and session checks.
Fresh branch clocks must reproduce the explicit job budget. Only a generic nonpassing attempt can report an interrupted step here.
The reader can verify the attachment offline against a pin or reimport both histories from Git.
For a [signed question selection](llm-dlc/tools/loop_review/branch.md#return-a-prepared-test-to-a-signed-review), the [draft](llm-dlc/tools/loop_review/scope_branch.py) follows the selected question to a prepared test in the original Git tree.
It pins the requested budget on a separate job and checks the collector's preparation, source and runner identities.
The [log reader](llm-dlc/tools/loop_review/prepared_logs.py) compares each task's own counts with the reported JUnit evidence.
The [portable reader](llm-dlc/tools/loop_review/prepared_test.py) checks the separate observation against the matching witnessed attempt without changing any historical answers.
For a [finite JVM comparison](llm-dlc/tools/loop_review/branch.md#repeat-a-public-jvm-comparison), the [project reader](llm-dlc/tools/loop_review/project_branch.py) checks the original caller, published measurements and executed classpath against the source and prepared inputs.
The new job keeps the registered command and requires its own execution, observations and runtime files without replacing a project attempt.
The [projection scheduler](llm-dlc/tools/writer_projections.py) excludes receipts marked `factory-policy-review` from project review intake even when the worker writes under the original project’s `runs/` path.
The [offline JVM comparison](llm-dlc/tools/loop_review/jvm_comparison.py) checks the original project review against the registered digest and reads the observations from both executions.
A different caller or runtime blocks equivalence even if the worker passed. Fresh outcomes stay separate from published verdicts.
[Reviewing control rules](llm-dlc/tools/loop_review/controls.md) applies stricter evidence requirements to published project questions.
The [reader](llm-dlc/tools/loop_review/controls.py) reproduces the [v1 decisions](llm-dlc/tools/loop_review/controls_v1.py) on the observation files.
[Input checks](llm-dlc/tools/loop_review/finite_calls.py) reject comparisons where the original candidate could treat different JSON types or an absent effect as equal.
The checks cover both revisions of each control and run before releasing a report, comparing a recorded answer or starting a local candidate.
The [offline page](llm-dlc/tools/loop_review/controls_page.py) shows each proposed reopening and can follow it from a dependent question back to the control that failed a check.
For a [source comparison](llm-dlc/tools/loop_review/controls.md#check-an-edit-to-the-publisher), the [reader](llm-dlc/tools/loop_review/control_source.py) registers one local publisher edit and the selected proposal before a separate [v1 candidate process](llm-dlc/tools/loop_review/finite_calls_v1.py) answers the decision inputs.
It compares verdicts and side decisions, checks the primary outcome on complete intent sets and separately scores earlier worker measurements, missing evidence and generated predictions.
The portable reader reconstructs the signed exchange without loading the candidate.
The [regression selector](llm-dlc/tools/loop_review/control_cases.py) checks a matching reference exchange and retains representative decisions and the first counterexamples from other edits to the same proposal.
The checkout’s [check-call command](llm-dlc/tools/loop_review/controls.md#keep-counterexamples-for-the-next-edit) runs explicitly selected local publisher code against those pinned inputs.
The [publisher regression](llm-dlc/tools/loop_review/publisher_history.py) selects the original review and observation bytes from one local Git batch at the reference commit or from a verified full inventory.
Offline replay regenerates every call and exercises the actual assessment summary before later qualifiers.
The [publisher command](llm-dlc/tools/loop_review/controls.md#bring-the-rule-into-the-checkout) can test the current rule or check both files against a witnessed review.
Its [patch writer](llm-dlc/tools/loop_review/control_patch.py) replays the locally generated direct rule on the original inputs and requires exact signed answers and declared reopenings before offering a patch to the rule and case.
A [one-question fork](llm-dlc/tools/loop_review/controls.md#reopen-one-question) fixes the intended change to the selected question.
The [reader](llm-dlc/tools/loop_review/control_focus.py) checks the target and preview against the pinned inventory and constructs a rule that retains every control passing at least one of the target’s failed checks.
A focused recording binds all 16 generated control combinations as well as the original calls.
The case selector retains those probes, and the patch writer refuses a focused change if it would reopen any other question.
Only the project publisher changes published verdicts.
[Finite branch replay](llm-dlc/tools/loop_review/branch.md#check-the-decision-on-the-new-branch) checks setup, environment admission, predictions and direct dependencies before computing separate answers from a new worker response.
The [reader](llm-dlc/tools/loop_review/jvm_replay.py) reproduces the original grades and verdicts and simulates losing each fresh reading.
Both readers keep a [pinned baseline](llm-dlc/tools/loop_review/finite_v1.py) of the [finite decision rule](llm-dlc/tools/finite_review.py) used by the [project assessment](llm-dlc/tools/project_assessment.py).
The replay digest binds both requests, the worker packet, the decision code and the separate results. The original graph and publication keep their earlier meaning.
For a [new budget choice](llm-dlc/tools/loop_review/precision.md#test-one-request-in-a-pick), the draft binds the pick and its replayed report to the parent journal.
The version 2 test and JVM observations name that pick in place of an implementation attempt.
A finite comparison may also carry packaged resource checks from the same registered caller.
They are checked against the original publication and the two executions and stay outside the linked question count.
The checkout's [result lookup](llm-dlc/tools/loop_review/branch_result.py) can locate the receipt on the writer line or the checkout parent and bind it to the commit that wrote it.
An explicit wait for a committed branch can send the keeper one collection timestamp when that job has finished in another workspace.
The importer still verifies the immutable receipt, including the evidence class required by the original question. The keeper owns collection.
[Reviewing both edits together](llm-dlc/tools/loop_review/consequences.md) connects a budget choice with a witnessed publisher rule on the same assessments.
The [supplemental importer](llm-dlc/tools/loop_review/finite_capture.py) checks collector outputs and setup receipts for finite decisions outside the original JVM paths.
The [path reader](llm-dlc/tools/loop_review/finite_paths.py) checks those links alongside the signed worker graph without changing its indices.
A scope returned from the [page](llm-dlc/tools/loop_review/consequences_page.py) can declare additional affected questions.
The [comparison](llm-dlc/tools/loop_review/consequences.py) withholds verdicts and dependent primary outcomes until their inputs are supported, then checks the separate worker and publisher answers on the same packet.
The [fork planner](llm-dlc/tools/loop_review/finite_forks.py) ranks eligible budget groups on the expanded inventory and can exclude groups that affect protected questions.
For [several targets](llm-dlc/tools/loop_review/consequences.md#plan-a-change-across-prs), the [solver](llm-dlc/tools/loop_review/scope_minimum.py) minimizes the union of affected questions or gives priority to preserving complete primary outcomes.
The comparison also reports the union of independent choices, before taking any earlier experiments into account.
A returned choice declares its full effect and must reproduce it by forward replay.
The [local pipe](llm-dlc/tools/loop_review/consequences.md#try-several-choices-in-one-reader) reuses the verified parent and publisher calls across choices.
An optional [evidence check](llm-dlc/tools/loop_review/finite_match.py) compares each changed measurement with the earlier experiments in the witnessed publisher exchange.
It verifies both request encodings, the common execution inputs and the original branch authorization before using any readings in a separate comparison.
A full pick can [request a separate worker comparison](llm-dlc/tools/loop_review/consequences.md#measure-one-remaining-question) on a direct measurement using the publisher indices.
The [checkout](llm-dlc/tools/loop_review/scope_branch.py) reconstructs the registration and setup links before drafting a test.
The [offline reader](llm-dlc/tools/loop_review/finite_worker.py) binds the new packet to that choice and keeps its results separate from the earlier signed publisher exchange.
The [contract adapter](llm-dlc/tools/loop_review/optional_audit.py) grades registered string returns and file digests under the original finite rule.
A [new publisher exchange](llm-dlc/tools/loop_review/finite_answer.py) registers the earlier policy and the new branch together before calling the same generated draft.
Only a separate signed reply covering the complete new input and omission tests can provide the edited publisher’s verdicts on these readings.
The [experiment export](llm-dlc/tools/loop_review/consequences.md#reuse-a-branch-on-another-proposal) preserves the original pick, measurement and signed exchange.
The [matcher](llm-dlc/tools/loop_review/finite_match.py) rechecks each supplied experiment on its original parent against the active publisher before considering its readings for another proposal.
The caller pins the complete private payload. A changed setup keeps every dependent verdict unavailable.
With [evidence as the priority](llm-dlc/tools/loop_review/consequences.md#plan-around-verified-evidence), the planner first checks the proposed direct requests against the available experiments.
It minimizes missing primary outcomes and unanswered finite questions before counting all affected paths and requests.
A version 3 selection records the assumed indices. The comparison checks them against the experiments and checks the forecast against the selected replay.
The branch reader checks the conditional selection and request only. No assumption can authorize reuse or supply an answer.
The [private comparison page](llm-dlc/tools/loop_review/finite_exchange.py) carries the replay inputs, including supplemental experiments and separate signed replies.
The trusted reader verifies the supplied page pin and regenerates the evidence and HTML before accepting a new pick.
With [explicit carry](llm-dlc/tools/loop_review/consequences.md#share-one-private-page-and-fork-it), the original branch enters the same experiment checks as a separate export.
Only the runner acts on live jobs.
[Worker claims](jobs/assembly_capacity.py) stage outside the active ledger before an exclusive link or a download charge update.
Under the same budget lock the [runner](jobs/pipeline.py) releases claims and on restart clears interrupted writes and dead local owners.
[Process exit tests](jobs/test_family_gate.py) cover both sides of each publication.
The runner uses the [worker-count rule](jobs/worker_slots.py) and includes its assignment sequence and active peers in the claim and result.
The [local capacity rule](jobs/runner_capacity.py) checks CPU and reserved memory and applies the physical memory floor.
The runner includes its probes and active reservations with the [assignment](jobs/README.md#local-capacity-at-admission) in the result.
[Admission capture](llm-dlc/tools/loop_review/admission_capture.py) checks that the probes correspond to the active claim numbers.
[Worker review](llm-dlc/tools/loop_review/workers.py) applies the same rule to those inputs or bounds earlier occupancy from strict clock overlaps.
It distinguishes individual conflicts from unavoidable excess among jobs admitted in the same second.
The [offline chart](llm-dlc/tools/loop_review/worker_page.py) presents separate, reproducible comparisons across limits.
The [worker CLI](llm-dlc/tools/loop_review/worker_cli.py) exports the reader, history and comparison commands together.
`loop.py simulate` [generates schedules](llm-dlc/tools/loop_review/worker_simulation.py) to check the reader with delayed releases and missing evidence against known occupancy.
[Capacity review](llm-dlc/tools/loop_review/capacity.md) combines all three local limits and the runner’s original physical memory checks.
The [capacity version reader](llm-dlc/tools/loop_review/capacity_versions.py) identifies recognized gate implementations from the same source inventory used for admissions, without loading old code.
The [runner map](llm-dlc/tools/loop_review/runner_map.py) records identical inventories on reachable ancestors for runner commits outside the selected revision's ancestry.
An explicit map and digest allow a missing original to use those sources. The importer checks both code inventories and the final history digest, retaining the named revision.
The separate source report distinguishes direct checks, attested mappings and unavailable inventories. A detached v1 history alone cannot identify that basis.
The [scoped contract](llm-dlc/tools/loop_review/capacity.md#recognize-a-runner-after-a-collector-change) can recognize the admission path across separate collector and resolver edits.
The [time audit](llm-dlc/tools/loop_review/audit_capture.py) recognizes the complete-clock caller through that same contract and retains the distinct caller and runner digests.
It validates offline histories, including shared measurements, before counting any match.
The inventory reader supplies verified source bytes to that check before releasing its cache. A source match still requires the complete runner digest for the receipt’s own revision.
The [reservation reader](llm-dlc/tools/loop_review/capacity.py) defines the v1 comparison and the independent checks on recorded charges.
The [Rust occupancy ledger](engine/src/resources/occupancy.rs) follows one stream per slot, retaining active charges and the earliest possible next admission after known releases.
Its batch projection uses the same transition on ordered claims and a separate strict interval index for observations without sequence numbers.
The [Rust admission index](engine/src/resources/admissions.rs) uses that projection to bind charges, check both headroom probes against the memory floor and compile the [resource gate](engine/src/resources.rs) in presentation order.
One preparation returns the baseline evidence and keeps the gate available for further edits. Missing receipts still consume every slot and charge listed in a snapshot.
The [occupancy adapter](llm-dlc/tools/loop_review/occupancy.py) identifies eligible sources, maps identities to positions and restores the original numeric types.
The standalone reader reconstructs peers, reservations and group bounds independently. It also supplies the original diagnostics on a contradictory baseline or arithmetic outside the index's range.
Incomplete imports retain source gaps and any quarantined identities. They support inspection of recorded jobs. They cannot pass a scope or preservation check or issue a counterproposal.
The [resource adapter](llm-dlc/tools/loop_review/reservations.py) exposes one prepared review to the worker and capacity commands and their generated schedules.
The same test runs on individual journal events and a prepared history. The batch index also computes the largest subset of simultaneous starts that can fit each proposal.
[Capacity sweeps](llm-dlc/tools/loop_review/capacity.md#compare-hundreds-of-proposals) pin ordered summaries against a fixed history, scope and source requirement.
The adapter checks the first proposal in each group of 32 against scalar replay. The portable reader uses scalar replay for all proposals.
The adapter binds its source to the report when applying the CPU tolerance before subtracting peer charges changes the whole-number allowance.
The [command](llm-dlc/tools/loop_review/capacity_cli.py) exports the [offline comparisons](llm-dlc/tools/loop_review/capacity_page.py), each with its own report digest.
The [Rust resource index](engine/src/resources/protect.rs) finds the observations and simultaneous groups behind each peak outside scope.
It raises ceilings to cover those observations and compares both plans, sharing repeated alternatives in [paired sweeps](llm-dlc/tools/loop_review/capacity.md#compare-each-proposal-with-its-relaxation).
The [counterproposal reader](llm-dlc/tools/loop_review/capacity_fork.py) checks the witnesses independently and verifies [a returned preview](llm-dlc/tools/loop_review/capacity.md#return-a-counterproposal) against both plans.
[Generated schedules](llm-dlc/tools/loop_review/capacity_simulation.py) compare both forms of evidence against known charges and releases.
A [preservation check](llm-dlc/tools/loop_review/capacity.md#require-evidence-of-preservation) can require a supported unchanged decision for every job outside the declared scope.
The [counterproposal experiment](llm-dlc/tools/loop_review/capacity_calibration.py) derives plans with and without reservations, then measures hidden conflicts against the retained claims.
[Worker review procedure](llm-dlc/tools/loop_review/admissions.md#change-the-worker-ceiling)
The [assembly inbox rule](llm-dlc/tools/inbox_policy.py) decides which deliveries the watcher flags and also applies to [reconciled notifications](llm-dlc/tools/loop_review/delivery.py) in a policy review.
[Inbox capture](llm-dlc/tools/loop_review/inbox_capture.py) checks the current sealed attempts within the job import batches. Packaging, Git verification and reference import use this path.
The [Rust inventory check](engine/src/bindings.rs) accounts for both expected and observed records, matching only unique keys with the same subject and commitment.
[Private coverage](llm-dlc/tools/loop_review/sharing.md#check-notification-coverage) lists excluded files and jobs with gaps separately from the signed review. The original v1 delivery module stays byte-pinned for comparison.
The [run controller](llm-dlc/tools/single_run.py) holds assembly attempts pending across polls of `wait`, `jobs` and `collect`.
Only after flushing the report does it ask the [keeper](llm-dlc/tools/queue_keeping.py) to merge those attempts into `assemblyDelivered` under the writer lock.
An interrupted acknowledgement can repeat a report.
The marker says nothing about whether a person read it.
The [recovery rehearsal](llm-dlc/tools/loop_review/recovery.md) uses [three disposable peers](llm-dlc/tools/loop_review/quorum/peers.py) and [a conditional append](llm-dlc/tools/loop_review/quorum/Journal.java) to journal numbered decisions on a separate copy.
The [launcher](llm-dlc/tools/loop_review/quorum/rehearse.py) verifies the prepared tools and projected requests before starting an isolated experiment.
The [driver](llm-dlc/tools/loop_review/quorum/driver.py) interrupts the leader and worker and can restore an interrupted delivery on fresh peers.
The [inbox adapter](llm-dlc/tools/loop_review/outbox.py) binds each event and file digest to the numbered review.
For the separate [local destination rehearsal](llm-dlc/tools/loop_review/shadow_inbox.py), verified openings bind each numbered job to its original job and attempt.
The action key covers operation, destination, occurrence and intended version. The numbered review and batch remain part of the private plan pin.
The same delivery journal checks the issued requests and receipts for that plan. SQLite stores the active generation, issues, payload reservations and immutable destination rows.
Only issued matches count toward acknowledgement. The local supervisor advances the generation by comparison with the previous value.
The destination checks the generation and plan inside every write transaction. No live notification or assignment uses this database.
The inbox adapter's shadow journal owns a private plan and the accepted event bytes. Proposals, pending requests and exported packets are detached copies.
The checkout's [Rust delivery rule](engine/src/delivery.rs) proposes the next ordered batch, checks complete acknowledgements and reconciles output inventories.
For a fixed plan of successful deliveries, the [Rust chain](engine/src/delivery/chain.rs) prepares every expected position under that rule.
The [format adapter](engine/bridge/src/inbox.rs) binds exact request bytes and distinguishes file hashes with a trailing newline from event hashes without one.
Inside the isolated rehearsal, the [delivery adapter](engine/bridge/src/replica.rs) stages each issue and acknowledgement with the [conditional writer](engine/src/journal/conditional.rs).
The [script](llm-dlc/tools/loop_review/quorum/partition.py) transfers its sealed binary frame unchanged. The engine checks the store head, exact suffix and sink inventory before resolving a lost reply.
ZooKeeper records the initial header digest at registration and commits the whole-frame digest with each record at the expected version.
The [supervisor](llm-dlc/tools/loop_review/quorum/ownership.py) locks and syncs a local ownership record across each exchange.
It uses the engine handoff through the bridge or the independent Python reader.
The peer checks the predecessor stamp and conditionally advances its version. Each append checks that version in the same transaction as the journal update.
The driver interrupts a supervisor before the swap and a second supervisor before reading the reply, retaining the old connections to test their exclusion.
A fresh supervisor must win another grant and the driver must reconstruct the same next request after a fenced read.
Clients check the registration on reconnect and the predecessor on every conditional write, including a duplicate of the first record.
The engine separately checks each payload commitment and the position of each delivery.
The driver publishes only missing committed files during recovery and syncs the directory before acknowledging the batch.
A [checkpoint](llm-dlc/tools/loop_review/recovery.md#restart-from-an-outstanding-issue) binds a committed store position and engine payload digest to the pending snapshot.
The driver supplies its pin separately to a fresh worker. The adapter streams fenced successors through Rust and checks the current output inventory before releasing the partition.
The rehearsal interrupts the replacement on its first new link. A second process must recover from the original pin and discover the remaining files independently.
[Packet export](engine/src/delivery.rs) reproduces the committed inputs and checks the inventory, pending identities, exact byte count and both the payload and transport digests.
The [format adapter](engine/bridge/src/inbox.rs) encodes the numbered events, retaining the original request bytes.
The full restart audit checks every frame from each peer against a separate Python reconstruction, which also serves the standalone reader.
The [source codec](llm-dlc/tools/loop_review/journal.py) also frames offline turn histories. For deliveries it rebuilds each checked group from the original logical packet.
[Rehearsal export](llm-dlc/tools/loop_review/recovery.md#check-the-replicated-frames) with `--save-engine` retains the header and exact replicated children.
With `--engine-journal`, `verify` checks those bytes against the numbered inbox and `simulate --failures` requires a complete synchronous control to reproduce them before interrupting the worker.
Reconciliation reports visible but unacknowledged work without dispatching it.
The [seeded simulation](llm-dlc/tools/loop_review/recovery.md#simulate-worker-interruptions) accepts generated requests or a publisher-pinned review.
The [engine](engine/src/delivery/experiment.rs) commits each issue and acknowledgement separately, restarts the simulated worker and checks the complete journal against an uninterrupted control.
The engine first replays the complete control. A single interruption shares the unchanged suffix only after the exact frames, state, outstanding requests and inventory agree at acknowledgement.
With [`--every-batch`](llm-dlc/tools/loop_review/recovery.md#interrupt-the-replacement-too), the worker and its replacement both exit in every batch. Each trial carries its own checkpoints and output directory forward.
The simulation shares the replica adapter’s plan and file commitments. The script reproduces the event tape independently before exporting the selected interruption and recovered state as ordinary shadow journals.
[`--save-repair`](llm-dlc/tools/loop_review/recovery.md#compare-a-repair-with-the-simulation) exports the intermediate inventory after the first replacement exits, in both a new rehearsal and the repeated simulation.
These files alone cannot establish which experiment produced them or whether any external action occurred.
The [package writer](llm-dlc/tools/loop_review/bundle.py) reproduces the complete original receipt before creating private openings and signing a numbered import.
The same check applies to script calls and `loop.py pack`. A returned child must reproduce on the numbered evidence before the owner can restore its original job IDs.
The package and [patch writer](llm-dlc/tools/loop_review/review_patch.py) compare decisions by exact JSON type and position. A witnessed question scope retains its original IDs.
With `pack --index`, the same import key also signs a [selection index](llm-dlc/tools/loop_review/sharing.md#index-and-selection-format).
The [adapter](llm-dlc/tools/loop_review/selection.py) uses the [Rust index](engine/src/evidence.rs) or [source reader](llm-dlc/tools/loop_review/merkle.py) to check disclosed rows and the labels reported for hidden ranges.
The [select command](llm-dlc/tools/loop_review/sharing.md#review-only-the-crossing-jobs) replays each disclosed decision and can return named exceptions for the full [proposal check](llm-dlc/tools/loop_review/edits.py).
An [indexed proposal](llm-dlc/tools/loop_review/sharing.md#check-the-exact-edited-decisions) retains the signed parent index and predicts the root of every numbered decision after the edit.
The owner verifies both parent signatures and checks the proposed root and totals by full replay.
Both `select` and `diff` can require an independent digest of the unsigned proposal with `--expect-patch`.
A [first-match query](llm-dlc/tools/loop_review/sharing.md#open-just-the-first-crossing) checks a single disclosed decision and the absence of the requested labels on its entire preceding prefix.
The recipient chooses the query. Later hidden matches still count against disclosure coverage.
The [sparse index](engine/src/evidence/disclosure.rs) authenticates additional paths under the same root and bounds the hidden occurrences of each label.
[Combining selections](llm-dlc/tools/loop_review/sharing.md#combine-disclosures-without-the-package) requires an identical signed index and exact agreement on overlapping inputs.
The reader checks the totals against those bounds and can extract just the requested rows without the complete package.
With [`select --after`](llm-dlc/tools/loop_review/sharing.md#find-the-first-crossing-after-two-proposals), the script checks each pinned exception file against the same signed parent.
It replays the union of job-specific edits and asks the engine for the original paths covering every edit and the requested candidate matches.
Only those original rows leave the selection. The JSON comparison identifies the projected matches separately.
Only a full replay audits hidden decisions and their classification.
A [local promotion comparison](llm-dlc/tools/loop_review/published.py) can link the job and its queue history to an annotated tag’s tree.
The [offline reader](llm-dlc/tools/loop_review/portable.py) verifies the import, openings and proposed exceptions.
The checkout can restore reviewed proposals to the original identities after rebuilding from Git.
[Rechecking a proposal](llm-dlc/tools/loop_review/recheck.md) verifies the original receipt and replays both policies on a second capture.
It joins the two cohorts by job ID, refuses to transfer exceptions to changed occurrences and reports lost coverage and new passing jobs over a threshold.
The [ordered comparison](engine/src/revisions.rs) and its [format adapter](engine/bridge/src/transfer.rs) distinguish locator changes, replacements and revised inputs.
[The same check](llm-dlc/tools/loop_review/recheck.py) serves the threshold search, portable example and transfers between dependency reviews.
A [private history update](llm-dlc/tools/loop_review/recheck.md#transfer-just-the-changed-evidence) must reconstruct the independently pinned target and reproduce the canonical set of edits.
[Phase review](llm-dlc/tools/loop_review/phases.md) checks launch inputs and effort choices from the Proof Workflow.
[The phase reader](llm-dlc/tools/loop_review/phases.py) uses the client’s invocation planner and resolves launch plans, handoffs and task receipts by digest before comparing a change.
The [local Git reader](llm-dlc/tools/loop_review/pinned.py) resolves earlier versions at the same path, checking batched blob contents by object ID before comparing the requested SHA-256. The runner inventory uses the same blob checks.
On a new start without an intake decision, the [dispatcher](llm-dlc/tools/proof_line.py) can record the queue's acknowledged choice of client, model and effort and the plan digest observed before setup or domain work.
The observation is part of the immutable start. Recovery keeps the first record and never infers a missing choice from newer defaults.
A domain that skips a setup session records reuse. The reader checks the comparison and handoff without adding a launch to the count.
The [phase adapter](llm-dlc/tools/loop_review/phase_replay.py) binds launches to their predecessors, task receipts, session legs and worker returns.
The [Rust graph](engine/src/dependencies.rs) traces the first missing or changed input within a generation and the first affected leg on each shared session path.
The [fork reader](llm-dlc/tools/loop_review/proof_fork.py) preserves worker evidence from earlier legs and withholds any finish that needs new work.
The phase view and proof fork report gaps separately from the positive evidence of a changed brief.
[A proof fork](llm-dlc/tools/loop_review/fork.md) follows the same change into other generations that cite the original setup.
[The launch survey](llm-dlc/tools/loop_review/fork.md#compare-all-launches) compares single edits on that checked projection.
The Rust graph evaluates the affected jobs and question paths in both directions. The adapter checks the first edit of each block of 32 against a complete fork.
The survey distinguishes losing a previously supported path from reaching one with missing evidence before the edit.
The [importer](llm-dlc/tools/loop_review/fork_capture.py) records the client planner's choices, reconciles labelled jobs with their sealed attempts and checks published question paths against the worker history.
The optional [round importer](llm-dlc/tools/loop_review/round_capture.py) checks the historical launch guards, replays queue acknowledgements and distinguishes inferred settings from recorded choices.
It binds each earlier request and prior setup pass to its Git evidence and checks the shared session’s order and publication inputs.
The proof fork and worker review use separate pinned projections for this cohort and retain whole-run round charges separately from watcher cents.
[Study charges](llm-dlc/tools/loop_review/phase_costs.py) require an exact roster, producer, start and finish. They describe the original phase across all its legs.
The proof input projection records the two study file digests actually found at the revision, using null for an absent file.
Only the pinned pair can supply study settings and charges. An incomplete or different pair leaves a visible cost gap and independent launch evidence available for review.
The [portable reader](llm-dlc/tools/loop_review/proof_fork.py) checks the handoffs and job receipts and keeps missing evidence visible alongside blocked questions.
The [browser](llm-dlc/tools/loop_review/fork_page.py) can return the proposed change and expected result without carrying the proposed brief text.
A verified frozen brief can establish a changed setup input even when its invocation settings are missing.
For [local brief edits](llm-dlc/tools/loop_review/fork.md#edit-a-brief-when-the-effort-setting-is-missing) the page binds the selected file digest to the precomputed consequences of changing that input.
The reader replays the fork independently and can compare the edited file with its commitment.
The [offline phase view](llm-dlc/tools/loop_review/phase_page.py) presents those decisions in order alongside the original evidence.
[Model budget review](llm-dlc/tools/loop_review/model-budget.md) checks four frozen native planner reports alongside their original profiles.
The [reader](llm-dlc/tools/loop_review/meter.py) reproduces token reservations and charges before changing the ceiling.
The [Rust ledger](engine/src/resources/ledger.rs) admits one reservation per account and binds its settlement to the issuing event.
It can recover outstanding reservations from the journal. The historical index uses that transition to check the original account, then finds the first change for a proposed ceiling.
`model-budget --ranges` merges the exact intervals across accounts and checks them against independent replay.
A prompt edit stops at the missing context measurement. A newly admitted request has no supported charge or reply.
The [browser](llm-dlc/tools/loop_review/meter_page.py) shows each side of the admission boundary.
[Turn review](llm-dlc/tools/loop_review/turns.md) follows an exact prompt change through signed local Codex observations.
With observation enabled, [the adapter](llm-dlc/tools/agent_client.py) uses [a private observer](llm-dlc/tools/loop_review/turn_capture.py) to commit to the input before dispatch and the CLI stream and result at close.
The observer translates client events to commitments. The [Rust recorder](engine/src/stream/recorder.rs) consumes bounded batches in order, replaces earlier message commitments with activity and validates the stream as it arrives.
The [bridge](engine/bridge/src/observations.rs) exports canonical event bytes only at close. The [local signer](llm-dlc/tools/loop_review/exchange.py) binds those bytes into the same two-frame receipt.
The source-only observer retains the independent Python implementation. A cached executable digest is local to the process and requires the same file identity, size, modification and change times. Parent receipts are always hashed again.
The [shared rule](llm-dlc/tools/loop_review/turn_protocol.py) checks location, completion and message agreement.
If only the run is known, the signed request keeps the run commitment without assigning a cycle. The [job importer](llm-dlc/tools/loop_review/lineage.py) identifies all possibly competing coordinates in that run.
The [growing comparison](engine/src/turns/watch.rs) checks the whole suffix before the [attribution index](engine/src/causal/attributed.rs) retracts its earlier matches and counts at those coordinates.
The [offline reader](llm-dlc/tools/loop_review/turns.py) opens a selection with `SignedTurns` and interns receipt, session and thread identities.
For a fork the [bridge](engine/bridge/src/observations.rs) locates the original frames. The reader checks the pinned envelope and exact agreement of any combined selections.
The bridge lends each canonical signal array to [stream replay](engine/src/stream.rs), which keeps the transition state and consumes the full array before returning a decision.
The [witness reader](llm-dlc/tools/loop_review/witness.py) checks the remaining canonical fields, parent links and Ed25519 signature over the original complete body. The adapter compares the signed assessment before using the decision.
The [continuity check](engine/src/continuity.rs) checks issuer uniqueness, resumed context, attempt order and parent commitments before replay.
An omitted predecessor leaves a gap. A contradictory parent stops the review, even across a gap.
Each stream retains its original fork declaration and bound thread across gaps and interruptions.
The continuity log stages the [fork relationships](engine/README.md#check-missing-predecessors) for the incoming batch and refuses a cycle before admitting any record.
Naming a parent session leaves the child's inherited context unverified. The reader applies the same checks to visible claims in an interruption selection.
The turn adapter selects the [unbound start convention](engine/README.md#check-missing-predecessors) for both replay and publication.
If several launches remain at position one before a thread binds, the first interruption still blocks later replies.
When filtering hides the retry, the reader checks that the committed range leaves room for each missing predecessor and reports its context as unknown.
The [interruption reader](llm-dlc/tools/loop_review/turns.md#follow-interruptions-without-the-full-selection) exports original signed receipts lacking a supported close with a separately pinned projection of the ordered selection.
For [streaming updates](llm-dlc/tools/loop_review/turns.md#produce-updates-as-receipts-arrive), `turns --stream-interruptions` verifies signed batches on a private pipe.
The Rust continuity log checks new claims against the committed prefix and each other before advancing the evidence index.
The producer retains the interrupted receipts, an incremental history digest and the current count in memory.
The receiver checks each disclosed stream, the disclosed links and the complete label selection at each update.
The local signatures cover individual frames. The party supplying each root is responsible for the order and the hidden labels.
[A prompt trace](llm-dlc/tools/loop_review/turns.md#check-a-recovered-prompt-edit) binds the ordered selection to an engine journal of its original commitments.
The [Rust reader](engine/src/turns/trace.rs) recovers that baseline and compares the entire proposal, restoring a snapshot before the group containing the first edit and checking its final state against the full baseline.
The [script adapter](llm-dlc/tools/loop_review/turn_journal.py) compares each proposed receipt to cold replay and checks a supplied journal byte for byte.
The portable reader rebuilds the same file from the signed inputs. Neither the projection nor the proposed effects establish execution.
[Turn surveys](llm-dlc/tools/loop_review/turns.md#which-prompt-should-i-revisit) compare each supported original prompt independently.
The [engine](engine/src/turns/survey.rs) connects the last writer of each session and run, computes lost replies on the dependency graph and checks sampled edits by indexed replay.
[Coordinated forks](llm-dlc/tools/loop_review/turns.md#combine-prompt-edits-on-one-history) require identical signed frames and compatible edits at shared positions.
The [Rust prompt index](engine/src/turns/forks.rs) establishes the unedited decisions and groups connected sessions and runs before replaying replacements.
On long components it caches the state every 256 events while the map holds at most 32 blocked contexts. Larger maps replay from the last retained state.
A later edit blocked by an earlier one contributes a proposed commitment but no effect or reply. Each complete report checks the sparse result against an unpartitioned replay.
`SignedTurns` keeps this index across comparisons. A [sweep of prompt alternatives](llm-dlc/tools/loop_review/turns.md#choose-which-edits-to-keep) can check subsets of a combined edit with `turns --sweep`.
The [dependency graph](engine/src/dependencies.rs) counts distinct edits with no changed ancestor and counts affected observations by label in groups of 64 alternatives.
It shares its counters with [prerequisite replay](engine/src/precedence/rollout.rs).
For a growing history the [streaming comparison](engine/src/causal/alternatives.rs) carries one bit per alternative on each affected context.
It joins prior reads and writes before counting active changes, agreements, missing observations and dependent outcomes.
The caller supplies stable keys across batches and admissible changes. The core retains only counts, first changes and blocked contexts.
An optional [reference projection](engine/src/causal/attributed.rs) reserves the first alternative for an unedited control.
It binds downstream observations to unique sources and counts losses only for observations supported by that control.
A competing source withdraws the earlier link and its original contribution to each count, even after later joins.
The [prompt rule](engine/src/turns/sweep.rs) accounts for original interruptions, replies and linked submissions, checking sampled results against the same transition on one slot.
The sweep digest covers the ordered alternatives and their effects. Selecting an alternative checks the counts against ordinary replay before sharing a fork. The fork and its report keep their existing formats.
On a [growing selection](llm-dlc/tools/loop_review/turns.md#keep-comparing-while-the-run-grows), `SignedTurns.watch` checks the starting comparison against the full sweep.
The [Rust writer](engine/src/turns/watch.rs) admits a whole suffix to the continuity log before updating any branch.
It uses stable session and launch commitments across batches. A new shared run can join paths that originally belonged to different slots.
`turns --sweep FILE --stream-sweep` checks the previous sweep pin and count on each update. The script authenticates new signatures and can export interruption proofs for the same original history.
This comparison holds no authority to dispatch. A restart or a change to the menu needs the original receipts.
A [shared fork](llm-dlc/tools/loop_review/turns.md#send-a-fork-without-disclosing-the-prompts) carries the signed frames in order and the reviewer’s proposed commitment under a separate file digest.
The recipient recomputes the consequences. The command and script both submit local text and proof paths to the comparison, which checks each disclosure before reporting its position and role.
Only the [projection](llm-dlc/tools/loop_review/turn_page.py) appears in the browser. No model provider attests to these records.
[Session review](llm-dlc/tools/loop_review/sessions.md) uses the watcher’s [handover rule](llm-dlc/tools/handover_policy.py) at recorded queue starts.
New handover records distinguish an already compacted session from an unavailable count with an explicit flag.
For older records without the flag the importer recognizes only the watcher's original wording for compaction after the last model call.
[The importer](llm-dlc/tools/loop_review/session_capture.py) hashes session identifiers and preserves the order of the committed journal without reading conversation files.
The [session adapter](llm-dlc/tools/loop_review/sessions.py) sends ordered starts and alternative thresholds to the [causal rule](engine/src/causal.rs).
It shares propagation with prompt forks and distinguishes contexts a decision only reads from those it can change.
For one integer parameter, the [range calculation](engine/README.md#find-every-threshold-that-changes-a-decision) intersects the supported thresholds of every context before applying a test.
It reports each boundary where any decision changes, even when aggregate counts stay equal. Scalar replay supplies cause paths on a selected branch.
The adapter checks recorded actions first and consults the watcher's rule on each admissible alternative.
The same ordered projection drives [all session thresholds](llm-dlc/tools/loop_review/sessions.md#check-every-threshold).
The adapter checks the inclusive rule at each relevant measurement and attaches the [job counts](llm-dlc/tools/loop_review/downstream.py) for each possible outcome.
The [engine](engine/src/causal/ranges.rs) computes the intervals and aggregates these weights. The analysis checks dispatcher overrides as Booleans.
`sessions --ranges LOW HIGH` reports contiguous choices with the same decisions. `--audit` replays every possible cut independently and compares the ranges.
`--expect-ranges` binds that survey. A selected `--threshold` still needs its own complete replay and retains its ordinary report digest.
`sessions.Forks` keeps the checked inputs for repeated choices and returns detached reports.
With a range and a selection the [session page](llm-dlc/tools/loop_review/session_page.py) carries the complete survey, the selected trace, recorded settings and a few nearby comparisons.
The page stores shared job observations once. It searches the computed intervals and offers a pinned command for a fresh replay of any choice.
The [v1 replay](llm-dlc/tools/loop_review/session_replay.py) supplies independent audits, portable replay and fallback if the rule changes.
The [case reader](llm-dlc/tools/loop_review/session_case.py) accepts a retained measurement after compaction and includes it in the input commitment.
When the handover considered a session distinct from both fork parent and child, a changed start can affect that prior session too.
Prefixes containing such a start also bind the case reader in the engine digest, including in [worker comparisons](llm-dlc/tools/loop_review/session_worker.py).
Restart requires a compatible snapshot with a separate pin or full comparison.
The snapshot belongs to this read-only analysis and grants no permission to restore the live queue.
[Downstream comparison](llm-dlc/tools/loop_review/downstream.py) checks the journal references in a time review from the same commit.
A session fork can make a job submission uncertain even when the job’s own timeout is unchanged.
The reader reports these jobs separately from repeated runs, preparation work and starts with missing handover evidence.
A [regression case](llm-dlc/tools/loop_review/session_case.py) from the browser or CLI binds the observations and journal prefix.
`loop.py check-sessions` applies the checkout’s rule to that prefix in a fresh replay and reports differences from the saved comparison.
[Worker comparison](llm-dlc/tools/loop_review/sessions.md#reproduce-a-response-reported-by-a-worker) binds that check to a [collected response](llm-dlc/tools/loop_review/session_worker.py).
The importer checks the original and submitted journal prefixes, runner code, declaration and complete step log, sharing the [branch test reader](llm-dlc/tools/loop_review/branch.py).
The offline reader recomputes the response while leaving worker identity and physical execution unverified.
[Sharing procedure and authority](llm-dlc/tools/loop_review/sharing.md)
[Tests](llm-dlc/tools/test_loop_review.py) cover the evidence boundary, independent gaps and edited copies.

The ordinary queue saves each start event in the same recovery intent as its phase, settings and session.
If the watcher exits before that save, [dispatch](llm-dlc/tools/queue_dispatch.py) checks the first controller leg against the selected entry and its settings.
Where a writer owns the launch, recovery also needs the matching started or completed command.
[The queue](llm-dlc/tools/brief_queue.py) applies a recovered acknowledgement through the ordinary start path and keeps an uncertain launch in place for reconciliation.

The [workflow replay](verification/replay/README.md) checks command behavior across changes to the queue, run controller and trace tools using recorded inputs and a disposable store.
`loop.py simulate --workflows` invokes that driver. The isolated worker reports the queue format and the trusted driver chooses its reviewed observations.
For [setup recovery](verification/replay/interrupted_start.py) it derives the expected cuts and retries from the original uninterrupted start, launch event and recorded defaults.
The [comparison](verification/replay/README.md#check-the-first-difference) keeps the two historically broken recoveries separate and identifies the first divergence after the launch.
[Time policy sweeps](llm-dlc/tools/loop_review/budget_forks.py) use the same ordered comparison for their sampled scalar checks.

## Who owns what

[Managed recording](llm-dlc/tools/managed_recording.py) resolves the operator's
host-local policy for a controller launch and the verification keeper. The
controller checks the actual worker protocol before dispatch. Required
recording can refuse an incompatible start. Optional recording reports a
coverage gap and leaves the client in control of its exit. The leg reader
checks the declaration against its controller binding. Coverage calls out a
missing capability or a completed recorded leg with no observed selections.
The controller records optional worker source markers at launch in its
declaration and private leg policy. These hints explain which observers a
preserved worker head can run. Only recorded observations establish coverage.
The [leg registry](llm-dlc/tools/recording_archive.py) records the worktree
identity and launch cut and verifies a private snapshot at leg end. Early
replacement and workspace pruning preserve registered streams first. Its
offline export can combine worker cuts with an explicit integration snapshot.

[Early setup](llm-dlc/early-setup.md) is an explicit per-brief choice. [Queue policy](llm-dlc/tools/early_setup.py)
selects eligible future briefs and counts active and ready work. The [watcher](llm-dlc/tools/early_dispatch.py)
reserves one owner per brief against the assembly budget and launches setup in a private workspace.
`brief_queue.py preparation` inspects progress, bounds advance work and records recovery decisions.
The preparation command can grant one explicit exception under a global
hold. It binds the hold, queue turn, brief inputs, family and preparation
generation (`preparation --allow-held` and `--revoke-held`). Selection, worker permits and writer reservation check the same
identity. The exception cannot start or land foreground work.
The [upgrade command](llm-dlc/tools/preparation_upgrade.py) prepares a
private merge from a stopped, clean setup and the canonical writer line.
A digest binds the preview. The original controller, base, generation and
job bytes survive. The saved previous head can be restored before new work.
Neither operation admits the private head.
The [withheld-case decision](llm-dlc/tools/preparation_withheld.py) binds
one never-executed consumer to its failed resolver, operation, job, setup
record and generation. An explicit acknowledgment with a reason removes
only that blocker from setup handoff. Acceptance and foreground adoption
recheck the pins. The pipeline still reports a blocked job and the domain
inherits the setup limitation.
The watcher accepts a named preparation with `next --finished RUN`. The queue checks it again and the
[writer](llm-dlc/tools/writer_workspace.py) admits that exact revision only on the brief's foreground turn.
The [family gate](jobs/family_gate.py) scopes format 9 jobs to a run, family and preparation generation.
The [runner](jobs/pipeline.py) gives foreground jobs priority and protects capacity for them.
The [Viewer export](llm-dlc/tools/viewer_export/) projects preparation attempts alongside the ordinary
brief lifecycle, preserving the existing wire representation when no preparation is configured or recorded.

For an explicitly commissioned ordinary multi-PR batch, the brief queue freezes the source bytes, ordered comparison identities and shared-view policy. One controller and provider session own each required phase. The queue handover lock serializes external landings and internal claims. A start or continuation commits its claim and budget charge together under the queue lock. If another writer changed the queue during preparation, the watcher releases capacity and rechecks on the next poll. Each position keeps its plan, bounded setup history and review identity. Advance preparation spends from the assembly budget and uses dedicated workspaces. The active family keeps its domain turn. [Operator commands and receipt formats](llm-dlc/whole-brief.md)

[Timeout policy](jobs/timeout_policy.py) computes the job budget, each step’s stall threshold, the progress check and the duration warning.
The runner owns the clock, CPU and output measurements, and process signals.
Each executed step keeps a bounded [observation journal](jobs/README.md#step-timeout-evidence) for replay under the original limits.
With an operator’s [stall preview](jobs/README.md#observe-an-earlier-threshold), a second instance of the same rule can request observations on the live polls.
Only the original instance can cause a signal.
The [Rust timeout comparison](engine/src/timeout/comparison.rs) checks both journals on their shared polls and retains the interval of thresholds with identical sampling requests.
It bounds earlier stops on incomplete clocks. Changed or unresolved decisions block later comparisons in the same job.
The [bridge](engine/bridge/src/budgets.rs) visits changed stages in budget order for each proposal in a [progress sweep](llm-dlc/tools/loop_review/progress.md#compare-stops-across-many-proposals).
The [script](llm-dlc/tools/loop_review/stalls.py) restores job names, original clock values and explanations.
The [v1 reader](llm-dlc/tools/loop_review/progress.py) remains pinned for the window comparison, portable replay and independent checks of sampled and selected proposals.
A later preview threshold can reuse the observations only when the same first sample and subsequent requests follow from those polls.
[Review procedure](llm-dlc/tools/loop_review/progress.md)

The runner supplies the executable search path for its jobs. An empty-home worker receives the machine's ripgrep executable through one read-only mount. Submission and the worker check declared tool prerequisites against the same machine environment. [Step tools](jobs/README.md)

The job view and result report derive operational reasons from receipts, passing successors and collection-hook outcomes. The authorized watcher compares actionable occurrences with its persisted notification state. Each case keeps its last job observations for a read-only status check. The queue report counts identified manual handovers, wakeups, denials and missing permission verdicts from the journal and scoped client observations. [Incident baseline and controls](verification/experiments/run-operations-recovery/handoff.md)

Workspace gzip verification belongs to `verified_bytes.py`. A new verifier re-identifies the object before its digest can reopen findings. `detections.py` keys findings by the scanner and literals loaded in that process. Each verifier saves its byte evidence separately so an older process finishing late preserves both versions' records. [Trace storage](llm-dlc/specification.md#storage)

The [proof storage router](jobs/storage.md) owns the volume binding, generation leases and recycle journal. The runner owns attempt eligibility and the producer owns scratch review. A routed worker’s filesystem view is independent of its network setting. Generated pin, released-input and resolution invocations use the runner’s installed producer executables. The [storage policy](jobs/storage-policy.json) names the writer and release condition for each class. Routed readiness receipts carry digests for a private metadata generation, including detached entry lists, and their payload generation; failed ordinary routed receipts also keep a sanitized one-line `why` summary so triage and `setup.py fallback` see the blocker. A verified volume copy updates only machine bindings. Reconciliation rejoins Git and private archive receipts to the volume inventory, restoring active input holds from recorded attempts. The originals service streams replay payloads from a pinned generation through bounded encoding space, reads each object back and spools its manifest. The local originals audit accounts for verified streamed parts separately and rehashes every file owed to the spool. [Replay closures](jobs/replay_storage.py) The [capacity report](jobs/storage_capacity.py) counts blocks by inode, reports which project blocks have hard links outside the query, and consults byte and inode reservations. [Scratch review](jobs/storage_review.py) groups files that differ from the exported commit. The [restore drill](jobs/storage_drill.py) rotates among published ordinary inputs and checks a bounded archive member.


The shared coverage checker owns exact membership of a finite proof domain and verification of a registered actor frontier. The numbered monitor adapter supplies the bound Java instructions, original-JVM observations, and start and join semantics used to reopen a certificate. The seat and selector readers use the same membership check for their respective domains. [Bounded schedule coverage](lib/README.md#bounded-schedule-coverage)

For a cyclic two-actor slot proof, the case supplies the bound instruction graph, an independent successor function and the projection of each concrete state. The library checks initialization and every reachable edge against the authenticated permission model. A visible empty exchange keeps its actor label even though the slot value stays empty. Repeating a method requires evidence that its return permits another invocation and that any successful installation can be selected for observation. [Closure check](lib/python/slot_refinement.py) · [Registered compiled mailbox](examples/650-reference-array-atomics/controls/mailbox-history.json)

For repeated public calls the case binds the actual typed callback, its return, the failed-link exception and each actor’s next invocation. The project publisher checks each claim against its registered JVM control and primary collector. A second collector can reconstruct a registered set of reachable graphs from the original private frames. Its evidence belongs to the claims whose source, coverage and graph digest agree. A broader open claim keeps its first unmatched operation in the review and subject index. [Public history qualification](llm-dlc/tools/project_permission_history.py) · [Jackson registration](verification/experiments/concurrency-proof-library/round-8/jackson.md)

The default workspace owns the project queue. `proof_line.py` selects one ready stage per admission and sends it through the existing controller. Scoped acknowledgments, a frozen brief and a receipt-bound deployment identify each generation. The host ledger is shared with the job runner. `session_costs.py` owns what a turn cost: one writer records each turn's own cost and its session's total, whichever client carried it, and the queue's spend cap is held against those records, with a reservation for a phase that has reported nothing yet. Assembly producers own their attempts and proposed changes. The collector writes the current result and the originating run's notifications. The trace writer recognizes a frozen publication whose only changes are canonical log URLs and keeps the continuing session's state. [Controls and receipts](jobs/README.md#concurrent-proof-workflow-jobs)

A project review can follow one row of a shared verification batch. Its registered plan names the row and the publisher verifies each collected job's case against the comparison. When a public-caller job also produces an application change plan, the publisher verifies its saved bindings, ordered original classpaths, both predictions and the independent JVM readbacks before reporting a paired conclusion. A superseded attempt is checked against the registration in its own job revision. Its first unresolved operation and receipt stay in the review. A mismatch on the parent keeps the paired claim open and the review identifies the first independently observed mismatch. [Project review](llm-dlc/project-proof.md)

A project can qualify an earlier direct checker result on its case-owned caller with a numbered target. The review checks the caller bytecode, the ordered project JARs, the registered property and bounds, and the independent JVM control against the two jobs’ receipts. It records the formal result on the revision checked and retains the earlier finite observations and checker stop. The comparison can attach collector-sealed upstream test outcomes as supporting evidence. [Caller qualification](llm-dlc/tools/project_caller_qualification.py)

The first native attempt records every compiled caller class by its package-relative JAR member name and digest. The independent target compares the complete inventory. A public JVM history that registers loaded class digests also needs those pins on its plan claim. Generation checks them once the caller manifest exists, and job submission checks again before charging a run. [Worker](llm-dlc/tools/project_worker.py) · [Project job admission](llm-dlc/tools/project_evidence.py)

The measured one-host profile uses one generation slot, two setup slots and one domain slot. Replaying three pinned PRs with the same eight formal side conclusions and original collector delays took 96.29 seconds at that setting and 215.94 seconds serial. Collection delays of 25 to 85 seconds exceeded the report writer's service time. The real job timings, campaign wall time and modeled rates are reported separately. [Assembly evidence](llm-dlc/loops/in-the-loop-proof-assembly-line-brief-results.md#throughput-and-operating-point)

`jobs/assembly_records.py` owns what a Proof Workflow phase may put on the line: one declaration (`PHASE_FILES`, `PHASE_RULES`) that the landing reads as its allow-list and the phase's prompts are rendered from, so a file a prompt asks for is a file the landing admits. `finding_numbers.py` owns the numbers of `verification/findings.md`: an entry is written under a provisional id wherever its author stands, and the line numbers it at the landing, once. `agent_client.py` (with [`agy_client.py`](llm-dlc/tools/agy_client.py) for Antigravity CLI `agy`, [`agy_guard.py`](llm-dlc/tools/agy_guard.py) for its `PreToolUse` safety gate, and [`agy_transcript.py`](llm-dlc/tools/agy_transcript.py) for reading its logs) owns the client boundary across Claude Code, Codex, and Antigravity (`agy`): model and effort resolution, headless turns, compaction, forking, instruction parity (`CLAUDE.md` / `GEMINI.md`), and reading a client's own words for a login that no longer works; the loop stops on it and `single_run.py` carries the stop to a person. [Phases](llm-dlc/project-proof.md#worker-handoff) · [Finding ids](llm-dlc/operating-notes.md#a-finding-is-written-under-a-provisional-id-and-the-line-numbers-it) · [Sign-in](llm-dlc/operating-notes.md#a-loop-that-stops-for-a-sign-in)

Handwritten repository records, commit messages and decision reasons may use this machine's home path. The queue formats generated paths with `run_common.portable`, and `jobs/setup.py record` also writes portable paths. Sync shortens the home when copying commit subjects, bodies and withdrawal annotations into trace manifests. The log redactor handles published session logs. [Specification](llm-dlc/specification.md#workflow) · [Operating notes](llm-dlc/operating-notes.md#home-paths-in-repository-records-and-session-logs)

`case_material.py` owns the reading of what a case's session is given against the precautions for a new session (VF-061): `check FILE` lists a pasted listing, a name for the looking it does and the work put as a search for a fault, as advice that refuses nothing, `keep --to FILE -- COMMAND` runs a command with its output in a file and one line of path, digest and counts in its place (the file is written when the command has ended by itself, and a killed command's output is kept as `FILE.partial`), and `named FILE` prints that line for a file that is already there, such as the result a registered helper wrote. The helpers that committed questions register by digest are frozen inputs and are not edited for this (`inspect_bytecode.py`; a test holds each registered input to its digest). The words themselves are in the three texts a case is given by: the project prompt (`llm-dlc/loops/domain-prompt-project.md`), the brief author's two texts (`brief-generation-template.md`) and what a parent is told of its hints (`project-proof.md`); `brief_queue.py delegate` repeats what the check says of a round's hints. [In practice](llm-dlc/operating-notes.md#what-a-cases-session-is-given-and-where-its-raw-output-goes)

`review_findings.py` owns what a Proof Workflow review found beyond the pull request's own question, and how the review's first lines word it: a claim the plan registered as a `Remaining defect`, a claim the fix side did not bear out, a question for the maintainers, each with an id that is the same however often the review is published. The first lines are generated from the claims and their observations and say, in this order, what the change altered, what the fix side did that no prediction expected, what the pull request left in place, and the pull request's own question as the comparison it is ("the bug reproduced on the parent, and the fix holds on the merge", never a bare "refuted" where the fix held). Publication writes the findings into the review's `review.json`. `review_candidates.py` owns the one list they reach, `verification/review-candidates.md`, generated from every published review and rendered again by each landing, and what somebody decided about a candidate, `verification/review-candidates.json`, which no publication writes and no landing regenerates: its classification, who made it and why, the observations it was made for, and the entry of the register that holds it. VF-065 in `verification/findings.md` preserves the history of investigations. Registration is independent of confirmation. [Review findings](llm-dlc/tools/review_findings.py) · [Candidates](verification/review-candidates.md) · [What a review says first](llm-dlc/project-proof.md#what-a-review-says-first)

[Finding confirmation](llm-dlc/finding-confirmation.md) begins with a Refuted claim on the compared revision. `finding_confirmation.py` distinguishes matched remaining defects from contradicted predictions, binds evidence and selects public decisions. `writer_staging.py` and `writer_reviews.py` return advisory triggers independently of publication. The domain session uses `review_candidates.py worklist`, `inspect` and `preview` through `finding_workflow.py`. `finding_reports.py` validates the local assessment and optional draft. `finding_decisions.py` checks immutable predecessors, grouping and evidence again when `record` goes through the existing classification writer. Only the user can record a filing `choice`. Neither command posts upstream.

The viewer exporter and snapshot importer default to legacy rows. Both require `--finding-assessments` to emit the optional closed v2 assessment. `viewer_export/finding_records.py` enforces visibility and verifies pinned receipt locations and public session availability. A public group contributes one external finding with separate witnesses. Internal obligations, questions and historical explanations remain distinct. See [rollout](llm-dlc/viewer-export.md).


A Proof Workflow wave runs on the watcher's polls alone. `proof_line.py` owns where a stopped phase stands, read from the run's own record and the runner's view of the run's jobs and never from a report: it lands a phase that ended by itself, counts one that waits on its jobs against the cap on open cases (`inFlight`) and not against its stage's running slots, continues it when its jobs are back, and leaves to the watcher a run that did not end by itself. It also owns how often a setup that ended owing something is continued instead of landed (once for each kind, twice in all), and where each continuation is counted: when the dispatcher continues the run, when the notes step sends a landed setup back, and when the run has had a leg since it was found to owe (somebody continued it by hand). A setup that was landed as it stands, by `next --finish`, is on record as that (`asIs`), and the notes step sends no such setup back; nor does it under `autoLand=0`, or for a handoff that is kept because a view pins it, which is judged as it stands. `brief_queue.py` says what a setup owes: before the landing, a record page without its record or a record that says its plan incomplete; at the notes step, a handoff on which the proof stage would admit no claim, which sends the setup back to its agent. The notes step has `jobs/setup.py record` write a record that a landed setup left out, so no brief that delegated a case repairs its setup. It also owns what the spend and start limits are held against (a wave, a batch, a period or the ledger's lifetime; either may be `unlimited`). `dead_letter.py` owns the queue's dead-letter list: an entry with a named blocker leaves the queue with its state, its records and its place, every entry of the list is asked again after each landing, and one the line has unblocked returns with the commit named. A member of a sealed round is not asked again (`closed_with_round`): it stays with its round's record, and neither a landing nor `release` returns it. `brief_queue.pinned_by_views` owns which files the queue does not write again: a handoff that a view which is out names with its digest. `queue_lock.py` owns the queue's two locks and what a command that waits is told; `queue_merge.py` owns how a handover's changes and another command's are brought together. `brief_queue.py` owns the commands and every record of them. [Dispatch and limits](jobs/README.md#concurrent-proof-workflow-jobs) · [The watcher's part](.claude/skills/orchestrate-run/queue.md)

The managed loop reuses the ITL session returned by a confirmed launch for
the rest of that controller leg. Each turn keeps its own invocation. The
[loop observer](llm-dlc/tools/loop_events.py) records automatic boundaries,
conductor questions and decisions, and explicit compaction requests and results.
Each top-level result carries its ordinal and available duration, step count and isolated cost.
The controller distinguishes a watcher's answer from a default or count limit. Its compact-first
policy records the actual outcome, including agy's automatic mode. The journal grant flag
describes a workspace-write exception. Full access requires no additional grant.
Coverage ties writer submissions to matching invocation and selection inputs.
A submitted candidate alone establishes neither authorship nor landing.

[Turn accounting](llm-dlc/tools/agent_client.py) captures the log boundary before
dispatch on a resumed Codex or agy conversation. Cost and tool timing use the
same newly appended records. The adapter checks the earlier prefix, provider
identities, task boundaries and available usage totals before attribution.
An ambiguous or unpriced turn keeps an unknown cost. Fork compaction uses the
copy's own boundary. These checks leave earlier session costs unchanged.

[Run commands](llm-dlc/tools/conductor.py) are serialized with the controller's handoff.
The [loop](llm-dlc/tools/feature-loop.sh) takes queued lines before reserving a cycle, before
asking for a verdict and after compaction. The last check before a cycle is its cutoff.
Commands received later apply at the next check. Each batch taken for a leg stays in
`commands.LEG.ID.pending` until the loop has written the new cycle count. The suffix
`applied-COUNT` records that acknowledgement. An interruption can leave the outcome
unknown. The loop stops on an unacknowledged batch and never repeats relative changes.
A restart preserves unread lines as `unconfirmed` and cannot take another leg's batch.
[Single run](llm-dlc/tools/single_run.py) retains the stop request for dispatch even
when a later command changes the remaining count. A recorded end takes precedence over
an outstanding verdict. Controller and watcher updates to the run record share a lock.

The queue works for one **family** at a time. `llm-dlc/tools/families.py` owns whom an entry is for (a brief is its own family, a standalone pull request belongs to `bau`, a case a brief delegated inherits its parent's) and which family is active: `select` is the one writer of the selection, called by `brief_queue.py next`, and it changes nothing until a family's turn is over and the family is drained, or the family cannot go on without a person, the budget or a stalled prerequisite. The next turn goes to the ready family that stands first in the queue's order, so `move` is the operator's control, and age counts only for a family passed over `familyPassLimit` times, which means that a family behind it took the turn. A round that has drained gives the turn back to its parent brief; `families next KEY` is honoured at a turn's end, at a give-up and at a seal. `families.py` also owns what keeps a turn where it is or a family out of it: a hold a person set holds every family, a begun brief with `holdAfter=yes` keeps the turn until it is done (`holds_after`), and a family parked until an entry is done or a word is given (`park`, `unpark`, `lift_parks`) is given no turn while its entries stay movable in the queue. `queue_keeping.tend` polls the dispatcher at each look of `single_run.py wait` for the active family's entries, and `brief_queue.py watch` is the same poll as a wait on the queue itself, for a watcher with no run of its own to wait on. The selection adds no CPU, memory, disk, start or spend authority: the stages' limits, the host's reservations and the caps hold as before, within the active family. `jobs/family_gate.py` owns what a runner does about it: the queue writes the gate beside the drain mark, a queued job whose `proof-family` label names a parked family is left waiting with the reason, and a job that names no family is never held. A worker's scope carries its family, so its jobs carry the label (`assembly_records.attach`). [Families](llm-dlc/specification.md#families-and-rounds) · [The family gate](jobs/README.md#the-family-gate)

[Family selection](llm-dlc/tools/families.py) rechecks an earlier start refusal for unlanded workspace commits against the current line.
An explicitly parked, interrupted domain can yield before review starts when [the writer](llm-dlc/tools/writer_runs.py) confirms the stop and the queue finds no commits by its session since launch.
The clean shared workspace can have advanced through admitted revisions.
The queue records the stopped leg’s receipt with the turn change, so another brief can use the workspace while the interrupted run waits for continuation in its original session.

On the proof host, Codex and Antigravity workers with write access share the mounted storage under `/srv/in-the-loop`. The client launchers grant access to the mount at turn startup. Filesystem ownership and ACLs govern access within it.

The [domain ending](llm-dlc/durable-briefs.md#domain-ending) defaults to bounded.
For an explicit open ending, `brief_queue.py` records the choice at domain launch.
`single_run.py` gives the watcher the admitted direction and flags a stopping point
on the agent's results page. The watcher judges each cycle's progress.

For an ordinary product domain, the [intake preview](llm-dlc/durable-briefs.md#verbatim-product-texts)
can select `prompt=verbatim`. The queue fills the approved brief path in both inline
texts. The controller and loop preserve their bytes and leave native subagent tools
at the client's defaults. This affects domain instructions and client flags only.
A confirmed `--restart-domain` replaces a held, explicitly interrupted domain with
no work committed. The queue records a new generation, keeps the original run
and receipt, and leaves the next launch to the watcher.

The queue entry’s `proofMode` selects ownership at domain time. In `single-parent`, the product session owns implementation, proof jobs and evaluation across its PR examples. In `two-pr-fork`, it evaluates the batch and delegates assisted PRs to one brief-lived fork with capacity for two open cases. The queue records the selection when staging a round and uses that record for all its memberships. A campaign commissioned to use separate evaluators delegates proofs in **rounds**. `llm-dlc/tools/rounds.py` owns the three records and their identities: a round's declaration (`round-declaration/v1`, whose `planSha256` seals its ordered positions, views, policy and what it requires), one membership record a position and assessment (`round-membership/v1`, written once at release), and the round's one results receipt (`round-results/v1`, named for its seal digest). `llm-dlc/tools/round_handoff.py` owns the handover in the queue: `delegate` stages a declaration for the parent's own run, `await_round` turns the parent's landed phase into a wait once the watcher has said `await-round` and the landed line holds the same plan, `release` gives each membership its queue entry or its observed review, `settle` writes the receipt when every membership has a landed report or a recorded disposition, and `resume` starts the brief again, once for that seal, in its own saved session or in a fresh one with the change recorded. A brief that waits holds no session and no slot. `round_handoff.py` also owns what a member is started with (`member_settings`: its kind's defaults under its family's `members` settings, under the round's declaration, under its position's, resolved and checked before anything is submitted for the member (`resolve_member`: its proving session's key and client, a view that narrows its checkout, and a client, model and effort that go together), and written into the member's entry at release), how an observed review is found (`Facts._observed`: by the pull request, the revisions and the assessment key, on the landed line as it is), and a round's progress (`members_state`). `rounds.py` owns the outcome `held-by-policy`, its words and its own list in the receipt (`heldByPolicy`, apart from `blockers`); `round_handoff.delegate` refuses a reassessment of a slot that was sealed so. `llm-dlc/tools/proving.py` owns proving sessions: which session a case's domain phase is a turn of, that a session has one turn at a time, who has it (a case set aside with its domain phase started and not landed still does, while it may return), the key's workspace and its generations, and what closes a session with its workspace (a provider's flag, a turn that will never land); `proof_line.py` asks it before a domain start and refuses a start on other settings than the membership resolved. `proving.py` also owns how a proving session begins and how long it lives when it is a **fork of its parent brief's session** (`members.domain.session=parent-fork`, `members.domain.forkLife=round|brief`): what the key's first turn is a copy of, or why it starts fresh (`source`: the brief has no domain session yet, its session is flagged, no copy can be made here), which sessions are flagged for good (`flag_session`, `flag_of`), and what ends a fork (`round_sealed`, `parent_ended`, `renew`). `round_handoff.py` owns that such a member follows its parent's client (`parent_domain`, `resolve_member`) and that the fork wins over a view that asks to narrow (`fork_over_view`); `brief_queue.py` owns the start itself (`proving_start`: `single_run.py start --fork SESSION --compact-first`), the fork's handoff text (`fork_texts`), the refusal of another client at `families set`, and the read-only forecast (`fork_view`, `families forks`). `llm-dlc/tools/agent_client.py` owns a Codex or Antigravity fork (`fork`: Codex's app server `thread/fork`, or `agy acp`'s `session/fork` via `agy_client.py`, the new thread/conversation binding with `forkOf`, and compaction in the same connection; the parent's binding is only read), and `llm-dlc/tools/feature-loop.sh` the order fork, compaction, first text for all three clients. `llm-dlc/tools/fork_record.py` owns the family's record of its past fork sessions (`llm-dlc/loops/forks/FAMILY.md`): its facts from the records, a case turn's story from the file the fork wrote, the parent's curation, the texts a fork and a parent are given, and a question asked of a past fork session (`ask`). No case writes to its parent's session. `single_run.claim_workspace` owns whose case a Proof Workflow workspace is at work for: a case's own for good, a proving session's for a turn. `proof_line.py` admits within the active family and holds an entry only for its own reason: a round whose release has not finished (nothing of a round starts before each membership has its entry and record), an overlapping declared write of an entry that has begun, or a position it comes after (`held_for_scope`); every compatible entry behind it goes on. `llm-dlc/tools/worker_view.py` owns what a delegated case is given from its view, what its worker may see, and what is said of what it saw. For every view that names assets, the ordinary one included, it says which hints and which previous report the case's comparison names (`inputs`) and holds each named asset to its digest on the landed line (`unavailable_assets`). A view hides nothing of the worker's checkout unless it asks to (`"narrow": true`; `rounds.narrows` is the one question, asked by the dispatcher, the release and the seal; until 2026-12-06 every declared view narrowed). For a view that asks, it resolves the view into what the checkout hides (of the upstream project's folder, and of the folders where runs record what they did, whatever is later than the view's snapshot and not the worker's own), makes the workspace hold only that before the client starts (`single_run.py start`, which also takes the list out of the session's environment and records it for each leg), widens the checkout by what the session itself wrote outside it so that its commit takes it (`adopt`, called by `sync.py commit` and at each start), keeps the evaluator's sealed notes off the line until their round is sealed, and reads each member's own session logs for exposures when the round is, each run against what none of its legs had as its own to read (what a leg was started without, what it was left with and watched, and what the line did not hold yet when the leg began). Other sessions' trace folders are left in the checkout and watched, not hidden: `sync.py commit` owns the check of every commit against its session's manifest and log, and reads them there. It says in its header which routes are enforced, which are detected and which are not closed. What a delegated case may land beyond its own folder is its declared write, by the `declared` row of `PHASE_RULES`, and a declared file the line changed since the phase began holds the whole landing. The landing takes that scope from the case's entry in the queue (`landing.with_declared_writes`), never from the marker in the worker's own checkout, which the session can write; and a marker that names another case than the run was started for (the run's own record, `scope`) lands nothing. `landing.phase_scope` and `landing.phase_files` are the one definition of that check, for the landing and for the queue's look at whether a refused landing would still be refused (`brief_queue.land_refusal`). [Rounds](llm-dlc/specification.md#families-and-rounds) · [Delegating a round](llm-dlc/project-proof.md#a-brief-that-delegates-rounds) On a successful parent pause, `single_run.py` renders the staged handoff from the current leg’s watcher decision, the committed declaration and the commit range. The feature loop appends it to the run record in place of its closing model call. The result receipt remains the queue’s responsibility.

A narrowed worker view withholds the parent’s recorded brief and its results page, including when the queue entry has a different name. It also withholds `itl/changes/` and `itl/highlights/`, including notes older than the snapshot that could reveal a prior assessment. The declaration can explicitly select a file as a member asset by path and digest.

| If you are changing or investigating… | Start here |
|---|---|
| **Proof libraries and semantics** | Rust owns class selection, bytecode interpretation, property and equivalence checking, and the output wire. Shared proof methods can also live in Python. The library map names the owner and a regression test for each decision. [Library map](lib/README.md#who-owns-which-decision) · [Checker internals](lib/README.md#the-tools-own-checker) |
| **Claims, callers and example tools** | `preflight.py` classifies what is ready, missing or already decided. `scaffold_example.py` materializes claims and tasks from a designed plan. `build.py` dispatches a runnable example and renders the records that its format supports. Use the catalog to find a real consumer before adding a shared adapter. [Preflight](examples/tools/preflight.py) · [Scaffolding](examples/tools/scaffold_example.py) · [Example catalog](examples/README.md#find-an-example) · [Target routes](examples/tools/targets/README.md) |
| **Scheduling and evidence transport** | `jobs/pipeline.py` owns admission, resource limits, attempts and collection for builds, tests, resolution and proof work. A manifest can fan out into ordinary, separately retryable jobs. It also owns the free-disk floor at admission, which only reports what it would defer unless the runner's `disk_mode` says `enforce`, and the `drain` and `admit` lever, which stops and resumes the admission of committed jobs for the whole repository while running ones finish. It owns the job format's levels too (`jobs/schema/job-format.json`): a job states the level it needs, the runner records the code it runs and the level that code reads, a job above that level is `held` with both named, and the runner hands over to its checkout's landed code when nothing is running, as the uploader does. A wait on a batch returns when every job left in it is held. The verification workload supplies checker-specific preparation and interpretation. Historical specs and job results remain under `verification/`. [Generic runner](jobs/pipeline.py) · [Batch contract](jobs/README.md#a-batch-from-a-manifest) · [Verification workload](jobs/workloads/verification.py) · [Record layout](verification/README.md#layout) |
| **Transfers off the machine** | One budget admits every request to the private archive's stores and to the public CDN, and measures it. The spool's one uploader works the private queue from the archive's journal. No agent runs it: for the machine's own archive it is the default checkout's code under the host's environment, whichever checkout sealed, and after a landing the one that stays gives its place to the landed code. A case it cannot settle is data, shown in the queue's status and told to the watcher. Nothing in the archive is deleted. A person withdraws named records (`artifacts.py withdraw`, refused from an agent's session), and a redacted log that is withdrawn from publication, or that the rules in use refuse, is closed to readers by a mark: the uploader stops sending it and every read through the tool refuses it. [Transfer budget](llm-dlc/tools/transfers.py) · [Archive and uploader](llm-dlc/tools/artifacts.py) · [Contract](llm-dlc/specification.md#original-outputs) |
| **Publication and promotion** | Evidence is prepared when it is produced, and a promotion reads it. `sync.py commit` seals a commit's logs under their digests, binds the commit to the session that makes it wherever that session's transcript is (Claude Code transcripts, Codex rollouts via `codex_rollout.py`, and Antigravity conversations via `agy_transcript.py`), and records who made it for `check` to compare. `trace_publication.py` merges a session's manifest that two lines wrote, as a union, when `sync.py regenerate` settles a merge, which then renders that session's summary and metrics again from it when both lines had rendered them. `checkpoint.py` scans what a push would expose and binds each published commit to its trailers and jobs. `detections.py` keeps what a scan found by content digest for the whole machine, apart from any decision. `redaction_rules.py` owns what a log holds: a secret is removed, and since redaction policy 10 a value of a review kind (an address, another user's home directory, a header, a long token) becomes a marker that names it by an id under a key that stays on the machine, unless a person approved that value. Nothing waits on such a value: `check` says it in a note, an agent may propose it for readability and need not, and only a person approves. An approval keeps the value in logs made afterwards, and `sync.Uploader` seals a log that is not uploaded yet again with the value put back before it goes out, under a new digest that the manifest, a publication fact and the release receipt record beside the old one; a published log never changes. The redaction decisions a promotion applies are the ones the promoted commit holds, read from Git, never the asking checkout's files. `promotion.py` owns the release inventory, the facts it is built from, the writer that moves `main` forward to the commit itself with an alpha tag, and the readers of both writers' records. `rehearsal.py` runs that writer on the repository's own commits with a stand-in for everything it writes to (a bare repository, a clean clone, folders for the CDN and the private store). Shared evidence and historical record readers live in [promotion_records.py](llm-dlc/tools/promotion_records.py). [Release inventory and writer](llm-dlc/tools/promotion.py) · [Rehearsal](llm-dlc/tools/rehearsal.py) · [Detection store](llm-dlc/tools/detections.py) · [Checkpoint](llm-dlc/tools/checkpoint.py) · [Earlier writer](llm-dlc/retired.md#the-earlier-promotion-writer) · [Contract](llm-dlc/specification.md#promotions) |
| **Briefs, agent cycles and landing** | `brief_queue.py next` advances the phase and records its handoff. It records nothing on a line with an unresolved conflict. When a landing it makes changes the queue's own code, the same process becomes the landed code before the next step, and the handover is a line of the queue's log. Before it dispatches, it settles as reported each Proof Workflow entry whose review is already on the watcher's landed line for the same pull request, revisions and assessment, and it starts nothing for an entry a run submitted while that run has not landed. A domain start that continues a session near its compaction point requests compaction or starts a new session according to `handover`. Managed agy uses automatic compaction and records a skipped manual request. The watcher starts setup, the domain run, or a pre-landing review / fixer pass (`single_run.py review`) through `single_run.py`, reviews cycle reports, gives another cycle or ends the run, and keeps jobs moving. For `product` briefs, `brief-kinds.json` enables a bounded pre-landing fixer phase by default (`review=auto` opposing the domain family: Antigravity `gemini-4-neon` at `xhigh` for Claude/Codex domain runs, Codex `gpt-6.3-astra` at `max` for Gemini domain runs, persistent `reviewSession=previous` per client, `reviewCycles=1`, `reviewHandover=compact` at `450k`, overridable or skipped with `review=none`, template [`llm-dlc/loops/review-agent-template.md`](llm-dlc/loops/review-agent-template.md), procedure [`.claude/skills/orchestrate-run/review.md`](.claude/skills/orchestrate-run/review.md)): before `domain-land` (skipped on intermediate `await-round` pauses or when `review=none`), it runs in the domain run's unlanded workspace, commits confident fixes and updates `## Review & Fixer Notes` in the brief copy. Substantive fixes return to the original domain session for a final cycle. The watcher lands all committed work once and mirrors the notes to the external brief. Each question it is asked carries what the verdict is weighed against: the bounded stopping point or the open direction, the briefs that wait behind the run, and a client error that came after a cycle's closing message, which ends the cycle as a cycle and not the loop as a failure. A queued brief's texts are the entry's own (`brief_queue.py set NAME first=... continue=...`, checked when set) or the template of its kind: the texts for briefs that prove pull requests, or those for product briefs. A kind's settings are kept beside its texts in `llm-dlc/loops/brief-kinds.json`, which owns what a brief of each kind and each phase of the Proof Workflow is started with when nothing is given with its entry: the client, model and effort, the session policy and handover, the setup model and effort, and the template. An entry resolves its own settings first, then its kind's, then the queue's defaults; `brief_queue.py defaults --kind KIND KEY=VALUE` changes a kind and commits the file, and is refused from inside a run. An entry queued before the file existed resolves as it did. `session=previous` is the last session of the same kind and client. Landing brings the workspace’s commits onto the development line. A merge that conflicts in real work is taken back. A review file the line holds only as a submission's own record (the placeholder or first rendering `prove` wrote, compared byte for byte or by the digest the queue's log recorded) is not real work: the landing takes the side of the run that published there, and says so in the merge. `merge_resolution.py` owns which conflicts need no judgment and how each is settled; the landing takes its steps from there (since 2026-12-07 it also settles the frozen queue log, the entries of `verification/findings.md` and `lib/tests/costs.json` rather than taking the merge back, and names them in the merge's words), and `merge_resolution.py resolve` settles the same files after a merge or rebase made by hand (generated trace files, `lib/tests/costs.json`, the frozen queue log, the entries of `verification/findings.md`, the script inventory, the review candidates) and lists what is left as real work. The queue's log itself never conflicts: `queue_state.py` writes each line as a file of its own. A `prove` that queues an entry writes no file at a review's path. When the landed line has a script under `verification/` that the script inventory lacks, or lacks one it lists, the landing then renders the inventory again, in a follow-up commit. Every landing attempt, a refused one included, leaves one record of where its time went: the wait for the landing writer apart, then each stage once (the rebase or merge, the checks, each generated-file projection by name, publication, the commits) and what no stage accounts for. [Landing timing](llm-dlc/tools/landing_timing.py) · [Brief queue](llm-dlc/tools/brief_queue.py) · [Run controller](llm-dlc/tools/single_run.py) · [Queue keeper](llm-dlc/tools/queue_keeping.py) · [Landing](llm-dlc/tools/landing.py) |

A fresh jj worker inherits the trace manifests at its starting parent. `trace_store.SessionFiles` reads a landing's trace metadata from the landed revision. The trace service supplies `sync.TraceReader` for the invocation. `trace_publisher` resolves the inputs required by metrics and merge rendering through it, and `trace_uploader` supplies the guarded CDN transport. The ordinary archive owns read-only verified bytes and enforces closure. For workspace gzip files, `redactor.SnapshotBytes` owns the versioned identity and digest records shared across policies. The checker binds findings and session verdicts to the active redaction policy. The uploader hashes its outgoing encoding and hands the transport those exact bytes. `trace_store.SessionChecks` keeps session verdicts under their effective inputs across the host. Older digest-cache writers cannot prune them. Transcript and sync state belong to each workspace. An operator can still request full adoption and a full audit. [Trace inputs and measurement](llm-dlc/specification.md#storage)

An assisted PR owner can keep the same domain run across technical milestones and reuse one brief-lived fork across ready PRs. The dispatcher admits each requested technical leg against the model budget. When a sibling is ready and the owner is waiting for jobs, it can land the waiting run's committed progress and loan the checkout to its sibling. The checkpoint records a workspace handoff. The review and the round disposition are published at the normal case completion boundary. Jobs, charges and scope stay with the originating case. [PR ownership and limits](llm-dlc/project-proof.md#one-fork-owns-the-proof-work-for-each-pr)

### Where the judgment is

The domain agent chooses the question, controls and next investigation. Tools do the repeatable work. Checkers and original executions supply evidence, and the receipt records where it applies. The watcher judges progress and whether to land. A person steers the work and resolves questions of intent or authority. [Run cycle](llm-dlc/README.md#a-single-agents-run)

### Who may do what

A person authorizes a run. Its agent commits work and submits jobs. Any agent may stop the admission of new jobs with `pipeline.py drain` and resume it with `admit`: the mark records who asked and why, and nothing running is cancelled. Whether the free-disk floor is enforced is the machine's setting, and so a person's. The watcher collects results and can checkpoint landed work to `develop`. A checkpoint conveys publication without a test guarantee. Promotion to `main` requires the user’s direction, a passing default run, published logs and verified originals. None of these waits on a value the redactor marked: any agent may propose one for the allow list and none has to, a person approves it at their terminal (or a run's watcher, for the origins the tool can check, while a person's delegation is on), and naming the allow list's entries under the machine's key (`sync.py allow rekey`) is a person's as well. Since 2026-12-02 a promotion moves `main` forward to the selected commit of `develop` itself, and an annotated alpha tag on that commit carries the record; the earlier writer, which commits a record on top and merges it back, stays until the user has made the first promotion with the new one. Archived raw outputs can have access restrictions. Which outside sources a machine vouches for is a person’s decision too: only a person adds a source to the list or approves a stand-in for a repository that is gone. An agent uses its judgment beyond the list: an https source outside it is fetched, warned in the receipt and proposed, unless the runner or the operation asks for strict mode, and a mirror on the machine itself needs no permission. What no mode allows is a source that is not https unless listed, or an answer from outside sent back into the machine. A job's file cannot decide it either: what the runner tells a resolution about fetching is the runner's to set, and a job that names one of those variables is not valid. [Sources and stand-ins](jobs/README.md#setup-a-running-case-asks-for) · [Operating procedure](CLAUDE.md) · [Checkpoints](llm-dlc/specification.md#checkpoints) · [Promotions](llm-dlc/specification.md#promotions) · [Original outputs](llm-dlc/specification.md#original-outputs)

What a brief of a kind, or a phase of the Proof Workflow, is started with (its client, model, effort and session policy) is the watcher's or a person's to change, with `brief_queue.py defaults --kind KIND KEY=VALUE`, which commits `llm-dlc/loops/brief-kinds.json`. The command is refused from inside a run: a run's agent says in its report what should change. Reading the kinds (`brief_queue.py defaults`) is anyone's. A kind's count of agents (`agents=N`, how many briefs of the kind may be at work at once) is changed by the same command and by the same people; raising it above 1 switches on something that has run on stand-ins alone, so it is a person's decision. [Brief queue](llm-dlc/tools/brief_queue.py)

A Proof Workflow plan is frozen by the generate stage, and any later phase of the same comparison (its setup, its domain run) may revise it with `project_plan.py revise`: rename, merge or add a task, change an environment, deepen or replace an observation, change a prediction, a control, the question or how a claim is checked (its strict attempt, its tasks, its deployment; anything the tool does not know to serve the plan alone counts as this). `project_plan.py` owns the revision records and the rule that the frozen plan stays; `jobs/setup.py` owns how a setup accounts for the tasks a plan names (`plan_coverage`), and the proof stage's gate and the setup's landing read that one rule. No phase is asked to look for revisions, and none may change what the plan is about (its pull request, revisions, routing decision or assessment): that is a new submission or a reassessment, and a person's or the queue's. [Plans and their revisions](llm-dlc/project-proof.md#worker-handoff)

The default workspace's working copy is shared: the watcher's landings, the queue's commands, the result collector and any session started there write in it at once. Whoever commits there commits what it made, and is not refused or kept waiting because another has work in progress; a landing merges with other sessions' uncommitted files in place and returns them uncommitted. The exceptions that remain (a file the incoming line also changed, a hand edit of `llm-dlc/README.md` under a landing's merge) are in the [operating notes](llm-dlc/operating-notes.md). `sync.py` owns that rule: `commit --only PATH ...` makes its commit on the line beside the working copy, leaves everything else uncommitted where it is (a merge the watcher has made and not yet committed stays the working copy's own), and says of each path whether the commit holds it. The queue's `add`, `set`, `move` and `remove` commit through it, a landing names its own merge by change id when it returns what another session wrote meanwhile, and `pipeline.py commit-paths` names the findings page only when the session that wrote in it asks. [A commit from a shared working copy](llm-dlc/operating-notes.md#a-commit-from-a-working-copy-that-several-sessions-share)

Any session may classify a review's candidate (`review_candidates.py classify`, which records who did and why and commits the record and the page) and prepare a report and its reproduction for the register. Filing a report upstream, or deciding not to, is the user's: nothing about a candidate goes outside the repository from an agent. The records of a batch that is held (`llm-dlc/loops/dead-letter-holds.json`) are read and listed, and not rewritten: `review_candidates.py rerender` leaves their pages as published for as long as the hold stands, refuses to rewrite any page while the hold's record cannot be read, and `--except` names further comparisons to leave.

A narrowed member's view withholds the parent brief at the copy path recorded on the queue. A replacement entry can have a different name from that file.

A round is declared by its parent's own run (`brief_queue.py delegate FILE`, refused for a run that is not the parent's), and nothing of it is released until that run's phase has landed with the declaration and the watcher has given the word `await-round` (`single_run.py answer NAME await-round`, or `single_run.py handoff NAME await-round --reason TEXT` for a run with no conductor). A run that ends with a round staged and the word `stop` is refused until the round is withdrawn. Withdrawing a staged round (`delegate --withdraw`), abandoning a round that is out (`rounds abandon`), asking for a family's next turn (`families next KEY`) and changing a family's settings (`families set`) are the watcher's and a person's, and are refused inside a run. An entry's family is named when it is queued or before it has begun (`add BRIEF family=KEY`, `set NAME family=KEY`); a delegated case cannot be given another. A delegated member authorizes spend only within the queue's limits: a round raises no cap, and a budget stop starts nothing. An evaluator seals its own notes (`worker_view.py seal`), and the queue alone publishes them, in the commit that seals the round they were sealed until. Nobody opens a worker's log to settle an exposure by hand: the receipt's finding stands, and a pair it marks is reported as assisted or unpaired.

No session picks the number of a finding. Any agent writes an entry under a provisional id (`finding_numbers.py new SLUG`); numbers are given in the default workspace alone, by a landing or by `finding_numbers.py number`, which is refused elsewhere. Signing a client in again is a person's: a loop whose client's login has run out stops with status 4 and tells them directly, and no agent restarts the run, looks for a token or changes client to get past it.

The queue's dispatcher lands a Proof Workflow phase that ended by itself and sets a blocked entry aside without asking anyone. The watcher judges what the dispatcher hands it: a run that did not end by itself, a landing that was refused. Any session may read the queue and its dead-letter list (`brief_queue.py list`, `status`, `blocked`, `reconcile --dry-run`, `reopen --dry-run`, `unblocked`). The watcher or a person changes it: `move`, `hold NAME`, `release NAME`, `reassess NAME KEY` (using a reassessment on a given entry is the submitter's choice). Three things are a person's alone, at their terminal: reopening a withdrawn generation (`reopen NAME --generation G`), ending the hold of a submitted batch (`release --batch ID`), and, as before, raising or lifting the spend and start limits.

The watcher can restore a restricted historical log to a digest using `artifacts.py analyze --verify-snapshot`. Before a withdrawal, the trace tools require that restore to match the digest in the commit. The manifest records the restricted occurrence, and the local copy stays. [Archive custody and private analysis](llm-dlc/specification.md#original-outputs)

A checkpoint refused for a value its outgoing blobs hold and the remote does not, such as a made-up credential in a test, is listed with `sync.py review --checkpoint REV`. Accepting such a value as a false positive is a person's decision, at their terminal, with `sync.py review accept ID... --checkpoint REV`. It covers that exact value only, and it counts once it is committed on the line: a checkpoint applies the redaction decisions of the commit it pushes, as a promotion applies the promoted commit's, not those of the checkout it is asked from. A structural refusal, or a kind that is never waived, is fixed rather than accepted: that includes a container the scan cannot open (an encrypted zip, a 7z) and a checkout with a replace ref or a graft in effect. [Checkpoints](llm-dlc/specification.md#checkpoints)

The promotion preview searches workspace manifests and verifies stored log bytes separately when a frozen commit lacks evidence. Its diagnostic names the locations that can supply each part. [Promotion records](llm-dlc/tools/promotion_records.py)

No agent moves `main`, pushes a tag or promotes. `sync.py release --dry-run`, `sync.py release inventory` and `sync.py release facts` (without `--restore`, which is recovery and a person's or the watcher's) read and change nothing, and `sync.py release rehearse` runs a promotion on stand-ins of its own and writes nothing real: any agent may run them.

The rehearsal checkout and its registered producer workspaces share one staging identity. The publication guard reads the linked Git worktree's registration, or the owning jj registry for a workspace without a colocated Git tree, before accepting the rehearsal state and its local destinations. [Rehearsal guard](llm-dlc/tools/trace_uploader.py)

## Which record answers which question

The [proof backlog](llm-dlc/proof-backlog.md) is an offline planning view. [Its reader](llm-dlc/tools/proof_backlog.py) keeps numbered tasks, project assessments, observed histories and benchmark properties in separate populations. [Campaign bindings](llm-dlc/tools/backlog_campaigns.py) and [cross-record checks](llm-dlc/tools/backlog_links.py) connect historical answers, qualifications, findings and holds to the original questions. Only the original evidence producers and their qualifiers decide a proof. The inventory preserves the recorded grades and suggests the next action without changing a queue or publishing a review.

The local commit writer stores its baseline, canonical Git ref, immutable attempts and accepted descriptor chain under
`refs/itl/writer/v1/`. The Git transaction binds an admitted commit to its logical submission even if the caller
loses the response. `sync.py writer reconcile` reads descriptors after its cursor and inserts each event, its
deliveries and the new cursor in one SQLite transaction. The submitting workspace supplies the exact candidate and
the trace archive holds newly bound cuts. [Writer contract](llm-dlc/specification.md#local-commit-writer)

The ledger derives each consumer's contiguous settled position from its delivery receipts. Its observed position
can be further ahead while an earlier job awaits recovery. Reconciliation from a named journal descriptor
verifies its ancestry and fills missing rows while retaining completed receipts and their lease history.
An uninitialized checkout can inspect its status before restoring a private backup. [Delivery ledger](llm-dlc/tools/writer_ledger.py)

A [batch submission](jobs/batch.py) can supply an [in-memory observation](jobs/README.md#observing-one-batch-in-memory) to record the requested and returned jobs and work, actual file actions and map heads.
[Tests](jobs/test_batch_observation.py) separate a partial write, repair, replacement and delayed duplicate.
The observation stays in the caller and changes no persisted job or map.
The CLI records no new submission history.

For each landed top-level receipt, [notify](llm-dlc/tools/writer_attention.py) reads the exact Git blob and projects the fields used by the [job attention policy](jobs/job_attention.py).
Given that projection, its original digest, repository and revision, `receipt_fact` builds the v1 event offline.
The ledger checks prior bytes and commits one event per receipt before the handler reads the next path.
[Compatibility tests](llm-dlc/tools/test_writer_attention.py) cover the committed prefix and the conflict when identical content returns at a different revision.
The [Java control](loops/java-formal-verification/test_writer_receipts.py) checks all 17 facts and the evidence lost under a direct project filter.

[Java writer evidence](loops/java-formal-verification/writer.md) reads a frozen review population with `python3 -ISB loops/java-formal-verification/writer_evidence.py`.
The [reader](loops/java-formal-verification/writer_evidence.py) joins visible receipts to the separate job files and current batch histories, reporting gaps independently of question support.
[Tests](loops/java-formal-verification/test_writer_evidence.py) cover receipt withdrawal, missing records and contradictory histories.

With a writer baseline installed, `sync.py commit` prepares the selected files beside the working copy in
an empty sparse jj workspace. Creation takes the integration lock. The writer forgets the workspace
without snapshotting other edits and discards its own temporary renders and stale merge candidates.
A blocked candidate remains available for recovery. An ordinary private phase retains its candidate
and its watcher admits that phase. After admission, including through `writer submit` and `writer resume`,
the integration checkout rebases matching edits directly. Differing edits leave a pending refresh
on the receipt. `sync.py writer prune-heads [--dry-run]` only targets unpinned, empty, undescribed
single-parent heads outside the canonical ancestry, workspaces and named refs.
[Commit preparation](llm-dlc/tools/writer_commit.py) · [Watcher landing](llm-dlc/tools/writer_workspace.py)

From integration, `sync.py writer land-candidate WORKSPACE|REV` selects one committed producer head.
`--dry-run` previews that selection without trying the merge.
[Merge preparation](llm-dlc/tools/writer_workspace.py) joins both trace inventories, merges findings by heading and the frozen queue journal by append order, and rerenders conflicted derived files.
For the same admitted brief, [durable_brief.py](llm-dlc/tools/durable_brief.py) joins independent delivery events by ID and renders the notes and changelog in causal order.
The reviewed head stays pinned. Conflicting events, changed definitions or competing updates to the same run or result collection stop the merge.
The watcher uses `--prepare-on-conflict` for ad hoc landings and owns routine resolutions in a separate workspace pinned to both commits.
It consults the producer or user when the changes require a choice of behavior.
The watcher tests and commits the merge there and submits that committed head from integration.
The writer retries a moving line up to three times with the same incoming revision, preserving earlier resolutions and linking each attempt to its predecessor.
`writer resume` always reuses the original inputs.
Contradictory trace identities stop admission. Reviewed work, proof phases and advance setup keep their scoped landing.
[Watcher procedure](llm-dlc/operating-notes.md#a-landing-that-conflicts) · [Writer contract](llm-dlc/specification.md#local-commit-writer)

A producer reports `prepared` and pending integrity checks until admission. The canonical receipt records
the checked range and binding count, or that the candidate was already reachable. The watcher can run
`sync.py writer serve maintenance` independently to drain local projections, notifications and private
transfers. Workers renew leases during long deliveries and release interrupted leases by token. After 20 consecutive non-transient failures the
worker records a blocked delivery. Operators can retry one delivery and rescue a stranded lease once
workers are idle. [Delivery worker](llm-dlc/tools/writer_effects.py)

A synchronous controller launch leases only its own event. A completed leg settles the wake in
the same ledger transaction. In watcher-only mode this also records the poll outcome. The armed
poller retains dispatch authority. Maintenance consumes `review-intake` and `review`. Missing case
registration parks intake until the matching projection arrives. Manual publication covers matching
receipts. The release operator owns `writer work site` or `writer serve site` separately.
[Backlog reconciliation](llm-dlc/tools/writer_backlog.py) powers
`sync.py writer reconcile-backlog [--dry-run]` from integration. It rechecks the terminal or successor
receipt, generation and tip under lock. It neither launches controllers nor delivers notifications.
Leases, ambiguous launches and outstanding reviews remain visible.

Both watcher paths use [one verification keeper](llm-dlc/tools/queue_keeping.py). A proposal identifies the selected jobs, owners, inputs and attempt. The keeper reopens the pipeline under the default workspace lock. [Keeper recovery](llm-dlc/tools/keeper_receipts.py) journals pending effects, notices and per-run results locally. The pipeline freezes the files of its own operation. The writer checks their exact modes and blob identities in the immutable snapshot. Only matching admission evidence permits release. A lost runner reply needs positive runner or job evidence. The setup wait marker names its member generation, leg and batch. A settled batch hands the decision to its watcher.

[Maintenance](llm-dlc/tools/writer_service.py) owns one service lock and a bounded observer. [Verification delegation](llm-dlc/tools/writer_maintenance.py) binds an operator selection to the local writer installation and control generation. `sync.py writer verification status` shows that selection, service health and recent comparisons. Only the operator can select `shadow`, delegate named actions with `execute`, or return to `watcher`. The default grants no service verification actions. Ordinary polling remains independent. The watcher keeps intake, family turns, dispatch, continuation, landing, publication and communication. A code change pauses new work until a clean restart or one explicitly enabled, preflighted handover.

[Upcoming work](llm-dlc/tools/writer_upcoming.py) publishes one replaceable private SQLite snapshot outside the checkout. [Row selection](llm-dlc/tools/upcoming_work.py) projects the queue, job lifecycle, active waits and writer receipts using the existing policy readers. `sync.py writer upcoming` checks the identity and age of that generation from any colocated workspace. It can neither reserve work nor advance a cursor. Queue and run records, the pipeline, the admission journal and the delivery ledger remain authoritative.

For a consumed preparation the forecast can settle a single unapplied
`pins.json` alert. The [queue reader](llm-dlc/tools/queue_events.py) reads only
the receipt, lock, retained pins and applied snapshot at the exact setup landing.
All four must agree on the pin used. The job keeps its producer, generation
and conflict record. Missing or inconsistent evidence leaves the alert open.

A stale forecast directs the watcher to `sync.py writer verification status`.
Its health report gives the last forecast attempt, changed sources, the age of the snapshot
and the reason for a maintenance pause. Private transfers awaiting work, retry or lease
completion are counted even during a pause when the ledger can be read. An unavailable
count stays unknown. A failed refresh preserves the previous observation time.

[Review input classification](llm-dlc/tools/writer_review_inputs.py) binds a comparison to its registered project folder on the admitted tree. A public caller or first registration can notify its parent. It cannot open another review. For a named caller under an assessment, the collector event retains the caller directory and submitting project entry. [Review intake](llm-dlc/tools/writer_reviews.py) checks that relationship before registration and again before crediting coverage. Historical supporting triggers have a separate operator preview, `sync.py writer reconcile-backlog --non-cases --dry-run`. A matching plan digest permits the operator to mark those triggers inapplicable. The ledger keeps that disposition separate from coverage by a published review. Script scheduling compares literal paths and executable modes on both sides of the landing.

[Retention](llm-dlc/tools/writer_gc.py) owns `sync.py writer gc [--dry-run] [--keep-days N]`.
The integration operator previews a reconciled writer, then pauses it before applying. The writer
measures age from its first recorded observation of eligibility. It verifies a private backup and
checks the same barrier, references, aliases and owners under lock before deleting redundant pins
in one Git transaction. Recovery uses the recorded inventory digest and retained attempt evidence.
[Migration](llm-dlc/tools/writer_migration.py) retires an orphan SQLite shared-memory file only
under an exclusive file lease and without a database, rollback journal or WAL.

The capture store seals normalized, redacted records under the archive root. A cut names their order, source
offsets, stream generation, policy and the uncompressed SHA-256. The private-transfer consumer assembles the
legacy gzip, uses the existing archive uploader and reports remote verification for the bound occurrence.
The public publisher still requires authorization of a frozen promotion range. [Capture and custody](llm-dlc/tools/capture_store.py)

Stop hooks record a request and wake a detached capture worker. The producer still seals its own exact cut
before submitting. Per-stream SQLite batches pack immutable redacted bytes, cache entries and observations.
A mutable stream's full previous byte prefix is hashed again on every capture. The parser
checkpoint and verified segment chain allow append-only normalization under matching policy,
decisions and marker identity. Parser dependencies that reach back into earlier records trigger
a full parse. Timing separates reading, source hashing, prefix verification, normalization and
redaction. Each new descriptor points at its observation chain. Readers reconstruct and verify the original v1 identity
and can still read loose segments. [Capture index](llm-dlc/tools/capture_index.py)

[Projection history](llm-dlc/tools/projection_history.py) checks the single parent, exact changed files
and generated table boundaries before the writer labels a metrics commit. Its optional local filter
checks the Git bytes again. These labels have no role in admission, evidence or promotion.

[Compare schedules](llm-dlc/metrics-schedules.md) with the [read-only report](llm-dlc/tools/writer_metrics_report.py).
It joins the private admission journal to confirmed publications, keeps observed counts separate
from simulated deadlines and samples timing without acting on the writer.

The metrics worker compares the last published input with the current admitted tree. It renders changed
sessions together after private-transfer seals their cuts, rebuilds the aggregate pages and acknowledges
covered deliveries. Shared renderer inputs require a complete render. Finding numbering, script inventory
and test-cost estimation materialize their pinned inputs without a full checkout.

An initialized line records the remote command before its effect. A checkpoint keeps the selected and expected
SHAs. A promotion freezes its original range, gives each public transfer an independent delivery, and uses the
existing atomic main/tag and inventory gate to finish. A verified served digest and byte count identify the
public rendition. A withdrawal fences subsequent transfers and requires deletion and CDN purge readback.
On an initialized line the [inventory reader](llm-dlc/tools/promotion_records.py) binds every publishable
session and digest to an ordinary private trace receipt, including sessions known only from manifests.
The [request handler](llm-dlc/tools/writer_publication.py) checks a size-stratified sample directly against
the private store before issuing any deliveries. Final inventory verification covers replacement digests too.
An unexplained missing original blocks publication. A failed job with an empty output list and a capture
recording that nothing was produced is reported separately. If only its source commit is in range,
the inventory requires the same attempt's verified ordinary job result to explain the absence.
The synchronous [publisher](llm-dlc/tools/release_delivery.py) reuses a preparation context for the request.
It reads private spool files in place and searches workspaces only for recovery. The [served reader](llm-dlc/tools/served_logs.py)
checks the complete gzip stream. The ledger records the verified size and digest before projecting publication facts.
The finalizer checks the exact identities against those receipts, verifies facts for the entire selected
range in private storage, including publications reused from earlier requests, and confirms the exact tag
object before answering the command. Recovery after Git accepts the update verifies that tag and main's
ancestry without reauthorizing transfers. [Rehearsal](llm-dlc/tools/rehearsal.py) initializes
an isolated authority when the source uses one. Its independent observer compares the ledger and every served object.
For a queued rehearsal the operator selects one committed job with `jobs/pipeline.py run --release-rehearsal JOB`.
The [adapter](jobs/workloads/release_rehearsal.py) validates the range and starts the installed tool under
the job's resource limits. The host process receives no job export, caller-supplied script or job environment.
The ordinary collector receives the summary.
An operator can inspect a command, its individual deliveries or the trace at one revision. [Remote effects](llm-dlc/tools/writer_publication.py)

The keeper retains the staged result until the writer line holds the same receipt bytes. A restart
can finish the release after admission. Before starting a runner the watcher checks the jobs still
listed as runnable against the spool to catch results that arrived during the view. The pipeline reads claims before the spool so a claim released during the listing can yield its finished result. It caches result IDs by immutable head and resolves
write-once job paths together. Paths changed more than once use their own Git history, including merge
resolutions. A result held by another head awaits
collection. The review worker retains the registration, plan, original receipts and renderer version. It verifies
every generated file. Maintenance groups ready cases by the brief path in the pinned plan. One scoped
transaction publishes the group and its per-case receipt aliases. Each command can recover independently
from a lost acknowledgement, including for a review with no changes. Independent consumers render the candidate register,
test costs, script inventory and metrics from committed inputs. [Change notes](llm-dlc/history.md) live in the original producer's commits.
[The builder and reader](llm-dlc/tools/change_log.py) bind a public identity, previous revision and evidence hashes.
The producer prepares selected reviews before freezing the candidate. When it adds a note,
it checks the evidence in the frozen tree before pinning the commit, including partial selections.
The independent review writer binds its
new note in the same attestation as the prepared files. Admission checks each introduction and both parents.
A scoped phase can add evidence for its own pinned case only. The collector describes job execution in the batch subject.
[Review subjects](llm-dlc/tools/review_history.py) use the existing assessment grades and identify
record updates that leave the evidence and conclusions unchanged.
A reassessment can name the original comparison's supplemental runtime by its registered key.
[Preparation](llm-dlc/tools/review_preparation.py) pins the original descriptor, projection and resolver
receipt. Older deliveries can recover these from their recorded Git revision only when the frozen
assessment already binds the same runtime and readiness bytes. The publisher rechecks the resolver,
pair, case, output digests and offline result before accepting the review. A matching review retains
its original bytes.
[Review publication](llm-dlc/tools/writer_reviews.py) · [Generated files](llm-dlc/tools/writer_projections.py)

A private producer can request a collected result with `submit --use-result JOB`.
[Result inputs](jobs/result_inputs.py) pins the admitted revision and collector digest, then reconstructs
and verifies the output tree inside the downstream export. A separate receipt distinguishes applied,
retained, empty and reconstructed outputs. [Staged reviews](llm-dlc/tools/writer_staging.py) bind
`project-publish --stage` to the prepared case and the canonical collector. An application that reuses a
staged Lean model must share the producer and descend from that preparation. Both job export and
publication requalify the original kernel receipt. Maintenance publishes the landed review independently.

The revision-bound `check --trace-inputs --json` checks inputs independently of summary and metrics
projections. Its cached verdicts are scoped to that check. A private check verifies the producer's
pinned segments and scans their bytes. After a rebase it can use a pinned predecessor
of the same jj change only when the manifest and its parent entry both match exactly.
This affects private input discovery only. A missing projection
for that preparation is pending. The inventory test allows the private line's own script changes.
A fresh queued run checks for unresolved keeper submissions and runner starts
before registration. A previous collection note triggers a readback of the
actual files still owed. The check never acknowledges or deletes anything.
The shared keeper labels work by submitting owner and rechecks the admitted and current
receipt bytes before retiring an acknowledged marker under the collection lock.
Only watcher collection retires successful early-setup mail against the accepted
attempt roster and matching preparation permit.
The keeper suppresses duplicate notifications independently of the run's
standing collection error. The [pipeline](jobs/pipeline.py) exposes
`wait --collected ID [ID ...]` for admitted receipts. A runner result alone
cannot complete that wait. Status and collection use the same [batching
window](jobs/batch.py).
The runner publishes input refusals through the next scan. The [admission reader](jobs/admission_history.py)
can report the last matching input refusal after exit, without controlling admission.
The [project inventory](jobs/project_inputs.py) checks pinned data with the runner's own code.
New registered schedule jobs declare their reader at job format level 11.
An optional ITL refusal records identity and reason independently of attempts and receipts.

Both automatic [collection paths](llm-dlc/tools/queue_keeping.py) share one 30-minute window from
the oldest successful finish. One scoped collector commit covers the available jobs across batches.
Failures, attention, readiness resolution, job dependencies, drains, interrupted work, a stopped phase’s
last results and a cross-workspace batch wait that needs its outputs bring collection forward. Manual collection remains immediate.
The oldest outstanding metrics request becomes due after 30 minutes. One successful render
covers the unclaimed requests included in its pinned input. New arrivals leave that deadline in place. [Job inputs](jobs/README.md#collected-inputs-in-a-private-workspace)

The queue owns the approved brief, prerequisites and operator hold. The run controller owns the selected
parent, per-leg reservation and launcher receipt. A worker with a lost spawn acknowledgement waits for evidence
of that same leg. A clean end creates one durable wake for the ordinary dispatcher. Cross-turn polling defaults
to watcher-only and changes mode by a person's explicit command. [Run admission](llm-dlc/tools/writer_runs.py) · [Watcher wakeups](llm-dlc/tools/writer_polls.py)

For a queue brief with review enabled, the domain agent and fixer commit privately in one workspace.
The writer records its owning brief, domain run and generation on each prepared candidate. Only the
watcher's `domain-land` step admits that work, including when a later submission contains it as an ancestor.
[Final review](llm-dlc/tools/final_review.py) compares the fixer's committed result with the head
it received. A change beyond the brief's review notes and generated trace files earns one final cycle in
the original domain conversation. A separate `final` run keeps the initial domain and review receipts
intact and uses the same private workspace, session, client, model and effort as implementation.
It may commit corrections or leave the work unchanged. No further review follows.
[Review notes](llm-dlc/durable-briefs.md#review-notes) go through `brief_records.py review-notes` for a durable brief.
The queue replays the selected reviewer's annotation events and compares the entire resulting document
before skipping the final cycle. Ordinary Markdown uses the same section boundaries for comparison and mirroring.
The writer binds the final attempt to both completed runs and the final controller's exact workspace head.
If the session is unavailable or the turn fails, the queue reports a warning and lands the committed work
once. A partial edit stays in a separate jj snapshot with a diagnostic diff. Uncertain process ownership,
a changed head or unaccounted edits require reconciliation before admission.
The queue store keeps this substep under `reviewNote.finalPass` in the v1 file, so private workspaces
running the previous code still recognize the owner. Queue readers expand the final run, status
and completed step before dispatch, history replay and viewer export.

Before a detached domain launch, the queue saves the owning run. Submission and resume check
the incoming changes and their jj evolution, including squashes. A workspace selected for
`land-candidate` must still have the same head at admission and resume. The review ticket binds the domain's completion receipt, admitted starting revision and exact unlanded
head. Independent maintenance commits can advance the integration line while the reviewer works.
A bare `next --finished` selects one stopped phase under the handover lock. Its receipt identifies
the member generation and selected controller leg, including across a restart into landed queue code.
Post-landing checkpoint, cleanup and outstanding journal updates resume independently. Dead
controllers require matching launch intent and PID records, process exit and a free loop lock.
Private continuations keep their admitted base and pin their workspace head, including setup phases with
unlanded progress. The ledger replaces an unreserved launch with changed inputs and cancels the old command
in one transaction. A reservation taken during preparation prevents the replacement. Completion releases only
the selected leg's capacity. The watcher's `wait` and `jobs` commands can recover a missed release when
that leg has a matching completion receipt and its controller is gone. An ambiguous spawn retains capacity
until reconciled. A detached controller
identifies its reservation so a delayed process cannot claim a later attempt. The watcher's
`single_run.py stop RUN` can reconcile a dead controller or cancel an unacknowledged reservation.
The queue retries a known transient failure once before a launch reservation. An unconfirmed reservation
needs reconciliation. A failed start leaves the brief at `review-start` until the watcher retries or
records a reason with `brief_queue.py waive-review RUN --reason TEXT`. A started review remains advisory.
The controller keeps the handover measurement with the review’s launch settings.
After an interrupted queue save, the watcher uses the selected writer acknowledgement or the local controller’s spawn record to restore the session, settings and start event without measuring again.
An unconfirmed launch stays pending.
[Review procedure](.claude/skills/orchestrate-run/review.md)

When a producer prepares a two-parent merge, the writer joins shared session manifests before extending
them with the current capture. It preserves both parents' log inventories and checks the full incoming
change against the first parent. The watcher still owns canonical admission.

The migration command prepares the historical inventory outside the writer lock. It acquires the former
landing, collector, sync and remote-transition locks, rechecks the sole integration parent, and installs the
baseline and a paused control ref atomically. The import records existing queue authorization and notifications
without dispatch. An operator can activate a compatible writer against this exact boundary. The backup includes
accepted and pending cuts, commands and verified prepared inputs. A restored instance begins paused. A narrow
pre-admission `sync.py writer rollback --backup DIR` retires a paused, unadvanced installation back to the previous
writer in one exclusive window after verifying its backup, reconciling unstarted launch intents and removing the four
baseline refs atomically while preserving `itl-writer-v1/` on disk. Rollback refuses once any commit attempt or
in-flight effect exists. On reinstallation the migration checks the retired ledger and preserves it in a private
`retired-*/` directory. It imports the current approvals and observations into a fresh database before creating
the four refs. The new journal starts at the new baseline even if the repository name and brief IDs are reused.
[Cutover](llm-dlc/tools/writer_migration.py) · [Backup and restore](llm-dlc/tools/writer_recovery.py)

The site worker builds its release view from the annotated tag and advances its visible local selection only
along forward ancestry. A reader can export the same evidence directly from a fresh Git clone with
`sync.py writer site --rev SHA`. [Site generation](llm-dlc/tools/writer_projections.py)

The [viewer snapshot importer](llm-dlc/tools/viewer_snapshot/README.md) reads a pinned public tree,
the watcher's queue and complete landing lines into a private migration directory. It takes the reconciled
writer cursor before sampling mutable inputs, records newer observations separately and checks withdrawal
fences again at handoff. The historical inventory binds each exported key to its evidence. Missing scopes
remain explicit. The importer can compare and upgrade a frozen earlier representation alongside the direct
build. It owns no delivery, sequence, publication or switch of the active generation. Only the two files in
the verified seed directory go to the continuous exporter.

The [viewer coverage checks](llm-dlc/tools/viewer_export/coverage_policy.py) bind metrics to a
session, log and redaction policy. The snapshot and incremental reader share editorial requirements
and pinned queue replay. The three historical review launches without runs have a digest-bound
decoder in the read-only replay. A failed launch remains failed. The exporter keeps unresolved
exceptions and unacknowledged coverage in private state. A scoped, expiring decision can authorize
an isolated dev rehearsal. Public activation still requires complete evidence.

The [continuous viewer exporter](llm-dlc/viewer-export.md) follows the commit writer through short,
read-only ledger snapshots. It adds no delivery to admission. Its records worker verifies the authority
and confirmed develop checkpoint, then reads pinned Git objects and selected watcher labels.
[The shared publication rules](llm-dlc/tools/trace_publication.py) resolve public and resealed trace
receipts. Either representation's withdrawal fence takes precedence. The private exporter database
commits landing offsets, usage attribution, affected rows, source pin and immutable batch bytes together.
A seed without an anchor or accepted coverage stays private. Conflicting receipts suspend the records
lane and prevent reclamation. The collector owns transport and destination acknowledgements.

The live worker has its own thread, SQLite connection, sequence and lock. The controller passes the
writer launch identity to the loop mirror, which uses a nonblocking datagram and a bounded file fallback.
The publisher retains the file cursor with the corresponding events. Text is disabled by default.
The two workers share one environment-bound outbox epoch and no writer or queue lock.
[Reader interface and commands](llm-dlc/tools/viewer_export/)

For a conditional two-frame proof, the case owns the entry assumptions, public controls and exact compiled sites. The shared frame executor owns the private store, clearing reference-array exchange and strong installing CAS. When the interval starts at the exchange, the publisher also binds its narrowed return to the actual defining loader, original interface and admitted pool classes. It checks the empty and occupied cases against every labelled successor. The project publisher requalifies the collected labelled prefixes against the model and binds the class, JDK accessors and unchanged controls before attaching `conditionalFrameTransfer` to the review. The qualified question names the implementation side. The public-entry operation, its evidence and the unknown Java schedule denominator travel with that narrower verdict. [Frame semantics](examples/tools/targets/frame_transfer.py) · [Publication and evidence checks](llm-dlc/tools/project_frame_transfer.py)

When admission withholds every finite question and allows an independent schedule,
the [worker](llm-dlc/tools/project_worker.py) validates the original comparison and records
`finiteWithheld` with the comparison and runtime digests. Each blocked side stays open.
The [reviewer](llm-dlc/tools/project_review.py) recomputes eligibility and validates both
pins and the deployment before considering schedule evidence. No finite observation is inferred.

For a question about every schedule of a few calls, the case owns the scenario (the initial state, one call an actor, the terminal observation), the observations its property allows, per-side run limits, optional single-property search objective (`exhaustive` or `first-outside-witness`) and each revision's prediction, registered in its plan before any run. With `route.scheduleCover.execution` set to `"project-worker/v1"`, manifest generation, Git-commit admission (`jobs/project_inputs.py`), the ordinary project worker (`llm-dlc/tools/project_worker.py`) and review staging bind the question file, scenario Java sources, explorer, controller, launcher and independent checker without a per-PR Python script, enforcing single-producer `(claim, side)` assignment before launch and again after finite observations before any search starts, and binding the step timeout separately from the estimated duration. The shared explorer steps the original classes on the pinned JVM and ordered deployment (deriving `original` and `dependency` roles from setup artifacts and rejecting scenario helpers that shadow classpath classes), and retains the receipt, classpath, compressed records and stage record (`before-receipt`, `controller-refusal`, `limit-reached`, `early-stop-witness`, `checker-rejection`, `completed-search`) per side while keeping finite JVM readback reuse independent. The independent checker rebuilds the run tree using exact `(parent_node, actor)` prefix sharing and per-run node-ID vectors. It checks interception, footprints, determinism and race closure. A replay must repeat the choices, enabled actors, instructions including preludes and local tails, terminal kind, observation, actor endings and waiting actors. A controller refusal must match the last explored run. An incomplete search can support only a repeated refutation. The project publisher reopens the collector outputs, checks the worker stage against its registered side, JVM, search limits and file digests, rederives the verdict, witness and secondary checks from the records, and writes `schedule cover`, `schedule counterexample` or an open row. The review counts a cover separately from a strict native proof. `python3 examples/tools/targets/schedule_explorer.py explore|check|witness` is the standalone command. [Explorer](examples/tools/targets/schedule_explorer.py) · [Independent check](lib/python/schedule_cover.py) · [Worker and publication](llm-dlc/tools/project_schedule_cover.py) · [Project inputs](jobs/project_inputs.py) · [Method and limits](lib/README.md#every-schedule-on-the-jvm)

For a no-argument public exchange method, the entry checker resolves one static final handle and two final fields on the exact receiver. With a verified, initialized class and stable field values it reconstructs the operand stack at each original instruction. A case can prepend these independent actor steps to a qualified suffix graph while retaining its labelled endpoints and path counts. The case supplies the loader, live field bindings, actor domain and evidence that the fields remain stable. [Entry semantics](examples/tools/targets/exchange_entry.py)

A case with two repaired releases can carry each actual frame through typed callback entry while the peer continues. The publisher checks the four defining classes, the unchanged controls, the state and labelled successors at every instruction, and the number of paths reaching each endpoint order. The subject index gives the occupied and empty questions their own counts and links to the collected graph. [Callback publication](llm-dlc/tools/project_callback_entry.py) · [Subject index](llm-dlc/tools/project_assessment.py)

For a release starting at public method entry, the case observes the initialized receiver’s final fields and array handle on its pinned JVM. The project publisher replays the earlier callback interval from the original classes, reconstructs both private operand stacks and checks every enabled peer step. The subject index retains each claim’s starting cells, independent control, endpoint counts and original thread-construction stop. [Public release publication](llm-dlc/tools/project_exchange_entry.py)

For a guarded callback, the shared bytecode checker binds the null path, the direct interface declaration and the concrete compiler bridge through entry to the typed instance method. The case establishes the actual loader, class bytes, runtime identities and the saved local. A concurrency proof must also bind that local to its installation and cover interference at dispatch. [Guarded callback binding](examples/tools/targets/callback_entry.py) · [Library contract](lib/README.md#bounded-schedule-coverage)

A blocked reassessment keeps its first publication stop inside the assessment directory. A later delivery can qualify that position while the rest of its input list proceeds. The review publisher uses the same collector lock for successful publication and for recording a blocker. [Assessment lookup and resumption](llm-dlc/project-proof.md#classify-and-reassess-a-pinned-change)

When an explicitly selected historical comparison lives on another checkout, intake restores missing caller, plan and batch inputs from the named commit. Reassessment qualifies each original claim against its own pinned subject. A changed subject or evidence method reopens its question. [Evidence reuse](llm-dlc/tools/project_assessment.py)

On a mixed change, each executable question and its control need an eligible subject. A source disposition or unresolved file can withhold a dependent question while the other subjects proceed. When a legacy plan cannot identify which changed artifact its earlier result covered, the reassessment preserves those receipts as historical evidence and leaves the current verdict open. [Subject routing](llm-dlc/tools/project_routing.py) · [Claim admission](llm-dlc/tools/project_environment.py)

The submission rollup joins each published claim to the subject ID in its frozen plan. It lists changed paths, verdicts on each side and receipts for that artifact. Linked callers keep their own registration. An inspection can use an explicit subject or the single subject shared by all its original questions. [Per-subject evidence](llm-dlc/project-proof.md#classify-and-reassess-a-pinned-change)

Supplemental class-file questions bind the original provider and readiness receipt to a registered child of a wider obligation. The review publisher checks the registration against the collected job and counts these inspections separately. The monitor explorer owns the method and receiver eligibility check used by the Kafka assessment. [Inspection and admission evidence](verification/experiments/pr-intake-routing/results.json)

A reopened assessment can register a new public caller under `callers/NAME/`. Its finite questions name their original obligations, routed subject, domain, falsifier and independent control. The job runs the case-owned caller on the original ordered classpaths and observation JDK. [Caller registration](verification/experiments/pr-intake-routing/register.py)

A strict target can retry the same predicate under a recorded initializer state. The first capture supplies the state digest. The target repeats the capture on the original JVM and checks the admitted inputs with its original oracle. Publication binds both attempts to the initializer class, caller bytes, ordered dependency and JDK. The review keeps this conditional result alongside the original cold-start result. [Startup target qualification](llm-dlc/tools/project_startup_qualification.py)

The native checker can follow a cold application initializer through a non-initializing bootstrap class lookup on a qualified Temurin image. It checks the concrete binary name against the complete module index and throws a class-only `ClassNotFoundException` on a miss. The checker records the name, image identity and launch assumptions. The proof cache binds the qualified image to reachable three-argument lookups. [Bootstrap lookup](lib/src/bmc/runtime.rs) · [Runtime image](lib/src/jimage.rs)

A cold-target reassessment compares each new frozen target key, original artifact, caller, control and bound with its earlier receipt. The publisher checks the newly executed operation against its independently observed JVM and the checker’s statement. A paired conclusion requires both strict side receipts under the registered relation. The original assessment keeps its earlier verdict. [Cold-target qualification](llm-dlc/tools/project_cold_qualification.py)

For a registered finite protocol, TLC owns the model verdict. The project publisher checks the collector’s original model, configuration, tool, completion record and state dump. The collector identifies the execution by its result in `model-runs/JOB/` or the assembly worker’s `runs/JOB/protocol/`. A receipt naming both results is ambiguous. With neither result the attempt stays open. The publisher can bind specific reachable-state values to ordinary JVM observations on the pinned revisions. The submission rollup records the model verdict with zero implementation sides. [Protocol qualification](llm-dlc/tools/project_protocol.py)

The [test runner](lib/tools/test_costs.py) records ordinary attempts in a [private run journal](lib/tools/run_evidence.py). [Cargo discovery](lib/tools/rust_test_run.py) binds each retry to its executable, and the [unittest recorder](lib/tools/unittest_evidence.py) binds each result to its case. The [job evidence reader](jobs/evidence.py) counts the qualifying attempt. A recovered checker or evidence failure needs an investigation against the original input before the [default gate](lib/tools/default_run.py) can certify it.

The two application-core test executables request a variant through the [shared fixture helper](lib/tests/application_build/mod.rs). The [fixture compiler](lib/tests/fixtures/application-core/compile.py) owns its class cache and publishes a complete directory under its content digest. Each test thread owns its writable proof outputs. The job runner’s [step progress policy](jobs/pipeline.py) receives monotonic elapsed time, CPU use and log size from the real subprocess loop. The same decision can be replayed with scripted observations.

The test-cost writer projects the source tree, the frozen historical measurements and exact tier decisions, and the immutable test attempts under `verification/test-costs/`. A Proof Workflow workspace named `proof-line-…` writes its working projection under `verification/.state/`. The landing writer refreshes the public `lib/tests/costs.json` after integrating source edits. After every landing it also compares the scripts Git tracks under `verification/` with those the script inventory lists (`verification/scripts.json`). When a script was added or removed, it renders the inventory and its page from the landed tree, in a follow-up commit of its own, so a run's new script has its row without anyone running the inventory by hand. Rows of scripts already listed wait for the next render. [Script inventory](jobs/script_inventory.py) Both the Rust and Python tier readers accept the workspace projection. [Test costs](lib/README.md#tests)

| Question | First record to read |
|---|---|
| What did the agent agree to investigate? | The admitted brief, its setup record and run decisions. The queue log records scheduling history: a file a line since 2026-12-07, after the frozen file of the lines before. [Queue log](llm-dlc/loops/queue-journal/README.md) · [its lines before 2026-12-07](llm-dlc/loops/queue.jsonl) · [Decision records](llm-dlc/decisions/) |
| What exactly was checked? | The source claim, prepared binding, execution ID and qualified receipt. For a supported example, the page leads back to its underlying evidence. [Reading an example](examples/README.md#how-to-read-an-example) · [Proof output](lib/README.md#proof-output) |
| Why does a committed job not start, and will waiting help? | The lifecycle `view`: `held` names the job format level the job needs, the words that make it so and the level the runner's code reads (`runner.reads`, `runner.code`); `blocked`, `unschedulable` and `invalid` carry their reasons, a runner elsewhere that refused the job is quoted, and `wait --batch` exits 5 with each reason when nothing left in a batch can move. A job on a readiness is of the level its operation's words need as well as its own (`operation` in `jobs/schema/job-format.json`), since the runner makes the view and the door its steps run behind. `STATE/runner.json` is the runner's own record of its code and `runner-handovers.jsonl` each handover to landed code. [Format levels and the runner's code](jobs/README.md#the-job-format-has-levels-and-the-runner-records-its-code) |
| Is a queued pull request already reported, and what is left for each? | `brief_queue.py reconcile --dry-run`: every Proof Workflow entry by name, pull request and assessment, with the review landed for it (path and commit) or its next step or blocker. An entry settled without a run carries `disposition: reported` and `reported` (the review, the commit it was read at, the four identities). A reported review may still hold open proof obligations: the review says which. [Queue procedure](.claude/skills/orchestrate-run/queue.md) |
| Why is an entry not in the queue, and what would bring it back? | `brief_queue.py list`: the dead-letter list, each entry with its blocker (kind, step and reason), the commit of the line at which it blocked, its batch, its place, whether it is held and by what, and what a person can do for it. The entry's `history` and the queue's log (`dead-letter`, `unblocked`, `release`, `reopen`) keep each move with the commit that unblocked it, and the case's `assembly/GENERATION/` folder has an event for each. `brief_queue.py blocked` says what the next `next` would set aside, and `unblocked BRIEF` what became of the entries a brief aimed to unblock. A person or watcher can archive a sealed member or a provider stop with `brief_queue.py archive --entry NAME OUTCOME REASON`. The queue store records the disposition in `deadLetter.archive` and the journal together. `list --archived` shows the reason and original blocker. Policy and round readers retain the original record. Held batches are in `llm-dlc/loops/dead-letter-holds.json`. [Dead-letter list](llm-dlc/tools/dead_letter.py) |
| Who holds the queue, and why does a command wait? | The note beside each lock in `llm-dlc/loop-summaries/` (`queue.lock.holder`, `queue.next.lock.holder`): who, since when and for what. A command that waits prints it and gives up after a stated time; a second `next` reports it as `busy`. [Queue locks](llm-dlc/tools/queue_lock.py) |
| What do the Proof Workflow's limits count, and what has a wave cost? | `brief_queue.py assembly`: `spend.scope` is what `maxSpendCents` and `maxStarts` are held against now (the wave, batch or period), `chargedCents` and `starts` are the ledger's lifetime totals, `usage.waves` has each finished wave's starts and cost, and `usage.admissionLog` each admission with its wave, batch and time. [Limits](jobs/README.md#concurrent-proof-workflow-jobs) |
| Whom is a piece of work for, which family is at work, and why does another wait? | `python3 llm-dlc/tools/brief_queue.py families` (`--json`): the active family with its turn and why the turn began, and each family with its place, how its entries stand, what it waits for (a person, the budget, a prerequisite) and how often it was passed over. Each row of `status` names its entry's family, and a delegated case its parent, round and slot. The queue's log has a `family` line for every turn that was a choice between ready families, and each `start` line names the family and the turn. [Families](llm-dlc/specification.md#families-and-rounds) |
| What did a brief delegate, what is still out, and what brings the brief back? | `python3 llm-dlc/tools/brief_queue.py rounds [PARENT]`: the phase, the round that is out with its denominator and each position (entry, view, work type, what it waits for, the settings each phase resolved to, its proving session and why it waits in that session's inbox, and `ended ..., not landed for N min` for a phase whose run has ended), since when it waits and when a member of it last moved, and what may be done next. `brief_queue.py watch` blocks until the queue has something to say, and names each phase that has ended and is not landed, once. On the line: `llm-dlc/loops/rounds/PARENT/ROUND/declaration.json`, `members/SLOT.json` and `results/SEAL.json` with its `.md` summary, which is what the brief is started again with. `python3 llm-dlc/tools/rounds.py forecast FILE` reads a plan of several rounds and starts nothing. [Rounds](llm-dlc/specification.md#families-and-rounds) |
| What could a delegated worker see, and what did it see? | The member's record (`requested`: the mode, the view and its digest) and the round's receipt: `effective.checkout` says whether the worker's checkout held only its view, or `whole` under a declared view that did not ask to narrow (with `checkoutWhy`; nothing such a worker read in its checkout is an exposure), `exposures` lists, for a view that narrows, what its own sessions' logs show beyond it (a hidden path or another session named in a command, a read or a fetch; lines of a hidden document; a log that could not be read; a checkout that was not narrowed), and `pairs` says whether a position's arms count as a pair and why not, and which of them were not kept apart (`notNarrowed`). [Views](llm-dlc/specification.md#families-and-rounds) |
| What would a family's first case fork, and what did its earlier forks do? | `python3 llm-dlc/tools/brief_queue.py families forks [KEY]` (`--json`): for each brief that is not finished, its client, model, effort and session (a Codex brief's thread or an Antigravity brief's conversation), what the family says for its members, and whether the first case of a round would fork that session or start fresh and why; it starts nothing. What a case's session was forked from is in its round's receipt (`outcome.effective.fork`) and in the queue's file (`proving[KEY].sessions`). What earlier forks did, snag by snag, is the family's record `llm-dlc/loops/forks/FAMILY.md` (`python3 llm-dlc/tools/fork_record.py show FAMILY`; `check FAMILY` says what differs from the records or waits for the parent's curation). [A forked proving session](llm-dlc/specification.md#families-and-rounds) |
| What did a batch or a brief from before rounds delegate, and what did it cost? | `python3 llm-dlc/tools/brief_queue.py rounds project --batch ID` or `rounds project PARENT`: read-only, from the queue, its runs' records and the landed line. [History, read as a family](llm-dlc/specification.md#families-and-rounds) |
| What did a family, a brief's phases and a round cost? | `python3 llm-dlc/tools/brief_queue.py families costs KEY` and a round's receipt (`costs`): actual, estimated, reserved and unknown spend, each execution counted once by its run, with an observed review's execution left to the family that ran it. [Rounds](llm-dlc/specification.md#families-and-rounds) |
| Why does a job of a delegated case not start? | The lifecycle `view`: a queued job of a parked family says so in `why`, and the view's `families` is the gate as the runner reads it (`verification-families.json` beside the drain mark). [The family gate](jobs/README.md#the-family-gate) |
| Did work run, fail, wait, or never start? | Use the lifecycle `view` for the job and its attempts. Inspect `execution`, `fulfillment` and `conclusion` in the result. The receipt-based `report` omits jobs without receipts. [Job states](jobs/README.md#the-state-of-every-job-and-its-reason) · [Reconciliation](jobs/README.md#reconciling-the-records) |
| Which plan is in force for a comparison, who revised it, and what is a first attempt graded against? | `plan.json` is the plan in force. `python3 llm-dlc/tools/project_plan.py show URL` names its revision and each revision before it: the phase and run that made it, what it changed and why, and whether a change to a prediction, a control, the question or how a claim is checked was made after results for it were collected. `plan-revisions/frozen.json` is the plan as the generate stage froze it; a plan with no `plan-revisions/` is the frozen plan. An attempt made under an earlier plan is graded against that plan in the review (`gradedAgainst`, under Execution), for its finite observations and without checking its binding to the setup again. The published review names the revision in force. [Plans and their revisions](llm-dlc/project-proof.md#worker-handoff) |
| Which task serves a name the plan gives, and why does a setup not count as complete? | The setup record's `plan` rows (`setup.py record`): each task the plan names, with its state (`ready`, `mapped`, `withheld`, `missing`, `insufficient`) and, for the last two, both names and what is lacking. The handoff's `serves` holds the mappings, the gate's answer says which task served a role (`servedBy`), and `setup-stop.json` holds the reason a setup's landing wrote no handoff. [The tasks a plan names](jobs/README.md#setup-as-a-tool) |
| What did a setup task decide by itself? | The setup record's ready rows carry what the task template decided (`template`), repeated under what may and may not be relied on. The task's own `tests-STEP.json` has every decision under `decisions`, and a readiness receipt says how its resolution ended under `resolution`. [The task template](jobs/README.md#setup-as-a-tool) |
| Which jars does a caller run on, and who chose them? | The class path document `jobs/classpath.py write` makes from a receipt: each entry with where it is from (the module's own jar, a sibling module's, a dependency by its coordinates and its place in the bundle) and its digest, and under `exceptions` every jar that is not the receipt's scope, with its reason. A run of the project worker records the same under `classpathFrom`. [A caller's class path](jobs/README.md#setup-as-a-tool) |
| Which settings of a setup are not yet in a build profile? | The setup record's `unprofiled` rows, on its page under *Not yet in a build profile*, and the output of `setup.py record`. [Build profiles](jobs/profiles/README.md) |
| Which model, effort and session was a run started with, and who decided each? | The run's own record (`queue` in `llm-dlc/loop-summaries/single-NAME/watch.json`), the queue's `start` line and the entry's `ranWith`: the entry, the phase, the kind (a Proof Workflow phase's own: `proof-generate`, `proof-setup`, `proof-domain`) and each setting with where it came from (`entry`, `kind NAME`, `queue`, `built-in`, or `dispatcher` for a project phase's session). For a `durable-brief/v1` record, `brief_queue.py brief inspect FILE` and `import-preview FILE` read the pinned settings, per-choice origins, embedded prompts, per-leg runtime bindings, changelog, and results directly from the Markdown file with zero side effects (`brief export --shareable` produces a privacy- and embargo-scrubbed results copy). `brief_queue.py defaults` shows what each kind gives now. [Durable brief records](llm-dlc/durable-briefs.md) · [Kinds' settings](llm-dlc/loops/brief-kinds.json) · [Queue log](llm-dlc/loops/queue.jsonl) |
| Which sessions worked a brief, and which briefs did a session work? | `python3 llm-dlc/tools/brief_queue.py report NAME` (every session that worked the brief, in order) and `report --session ID` or `report --sessions` (every brief and phase a session worked). One line a leg of each run: a restart after an error is a second leg of the same run, with the leg's time span, its cycles and the line that says how it ended, and what the session was forked from. From 2026-12-04 the queue records each start under `sessions` in its own file (the session's client and kind, whether `previous` continues it, its parent and the point it was forked at); everything older, and every leg, is read from the runs' own records (`llm-dlc/loop-summaries/single-NAME/watch.json`), their loop records and the queue's log, and says `reconstructed`. What no record holds is said, not guessed. [Session record](llm-dlc/tools/session_record.py) · [Queue log](llm-dlc/loops/queue.jsonl) |
| What did a turn, a run or a wave of phases cost? | The run's own record of its turns, `python3 llm-dlc/tools/session_costs.py run RUN_DIRECTORY` (`llm-dlc/loop-summaries/single-NAME/turns.jsonl`): every turn once, with **its own cost** (`turnUsd`) and its session's running total beside it (`sessionUsd`), the same two meanings for Claude Code, Codex, and Antigravity (`agy`), and `basis` for how the turn's cost was found. `single_run.py status` gives the sum as `spent`, `brief_queue.py list` gives it for each phase, and `brief_queue.py assembly` gives the Proof Workflow's spend cap against those sums (`spend`) with each phase's charge (`usage.phases`). A `turn done` line of a `loop.log` from before 2026-12-04 carries one figure: `session_costs.py log FILE` says what it means for that client and never adds up a session's totals. [Turn costs](llm-dlc/tools/session_costs.py) · [The spend cap](jobs/README.md#concurrent-proof-workflow-jobs) |
| How long did a job wait between its writing and its start, and for what? | The job's result, `timing.queue` (`jobs/job_times.py`): when it was written, announced by a commit, first seen by a runner and admitted, whether a runner was at work when it was announced, and what the runner said while it waited. `queueWait` counts from the job file's `submitted.at`, which for a batch is the manifest's date. `python3 jobs/pipeline.py view` gives the same for a job that has not started. [`jobs/README.md`](jobs/README.md) |
| Where did a landing spend its time, and which stage was slowest across a wave? | The run's own record of its landing attempts, `python3 llm-dlc/tools/landing_timing.py [RUN ...]` (`llm-dlc/loop-summaries/single-NAME/landings.jsonl`): one line an attempt, landed or refused, with the run, workspace and phase, the outcome, the seconds it **waited for the landing writer**, the seconds it **held it**, and each stage once under its kind (`merge`, `checks`, `projections` by name, `publication`, `commits`), where a kind is `measured`, `skipped` with the reason, `not reached` or `not measured`. What no stage accounts for is its own figure, and the stage a refused attempt stopped in keeps its partial time. The report ends with the slowest stage over all the attempts it read. The records are local to the checkout that landed, as the runs' other records are. [Landing timing](llm-dlc/tools/landing_timing.py) · [Operating notes](llm-dlc/operating-notes.md#where-a-landing-spent-its-time) |
| What did the reviews find beyond each pull request's own question, and has anyone looked at it? | [`verification/review-candidates.md`](verification/review-candidates.md), or `python3 llm-dlc/tools/review_candidates.py list` (`--open` for what nobody has classified, `--json` for the counts and every field): each candidate with its pull request, both revisions, the claim, what each revision was observed to do and the evidence. Regression candidates on a merged revision come first; a candidate the register (VF-065) holds is listed with its entry. A review published from 2026-12-04 on also carries them as `findings` in its `review.json`. [Candidates](llm-dlc/tools/review_candidates.py) |
| What was decided about a candidate, by whom and for which observations? | `verification/review-candidates.json`, through `review_candidates.py classify`, `record` and the user’s `choice`. The classification (a regression introduced by the change, a defect the pull request left in place, a harness or fixture artefact, intended behaviour, a question for the maintainers), why, the evidence, who and when, and the digest of the observations it was made for. A candidate whose observations changed since is asked again. `review_candidates.py show ID` prints one whole. |
| Which number did a finding get that a commit message or a log cites by its provisional id? | `python3 llm-dlc/tools/finding_numbers.py resolve ID`, from `verification/finding-ids.json`, which the line writes when it numbers an entry. `finding_numbers.py check` says which entries still wait for a number and exits 1 on a number two entries have. [Finding ids](llm-dlc/operating-notes.md#a-finding-is-written-under-a-provisional-id-and-the-line-numbers-it) |
| Did a run stop for something only a person ends? | The run's state: `single_run.py list` puts such a run first with `needs`, and `wait` returns its end with `needs` and `tellTheUser`. The loop's status 4 is a sign-in; the state names the client, its words, the command, and how the person was told. [Sign-in](llm-dlc/operating-notes.md#a-loop-that-stops-for-a-sign-in) |
| What may a Proof Workflow phase land, and what was it told? | `PHASE_FILES` and `PHASE_RULES` in `jobs/assembly_records.py`: the landing's allow-list and the list in the phase's first text and continue message are the same rows. [Phases](llm-dlc/project-proof.md#worker-handoff) |
| What earlier work exists on a repository? | `earlier_work.py LIST` reads the catalog examples, the records under `verification/projects/`, the setup records, the results pages and a small registry for evidence that names no repository. It proposes which cases of the list could share a fixture. The `.earlier-work.json` beside a generated brief is the lookup its author wrote from. [Earlier work lookup](llm-dlc/tools/earlier_work.py) · [Registry](verification/projects/earlier-evidence.json) |
| What landed, and what can others reproduce? | Check the landed revision, the checkpoint or promotion, and the evidence referenced from that tree. `sync.py release show REV` prints the record of the promotion that made a commit `main`: the alpha tag on the commit, or for an earlier promotion the summary in its tree. An `LLM-Trace` links a session log. A commit with multiple trace lines leaves authorship ambiguous. [Publication records](llm-dlc/specification.md#workflow) · [Open findings](verification/findings.md) |

The operator can copy a drained storage volume through `storage bind-copy --from OLD --copy`. The router takes the existing writer locks, checks the configured filesystem UUID and compares content, access and hard-link relationships across all six areas before updating the journal binding. A superseded root loses its writer authority. [Storage procedure](jobs/storage.md)

The routed runner charges scratch expansion to the data device and control records to its state device. Its samples, outstanding reservations, byte and inode floors and recovery marks are per filesystem. The checkout device owes the collected output. [Admission and sampled usage](jobs/storage_capacity.py)

The system timer uses the existing ordinary archive reader to supply a release plan or a bounded sample. A dedicated cleanup identity checks the bound generations or the member against the registered manifest, and reports its own UID. Its only purge exercise operates on a separate disposable journal and volume. The host operator installs the account, ACLs and system schedules. [Timer handover](jobs/storage.md#system-timer-handover)

## What is not built yet

The [question catalog](.itl/README.md) reads pinned offline inventories.
It has no live projection of claim support across admitted or withdrawn Java receipts.
Broader study automation and a compact encoding of shared citation ancestry remain open.
The existing v1 assessment pins still cover the full expanded paths.

[Loop-local run review](loops/README.md#review-a-run) leaves Java records in place.
A producer writing to new paths still needs matching phase prompts and landing scopes, narrowed worker views, disclosure controls and viewer refresh.
Earlier trace reconstruction and attribution of the remaining reports need separate evidence.

[Factory policy review](llm-dlc/loops/getintheloop-north-star-results.md) covers time decisions, job prerequisites and local worker, CPU and memory limits at recorded admissions.
Replaying complete scheduling decisions, including resource contention and later queue order, needs an ordered record of the scheduler’s other inputs.
General branch execution beyond independent tests, prepared tests with matching report evidence and finite public JVM comparisons, independent witness receipts and replicated recovery of the live factory across hosts remain open.

Publishing guarded evidence to production still needs separate long-lived key custody, an isolated release service and protected collector destinations. The local rehearsal uses ephemeral keys. Unsupported private material stays in the writer's outstanding coverage until it has its own producer binding. [Activation and rollback](llm-dlc/publication-guard.md#activation-and-rollback)

| Open question | Where to check progress |
|---|---|
| When can agents rely on a shared event service? | The [engine](engine/README.md) runs in process. The [local rehearsal](llm-dlc/tools/loop_review/recovery.md#hand-off-a-writer) fences superseded connections and recovers committed deliveries. It recovers the supervisor from an intact local ownership record. Loss of that directory, authority at external sinks and recovery across independent hosts remain open. |
| When does whole-brief execution become the ordinary multi-PR default? | The live gate needs a due ordinary commission, one internal generator and at least two runnable PRs with job-backed reviews from the same domain session. The rollout command verifies provider turns, landed receipts, interleaving and two independently collected case reviews before committing the default for new commissions. [Acceptance contract](llm-dlc/loops/17-one-session-per-brief-phase.md) |
| What storage policy remains for the operator? | Spring Boot uses the mounted data drive after a verified rollback and cold recovery. The report-only user timers remain active until the operator accepts the system services under their dedicated identity. Fleet migration, enforced floors, production purge and hard write quotas are operator decisions. Quotas need a separate ceiling test, and durable recycle sizing needs more release days. [Two-drive evaluation](llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief-results.md) |
| Which new PRs reach a formal result from the URL alone? | The repository-operated Proof Workflow takes the URL and returns a revision-bound report. Its calibration produced fresh strict proofs and a replayed counterexample. A previously unworked CLI change produced finite evidence and an explicit checker stop. Generalization of automatic intent and caller selection remains open. [Project workflow results](llm-dlc/loops/in-the-loop-project-pr-proof-workflow-brief-results.md) · [Blind caller results](llm-dlc/loops/in-the-loop-blind-caller-and-pr-verification-brief-results.md#recovery-of-customer-intent) |
| Will a natural batch use the generic runner throughout? | Manifest fan-out and delayed setup have executable evidence. The jobs campaign distinguishes those gates from adoption by a real batch, complete historical reporting, and independently verified inputs. Fetch-slot tuning and remote capacity also need operational evidence. [Jobs campaign results](llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md#where-the-work-stands) · [What settles it](jobs/README.md#what-is-not-settled-yet) |
| Is setup a tool for a whole batch, with an agent on it and sources outside the machine? | A setup is one request and jobs: a pin job and an input lock, a readiness receipt a task, a setup record. That is shown on the S batch's 47 offline cases, from this machine's own mirrors: 46 came ready after one fetch run and one offline run each, their jobs ending as on 2026-11-27, and one is withheld because its test needs the network. Not shown: a setup phase in which an agent uses the skill (the gate ran the skill's commands on the task table of 2026-11-27), a case whose tests need the network, and the door asking a real repository on purpose, which a follow-up run is briefed for. The door serves Maven's layout to Maven and Gradle and nothing else. [What of setup is not built](llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md#what-of-setup-is-not-built) · [The follow-up brief](llm-dlc/loops/in-the-loop-door-online-follow-up-brief.md) |
| Can the queue work several briefs of one kind at once? | Built on 2026-12-04 and switched off: no kind has a count of agents, and the queue is one brief at a time. A kind's `agents` (`brief_queue.py defaults --kind KIND agents=N`, beside its settings) lets N briefs of the kind be at work: the first in the queue's workspace and the kind's own session, each further one in a jj workspace of its own and a session forked from that one, and a client that cannot fork is refused a count above 1. Landing stays one at a time, in the order the runs are said to have finished (`next --finished RUN`). It has run on stand-ins alone. Not shown: two real briefs whose landings meet in shared files, a fork taken from a session in the middle of a turn, and what two sessions of one kind should share afterwards (a fork's context does not return to its parent). [Brief queue](llm-dlc/tools/brief_queue.py) · [Its tests](llm-dlc/tools/test_queue_agents.py) |
| Which findings still need investigation? | The [confirmation worklist](llm-dlc/finding-confirmation.md) includes matched remaining defects and contradicted predictions. Current release coverage and contract judgments still require investigation. [Pilot and remaining work](verification/experiments/finding-confirmation/README.md) |
| Does a delegated case run under the tool revision its round was declared at? | No. A case runs the tools of the line it is admitted on, and its entry records that revision (`toolRevision`); a round's receipt says when two arms of one position ran under different ones, and such a position is not counted as a pair. Pinning a round's children to one tool revision (a frozen tools tree per round, and what a landing of the queue's own code then means for a round that is out) is not built. [Rounds](llm-dlc/specification.md#families-and-rounds) |
| Is a delegated worker confined to its view? | Only when its view asks to narrow its checkout (`"narrow": true`). Since 2026-12-06 a view hides nothing unasked: it names what its case is given (hints, a previous report), and the worker sees the line. The historical merge intake used narrowed views across three upstream repositories. An intake member’s checkout hides post-snapshot files of its family’s case owners in other repositories, with exceptions for allocated assets and declared writes. For a view that asks: in its own checkout, yes, and in what it is given at submission. Not beyond: the repository's history, the other checkouts on the machine, the web and other sessions' logs stay reachable, and a use of them is detected from the worker's own session log after the fact, not prevented. A file-system and network boundary around a worker's session is not built. Within the checkout these stay: `llm-dlc/index.json` and each record folder's own `README.md` and `index.json`, which the tools rewrite at every commit and which name other work without holding it; every other session's trace folder under `llm-dlc/traces/` with its summary and stored log, which the commit check reads (a read of one is detected, by its path); and other cases' setup records under `verification/setups/`. A narrowed checkout whose commit check does not need the other sessions' folders is not built. Detection reads lines of 60 characters or more of what an agent wrote, so a short line (a verdict in a case card) is found only by the route to it, and a Codex session's subagent threads are not read (Claude Code's are). A job a worker submits runs on the whole committed tree and has no session log, so what it read is seen only in what the worker then read of its result. The brief, a round's declaration and the published reviews are on pushed commits; only what an evaluator seals is kept off them until the round is sealed. [Views](llm-dlc/specification.md#families-and-rounds) |
| Can a round's cases run while their brief evaluates, or a delegated member be a brief of its own? | No. While a brief's session is at work the queue serves that brief alone, so a case left over from a sealed round goes on when the brief waits again or has ended; and a member is a Proof Workflow case (a `proof-case`, or a `shared-change` with its declared writes), not a product brief with a session policy of its own. [Rounds](llm-dlc/specification.md#families-and-rounds) |
| Can a proving session take work while it is at work, or choose among the cases that wait? | No. A proving session (`llm-dlc/tools/proving.py`) takes one case a turn, in the queue's order, when it is idle: a case is not messaged to a session whose turn is under way, a session is not given several cases in one turn or the choice of their order, and it cannot say through the queue that it will not take a case (its watcher holds the case). A proving session can start as a compacted fork of its parent brief's session (`members.domain.session=parent-fork`), which is as near to the parent's own session as a case comes: no case writes to the parent's session. A `blind` case, and a case whose view asks to narrow its checkout, share no session (but a fork case under such a view keeps the fork, and the view is not applied), and a case that is set aside with its turn not landed keeps the session until it returns or will never land; no word frees a session over such a case while it stays set aside (`release`, `remove`, or `hold --policy` after a filter stop are the three there are). No proving session, forked or not, has run live: the tests take a second turn through the real start as far as its check of whose workspace it is, the clients' fork and compaction are tested on stand-ins, and the Codex app server's `thread/fork` was read from its schema (CLI 0.174), not called. The first live one is the watcher's to read closely: the workspace's move onto the line before a turn (`landing.onto_line`), the first start in a key's fresh workspace, that a Codex thread forked through the app server is there for the first cycle's `exec resume`, that the copy's compaction runs without a `thread/resume` first, and what the first cycle of a fork is priced as. A question fork (`fork_record.py ask`) has not run against a real client either. [Proving sessions](llm-dlc/specification.md#families-and-rounds) · [VF-122](verification/findings.md) |
| What stops a new session minutes into one case, and can it be prevented? | Not known. Two readings are open (how a case is presented; what its code is about) and neither is tested: the policy allows no retry of stopped material. Built under either: raw output kept in files, cases and hints worded by property, and a check that reads the given texts. The check names nothing in what the two stopped cases were given, nor in the case that was not stopped, so it forecasts nothing. Not built: anything that chooses a model, a client or a session by a case's subject, a record of what a stopped session itself had printed, and new names for the helpers and records that are called after the inspection they do (`inspect_bytecode.py`, `bytecode-question.json`), which committed jobs name by path. [VF-061](verification/findings.md) · [In practice](llm-dlc/operating-notes.md#what-a-cases-session-is-given-and-where-its-raw-output-goes) |
| Which concurrent Java does the schedule explorer still refuse? | Built on 2026-12-08 for two or more already-started actors, one call each, under sequential consistency. It refuses `Object.wait`, a thread start or join, a sleep, an interrupt and a timed park (unless the claim registers that timed waits never expire), and any native method with no registered effect. It gives no Java memory-model conclusion and no result beyond its one initial state. Each run is a new JVM, and an array or unsafe access whose object the frame's instructions do not tell conflicts with every access it could alias, which costs runs and never a verdict. Round 2 of the concurrency transfer study measured it on five cases that did not drive it: two were decided on both revisions, and three stopped. What stopped them and is not built: a search that ends within a job's bound where two actors share a `java.util.concurrent` lock or a lock-free queue (an unsafe access names its object and not its field, and no run is cut short as equivalent to one already made), a random draw inside the code under study (`ConcurrentSkipListMap`'s index levels), any result over unboundedly many calls, and any result under the Java memory model. [Method and limits](lib/README.md#every-schedule-on-the-jvm) · [Round 2's stops](verification/experiments/concurrency-transfer-10/round-2-score.md) · [Study](llm-dlc/loops/in-the-loop-concurrency-transfer-10-brief-results.md) |
| Does the product operate a distributed agent fleet? | The [local simulation](engine/swarm/README.md) tests deterministic partition recovery with scripted replies. A production transport, cluster membership, fenced assignment to hosts and real worker reconciliation remain open. The local command records explicit evidence and cannot determine a model’s internal interpretation of instructions. |
| Can a second host increase project throughput? | The single-host watcher and runner share a local claim and resource ledger. A second host still needs disjoint assignment or fenced shared claims, digest-verified bundle transfer and a matched measurement. [Assembly results](llm-dlc/loops/in-the-loop-proof-assembly-line-brief-results.md) |
| Has a real promotion been made by moving `main` to the commit itself? | Yes. On 2026-12-05 the user promoted `0d3841859eb3` from `472c73dab0c1` (979 commits) with `sync.py release`, with the default run skipped at their word. `main` and the annotated tag `promotion-alpha/0d3841859eb3…` went to the remote in one atomic update, and `develop` was not touched. Publishing the range's 1,258 logs took about 90 minutes and a second run: 59 uploads failed on connection resets, and the same command finished from the recorded, verified work. Before it, `sync.py release rehearse` ran the whole promotion on stand-ins, and the dry run found nothing that blocks. The user considers the writer's trial run (2026-12-05), and protects the release tags on the remote with a ruleset. The initialized command retries transient delivery errors and shares the checkpoint lock during the final push and readback. Remaining work includes parallel publication, rescanning after rule changes, retiring the alpha name, independent attestation of test coverage, a transfer budget across hosts and the open review findings. [Promotion design results](llm-dlc/loops/in-the-loop-promotion-design-proposal-results.md) · [VF-100, VF-101, VF-121](verification/findings.md) |
| Which controls still need to be generalized across runs? | Campaign-specific sealed producers, bounded requests for a model worker, resuming after a client refusal, machine-wide run visibility, complete run cost and trace attribution have separate open decisions. Consult the finding’s closure condition and the current implementation before planning another fix. [Findings register](verification/findings.md) · [DLC specification](llm-dlc/specification.md) |

### Moving one writer decision to itl

Start with the [replay and question controls](loops/java-formal-verification/writer.md).
The [Python factory](engine/README.md) still owns every delivery.
The next milestone is a disposable Java batch whose receipt can be decided with the Python rule disabled and whose submitting turn can be challenged independently.
Keep one canonical Git line and one SQLite delivery per `(event, notify)`.
A submission satisfied without a landing has no fan-out.

1. **Preserve the producer before the workspace disappears.**
   Start at [the batch observation](jobs/README.md#observing-one-batch-in-memory).
   Capture intent before mutation and persist the actual locked outcomes privately.
   Bind request, physical attempt and stable resend keys to the installation, lineage, authorization generation, registered owner, launcher claim and provider binding reference.
   Connect [the manifest CLI](jobs/pipeline.py), [direct submissions](jobs/lean.py) and [brief evidence](llm-dlc/tools/batch_evidence.py), including shared setup and cached replies.
   Preserve the separate raw, effective, work, specification and map pins.
   The in-memory specification digest is a separate readback, which can race a replacement.
   Bind the exact bytes validated or written and check them again against admission.
   An absent `before` pin alone cannot establish that there was no prior map.
   Keep process launches, network and evidence scans outside the batch lock.
   Use interruption tests before and after each job write, map publication, import and acknowledgement.
   On a disconnected producer, seal and verify its records before retirement.
   Admit identical redelivery once, reject conflicting bytes and report a missing observer as a gap in shadow.
   A map alone cannot prove who first wrote a job.
2. **Decide one receipt offline.**
   Build a downstream [Rust rule](engine/src/lib.rs) behind a trusted, bounded entry point using the [source fingerprint pattern](llm-dlc/tools/loop_review/native.py).
   Keep Git reads and the SQLite sink on the host.
   The in-process receipt projection trusts the reader and can carry private notes or malformed fields.
   Check size, types, ordering and digest binding before crossing a process boundary.
   Represent unsupported inputs explicitly.
   Version the mapping from ordered path outcomes, checked receipt projections and relevant prior facts.
   Give the rule responsibility for eligibility, reason order, identity and duplicate or conflict decisions.
   It must receive enough evidence to decide without Python’s answer, clock, network, files or live executor.
   Compare exact encoded bytes, including booleans versus numbers, missing versus null, and ordered lists.
   Preserve the v1 re-landing conflict as a control.
   Before takeover, distinguish a content fact from a landed occurrence keyed by installation, landing event and job.
   Bind revision and receipt digest immutably, reject contradictory reuse, and test one intended viewer invalidation through rollback.
   Never overwrite a historical v1 fact.
3. **Answer one private question.**
   Join checked admissions, execution attempts and collected outputs to the Java review and its selected citations.
   Retain every request and disposition, including a reused job, separately from any supported first writer.
   Capture the [provider binding](llm-dlc/tools/agent_client.py) while the workspace still exists.
   Reuse the [turn checks](llm-dlc/tools/loop_review/lineage.py) for a unique work cycle and matching thread.
   A second claimant can make a link ambiguous, even if one thread matches.
   A commit trailer or proximity in time cannot establish attribution.
   Bind each exact [capture cut](llm-dlc/tools/capture_store.py) independently of its visible digest.
   Show what survives losing one log at the same cutoff, with the first missing link.
   Keep unavailable, unsupported, conflicting, ambiguous and withdrawn evidence distinct.
   Keep private identifiers, notes, equality links and raw logs out of tracked fixtures, viewer output and public events.
4. **Rehearse ownership and recovery before an operator switch.**
   Start on Python and compare in shadow with no leases, writes to the factory, launches or follow-on work.
   Freeze installation, descriptor head, SQLite cursor, policy, loaded code and generation at one boundary.
   Compare like prefixes including pending work, no-ops and consumer progress.
   Select complete landings from an explicit roster that includes supporting jobs.
   Leave mixed or unresolved deliveries entirely with Python and record each exclusion.
   Pin the route across maintenance, manual work, retries and recovery inside [notify](llm-dlc/tools/writer_effects.py).
   Adding a consumer to `EFFECTS` can enqueue historical work on reconciliation.
   Fence **each** fact in its SQLite transaction against stale generation, token, expiry and changed prior state.
   Record the decision, input and policy pins with it.
   Include the artifact, ABI, rule, lockfile and adapter in [preflight](llm-dlc/tools/writer_service.py) and all new state in [backup and restore](llm-dlc/tools/writer_recovery.py).
   A missing selected implementation stops that scope.
   Drain under the effects barrier, reconcile uncertain writes and only reassign proven outstanding work under a newer generation.
   Never restore an old ledger over later effects.

For acceptance, replay a 49-row submission across two sessions and workspaces, supersede a row, lose a reply and change owners during retry.
Exercise a success, a failure and a mixed landing, process death after a durable prefix, expired workers, restore, rollback and another restart.
Require identical deterministic job bytes, exact Java memberships, zero unexplained parity differences and no duplicate dispatch.
Measure matched latency percentiles, throughput, lock waits and holds, bytes read and retained, oldest pending work and restart cost.
Keep disposable and live results separate.
Only after this transfer consider using a private cut index to choose [metrics refresh inputs](llm-dlc/tools/writer_projections.py).
Admission, scheduling, provider parsing, archive custody and disclosure remain separate decisions.

## How this page is kept

The [editing rule](CLAUDE.md#architecture) now lives with shared instructions.

### Retiring something

Record the replacement and last working revision, move live callers, and preserve the historical evidence. Scripts can be invoked by committed job text or loaded by path. Consult their inventory before removing one. [Retirement register and procedure](llm-dlc/retired.md) · [Script inventory](verification/scripts.md)
