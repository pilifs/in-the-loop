# Investigate a decision

[Compare two attempts](../cli/README.md#why-did-todays-run-differ) first. Then use Python 3.11+
and the same binary to follow a decision to its sources. In a new private directory run

```sh
itl python .
itl python --inference .
itl demo case
head=$(python3 itl_inference.py history.jsonl --local --offline case/history)
python3 itl_inference.py history.jsonl --pin "$head" --trace 00000000000000000000000000000004
python3 itl_inference.py history.jsonl --pin "$head" --search attempt capture eq '"unavailable"'
```

For your own sessions, run the capture command inside the worktree with a new output path and omit
`--offline case/history`. Supply `--at HEAD` for an earlier journal head. The wrapper can show declared
context, file inputs and a result without knowing a single word of a provider request.
Use `--show ID` for a single row, `--compare ID ID` for fields and ordered links,
`--edit ID ID ID` for three simultaneous changes and `--hold ID` to keep a particular representation fixed.
The two pins serve different purposes. The journal head identifies what the wrapper stored.
The inventory hash identifies what this reader exported.

## Use the same journal as a catalog question

After [initializing the shared questions](../cli/README.md#ask-about-your-own-runs),
export `itl python --inference DIR` and `itl python --questions DIR` to a trusted
private directory. From the worktree root, in Python with those modules available,
use a trusted installed binary. Supply `at=HEAD` for an earlier journal head.

```python
from pathlib import Path
import json
from itl_inference import Ledger
from itl_questions import evaluate, compare_frequency

history = Ledger.local(for_questions=True)
spec = json.loads(Path(".itl/questions/outcomes.json").read_text())
before = evaluate(history, spec, {})
trial = dict(spec, expected=[{"Exit": 0}, {"Exit": 3}],
             assumptions="Both codes are expected for these commands.")
after = evaluate(history, trial, {})
print(history.revision, compare_frequency(before, after)["cleared"])
for key in before["unexpected_ids"]:
    print(key, history[key]["facts"]["outcome"], history[key]["links"])
```

The adapter requests `itl inference --json --questions` at one verified boundary.
The original `Ledger.local()` export stays byte compatible. Both support a private
journal copy as the first positional argument. The question view keeps the first
group digest in the journal scope and adds a `record` case key on each attempt
and choice. A missing process result has an explicit `outcome` gap. Select
`kind="attempt"` for invocations and `kind="choice"` for picks.

At each pick the installed reader checks the recorded decision and applies the
opposite priority rule to its sealed candidates. The projection resolves winner
positions to invocation IDs under `pick` and `alternative`. It records
`winner_changed` only for two unique winners. Filter by `order` to investigate
one original rule. To try your own calculation read the ordered
`history[key]["facts"]["pick"]["candidates"]`. Using current attempt results could
admit a completion that the selection never saw. An analysis of later arrivals
belongs in a [separate study](../cli/README.md#what-if-we-waited).

## Inspect several cases together

With the exported inference and questions modules on your Python path,
try the Reserve example from this checkout. The manifest pins the
inventory. One calculation supplies the requested cases in order.

```python
import json, tomllib
from pathlib import Path
from itl_inference import Ledger
from itl_questions import case_readings

root = Path(".itl")
project = tomllib.loads((root / "project.toml").read_text())["projects"]["pelican"]
folder = root / "projects/pelican"
spec = json.loads((folder / "questions/review.json").read_bytes())
with (folder / "fixtures" / project["fixture"]).open("rb") as stream:
    h = Ledger.read(stream, expected=project["sha256"])
result = case_readings(h, spec, {"measure": "manuscript"}, ["story-0056", "story-0423"])
for key, reading in result["readings"].items():
    print(key, reading["pairs"], reading["default"]["pairs"])
    print(reading["case"]["repeat"], reading["sources"])
```

Each pair uses the declared order. At `story-0056`, the manuscript
changes while the slot stays the same. An override keeps the default
measure's own readings, including any preview gaps. Cases with excluded
or unknown eligibility have no pair judgments. For frequency questions
inspect `case["records"]` on the reading. For support questions also
export the support module. Only the starting view's visible citations
and recorded gap sources appear. An unknown case ID fails the request.

This calculates from the supplied ledger and resolved declaration. To
check a saved answer's bytes and calculation, use
[`questions verify --case`](../cli/README.md#inspect-one-case-in-a-saved-answer).

## Find every case with the same reading

Continue with the Reserve ledger and declaration above.

```python
from itl_questions import case_groups, evaluate

slots = evaluate(h, spec, {})
books = evaluate(h, spec, {"measure": "manuscript"})
for group in case_groups(slots, books)["groups"]:
    left, right = group["readings"]
    if left["pairs"][0][2] == "same" and right["pairs"][0][2] == "changed":
        print(group["ids"])
```

The four IDs include `story-0056`. Pass one answer for a single roster.
Pass two with the same case identities to group by the joint result.
Check the declarations with [compare_patterns](#compare-two-ordered-studies)
first if comparing different studies. Older ordered answers omit the
case key fields. The CLI checks compatibility before grouping.

The function reads the answers alone. Ordered studies keep all pairs in
declaration order as `[left, right, state]`. They group by agreement and
by problems on unresolved arms. To inspect the actual measurements, look
up each ID in `answer["cases"]`. For frequency and support, groups use
the state, typed value and reason. The same result may have different
citations. A missing side is `None`. New IDs follow the first roster in
their own order. Group numbers start at one and apply only to this table.

## Find the questions behind a record

Use `QuestionIndex` when you know the observation ID and need the cases
that refer to it. Register resolved questions on one checked ledger, under
names of your choice. Reuse the same index for more IDs. The example uses
the journal, declarations and alternative expectation above.

```python
from itl_questions import QuestionIndex
from itl_inference import route_path

index = QuestionIndex(history)
index.add("original", spec)
index.add("alternative", trial)
for key in before["unexpected_ids"]:
    result = index.lookup(key)
    print(key, "direct links", result["occurrences"])
    for name, study in result["studies"].items():
        for hit in study["matches"]:
            target = hit["record"]["id"]
            print(name, hit["case"], hit["state"], hit["path"])
            if hit["path"] == "reached":
                print(route_path(result["routes"], target))
```

The ledger can come from any layout. Supply the declaration with its default
measure resolved. The index reads no manifest, location or private state.
It shares selections on this revision. After appending a row, build a new
index. Mutating a returned result cannot change a later lookup.

The optional third argument to `index.add(name, spec, arguments)` takes
the same settings as `evaluate`. For example, pass `{"measure": "seen"}`
for an ordered study or `{"group_by": ["route"]}` for a frequency
study with that context. For grouped results look for `group_by` in
the study and `group` in each match. A null group has an `unassigned`
reason. The Python API computes its own answers. Use the
[CLI replay](../cli/README.md#look-up-a-record-in-an-earlier-answer)
to verify someone else's packet.

The `references` list retains every direct link position. The `routes`
forest contains matching records and the steps needed to reach them.
A direct contextual reference can have `direct=True`
and `path="unreached"`. A gap or opaque referrer has `path="blocked"`.
A study with its own route settings also gives `declared_path` for that
separate query. Ordered matches give the arm, slot size and status of each
pair that includes the arm. Repeated rows can leave that comparison unresolved.

For [support questions](support.md), also export `itl python --support DIR`.
The index uses `Study.uses(key)` to return the case itself or the cases that
name the requirement, in roster order. Look for `before` and, for a usable
input, `without`, `change` and `view_sha256`. A missing requirement can
match even with `present=False`. The study's separate `dependencies` list
identifies reachable cases or pieces of evidence. Follow the path to each
with `route_path(result["routes"], entry["id"])`. An upstream record
can reach evidence without itself being required by the rule.

Pass `{"without_origin": ["Luna"]}` or `{"without": ["1325"]}` to
keep an earlier withdrawal in place. The index resolves the list of IDs
and prepares the common part of each trial pin once per view.
`withdraw_each` leaves lookups at the starting view. Each match tests
just one further loss if possible. A study reports `withheld` for the
queried ID and marks withheld records in its dependency list. If any
indexed view withholds the ID, the shared result omits its raw
`evidence` value. Other studies still use their own visible inputs.
All paths and references come from the intact ledger. Hypothetical
withdrawal cannot provide access control.
An unknown ID with no such match raises
`ValueError`. To test all omissions for a wide ballot, call
`Study.answer(withdraw_each=True)` once so related trials share one count.

## Try a different rule on the same evidence

With `history` and `spec` from the journal example, change just the
expectation. The [CLI](../cli/README.md#challenge-a-single-answer) can
start with a verified answer. In Python you supply the checked ledger,
resolved declaration and arguments. This API evaluates both readings
from scratch. It cannot verify the origin of a received packet.

```python
from itl_questions import challenge, template

args = {}
candidate = template(spec, args)
candidate["expected"].append({"Exit": 3})
candidate["assumptions"] = "For this task, exits 0 and 3 both count as expected."
result = challenge(history, spec, args, candidate)
print(result["edits"], result["comparison"]["cleared"])
for key in result["proposal"]["unresolved_ids"]:
    print(key, result["proposal"]["cases"][key]["reason"])
```

`template` copies the question with the effective measure, grouping and route
settings. Edit these directly. A saved invocation cannot override your
changes. An input cutoff or hypothetical support withdrawal stays outside
the declaration. Both calculations use the one ledger you supplied and
the same support arguments. For ordered studies and frequency questions,
you can supply a reusable path index as `index=`. An identical selection
and context can share a single scan. The returned proposal is safe to edit
independently of the original. For support studies also export
`itl python --support DIR`.

To compare two sets of settings without reading records, use
`itl_questions.setting_changes((spec, args), (candidate, {}))`.
The `fields` list compares the two effective templates and
`calculation_fields` omits titles, assumptions, example IDs, input defaults
and the menu of measures. Moving an override into the declaration can
leave both lists empty even when the declaration bytes changed.
Check the evidence, withdrawals and actual case readings separately.
[Resume](../cli/README.md#return-to-private-work) uses this same template
after replaying a saved study.

## Try two rules on two histories

Use the question and private alternative from
[the journal example](#use-the-same-journal-as-a-catalog-question).
After another recorded command, keep the original ledger and open the later one.
Each side of `crossed` takes the same three arguments as `evaluate`, as a tuple.
Use two checked ledgers from any layout. Check case identities before combining
them. A journal's first committed group is one such check.

```python
from itl_questions import crossed

later = Ledger.local(for_questions=True)
if history["journal"]["facts"]["first"] != later["journal"]["facts"]["first"]:
    raise ValueError("different journals")
report = crossed((history, spec, {}), (later, trial, {}))
table, = report["tables"]
print("Switch rule on each history", table["by_question"])
print("Switch history under each rule", table["by_evidence"])
print("Matching endpoints hide a difference", table["masked"])
print("Missing from at least one roster", table["partial"])
```

`cells` are in evidence order, with both questions in order for each view.
Each cell pins the inventory, effective declaration and arguments, and result.
The CLI exposes the same report under `crossed` with
[`questions compare --cross --json`](../cli/README.md#what-if-both-the-rule-and-the-evidence-changed).
For IDs in a table's `patterns`, the four `states` follow cell order.
A null means outside the roster. The two change lists for each factor use
members shared at that step. Only cases in all four cells can be `masked`.
Pass `case=ID` for all four readings and citations without changing the counts.

For frequency questions, `report["expected_on_both"]` counts how many cases
met each question's expectation on both inputs (`left`, `right`). The
`among_left` counts partition the left set by the right question. Missing
from either right roster (`outside`) takes priority, then an unresolved
reading (`unresolved`). The remaining cases met the right expectation on
`both`, `one` or `neither` input. `examples` gives a case ID per nonempty
group. For every counterexample with two definite misses, use

```python
misses = [key for pattern in table["patterns"]
          if pattern["states"] == ["expected", "unexpected", "expected", "unexpected"]
          for key in pattern["ids"]]
```

Frequency tables compare classifications. Ordered studies have one table
per common ordered pair. In both, `value_changes` holds the cases where
one or more values changed across histories under each fixed question.
Only slots with exactly one known reading at both cutoffs qualify.
For support studies export `itl python --support DIR` too. A hypothetical
withdrawal travels with the inventory. Use `{"without": ["record-id"]}`
for that side's arguments. [Check all 17 receipts](../../../.itl/tests/verify_receipts.py).

## Send a smaller history

Choose an explicit list of observations. Keep the originals for
checking the selection or expanding it later. For example, after
the local demo above, save a single attempt and trace it again.

```sh
printf '%s\n' '["00000000000000000000000000000004"]' > ids.json
part=$(python3 itl_inference.py history.jsonl --pin "$head" --excerpt ids.json selected.jsonl)
python3 itl_inference.py selected.jsonl --pin "$part" --trace 00000000000000000000000000000004
```

In Python use `selected = h.excerpt(ids)`. Supply a nonempty list
of distinct IDs. The new ledger copies each named row intact in
inventory order. The first reference to a direct parent outside
the list inserts a single gap under that parent's ID. Its source
identifies the original revision. Deeper ancestors stay out unless
named. A checked span requires explicitly selecting its source so
the recipient can verify the bytes. A fresh excerpt can restore a
missing input without changing an earlier export.

Review the selection before sharing. **All fields and links on each
selected row remain visible**, including labels, text, parent IDs
and any private details. Use an inventory already cleared for the
recipient. Send the ID list and both pins with the excerpt. The
recipient can check its own pin and search the included rows.
Anyone with the full ledger can repeat the selection and compare
pins. The excerpt alone cannot prove completeness or establish how
well the selection answers the question.

For a small selection from a large file use `--spool DIR` as below.
After validating the file, the reader looks up the selected rows by
ID and keeps the new ledger in memory.

## Inspect a large inventory with less memory

Use `--spool DIR` with an existing inventory and a writable directory on
disk. The reader validates the entire input and its pin before answering.
It keeps the canonical rows in a private temporary file and removes the
file on exit. Import compares the input directly with its canonical encoding.
Short reads and writes resume at the next byte. A stalled write leaves the
previous revision and indexes intact. Allow space for the inventory and any rows you add.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
python3 itl_inference.py history.jsonl --pin "$head" --spool "$HOME/.cache/in-the-loop" \
  --compare 00000000000000000000000000000004 00000000000000000000000000000005
```

In Python, keep the same ledger open across questions. The underlying
stream can close or change after import. Appends go to the private copy.
Call `h.write(output)` inside the block to retain a new history. Read
rows, update watches and compare historical assessments inside it too.
Pass the pin from the inventory producer as `head`.

```python
from pathlib import Path
from itl_inference import Ledger

def inspect(head):
    scratch = Path.home() / ".cache/in-the-loop"
    scratch.mkdir(parents=True, exist_ok=True)
    with Path("history.jsonl").open("rb") as stream:
        with Ledger.spool(stream, expected=head, directory=scratch) as h:
            print(len(h), h.revision)
            print(h["00000000000000000000000000000004"])
```

The default `Ledger.read` keeps rows in memory. Both modes index IDs,
offsets and references in memory. A large answer, `h.export()` or a
native index can still need substantial space. Prefer `h.write` for
streaming output. Omitting `directory` uses Python's temporary directory,
which may itself reside in memory.

## Compare a case across inventories

Use the [two lockfiles](../../../.itl/examples/lockfile/README.md#what-changed-under-stacker)
or two of your own checked ledgers. From the example Git root with
`itl_inference` and `itl_questions` on your Python path, try this.

```python
from pathlib import Path
import json, tomllib
from itl_inference import Ledger, upstream_path
from itl_questions import compare_inputs, evaluate

root = Path(".itl")
project = root / "projects/stack"
settings = tomllib.loads((root / "project.toml").read_text())["projects"]["stack"]
spec = json.loads((project / "questions/versions.json").read_bytes())

def load(binding):
    with (project / "fixtures" / binding["fixture"]).open("rb") as stream:
        h = Ledger.read(stream, expected=binding["sha256"])
    return h, evaluate(h, spec, {})

a, left = load(settings["inputs"]["early"])
b, right = load(settings)
scan = compare_inputs(a, left, b, right)
print(scan["changed"])  # stacker, one link back to cc
changes = compare_inputs(a, left, b, right, case="stacker")
print(changes["changed"]["cc"]["links"])
print(changes["entered"])
print(upstream_path(changes["after"], "r-efi"))
```

Align case and record identities before calling `compare_inputs`. Use evaluated
answers and their original ledgers. The helper checks inventory revisions
where available and applies both withdrawal views. Plain ordered studies
can lack a revision. The [installed comparison](../cli/README.md#did-the-inputs-behind-this-case-change)
replays both answers first and checks project and case keys.

To supply your own rosters, call `a.scan_upstream(b, cases, later_cases=other)`.
Each mapping gives a list of observation IDs per case. The scan returns
separate `added`, `removed`, `no_targets` and `different_targets` lists.
Targets are distinct IDs in first-seen order. For matching nonempty starts,
`changed` maps each affected case to one nearest changed record and its
distance in links. Ties follow target order then link order. The remaining
cases fall under `citation_only` or `unchanged`. A record change stops
the search for a witness on that branch. Unchanged branches share their nearest result
across cases, so even a long chain needs only one visit per reached ID.

When the lists differ, `target_changes[case]` reports counts for
`added`, `removed` and `shared` starting IDs. `reordered` compares
the relative order of shared IDs only. With shared starts, a
`changed` result gives the nearest change on those paths, breaking
ties in left order. Where no such change exists, `citation_only`
reports whether a citation changed. With no shared starts neither
finding is available. For example, start each package at its
immediate dependencies in the same two lockfiles.

```python
def dependencies(h):
    return {r["id"]: [link[1] for link in r["links"]] for r in h.rows()}

before, after = dependencies(a), dependencies(b)
scan = a.scan_upstream(b, before, later_cases=after)
print(scan["target_changes"]["jvmcontract"])
detail = a.compare_upstream(b, before["jvmcontract"], later_targets=after["jvmcontract"])
print(detail["target_changes"]["added"])  # ['cadical']
```

Seven dependencies stay on the list. One of those, `stacker`,
points to the changed `cc` record. The single-case walk gives the
actual added and removed IDs and follows **both** full lists. Paths
through different starting IDs can meet at a shared ancestor that
the nearest-change search never visits.

Separately, `scan["stops"][side][kind]` lists case IDs in that side's
roster order. Use `before` or `after` and `gap` or `opaque`. The scan
includes all visible starts on that side, even for an added or removed case.
Each list contains a case at most once. These lists can overlap each other
and the change categories. For one case, compare with the **values** of
`changes[side]["stops"]`, whose keys are the actual stopping records.

This search continues beyond a change, sharing the reached stop kinds
across starts in each visible view. A ledger with no gap or opaque records
needs no extra walk. A field gap alone does not end a path. Check the
producer's source list and links independently of these recorded stops.

For all changes in a single case, use `case=` as above. To see the changed
facts and gaps on one record reached on both sides, add `values_for=record_id`.
An absent key remains absent. The values may be private. For one pair of
target lists directly, use `a.compare_upstream(b, targets, later_targets=other)`.
Both ledger methods default to the original starts on the second side.
Supply `without` and `later_without` to skip withdrawn IDs at every step.
A hypothetical view never redacts the original ledger.

Each side visits just the dependencies reachable from its targets,
following `from`, `uses`, `included` and `span` back to the first gap or
opaque record on each path. `nodes` includes the targets themselves.
Each node stores one shortest hop toward a target. Ties follow target
order then link order. `upstream_path` expands those hops on demand.
Positions count from zero in the full link list, including context.

`entered` and `left` classify each ID in the opposite inventory as
`absent`, `elsewhere` or `withheld`. For common IDs, `changed` distinguishes
kind, mode, typed facts, gaps and link edits. It names fields without
returning their values. The two link intervals exclude an equal prefix
and suffix, retaining any equal links in the middle. They include contextual
edits even though the walk never follows them. At a stop no links are inspected.
`citation_only` lists records whose only visible change was the source.
This comparison cannot tell whether a recorded dependency influenced a result.

## Which inputs differ?

Compare the citation audit with the chart from the demo above.

```sh
python3 itl_inference.py history.jsonl --pin "$head" --origins \
  00000000000000000000000000000004 00000000000000000000000000000005
```

Both depend on the measurements (01) and the earlier editing session (02).
The audit alone depends on the draft (03). The chart names the measurements directly.
The audit reaches them through 02 and also through 03. The answer keeps one shortest
route per input and side. Follow `toward_left` from 01 to 02 and then 04.
Run `--show` on 04 to see the links behind the final step. Use `--trace` for the full
recorded graph including other routes.

In Python, call `index.origins(left, right)` inside `with h.native() as index:`.
The index sends only new rows after the first call. Three lists in observation order
identify `left_only`, `right_only` and `shared` inputs. Each ID counts once regardless
of how many paths or links reach it. Either target can be an input to the other.
Different IDs may stand for identical bytes. An ancestor need never have appeared in
the model request. Check capture and direct inclusion separately with `h.trace(id)`.

The search walks backward through `included`, `from`, `span` and `uses`, including the
recorded inputs of external steps. When several shortest paths exist, the first link
in recorded order wins at each tie walking backward. Missing and opaque records end
a path, including at a target. To treat a summary or other input as fixed, pass
`hold=[id]` or add `--hold ID`. Holds must be distinct records in the inventory.
They exclude targets and gaps. The `stops` map names reached boundaries, including held IDs.
Anything beyond such a stop can still appear through another route.

## Did the input order change?

Two votes can cite the very same sources in opposite orders. Try two decisions
from the demo. To inspect more pairs in the same call, repeat `--align`.

```sh
python3 itl_inference.py history.jsonl --pin "$head" --align \
  00000000000000000000000000000004 00000000000000000000000000000005
```

Read the direct dependencies in `left` and `right`. Each entry in `positions`
answers where the corresponding left input appears on the right. Positions
start at zero. A missing occurrence has a null position. The `added` list
gives positions on the right with no partner. For example, moving from
`[A,B,A]` to `[B,A,C]` gives `positions=[1,0,null]` and `added=[2]`.
The first occurrence of A matches the first, the second matches the second,
and so on. No attempt is made to infer why an order changed.

In Python, call `index.align([(left, right), (other, another)])` within
`with h.native() as index:`. Results follow the supplied order. An opaque or
missing target has a null alignment. A direct link to a missing parent still
identifies that occurrence. The list covers the same dependency relations
as origins, in recorded order. A reference to text on file is excluded.
Equal IDs establish neither equal projected fields nor equal request bytes.
Check link evidence with `--show` and compare prepared prompt digests when available.

## Where does a source appear directly?

The audit and the chart both depend on the measurements. Which one
lists that file as an input? Start with the source IDs you care about
and the decisions to inspect. Use the same demo history.

```sh
python3 itl_inference.py history.jsonl --pin "$head" \
  --occurrences '["00000000000000000000000000000001"]' \
    '["00000000000000000000000000000004","00000000000000000000000000000005"]'
```

Read `occurrences`. The audit (04) has an empty list. The chart (05)
lists the measurements (01) once at position 1 with label `declared file`.
Its conversation predecessor occupies position 0. Open the audit with
`--trace` to see how it depends on the same measurements indirectly.

In Python, call `index.occurrences(sources, targets)` with two nonempty
collections of observation IDs. Each list keeps the first occurrence
of each ID. Each matching **link** counts separately, including repeated
links to the same source. Positions start at zero within the full ordered
list of direct dependencies (`included`, `from`, `span` and `uses`).
A reference to an available file takes no position. Check the label and
the original link with `--show TARGET` before drawing conclusions about
what a client prepared or a provider received.

The `counts` map lists totals by source across the visible targets. A gap
or opaque target gives a null list and an entry in `unknown`. A visible
target can still have a direct link to a missing source. For a large
selection use `counts=True` or `--counts` to skip collecting individual
matches. The native index scans the selected dependency lists in blocks
without enumerating every source and target combination.

## Where do the shared inputs end?

For long histories, replace `--align` above with `--prefixes`, or
call `index.prefixes(pairs)`. The native index compares two recorded
dependency lists directly. Each non-null `prefix` contains their two
lengths (`left`, `right`) and two counts of consecutive matches from
the beginning. `parents` compares input IDs. `labeled` also requires
identical evidence labels. For instance, a reader might receive a
story with its author's explanation, then just the story. If the ledger
records the same two source IDs but the second label changes from
`review` to `choice`, the counts are 2 and 1. Inspect the second link.

Only dependency occurrences count. A missing or opaque target returns
null. An empty list is observable and has length zero. The comparison
ignores relation names, span coordinates and request text. Two requests
can have the same recorded dependencies in the same roles and still
ask different questions. Use `--compare` to inspect the full links and
fields for a particular pair.

## What changed across two sets of requests?

Use `index.input_changes(left, right)` to count every pairing of two
lists of observation IDs. For example, compare two versions of a handoff
in every crew. To compare only the two versions **within** one crew,
give one ID on each side. The equivalent CLI takes two JSON arrays.

```sh
python3 itl_inference.py history.jsonl --pin "$head" \
  --input-changes '["00000000000000000000000000000003"]' \
    '["00000000000000000000000000000004","00000000000000000000000000000005"]'
```

Each entry under `changes` gives a pair count and the first example in
left then right list order. Repeated IDs count each time. The native
index counts the product in blocks. For two nonempty lists, a single
insertion or removal preserves the first or last input ID. The index
counts pairs with neither end in common as replacements in bulk.
If all requests share an endpoint, comparison can still take time
proportional to the number of pairs.

* `same` means identical ordered direct input IDs and evidence labels.
  `relabeled` means equal IDs with different labels.
* `inserted` and `removed` mean one contiguous block of IDs accounts
  for the difference. These categories allow label changes, including
  renumbered positions after an insertion. A block may be the whole list.
* `replaced` covers every other change to the IDs, including a reorder.
  `unknown` means either target is a gap or opaque.

These categories describe links. Inspect an example with `--align`
and check the recorded fields and client bytes separately. In particular,
a repeated blind reading of a separately recorded copy can have identical
request bytes and a different manuscript ID.

## Where is the first changed input?

Use `--input-diff` for each particular pair you care about. For example,
compare the draft with the citation audit, then the audit with the chart.

```sh
python3 itl_inference.py history.jsonl --pin "$head" \
  --input-diff 00000000000000000000000000000003 00000000000000000000000000000004 \
  --input-diff 00000000000000000000000000000004 00000000000000000000000000000005
```

In Python, use `index.input_diffs([(draft,audit), (audit,chart)])`.
Read `changes` for counts and first examples in the categories above.
Only the supplied pairs count. Open `comparisons` to see each pair in
order, including repeats. A missing or opaque target counts as `unknown`
and returns a null `diff`. A link to a missing source still counts.

For a large comparison, pass `counts=True` or add `--counts`. The
answer omits `comparisons` and keeps the first pair of target IDs in
each category. `index.input_diffs(pair_iterator, counts=True)` streams
up to 4,096 pairs to the native index at a time. Keep the ledger fixed
while the iterator runs. Follow up with `--input-diff LEFT RIGHT` on
any example to inspect its evidence.

For each visible pair, `diff` gives the length of the longest common
`prefix` followed by the longest common `suffix` that fits in what
remains. Both require matching IDs **and** exact evidence labels.
Read `left` and `right` for each remaining interval. Its `width` counts
all occurrences inside, including any matches between changes.
Its `first` names the first remaining ID and label, or null for an empty
interval. No full list of links has to cross the native interface.

For example, a reviewer can see the same three reports with only
the middle one switching from `2 choice` to `2 review`. Both intervals
have width one and name the same source. This is a `relabeled` pair.
If a new report precedes the second one, the pair may be `inserted`
with a wider interval because the labels of later reports were
renumbered. Compare the actual fields before inferring a disclosure.
The index follows declared dependency order and ignores relation names,
span coordinates and text. A match says nothing about other changes to
request bytes or what reached a provider.

## Which earlier results fed each request?

Both the citation audit and the chart have the measurements in their history.
Did each have a route to those measurements without going through another
worker? On the same demo, run

```sh
python3 itl_inference.py history.jsonl --pin "$head" --frontier \
  00000000000000000000000000000004 00000000000000000000000000000005
```

Look at `inputs`. The chart (05) names the measurements (01) and the editing
session (02). The audit (04) names the editing session and the draft (03).
To check the earlier route, add 03 as a third target. Its own inputs include
01. Each row answers a separate question, even when one target supplies another.

Call `index.frontier(targets, hold=[])` to check a whole group. For each target
the index walks backward through derived steps such as field projections. It
stops on each path at the first external result, missing or opaque record, held
input or derived record with no dependencies. The `stops` map gives the reason
for each of those IDs using `external`, `gap`, `opaque`, `held` or `derived`.
Each input appears once per target in observation order. Repeated targets
count once. A target with no parents has an empty list. An opaque or missing
target also has an empty list and its own entry in `stops`.

Use the same dependency links and hold rules as for origins. If a scheduler
used a vote to assign a reviewer, the vote can be an input to dispatch without
appearing in the prompt. Query the prepared prompt by its own ID and inspect
the links with `--show`. The result establishes neither delivery to a provider
nor the influence of an earlier answer.

## Which decisions would need new evidence?

Try changing the editing session (02) and the draft (03) separately.

```sh
python3 itl_inference.py history.jsonl --pin "$head" --consumers \
  00000000000000000000000000000002 00000000000000000000000000000003
```

Look at `consumers`. The editing session leads to the draft (03), citation audit
(04) and chart (05). The draft also reaches the audit, and three more tasks
(06, 08 and 0a). The audit has two reasons to reopen. The chart has only one.
Inspect either route with `--edit SOURCE --explain TARGET` using the full IDs.

In Python, call `index.consumers(sources, hold=[])`. Each source counts once.
Treat its replacement as supplied, even if the original was missing or opaque.
Each list gives the first external, missing, opaque or held records on the
downstream paths, once each in observation order. Read their types in `stops`.
A derived calculation with no further use contributes nothing unless held.
The same dependency links and hold rules apply as for `frontier`.

Each row agrees with the stops and holds of a separate `index.plan([source])`
under the same assumptions. Use `--edit` with multiple IDs for simultaneous
replacements. For example, supplying both 02 and 03 together leaves no need to
produce 03 again. Neither query runs a worker or predicts a different answer.

## Follow one source to a population

For a checked ledger `h`, name your own population or use the roster of
[a catalog question](../cli/README.md#follow-a-source-across-a-study).
This example uses the pinned Java inventory and the `java/settled`
declaration as `spec`. The route calculation requires no running service.

```python
from itl_inference import route_path
from itl_questions import evaluate

args = dict(source="diagnostic-26", via="status/diagnostic-26")
routes = h.source_paths(targets=h.ids("reading"), **args)
print(routes["counts"])  # all reading observations
selected = evaluate(h, spec, args)["routes"]  # the question's 12 records
print(selected["targets"])
for through in (True, False):
    print(route_path(selected, "reading/3-2-status", through=through))

with h.native(binary="itl") as index:
    assert index.source_paths(targets=h.ids("reading"), **args) == routes
    assert evaluate(h, spec, args, index=index)["routes"] == selected
```

Use the in-process reader for a single study. A reusable Rust index pays
for conversion on the first query and can serve many questions over the same
history. Both scan in observation order, recording at most two predecessors
per node. Each keeps one shortest path per side. Ties follow the first
eligible link looking back from the target. The result retains only steps
needed by the selected paths, with zero-based positions in the full link list.
Each expanded step names the child, link position and original link.

Without `via`, use `route_path(routes, target)` for one path.
With a handoff the default path avoids it and `through=True` requires it.
A handoff at the target counts as through. A source that is also a target
has class `source` and no incoming step. Gap and opaque targets have class
`blocked`. Any such intermediate stops a path. A named source can itself
be missing, so check its mode and gaps in `routes["nodes"]`. Its appearance
proves only that another record named it.

Only `from`, `uses`, `included` and `span` are dependency relations.
Pass `exclude_labels=["prepared fields only"]` to either path reader to
ignore that exact label everywhere. An absent label has no effect.
Contextual links remain discoverable through `h.references(id)`.

Comparison matches targets by observation ID. It checks the selected paths'
IDs, positions and labeled links, including spans. A new equal-length tie can
change the chosen path. Unselected alternatives can change without affecting
either witness. Use the pinned inventories to examine the complete inputs.

## Could this information also arrive another way?

Suppose you remove the editing session (02) from the audit's handoff. Could the
measurements (01) still reach the audit (04)? From the demo inventory, run

```sh
python3 itl_inference.py history.jsonl --pin "$head" --via \
  00000000000000000000000000000004 00000000000000000000000000000002
```

Yes. The measurements appear in `both`. Follow `toward_handoff` from 01 to 02,
then `toward_target` from 02 to 04. Follow `toward_target` directly from 01
and you get 01 → 03 → 04, through the draft. The same audit can depend on
02 indirectly through 03 as well. The second route tells you that removing
one handoff alone need not isolate a worker from a particular source.

Call `index.via(target, handoff, hold=[])` for this partition in Python.
`through_only` lists inputs whose recorded paths to the target all pass through
the handoff. `bypass_only` lists inputs whose paths all avoid it. The two named
records are distinct and excluded from these lists and from `both`. An unreachable
handoff gives `reached=false` and contributes no ancestry. A reached opaque or
missing handoff has a path to the target but exposes no sources. The same holds,
boundaries and tie breaking apply as for origins. Check the direct links at each
hop for the basis. A path through a selection rule may explain dispatch alone.
The graph cannot tell you what a worker would reconstruct with different inputs.

## Which sources can bypass a handoff?

Compare several routes at once. In the demo, can the measurements (01)
reach the audit (04) and chart (05) through the draft (03)? What if a
worker kept the editing session (02) fixed?

```sh
source_id=00000000000000000000000000000001
session=00000000000000000000000000000002
draft=00000000000000000000000000000003
python3 itl_inference.py history.jsonl --pin "$head" \
  --bypass "$source_id" "$draft" 00000000000000000000000000000004 \
  --bypass "$source_id" "$draft" 00000000000000000000000000000005 \
  --hold "$session"
```

With the session fixed, the audit still has the route through the draft.
The chart still gets the measurements directly. Remove the hold and the
audit has both routes. Use `--via TARGET HANDOFF` for the individual
hops and boundary records behind a comparison.

Call `index.bypass([(source, handoff, target), ...], hold=[])` for the
same check in Python. The `comparisons` list preserves query order and
repeated triples. A row has `through=true` if some recorded path crosses
the handoff and `bypass=true` if some recorded path avoids it. Two false
values mean there is no visible path under these assumptions. Check the
capture gaps before drawing a conclusion. An observed dependency says
nothing about which information influenced the worker.

Supply at least one triple of distinct IDs. Holds must be unique, present
and separate from all handoffs and targets. A held, opaque or missing source
can still have recorded links to later observations. Tracing stops there.
By default the native index shares calculations across 64 triples at a time. Group
queries on related histories together to take advantage of shared paths.

## How many sources reach each target both ways?

To check the same source list against many handoffs, send the sources
once per batch. This example checks two sources against both the audit
and the chart. Run it from the demo directory above.

```sh
python3 - "$head" <<'PY'
import sys
from itl_inference import Ledger

with open("history.jsonl", "rb") as f:
    h = Ledger.read(f, expected=sys.argv[1])
measures, session, draft, audit, chart = [f"{n:032x}" for n in range(1, 6)]
with h.native() as index:
    rows = index.handoffs([measures, session], [(draft, audit), (draft, chart)])["comparisons"]
    for row in rows:
        print(row["target"], row["counts"], row["examples"])
    source = rows[0]["examples"]["both"]
    print(index.bypass([(source, draft, audit)], witnesses=True))
PY
```

The measurements reach the audit both through the draft and around
it. The chart has only paths around the draft. Each pair is in
`(handoff, target)` order. Its counts partition the distinct supplied
sources into `through_only`, `bypass_only`, `both` and `neither`. Each
nonempty group gives its first source in input order. A `neither`
result means no visible path under the query assumptions. Inspect
`index.via(target, handoff)` for gaps and other stopping points.

Supply at least one source and one pair. Keep sources separate from
all handoff and target IDs. The result preserves pair order and repeats.
The same `hold` and `exclude_labels` options apply as for `bypass`.
Use them again when requesting paths. The native index groups up to 64 distinct pairs per
backward search. Keep pairs with shared ancestors together to reduce
repeated work. Requests split into
bounded batches along either dimension. The reader keeps one row per
pair even when a source list would generate millions of triples.

## How did the source get there?

The audit has two routes. Which one relies on the conversation?
Ask for the paths in the same demo inventory.

```sh
python3 itl_inference.py history.jsonl --pin "$head" --witnesses \
  --bypass 00000000000000000000000000000001 \
           00000000000000000000000000000003 \
           00000000000000000000000000000004
```

| Path | IDs from source to audit | Evidence on the two hops |
|---|---|---|
| Through the draft | 01 → 03 → 04 | declared file → declared file |
| Around the draft | 01 → 02 → 04 | declared file → conversation predecessor |

In Python, call `index.bypass(triples, witnesses=True)`. The extra fields
`through_path` and `bypass_path` give one shortest path for each true
flag. Each hop has an entry in `through_labels` or `bypass_labels`, in
the same order. A false flag gives two empty lists. Ties favor the first
eligible dependency walking back from the target. To inspect the relation,
source record or byte span behind a hop, use `--show` on the ID it leads to.
The selected chain shows one way the recorded dependencies connect.
It leaves the worker's use of the information open.

The same holds and label exclusions apply at every hop. The index shares
a search across sources for each handoff and target in a batch. When
screening many cases, ask for flags first and request paths on the cases
you want to inspect. The output repeats the full path for every match.

## Which paths depend on a particular label?

Can the measurements still reach the audit if we follow only the declared
file inputs? In the demo, leave out the conversation links and any other
declared context.

```sh
python3 itl_inference.py history.jsonl --pin "$head" \
  --bypass "$source_id" "$draft" 00000000000000000000000000000004 \
  --exclude-label 'conversation predecessor' --exclude-label 'declared context'
```

The path through the draft survives. The path around it disappears. Replace
the last line with `--exclude-label 'declared file'` and both disappear.
Use `--show ID` to see the label in the third position of each link.

In Python, pass `exclude_labels=["dispatch control"]` to `index.bypass`,
`index.handoffs`, `index.via` or `index.origins` to try leaving out decisions that the
[Pelican reader](../../../loops/pelican-swarm-benchmark/board.md) recorded
as routing work. Each label matches the full evidence string, case included,
on dependency links at **every hop**. Two links to the same source can carry
different labels. If either survives, the source is still reachable from
that step. The answer echoes the distinct labels and lists in
`unmatched_labels` any absent from all dependencies at this revision.
Repeating the question after an append can pick up a previously absent label.
Other questions and refresh plans still see the full history.

Try the [Commons Pool example](../../../loops/java-formal-verification/pool-status.md#start-at-one-lookup)
in its own shell with the history and variables from that guide.

```sh
python3 "$reader" "$history" --pin "$head" --via 0-1-status status/diagnostic-54 \
  --exclude-label 'registration underlying the trial rule'
```

`plan-1` still appears in `both`. Follow `toward_handoff` and its first hop
has changed from the status record to `job-1`. The job produced the diagnostic
that supplied a field to the status record. Also exclude `source field` and the
plan moves to `bypass_only`. A path can survive even when the specific basis
for claiming a rule was supplied has gone. Inspect the prepared fields
separately before drawing that conclusion.

## Ask a different question

An application can append observations while a search is open. The reader validates each reference against
an earlier occurrence. Give a correction a new ID and link to the earlier row. Keep its observation time
separate from the time it describes. Preserve the original when an explanation changes.

```python
from itl_inference import Ledger, pin

h = Ledger()
h.add("rule", "document", "local fixture", facts={"text": "Check the registration first."})
h.add("short", "memory", "summary tool v1", facts={"text": "Check the registration"},
      links=[("span", "rule", "preserved prefix", [0, 0, 22])], mode="derived")
watch = h.search("attempt", "model", "eq", "one")
before = watch.answer()
h.add("try", "attempt", "fixture request", facts={"model": "one", "capture": "complete"},
      links=[("included", "short", "request item 0")])
after = watch.answer()
print(after, h.trace("try"))
with h.native() as engine:
    print(engine.plan(["rule"]))
    print(engine.plan(["rule"], hold=["short"]))
with h.history(["try"]) as graph:
    print(graph.fork(["rule"]).verify().status("try"))
```

A span compares nonempty UTF-8 bytes at source offset, destination offset and length. Equality says
nothing about meaning. The direct inclusion here is only `short`. The path also shows `rule`.
Record a span only if both texts may travel with the review. Otherwise use a declared source link.
Represent each context revision explicitly and give each attempt, retry, result, action and check its own
occurrence where separately observed. The same representation may arrive more than once.
Use an ordered list of links with the evidence for each route.

| Link | What the observer claims |
|---|---|
| available, selected | Stored or retrieved. Neither implies delivery. |
| included | Direct item in a captured request, in order. A reference can be the entire item. |
| from, span | A transformation names a source or retains checked bytes. |
| uses | A recorded dependency, including a local declaration. |
| previous, retry, references, cites | A relationship worth following, without a refresh dependency. |

An attempt's `facts.capture` is complete, partial, reference, prepared or unavailable. Empty inclusion
under partial capture only describes the observed portion. Prepared and unavailable return null.
`trace` follows included, from, span and uses. Inspect each linked row's basis. Its `later` list
contains direct subsequent links in this inventory, even citations and rejected retries.
Use `Ledger.rows()` for other joins, filters and domain checks. Code comes from the reader.
Nothing in the inventory chooses a command, file to open, module, model or evaluator.

Native refresh follows those four dependency types. A derived calculation can be reconsidered,
an external step requires new work, an opaque step lacks a recipe and a gap lacks evidence.
The default is external. A join on a reachable path can still need another parent's return.
The plan lists the first stops along each path and performs no work. Holding a representation cuts
that path under an explicit assumption. The ordinary History projection follows dependencies beyond
such stops for [downstream impact and selective sharing](README.md#send-one-question-without-sending-your-history).
It treats each row as one unit, including an invocation's outcome. Use History.local for
time-sensitive picks and file substitution on a journal.

## Explain one stop

When a large plan stops at a decision, add `--explain ID` to the same `--edit` command.
In the example above, `engine.explain(["rule"], "try")` inside the native context gives the
rule, the short memory and the attempt. Each step includes its source and the direct links
that support the hop. Any parallel links between those two observations stay visible.
With `hold=["short"]` the path to the attempt is empty. The path to the held memory still ends there.
An empty path describes this edit, cut and set of recorded dependencies.
It says nothing about unobserved influences.

The engine returns one shortest path. Ties prefer the earlier edit in the supplied list, then the
most recently appended child at the first difference. It never walks through an external, opaque,
missing or held step unless the step itself is a supplied edit. Use `trace` for the full recorded ancestry.

## Check many decisions together

Use `--edit rule --routes short try` or call `engine.routes(["rule"], ["short", "try"])` on the example
above. The result includes `parents` equal to `{"rule": null, "short": "rule", "try": "short"}`.
Follow a target back to a null parent to reach its edit. Common steps appear once.
Holding `short` leaves it in the tree and puts `try` in `unreached`. Repeated target IDs count once.
No record beyond the current revision can enter the result. Use `--explain` for the supporting
links and source of a particular path.

## Challenge a selection

```python
from io import BytesIO

packet = h.review(after["question"], reviewer="editor", cites=[["short", "text"]],
                  interpretation="The missing condition may matter.",
                  challenge="The worker might have retrieved the original.",
                  experiment="Keep the task fixed and vary access to the original.")
peer = Ledger.read(BytesIO(h.export()), expected=h.revision)
print(peer.verify(packet, expected=pin(packet))["answer"])
print(peer.search("memory", "text", "contains", "first").answer())
```

Share **only permitted inventories**. They contain all rows, including exclusions, sources and text.
Pass both SHA-256 pins independently. A pin checks bytes, never authorship or truth.
A return binds a reviewer, question, selection, field citations, paths, objection and experiment.
Use `--verify RETURN SHA256` beside the inventory, or write another return using `review`.
Only if advice is reused, call `h.advice(packet, expected=pin(packet))` at the reviewed head
and record the resulting ID as an input of that later attempt.

Each `itl-selection/v1` partitions the named kind through the indicated observation count.
`eq` compares typed JSON values, `ge` compares numbers, and `contains` searches literal text.
Absent and null fields, declared gaps and unsuitable operands stay unknown. A live search tests only
the appended suffix on update. Materializing an answer copies its groups. Earlier returned answers
remain independent. Store a prefix with `h.write(stream)` and its revision to reopen that head.
The reader expects canonical JSON lines in order and retains one copy of each line in memory.
For very large histories split at independent sessions or use a bounded window with explicit missing inputs.

## Count one outcome per case

Export both modules with `itl python --inference DIR` and `itl python --questions DIR`.
The following program works in that directory without Git. Try the same calculation
with a checked inventory from `Ledger.read(stream, expected=pin)`.

```python
from itl_inference import Ledger
from itl_questions import evaluate, compare_frequency

h = Ledger()
h.add("job-a", "result", "receipt#1", facts=dict(task="a", status="failed", exit=0))
h.add("job-b", "result", "receipt#2", facts=dict(task="b", status="passed", exit=0))
spec = dict(schema="itl-frequency/v1", title="Which tasks need review?", operation="frequency",
            input="default", question=dict(kind="result", by=["task"], where={}, measure="status"),
            expected=["passed"], context=["exit"], examples=["a"], roster=["a", "b", "c"],
            assumptions="One passed receipt per scheduled task.")
first = evaluate(h, spec, {})
print(first["distribution"], first["unresolved_ids"])  # c has no receipt
alt = dict(spec, question=dict(spec["question"], measure="exit"), expected=[0], context=["status"],
           assumptions="A zero exit code suffices.")
print(compare_frequency(first, evaluate(h, alt, {}))["cleared"])  # a
```

The counts describe the selected records. An expected response can still be wrong.
If two rows share a task ID, both stay visible and the task is unresolved. Choose
which retry to use in the domain reader and record how you chose it.
See [the batch example](../../../.itl/examples/batches/README.md) for the underlying distinction.

To match cases across different record IDs, supply the same fields in order
on both inputs. For several fields use `itl-frequency/v2`. Both
`h.readings` and `evaluate` use the [ordered study](#compare-two-ordered-studies)
convention. A single field holds the string ID directly. Several fields
form a compact JSON array encoded as a string. Use `case_id` for roster
entries, examples and lookups. It keeps typed values such as 0 and false
distinct. Missing components leave the observation in `unknown`.

```python
from itl_inference import case_id

h = Ledger()
h.add("run-1", "result", "ticket#1", facts=dict(task="a", build=3, status="passed", exit=0))
key = case_id("a", 3)
trial = dict(spec, schema="itl-frequency/v2", question=dict(spec["question"], by=["task", "build"]),
             examples=[key], roster=[key, case_id("b", 3)])
print(evaluate(h, trial, {})["cases"][key])
```

`compare_frequency(left, right)["both_expected"]` counts cases meeting
the expectation in both readings. When **both** the input and question
changed, [run all four readings](../../../.itl/examples/ballots/check.py)
before attributing the difference to a new rule.

For a custom calculation, `h.readings(**spec["question"], context=spec["context"])` returns
groups of cited measurements, known exclusions and records with unknown membership.
This low-level call reads the recorded fields as they stand. The catalog evaluator
additionally checks whole-choice previews and applies the planned roster and expectations.
Use `evaluate` when comparing with a catalog answer. Review a useful declaration by
saving its JSON under `.itl/projects/<project>/questions/` or the shared `.itl/questions/`.

### Check selected cases

Continue the example above. A reviewer can keep expectations in any
layout. Inspect the proposed readings independently before keeping them.

```python
from itl_questions import case_examples, check_examples

examples = case_examples(h, spec, ["a", "c"])
print(examples["cases"])  # one failure and one missing receipt
for row in check_examples(h, alt, examples):
    if row["status"] != "ok":
        print(row["case"], row["expected"], row["actual"])
```

Each call evaluates the whole question once on the checked ledger.
Only selected case readings enter the examples. The inventory pin must
match. The reviewed question may change. Outcomes compare as typed JSON
and an absent case always fails. A change to the explanation of a gap
can fail even when the class stays the same. A passing sample says
nothing about unselected cases or the correctness of the original source.

For a support question, export `itl_support` too. Pass
`view={"without": ["1326"]}` or `view={"without_origin": ["A"]}`
to `case_examples` for one hypothetical view. For the [CLI format](../cli/README.md#keep-examples-that-can-fail)
the returned object goes under `examples` beside the qualified question
ID, project and fixture input. A reviewer can supply separately derived
expectations in the same format.

### Compare two fields on one record

Use a v2 frequency question when a record carries both observations.
For example, a desk might ask whether two supervisors agreed.

```python
from itl_inference import Ledger
from itl_questions import evaluate

h = Ledger()
h.add("one", "reading", "sheet#2", facts={"verdict": "Y", "second": "N"})
h.add("two", "reading", "sheet#3", facts={"verdict": "Y"}, gaps={"second": "not selected"})
q = dict(kind="reading", by="observation", where={}, measure="verdict", same_as="second")
spec = dict(schema="itl-frequency/v2", title="Agreement?", operation="frequency",
            question=q, expected=[True], assumptions="Require both ratings.",
            input="default", examples=["one", "two"])
answer = evaluate(h, spec, {})
assert answer["unexpected_ids"] == ["one"]
assert answer["cases"]["two"]["records"][0]["gaps"] == {"second": "not selected"}
```

For a custom rule, `h.readings(**q)["groups"]` keeps each record's
`values`, any `gaps` and the comparison `value` (true, false or null).
Equality uses canonical JSON. Objects ignore key order, arrays keep
order and booleans differ from numbers. Null, absent fields and opaque
or gap records cannot establish agreement. The catalog also requires
a complete `choice` on either side. Keep both measurements out of
case keys and filters. Only one matching record per case can settle
the question. See the [scorecard](../../../.itl/examples/roundtable/README.md)
for a check against the public source.

### Compare a field across a recorded link

A turn can be its own case. Use `by="observation"` for the ledger ID,
or `by=["observation"]` to group by a fact literally named `observation`.
The optional `matches` rule compares against one field on an earlier record.

```python
from itl_inference import Ledger
from itl_questions import evaluate, fields, linked_fields

h = Ledger()
h.add("plan", "design", "plan#1", facts={"target": 0})
h.add("check", "result", "receipt#1", facts={"exit": 3},
      links=[("references", "plan", "appendix"), ("uses", "plan", "target")])
q = dict(kind="result", by="observation", where={}, measure="exit",
         matches=dict(relation="uses", label="target", field="target"))
spec = dict(schema="itl-frequency/v1", operation="frequency", title="Did the exit match?",
            question=q, input="default", expected=[True], examples=["check"],
            assumptions="Compare one result to one planned exit.")
print(fields(h)["result"]["links"])
answer = evaluate(h, spec, {})
records = answer["cases"]["check"]["records"]
print(records[0]["observed"], records[0]["links"], records[0]["value"])  # 3, position 1, False
print(linked_fields(answer, records)["plan"])  # target 0 and its source
```

The result contains a shared `linked` table. Every matching occurrence retains
its zero-based position and ID. Only a unique link from a visible record gets
a `compared_to` ID. Repeated links to the same record still prevent a unique
comparison. Missing fields, nulls, incomplete choices and gap or opaque records
leave the result unresolved. Otherwise equality compares canonical JSON,
so `false` and `0` differ even inside arrays. Expectations must be booleans.

The reader checks direct links only. A citation may qualify for this comparison
without extending a dependency path. In a `QuestionIndex` lookup,
`consulted_by` lists the cases that actually used the selected ID as the
linked record, including attempts to read a missing value. Other matching
records may only have a path from it. When comparing saved answers, the
`linked` difference can change even if the equality outcome stays fixed.

For a custom check, `h.readings(**q)` returns groups and the same linked
table before the catalog's choice-preview rule. A Python caller may supply
`prepare`, a function returning a qualified row given a fresh decoded row.
Keep it deterministic. A shared linked source is read once per scan.
A declaration cannot supply a function. [Try a larger example](../../../.itl/tests/measure_links.py).

### Group those cases again without reading the inventory

```python
from itl_questions import breakdown

by_exit = breakdown(first, ["exit"])
group, missing = by_exit["groups"]
print(group["key"], group["counts"], group["distribution"])  # [0], one pass and one failure
print(missing["ids"], by_exit["unassigned"])                 # c has no record
grouped = evaluate(h, spec, {"group_by": ["exit"]})
assert grouped["breakdown"] == by_exit
```

Pass the result of a calculation or a verified replay to `breakdown`. It
uses the cited context and outcome buckets already in that reading. It
does no verification itself. Keep a useful breakdown with
`dict(spec, group_by=["exit"])` or supply a list of fields at invocation
time to replace the default. [CLI example](../cli/README.md#count-outcomes-by-group)

Each group has a list of key values in field order. The key is null for
unassigned cases, with an explanation per case in `unassigned`. Duplicates
can agree on a group without yielding a single outcome. Type distinctions
also apply to structured context. Group and case order follow the first
appearance in the roster. The distribution lists only observed values,
in the full answer's bucket order. Each case occurs in just one group's
`ids`. To see its evidence, read `first["cases"][case_id]`.

`compare_frequency` aligns identical ordered fields. A group records
members entering or leaving, including additions to and removals from the
roster. `moved` covers only cases present on both sides. `reclassified`
covers changing state within the same group, including a gain or loss of
resolution. With different fields the group comparison is unavailable
and both summaries remain accessible. The overall comparison still runs.
A crossed study checks group changes on each side of the four-way comparison.

## Did two rules select the same records?

A menu can change order between requests. Count how often the third option was
chosen and how often the coverage report was chosen. Equal totals can conceal
a complete change of evidence. Start with one observation per lookup.

```python
from itl_inference import Ledger

h = Ledger()
for key, letter, route in [("x", "C", "evidence"), ("y", "A", "coverage")]:
    h.add(key, "lookup", "example", facts=dict(item=26, letter=letter, route=route))

watch = h.watch_overlap(kind="lookup", by=["item"],
                        left=dict(field="letter", op="eq", value="C"),
                        right=dict(field="route", op="eq", value="coverage"))
print(watch.summary()["cases"])
case = watch.case(dict(item=26))
print(case["status"], case["examples"])
```

Here `equal_count` means equal totals with **different IDs**. Only `x` meets
the left rule and only `y` meets the right rule. Use `h.trace("x")` to check
the evidence. A case with exactly the same IDs on both sides is `same`, even
when both selections are empty. Other complete cases have `different_count`.
Any missing or invalid comparison makes that case `unresolved`. A missing
observation can only be counted if the history includes a record for that gap.

Both rules accept the same `eq`, `ge` and `contains` operations as `h.search`.
Pass an optional `where` dictionary for exact filters on the shared population.
The summary counts cases by status and observations by `both`, `left_only`,
`right_only`, `neither` and `unresolved`. The first ID in each occupied
category appears under `examples`. After appends, the watch reads new rows
of the selected kind and updates the affected groups. Previous answers stay
unchanged. Use `case` to inspect both decisions and gap reasons for each ID,
or `answer()` to see all groups, known exclusions and rows with unknown case
or filter fields. Those unknown rows sit outside all group counts.

The installed reader takes the same JSON with `--overlap`. Add `--counts`
for the summary. Save the query in a review draft's `question` to let
another reader challenge either rule. In a discussion, a change from
left only to right only is a changed observation even if the group
totals agree. Membership comparisons are per observation ID.

```sh
q='{"kind":"lookup","by":["item"],"left":{"field":"letter","op":"eq","value":"C"},"right":{"field":"route","op":"eq","value":"coverage"}}'
python3 itl_inference.py history.jsonl --pin "$head" --overlap "$q" --counts
```

## Which groups have all their inputs?

An editor can read a draft once the author replies. A panel also needs a critic.
Declare both rules before any replies arrive.

```python
from itl_inference import Ledger

h = Ledger()
q = dict(kind="reply", modes=["external"], field="vote",
         groups={"editor": ["author"], "panel": ["author", "critic"]})
w = h.watch_requirements(**q)
print(w.case("panel")["absent"])  # ['author', 'critic']
h.add("author", "reply", "ledger:1", facts={"vote": "no"})
print(w.answer()["ready"])        # ['editor']
h.add("critic", "reply", "ledger:2", mode="gap", gaps={"vote": "timeout"})
print(w.case("panel")["unknown"]) # {'critic': 'timeout'}
```

A negative vote still counts as a returned vote. Add `value="yes"` to require
that exact typed JSON value. Omit `field` and `value` to check only kind and
mode. Each group needs a nonempty list of distinct observation IDs.
Shared inputs count once across the inventory. An ID that never appeared
is `absent`. A different kind is `excluded`. A gap or opaque observation
outside the allowed modes is `unknown`. Other disallowed modes are
`excluded`. Among accepted rows, null or missing fields are `unknown`
and mismatched values are `excluded`. Inspect `h[id]` for the source.
Only named IDs enter this calculation. Readiness describes the proposed rule.
No action, delivery or permission follows from it.

After the first update, `w.summary()` returns counts and pins without copying
the lists. Each update probes required IDs or scans newly appended IDs,
whichever set is smaller. It decodes only new relevant rows.
`w.answer()` reproduces `h.requirements(**q)` with the question and all IDs.
Use `h.review(q, ...)` to share an assessment. If a correction arrives with
a new ID, change the question to cite it. Keep the previous answer pinned.

For the installed reader, put the question in a JSON file. Large groups
can use the same command as small ones. Omit `--counts` for the input IDs.

```sh
python3 "$reader" "$history" --pin "$head" --requirements rule.json --counts
```

For example, on the Pool history below, ask about the three expected
recommendations after the missing lookup.

```json
{"kind":"reading","modes":["derived"],"field":"parent","groups":{"lookup":["reading/0-5-selected","reading/0-5-repeat","reading/0-5-status"]}}
```

The [Caucus check](../../../loops/pelican-swarm-benchmark/caucus-study/requirements.py)
tests six ways of grouping replies and repeats each calculation with first
attempts alone. The [Pool reader](../../../loops/java-formal-verification/pool_status.py)
groups parent recommendations by the menus and models required for comparison.
Run both offline from the repository root.

```sh
python3 loops/pelican-swarm-benchmark/caucus-study/requirements.py
python3 loops/java-formal-verification/pool_status.py
```

## Compare matched cases

To ask whether the same reviewer requested a different record after the menu changed,
use the [Pool trial](../../../loops/java-formal-verification/pool-trial.md) inventory and run

```sh
python3 itl_inference.py "$history" --pin "$head" --pairs \
  '{"kind":"attempt","by":["item","model"],"arm":"view","left":"plain","right":"domain","measure":"route","where":{"stage":"ask"}}'
```

In Python use `h.pairs(**question)` with the same fields. Pass that question to `h.review` to bind
an assessment to the results. The calculation uses the stated key, with typed JSON equality.
Choose the key carefully. Identical labels from different jobs need not describe the same case.
Only a pair with one record on each side and two known measurements can be `same` or `changed`.
Missing sides, missing measurements and duplicate observations stay `unresolved` with their IDs.
Definite mismatches go to `excluded` and gaps in filters or keys to `unknown`. The population
is the named kind. A case absent from both arms needs an independent roster to be detected.
These counts make no assumption that the setting caused a difference.

### Follow a changing comparison

Use a running query to avoid a fresh pass over the inventory. For example, try this on the
[Pelican scorecard](../../../loops/pelican-swarm-benchmark/roundtable.md). The same methods
work on a growing ledger. A pair becomes unresolved if a second observation arrives on
a side already counted. An earlier snapshot still describes the original evidence.

```python
from itl_inference import Ledger

with open("history.jsonl", "rb") as stream:
    h = Ledger.read(stream, expected=head)
watch = h.watch_pairs(kind="reading", by=["case"], arm="arm",
                      left="real", right="repeat", measure="verdict")
print(watch.summary())
print(watch.directions())
print(watch.case({"case": "pitch-001"}))
before = watch.answer()
```

Each call incorporates new observations. `update()` returns the number of inventory rows
covered since the previous update. The index decodes rows of the selected kind only.
`summary()` reports counts of cases and separate counts of excluded and unknown observations.
For a short table append `--directions` to the `--pairs` command above. The same calculation
is available as `directions()`. Read each row from the left value to the right value. For instance,
among the [Pool lookups](../../../loops/java-formal-verification/pool-trial.md) four shifted from
plan to replay. A count of changes alone loses that distinction. Only resolved pairs enter
the table. Other counts remain in the summary. The first call indexes occupied cells.
Later updates can retract an earlier count if a duplicate arrives. Choose a categorical field
for a short answer. A measure with unique values can produce one row per case.

`case(key)` returns one group or None when neither side has a known key in scope.
`answer()` copies every group, exclusion and gap for a stable result equivalent to
`h.pairs(**question)`. Keep a watch only for a comparison that will be reused. It retains
the selected measurements and IDs in memory. For independent shards, use complete cases per
shard or reconcile by full case identity before counting.

### Could missing observations reverse the comparison?

Choose an outcome and count its occurrences on the right minus the
left. For the [Pool status study](../../../loops/java-formal-verification/pool-status.md),
compare requests for `replay` under two menus. Run from the repository
root with a new history file.

```sh
python3 loops/java-formal-verification/pool_status.py --history pool.jsonl
python3 core/engine/python/itl_inference.py pool.jsonl \
  --pin ec5b62aeee299777da7488249c9c17e43c3fb11c646e1433ef6a585dfe2646ae \
  --pairs '{"kind":"lookup","by":["item","model","order"],"arm":"view","left":"plain","right":"domain","measure":"route"}' \
  --bounds '"replay"'
```

In ten complete pairs, six domain menus and zero plain menus led
to a replay request. Across all 18 pairs the difference could be
as small as zero or as large as 14. Six pairs lack both replies.
On the other two incomplete pairs, one domain menu already has
a replay request and one plain menu has a different request. Each
can contribute zero or one. A tie remains possible.

```python
watch = h.watch_pairs(kind="lookup", by=["item", "model", "order"],
                      arm="view", left="plain", right="domain", measure="route")
result = watch.bounds("replay")
print(result["complete"])  # cases, left, right, net
print(result["low"], result["high"])
for cell in result["cells"]:
    print(cell["left"], cell["right"], cell["cases"], watch.case(cell["example"]))
```

Each measured side is a `match` or `other` by typed JSON equality.
Choose any non-null JSON value. For each `absent`, `gap` or `duplicate`
side, the calculation allows either outcome independently. A measured
partner stays fixed. The range describes possible counts under those
assumptions. It gives no probabilities. Only cases with at least one
in-scope key enter the range. Inspect `unknown` and `excluded` separately
with `watch.answer()`. An entirely unrecorded case needs a roster.

The watch keeps an index for the last requested outcome. A new
observation updates its own case, including when a duplicate
invalidates an earlier example. Prior results stay frozen.

## Did the same input get different answers?

To [keep this question in a catalog](../cli/README.md#did-repeated-observations-agree),
use `--repeats` with a case key. The equivalent Python on a checked Pool
ledger needs only the exported inference and questions modules.

```python
from itl_questions import evaluate
spec = dict(schema="itl-frequency/v2", title="Do recommendations agree?",
            operation="frequency", input="default", expected=[True], examples=[],
            assumptions="One case per model and prepared digest. Count all decisions.",
            question=dict(kind="attempt", by=["model", "prepared"], measure="parent",
                          where={"stage": "decide"}, repeats="all"))
answer = evaluate(h, spec, {})
print(answer["counts"], answer["repeats"]["pairs"])
for key in answer["unexpected_ids"]:
    print(key, answer["cases"][key]["repeats"]["first_change"])
```

`itl_inference.repeat_summary(records)` accepts a sequence of readings
with `id` and `value` from one case. It returns the counts of measured
and missing values, the first disagreeing IDs and unordered pair counts.
It keeps one frequency per distinct measured value. The question applies
the same choice preview checks as other frequency questions before counting.
It accepts a contradiction despite gaps and requires two or more records
with no gaps for agreement. For two matching values and one gap, the watch
below says the measured values are the same. The question abstains.
Neither calculation establishes independent attempts.

Group repeated attempts by the fields that identify the input. A case
can have any number of observations. For example, use the
[Pool status study](../../../loops/java-formal-verification/pool-status.md)
to find decisions on the same prepared request and model. Run from
the repository root with a new output path.

```sh
history="$HOME/pool-repeats.jsonl"
python3 loops/java-formal-verification/pool_status.py --history "$history"
python3 core/engine/python/itl_inference.py "$history" \
  --pin ec5b62aeee299777da7488249c9c17e43c3fb11c646e1433ef6a585dfe2646ae \
  --repeats '{"kind":"attempt","by":["model","prepared"],"where":{"stage":"decide"},"measure":"parent"}' \
  --counts
```

The 66 decisions form 30 groups. Eight have one decision. Of the 22
repeated requests, 21 give the same disposition every time. For the
remaining request, `2-4-selected` says refuted and `2-4-repeat` says
open. Inspect those IDs with `--compare`. Switch the measure to
`seen` and one group still disagrees. It is a different group.
Three readings say no, no and yes. That contributes one matching
pair and two conflicting pairs. Large groups carry more weight in
pair counts. For the 14 lookups that yielded no decisions, inspect
the planned slots in [the matched comparison](#compare-a-change-with-an-unchanged-repeat).

In Python, a Pelican reviewer can pool all readings of each distinct
manuscript within its story, including exact copies across revisions.

```python
q = dict(kind="petition-grade", by=["story", "identity"], measure="yes")
watch = h.watch_repeats(**q)
summary = watch.summary()
if summary["first_change"]:
    left, right = summary["first_change"]
    print(h.compare(left, right))
    row = h[left]["facts"]
    print(watch.case({key: row[key] for key in q["by"]}))
```

Choose the case key carefully. Pooling readers asks whether anyone
disagreed. Add `reader` to `by` to ask whether the same
reader seat returned different answers. The same text can come with different
questions. Even matching prepared bytes leave provider state unobserved.

| Field | Meaning |
|---|---|
| `cases` | Groups with zero (`empty`), one (`single`) or several known measurements. Several are `same` if all agree and `changed` if any disagree. |
| `pairs` | All unordered pairs within each group. A missing measurement makes only its own pairs `unresolved`. |
| `measured`, `gaps` | Counts of grouped observations with and without a known measurement. |
| `first_change` | First conflicting pair of observation IDs in ledger order, or null. |
| `excluded`, `unknown` | Definite filter mismatches and remaining observations with missing keys or filters. |

Values compare as typed JSON. False and zero differ. Null measurements
are gaps. The watch indexes each new observation of the chosen kind
once. It counts pairs from value frequencies and retains positions to
retrieve the records on demand. Use `where` to restrict the population,
such as `where={"round": 1}`. Omit `--counts` for the full
`itl-repeats/v1` snapshot with `groups`, exclusions and unknowns.
The same snapshot is available from `watch.answer()` or `h.repeats(**q)`.
Pass `q` to `h.review` to share the evidence for your interpretation.

## Compare two ordered studies

Export `--inference` and `--questions` to the same private directory.
With those modules on your Python path and the [Java sample](../../../.itl/README.md)
under the current directory, compare two measures with the evidence fixed.

```python
from pathlib import Path
from itl_inference import Ledger, decode
from itl_questions import evaluate, compare_patterns

root = Path(".itl/projects/java")
with (root / "fixtures/pool.jsonl").open("rb") as stream:
    h = Ledger.read(stream, expected="ec5b62aeee299777da7488249c9c17e43c3fb11c646e1433ef6a585dfe2646ae")
review = decode((root / "questions/review.json").read_bytes())
reports = decode((root / "questions/reports.json").read_bytes())
before = evaluate(h, review, {})
after = evaluate(h, reports, {})
delta = compare_patterns(before, after, left_spec=review, right_spec=reports)
for pair in delta["pairs"]:
    if pair["before"] and pair["after"]:
        print(pair["left"], pair["right"], pair["became_different"], pair["became_equal"])
for reading in delta["details"]["1-3-ask"]["after"]["status"]:
    print(reading, h[reading["id"]]["source"])
```

Pass the two resolved declarations because v1 readings alone lack the kind,
case field and arm field. The caller owns the identity mapping. `gained` and
`lost` report resolution changes among shared cases. An added or removed pair
has a null side. The result keeps the first study's order followed by additions.
Plain `evaluate` results leave `same.inventory` unknown. To include a checked
revision, supply `dict(before, revision=h.revision)` and the equivalent for the
other answer at its own cutoff. The CLI replays and checks both automatically.

For an ad hoc calculation, `h.pattern_readings(**review["question"])` groups
measurements under `groups[case][arm]` and returns exclusions and unknown keys.
This low-level operation reads the field as recorded. Use `evaluate` to apply the
whole-choice preview rule, planned roster, declared order and requested pairs.

## Keep distinct readers on the same case

With the [Access inventory](../../../.itl/examples/readers/README.md) open
as `h`, use its recorded field names. Inspect values only for fields
you are permitted to display. The checked catalog path uses the same
operations.

```python
from itl_inference import case_id
from itl_questions import record_fields, field_values, preview_pair, evaluate, compare_patterns

detail = record_fields(h, "access/pitch-009-Luna-bundled")
print(detail["record"]["links"], detail["sources"])
print(field_values(h, "access", "arm", where={"first": "peer"}))
spec = dict(schema="itl-inference-study/v2", title="Different verdicts?",
            operation="patterns", assumptions="One public rating per side for each pitch and model.",
            question=dict(kind="access", by=["case", "model"], where={},
                          arm="arm", arms=["bundled", "separate"], measure="verdict"),
            measures=["verdict", "shown"], compare=[["bundled", "separate"]],
            examples=[case_id("pitch-009", "Luna")])
print(preview_pair(h, spec))
a = evaluate(h, spec, {})
b = evaluate(h, spec, {"measure": "shown"})
pair, = compare_patterns(a, b, left_spec=spec, right_spec=spec)["pairs"]
print(len(pair["both_different"]), len(pair["became_equal"]))  # 26 and 91
print(a["cases"][case_id("pitch-009", "Luna")])
```

`record_fields` reads just one observation and its direct parents.
Each distinct parent contributes its source, kind and mode once.
Repeated links retain their positions. The returned record is a fresh
copy with incomplete choices represented as gaps. This reads the intact
inventory. For a hypothetical withdrawal use the
[support profile](support.md#inspect-a-plan).

`field_values` uses the whole-choice rule and distinguishes missing
values from unknown filters. `preview_pair` checks a single observed
pair before adding any roster. V2 carries the effective selection and
assumptions in the result. The declaration supplies the ordered fields
in `by`. A single key must be a nonblank string. For multiple fields
`case_id(*parts)` encodes the non-null JSON values as one canonical
array string. Use it for planned roster IDs, examples and lookups.
It distinguishes `false` from `0` and preserves separators inside names.
A comparison requires the same fields in the same order. A changed
filter can remove cases from an observed roster or leave missing slots
on a fixed one.

For a lower-level scan, `h.value_counts(kind, field, where=...)` uses
raw values. `h.pattern_readings(**spec["question"], also="shown")`
adds a second set of groups under `also` with the same membership and
one traversal. Both accept `prepare`, a caller-supplied function returning
a qualified row from a fresh copy. In `value_counts` the measured field
and filters must each occur in the prepared facts or gaps of at least
one row of that kind. A preparation can derive a field or rename it.
The catalog shares the scan only
when both measures have the same preview rules. A saved declaration
cannot supply a function.

## Select whole cases by a named arm

The [rating example](../../../.itl/examples/readers/README.md#does-an-invalid-choice-count-as-a-skip)
tests how much it matters to distinguish an explicit skip from an
invalid lookup. With the same checked Access ledger as above, run

```python
from itl_questions import challenge

skip = dict(spec, title="Did the verdict change after an explicit skip?",
            question=dict(spec["question"], arms=["separate", "closed"]),
            assumptions="Only separate records with an explicit skip qualify.",
            compare=[["separate", "closed"]], measures=["verdict"],
            when={"separate": {"request": "skip"}}, examples=[case_id("pitch-019", "Luna")])
none = dict(skip, title="Did the verdict change without a reason shown?",
            assumptions="Include invalid choices if no reason was shown.",
            when={"separate": {"shown": "none"}})
report = challenge(h, skip, {}, none)
print(report["original"]["eligibility"]["counts"])  # 632 eligible
print(report["proposal"]["eligibility"]["counts"])  # 659 eligible
pair, = report["comparison"]["pairs"]
print(pair["entered"]["changed"])  # pitches 782, 827 and 847 for Haiku
```

The roster includes every candidate after observation filtering.
`eligibility.states` assigns each one `eligible`, `excluded` or
`unknown`. The last two remain inspectable in `cases` but do not
contribute to a pair's three outcome counts. All conditions apply
together. A known mismatch on a unique reading excludes the case.
Otherwise any missing field or missing or duplicate qualifying slot
makes eligibility unknown. Whole-choice limits apply to these fields too.

To ask about initial failures, set `when={"before": {"passed": False}}`
and include `passed` in `measures`. Put `before` first in every pair in
`compare`. A condition on a measured field is allowed only on that
common reference arm. The condition stays on `passed` when you switch to
a different measure. The template preview reports `missing` for the
observed roster and `eligible_missing` for the selected cases.
[Check a worked example](../../../.itl/examples/clocks/README.md#did-another-method-meet-the-deadline).

In a comparison, `eligibility.transitions` lists changes among shared
roster IDs. Each shared ordered pair breaks out the results for those
that `entered` or `left_eligible`. Additions to the roster itself are
still separate. In a crossed comparison `unknown` means missing
eligibility evidence, `unresolved` means an eligible comparison lacks
a value and null means outside the roster.

For a custom policy, `h.pattern_readings(**skip["question"],
arm_context={"separate": ["request"]})` supplies `context` and
`context_gaps` on just the requested records. It leaves classification
to you. The installed reader can reuse a scan for different accepted
values of the same fields. The question cannot supply Python code.

## Compare a change with an unchanged repeat

Did both originals agree before the variation gave a different answer?
For the [Commons Pool status study](../../../loops/java-formal-verification/pool-status.md)
run these commands in the repository root. Supply a new file path.

```sh
history="$HOME/pool-readings.jsonl"
python3 loops/java-formal-verification/pool_status.py --history "$history"
python3 core/engine/python/itl_inference.py "$history" \
  --pin ec5b62aeee299777da7488249c9c17e43c3fb11c646e1433ef6a585dfe2646ae \
  --patterns '{"kind":"reading","by":["lookup"],"arm":"arm","arms":["selected","repeat","status"],"measure":"parent"}' \
  --directions
```

Read the values in the requested order. Three lookups returned
`refuted, refuted, open`. One returned `refuted, open, open`. The latter
changed on a repeat even before considering the status condition. Fourteen of
36 lookups lack complete readings. Omit `--directions` to see individual IDs,
including `reading/2-4-selected` under lookup `2-4-ask`.

The same question works with `h.patterns(**question)`, `h.review` and
`h.watch_patterns(**question)`. The watch supports the same operations as
the two-condition watch. The `arms` field takes two or more distinct names.
Its order defines the columns, independently of observation or dispatch order.
Each group's `slots` maps names to lists of occurrences. An absent name means
no occurrence. Missing measurements, missing conditions and duplicates leave
the group unresolved. Only complete groups contribute to joint counts.
Measurements compare as typed JSON, so false and zero differ. As with pairs,
a group absent from every condition needs an independent roster.

### Which cases accounted for the change?

Replace `--directions` with `--strata view` in the Pool command.
All six changes were in the domain view. There were eleven complete
lookups and seven unresolved in each view. One of the six changed
even on a repeated request. Try `--strata seen` instead. Two lookups
have conflicting findings alongside three identical recommendations.

```python
watch = h.watch_patterns(kind="reading", by=["lookup"], arm="arm",
                         arms=["selected", "repeat", "status"], measure="parent")
for row in watch.strata("view")["strata"]:
    print(row.get("value", row["state"]), row["status"], row["cases"])
    print(watch.case(row["example"]))
```

Both `--patterns` and `--pairs` support this summary. Match first,
then group outcomes by the requested field across all in-scope
observations of the case. A `known` value requires every occurrence
to supply the same typed value. Two distinct recorded values give
`conflict`, even if another occurrence lacks the field. Otherwise
a missing or null value gives `gap`. An absent arm leaves the
comparison unresolved, with the grouping based on the rows present.
A late duplicate can change the group and retract the earlier result.

Every row includes the earliest example by last observation order.
Resolved rows include the measured values in query order. The watch
keeps one grouping field at a time and updates only the affected
case on append. Changing the field rebuilds the grouping. Selecting
on an outcome or on a later assessment can describe a difference
without explaining what caused it.

### Why is a comparison unresolved?

Replace `--directions` above with `--coverage` to count cases by which
measurements are available. In Pool, 22 lookups have three measured
recommendations. All 14 unresolved lookups have three gaps. Start with
`0-5-ask`. Its first reading has the recorded reason `no valid choice`.
Follow the link to the lookup. The trial recorded a slot for every
planned reading, even when a failed lookup prevented all three calls.

```python
watch = h.watch_patterns(kind="reading", by=["lookup"], arm="arm",
                         arms=["selected", "repeat", "status"], measure="parent")
for row in watch.coverage()["coverage"]:
    print(row["pattern"], row["cases"], watch.case(row["example"]))
```

Read the labels in the requested order. **Absent** means there was no
observation in scope for that slot. A single occurrence is **measured**
if it has a non-null value or a **gap** otherwise. Two or more occurrences
always count as **duplicate**, even with equal values. Use the example
to inspect each occurrence and any recorded reason. Absence alone cannot
establish whether a call ran.

Each known case counts once. Excluded and unknown observations stay
separate. A case absent on every arm remains invisible. The optional
index keeps one entry per known case, sorting existing cases once when
first requested. A new occurrence updates only its case. Each example
is the earliest case to reach that pattern and still have it.

### Which answers stayed together?

Replace `--directions` in the command above with `--agreements` to
find repeated patterns even when each case has its own possible answers.
Each distinct measurement within a case gets the next number starting
at 1, in the requested order. For example, both `open, open, refuted`
and `refuted, refuted, open` give **1, 1, 2**. In Pool there are five
such cases. One other case already changed at the repeat and stayed
there (**1, 2, 2**). Sixteen agree throughout. Fourteen are unresolved.

```python
watch = h.watch_patterns(kind="reading", by=["lookup"], arm="arm",
                         arms=["selected", "repeat", "status"], measure="parent")
for row in watch.agreements()["agreements"]:
    print(row["pattern"], row["cases"], watch.case(row["example"]))
```

Each example identifies the earliest completed case that still qualifies.
Use its slot IDs to check the original requests. The numbers describe
equality alone. They carry no preference, and do not identify the reason
two decisions differed. Ask for `directions()` to retain the values.
The optional index keeps one entry per resolved case so that a late
duplicate can retract an example and expose the next one. Requesting
it on a watch with existing results sorts those cases once by completion.
After that only affected cases change.

### Did the two fields change together?

Were different decisions made on the same material? Did people who
disagreed on a finding still recommend the same action? Separate totals
cannot tell you whether the changes happened in the same cases.

Use `--joint-agreements seen` in place of `--directions` above.
The first pattern describes the recommendation (`parent`). The other
describes the finding (`seen`) on exactly those readings. In Pool six
lookups have varying recommendations with one consistent finding.
Two have varying findings and one consistent recommendation. Fourteen
agree on both. Another fourteen lack both measurements throughout.

```python
watch = h.watch_patterns(kind="reading", by=["lookup"], arm="arm",
                         arms=["selected", "repeat", "status"], measure="parent")
for row in watch.joint_agreements("seen")["joint"]:
    print(row["pattern"], row["other"], row["cases"])
    case = watch.case(row["example"])
    for arm, records in case["slots"].items():
        for record in records:
            print(arm, record, h[record["id"]]["facts"].get("seen"))
```

The two lists assign numbers **independently** in the requested arm
order. A pattern of `[1, 1, 2]` alongside `[1, 1, 1]` means the first
measurement changed only on the third reading while the other stayed
constant. It says nothing about equality between fields. A field can
be a text identity, input digest, choice or any other recorded JSON value.
A missing or null measurement gets `gap` in that list alone. An
`absent` or `duplicate` slot has that label in both lists. These labels
never consume a number. The headline case counts still apply to the
first measure. No observation in scope for any slot means no case.

The watch keeps one joint index for the latest second field. Changing
that field rebuilds the index. Each new observation updates only
the affected case. Examples use the same rule as coverage. Inspect
their sources before inferring that two equal fields establish a
shared request. In particular a retry may have changed the text.

### Would another measurement reverse the comparison?

An agreement pattern groups both `[true, false]` and `[false, true]`
under `[1, 2]`. To spot a reversal, count the actual values together.
Use a pattern watch in Python and name the extra measures in the
order you want them. For example, in the Pool history above, compare
the recommended disposition with the finding on the same readings.

```python
watch = h.watch_patterns(kind="reading", by=["lookup"], arm="arm",
                         arms=["selected", "repeat", "status"], measure="parent")
table = watch.sensitivity(["seen"])
for cell in table["cells"]:
    disposition, finding = cell["values"]
    print(cell["cases"], disposition, finding, cell["example"])
```

For the command line, add `--sensitivity seen` after `--patterns`
and its JSON question. Supply several field names to see how the
answers move together. The computation uses only observed values.

Two lookups had `open, open` and a different third disposition, with
three `no` findings. Which way did they move? In `3-2-ask` the third
recommendation was `established`. In `0-2-ask` it was `unknown`.
Fourteen lookups lacked both measures. Use `watch.case(cell["example"])`
to get the observation IDs and inspect each with `h[id]`.

Each cell counts cases with the same ordered values, preserving JSON
types. The first list in `values` gives the watched measure in arm
order. Each further list gives an additional field in the same order.
The names are in `table["measures"]`. For a comparison of two arms
with a second vote, `[[False, True], [True, False]]` records a reversal.
The caller decides what that means for the decision.

Each entry in `slots` describes one arm. A `single` observation can
have a missing or null field, shown as `None` for that measure alone.
An `absent` or `duplicate` slot has `None` for every measure. The usual
case totals refer to the watched measure alone. The watch indexes the
latest selection of additional fields. New observations update only
the affected cases and can replace the example, as in coverage. Use
fields with few distinct values to keep the table small.

### How often did two readers disagree?

Using the Pool history above, ask about the observation and the recommended
disposition separately. Run this from the repository root.

```sh
PYTHONPATH=core/engine/python python3 - "$history" <<'PY'
from itertools import combinations
import sys
from itl_inference import Ledger

with open(sys.argv[1], "rb") as stream:
    h = Ledger.read(stream, expected="ec5b62aeee299777da7488249c9c17e43c3fb11c646e1433ef6a585dfe2646ae")
arms = ["selected", "repeat", "status"]
for field in ("parent", "seen"):
    w = h.watch_patterns(kind="reading", by=["lookup"], arm="arm", arms=arms, measure=field)
    print(field, w.pairwise(combinations(arms, 2))["pairs"])
    print(w.case({"lookup": "0-3-ask"}))
print([h["0-3-" + arm]["facts"]["prepared"] for arm in arms])
PY
```

The three recommendations agree at `0-3-ask`. All three prepared inputs
had the same digest. The judgments on the highlighted observation were
**no, yes, no**. Across all 36 lookups, comparing selected with repeat
finds one split on each question. They occurred on different lookups.
Fourteen are unresolved for each pair.

Give `pairwise` one or more distinct pairs of condition names, such as
`[("selected", "repeat")]`. Each pair covers the whole pattern roster.
A missing, repeated or unmeasured slot makes only comparisons involving
that slot unresolved. Other slots may still disagree. The top-level
`cases` counts refer to the complete pattern. The `pairs` counts can
overlap. Use `case` or `answer` to inspect IDs and gaps. Verify shared
inputs separately. Equal measurements alone say nothing about input identity.

The watch keeps counters for the latest list of pairs. New observations
adjust only pairs involving the new slot. Changing the list recalculates
counts from the cases already on hand.

### Did the question matter more than the presentation order?

Ask one reader which of two stories a child could retell and which a
family would reread. Present both orders and repeat each request.
Record the identity of the chosen story in both orders. A choice of
position 1 points to a different story when you reverse the pair.

This invented reader always picks Elm for retelling and Ash for rereading.

```python
from itertools import product
from itl_inference import Ledger

h = Ledger()
factors = [
    dict(field="question", levels=["retell", "reread"]),
    dict(field="order", levels=["ab", "ba"]),
    dict(field="repeat", levels=["first", "again"]),
]
arms = ["/".join(levels) for levels in product(*(f["levels"] for f in factors))]
w = h.watch_patterns(kind="vote", by=["pair", "reader"], arm="slot", arms=arms, measure="book")
for i, slot in enumerate(arms):
    h.add(f"vote/{i}", "vote", "fixture",
          facts=dict(pair=9, reader="Lee", slot=slot, book="Elm" if i < 4 else "Ash"))
rows = w.crossed(factors)["factors"]
for row in rows:
    print(row["field"], row["edges"], row["cases"])
change = rows[0]["directions"][0]
print(change["slots"], change["ids"])
print(w.case(change["example"]))
```

There are four comparisons, or **edges**, per factor for this one case.
An edge changes one factor from its first to its second level while
holding the other levels fixed. All four question edges changed.
All four order edges and all four repeat edges agreed. The first
question edge goes from Elm at `vote/0` to Ash at `vote/4`. The
`directions` rows give counts and one example for each measured
transition, including equal values.

**Arm order defines the design.** Give each factor a distinct field name
and two distinct level names. Both `crossed` and `interaction` require one
arm per combination in product order, with the last factor varying fastest.
Keep the factors, levels, arms and any requested pairs in arrays.
The underlying pattern question includes the arms. Save the other choices
with it so their order survives a JSON round trip.

```python
from itl_inference import decode, encode, pin

pairs = [[arms[0], arms[4]], [arms[0], arms[1]]]
design = encode(dict(question=w.summary()["question"], factors=factors, pairs=pairs))
print(pin(design))
saved = decode(design)
reopened = h.watch_patterns(**saved["question"])
assert reopened.crossed(saved["factors"])["factors"] == rows
print(reopened.pairwise(saved["pairs"])["pairs"])
```

Sorting the keys of these objects preserves the comparison. Reordering
an array changes the design digest. Include any bounds or interaction
arguments when saving those questions too. A legacy dictionary of
several factors still uses its iteration order and raises a warning.
Sorting that dictionary may already have relabeled the comparisons.
Recover the intended order from the original design before converting it.
Check against the recorded inputs that each slot actually received its
intended treatment. For the repeat, check whether the requests were
identical. Multiple edges from the same case share evidence.

The top-level `cases` counts compare all slots. Each factor has a
separate count. A complete case is `changed` for that factor if any
of its edges changed. Otherwise it is `same`. Any absent, duplicate
or unmeasured slot makes the case `unresolved` for all factors. The edge counts keep
every comparison with two unambiguous measurements, even in those
cases. Use `w.coverage()` to distinguish the gaps and `w.answer()` for
exact IDs and exclusions.

The watch indexes cases by their ordered outcomes. New observations
update the affected cases. Each call counts edges once per distinct
outcome pattern, weighted by its case count. Categorical outcomes keep
this table small. Examples can change as evidence arrives.

The installed reader takes one `--factor` in order for each pair of
levels. For the example above save the inventory and question first.

```python
from pathlib import Path
from itl_inference import encode
Path("votes.jsonl").write_bytes(h.export())
Path("query.json").write_bytes(encode(w.summary()["question"]))
print(h.revision)
```

Set `revision` to that printed value, then run

```sh
python3 itl_inference.py votes.jsonl --pin "$revision" --patterns "$(cat query.json)" \
    --factor question retell reread --factor order ab ba --factor repeat first again
```

### Which factors could the missing replies reverse?

When comparing several factors, give `crossed` a non-null JSON outcome.
For example, try `w.crossed(factors, bounds="Ash")` above or append
`--bounds '"Ash"'` to the command. Changing the question added four
choices of Ash. Switching the order or repeating the request added zero.

For real observations, cross the two menus and two models from the
[Pool investigation](../../../loops/java-formal-verification/pool-status.md).
Run this from the repository root. Each lookup keeps a link to its
original record, including any gap.

```sh
PYTHONPATH=loops/java-formal-verification python3 - <<'PY'
from itertools import product
import pool_status

h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
factors = [dict(field="menu", levels=["plain", "domain"]),
           dict(field="model", levels=["claude-haiku-5-5", "gpt-6-luna"])]
arms = ["/".join(values) for values in product(*(f["levels"] for f in factors))]
for r in list(h.rows()):
    if r["kind"] != "lookup":
        continue
    f = r["facts"]
    h.add("slot/"+r["id"], "slot", "menu-by-model/v1", mode="derived",
          facts=dict(f, slot=f["view"]+"/"+f["model"]), gaps=r["gaps"],
          links=[("from", r["id"], "lookup")])
w = h.watch_patterns(kind="slot", by=["item", "order"], arm="slot", arms=arms, measure="route")
for row in w.crossed(factors, bounds="replay")["factors"]:
    b = row["bounds"]
    print(row["field"], b["complete"], b["low"], b["high"])
    for cell in b["cells"]:
        print(cell["left"], cell["right"], cell["edges"], cell["slots"], cell["example"])
PY
```

| Change | Complete edges out of 18 | Replay requests on complete edges | Possible change across all edges |
|---|---:|---:|---:|
| Plain → domain, same model | 10 | 0 → 6 | 0 to 14 |
| Haiku → Luna, same menu | 4 | 1 → 2 | −3 to 11 |

Missing replies could erase the menu difference and could reverse
the model difference. Try `w.case(cell["example"])` to inspect the
measurements, gaps and source IDs at the two slots.

Each factor's `bounds` gives the count at the second level minus the
count at the first. Each edge contributes at most one in either
direction. The [paired rule](#could-missing-observations-reverse-the-comparison)
keeps every measured partner fixed. A case with just one recorded
slot includes edges where **both** sides are absent. Keys with no
record in scope remain outside the calculation. Each range considers
its factor separately. The same observation belongs to several edges,
so their extremes across factors may be incompatible.

### Did the menu change both models' choices equally?

Keep the same four slots for each item and presentation order. For each
model, count how many more times it requested replay on the domain menu
than on the plain menu. Compare the two gains on the **same** cases.
Add these lines inside the Pool example above after the loop.

```python
r = w.interaction(factors, "menu", "model", bounds="replay")
print(r["groups"], r["complete"], r["low"], r["high"])
for cell in r["cells"]:
    print(cell["pattern"], cell["groups"], cell["slots"], cell["example"])
```

Only one of nine groups has all four choices. On `diagnostic-26` with
the plan first, both models switched to replay. Each gained one, so
the difference was zero. Across all nine, Luna's gain minus Haiku's
could be **−10 to +4**. The ten complete menu comparisons above
include eight for which the other model lacks at least one reply.

Give `interaction` the factor to change and the factor to compare
across. It holds the remaining factors fixed, so two repeats give two
groups per case. Each cell lists the four slots in comparison order.
The first two give the change at level one and the last two give the
change at level two.
`complete.first` and `complete.second` count the gains on complete
groups. `complete.net` is second minus first. Each group can contribute
−2 to +2. For example, losing one replay request at the first level
and gaining one at the second contributes +2.

The bounds keep every measured choice fixed. Since the groups have
disjoint slots, assigning each `absent`, `gap` or `duplicate` slot
either outcome independently can attain each endpoint. These limits
describe the selected inventory and make no claim about future choices.
Inspect `w.case(cell["example"])` for the underlying records. With the
installed reader, append `--interaction menu model --bounds '"replay"'`
to the corresponding `--patterns` and ordered `--factor` options.

### What did a narrower shortlist leave out?

Suppose we want at least one worker to request replay. Among
the nine Commons Pool cases above, compare the two plain replies
with all four replies, including the same two. Use the same
watch and the arm order from that example.

```python
r = w.any_match(arms[:2], arms, bounds="replay")
print(r["matches"], r["low"], r["high"])
for cell in r["cells"]:
    print(cell)
    print(w.case(cell["example"])["slots"])
```

Adding the domain replies yields **one to nine** additional cases
with a replay request. On the plan-first `diagnostic-26` both plain
replies chose something else. On five more cases we saw a replay
request in the domain replies and lack at least one plain reply.
We cannot tell if the narrow selection missed those opportunities.
Starting with the domain replies instead gives a gain of **zero
to two** from adding the plain replies.

Each list names distinct slots from the original question. An
empty list never matches. A case enters the roster if any of the
question's slots was observed, even outside both lists. Each case
counts once per list, however many slots matched. `matches` gives
ranges for the two counts. `low` and `high` bound right minus left.

The reader partitions the slots into left only, shared and right
only. A part with a measured match counts as a match. Otherwise a
missing, duplicate or unmeasured slot makes that part unknown.
A shared unknown can resolve only once. For example, two identical
lists have zero difference even if every reply is missing on both.
Each cell gives its possible per-case difference and a key to
inspect. The calculation describes recorded options. It cannot
predict which option a worker would pick.

The installed reader accepts two JSON lists after `--any-match`
with `--patterns` and `--bounds`. For example, for slots `a`,
`b` and `c` use `--any-match '["a","b"]' '["b","c"]' --bounds true`.

### Do both workers have to ask?

Try a stricter rule on the same Commons Pool observations. Count an
item and menu order once only if **both** models requested replay.
The caller sets this rule. It carries no authority over a verdict.

```python
r = w.threshold_match(arms[:2], arms[2:], minimum=2, bounds="replay")
print(r["matches"], r["low"], r["high"])
for cell in r["cells"]:
    print(cell, w.case(cell["example"])["slots"])
```

With the plain menu, even filling every gap with a replay request
leaves **zero of nine** cases with two requests. With the domain menu,
**one to five** qualify. On plan-first `diagnostic-26`, both requested
replay only with the domain menu. On four more cases one model did
and the other reply is missing. This result can coexist with the
[earlier comparison](#which-factors-could-the-missing-replies-reverse),
where missing replies could erase the difference in individual calls.

Each list names distinct slots. Give `minimum` a positive integer.
A shorter list can never qualify. The roster and gap rules are the
same as for `any_match`. Each cell reports the range of matching slots
in each of three parts, `left_only`, `shared` and `right_only`.
The calculation lets each absent, duplicate or unmeasured slot take
either outcome, with one answer for a slot on both lists. If both
lists already have two hits and share one unknown, requiring three
can leave both totals open while their difference stays exactly zero.

The watch indexes these ranges for the last two lists and target.
Varying the minimum reuses them. A late observation updates its
own case and can replace a cell's cited example. With the installed
reader use `--patterns`, `--threshold-match 2 '["a","b"]' '["b","c"]'`
and `--bounds true` for a boolean measure.

### What if each case has its own shortlist?

A worker can open a reserve draft, inspect it and still submit the
original. Put one row per draft in the ledger. Use two boolean fields
to record which drafts each procedure actually put up for debate.

```python
from itl_inference import Ledger

h = Ledger()
for draft, original, invited, match in [
    ("first", True, False, False),
    ("other", True, True, None),
    ("reserve", False, True, True),
]:
    h.add(draft, "draft", "reader", facts=dict(story=1, draft=draft,
          original=original, invited=invited, match=match))
w = h.watch_patterns(kind="draft", by=["story"], arm="draft",
                     arms=["first","other","reserve"], measure="match")
r = w.selected_match("original", "invited", bounds=True)
print(r["low"], r["high"])  # 0 1
print(r["cells"][0]["possible"])  # [[False, True], [True, True]]
```

Each pair gives one possible answer to “did either list contain a
match?” in left, right order. The invited pair certainly contains a
match. The original pair might already have had one. Each cell counts
cases with the same possibilities and gives an example for `w.case`.
`cases` still describes the underlying pattern across all slots.

A shared draft has one outcome. An absent or duplicate slot leaves
both membership flags and the outcome open. A missing or nonboolean
flag can be true or false independently. The reader assumes no quota
on either list. Use two distinct flag names separate from the measure.
A missing measure can match or miss. An unselected draft contributes
nothing even when its outcome is unknown. The watch retains the last
selection and updates affected groups on append. There are at most
four possible pairs at each step regardless of the number of slots.

Use `--selected-match original invited --bounds true` with
`--patterns` on the installed reader. For a different example,
compare two ways to read the Commons Pool receipts. Keep the first
opinion everywhere or substitute the status reading only after a
recorded replay request. On the 14 missing decisions both rules
choose the same missing slot. The number of “refuted” recommendations
falls by exactly four even though both totals remain uncertain.
That describes recommendations and leaves proof authority with
the factory.

## Compare two reviewers

Did the search change, or did new evidence arrive? Try the two [Commons Pool reviews](../../../loops/discovery/README.md)
from the repository root. This works offline with the reader alone.

```sh
reader=core/engine/python/itl_inference.py
cases=loops/discovery
head=40f2d4e91671ea75d2de63310ea5de847eaed25cbc6842af964a7e4a40cc6e3e
first=3f71760b8eacde0e249a615d3aca17d7c813f31e2363f74c304576cc5ad2eb13
second=0a1502591e58898625a71e8c874dba22d6a0f693d8522bf54ddc2f9ffb486637
python3 "$reader" "$cases/pool.jsonl" --pin "$head" --discuss \
  "$cases/proposal.json" "$first" "$cases/pool-return.json" "$second"
```

Both reviewers used the same 29 observations. Both searches include `primary-2` and exclude `primary-1`.
The second asks for a registered disposition. All 16 diagnostics lack that field. Counting them as
negative results would hide why the reviewers disagree.

To return a third view, save a draft as `draft.json` in a private folder. Set `dir` to that folder. Use the `question` object
from a search, requirements, repeat, pair or pattern query, changing its filter if you wish.
For a draft to send to another reviewer, add a top-level `revision` with the SHA-256 of the
inventory you were looking at. Both `--review` and `Ledger.review` reject a different inventory
even when it contains the same observation IDs. Omit this optional field to ask the question
over the caller's current inventory. The completed assessment always pins its answer.
Here is one possible draft.

```json
{
  "question": {"kind": "search", "field": "disposition", "op": "eq", "value": "open"},
  "reviewer": "another maintainer",
  "cites": [["primary-1", "disposition"], ["primary-2", "disposition"]],
  "interpretation": "Inspect what changed between the two primary searches.",
  "challenge": "The second search could have reached a different schedule by chance.",
  "experiment": "Repeat both searches at the same budget with independent seeds."
}
```

```sh
third=$(python3 "$reader" "$cases/pool.jsonl" --pin "$head" --review "$dir/draft.json" "$dir/third.json")
python3 "$reader" "$cases/pool.jsonl" --pin "$head" --discuss \
  "$cases/pool-return.json" "$second" "$dir/third.json" "$third"
```

The reader creates a new private file with the answer and full cited paths.
Share only permitted material. Obtain each review's SHA-256 separately. In Python call
`h.discuss(first_bytes, second_bytes, expected=[first_pin, second_pin])`. The reader verifies each
assessment at its original cutoff in this ledger. Put the earlier one first. A rewritten prefix fails.
Both questions must use the same observation kind and query type (search, requirements, repeats, pairs or patterns).

- `reviews` retains both accounts, original answers, citations, source locations and pins.
- `appended` lists all new observations through the second cutoff. `later` maps earlier IDs to new
  direct references of any kind. Later references stay outside the earlier assessment.
- `evidence_change` repeats the first question at the second cutoff when the inventory grew.
  `query_change` compares the searches at that cutoff. When both changed, `replay` holds the intermediate
  answer. An unnecessary comparison is null.

For requirements, comparisons report group names by readiness. Inspect
`became_ready`, `became_blocked`, `still_ready`, `still_blocked`, `new` and
`removed`. A group can stay blocked while its outstanding inputs change.
Compare the two answers for the specific IDs.

Other comparisons group observation IDs by category. `same` includes unchanged exclusions, `added` and `left` cross
the selection boundary, and `changed` switches between equal and different measurements.
An unknown field or unresolved pair on either side goes to `unavailable`. For repeats this includes
each missing measurement and any case with fewer than two known measurements. Newly observed IDs of the
requested kind go to `new` first, including gaps. Inspect the answers for actual values and reasons.
Agreement on a category says nothing about whether to adopt a recommendation.

### Compare drafts that cite overlapping paths

Many cited decisions can share thousands of earlier observations. If you have both
reviewers' drafts and the pins for their completed assessments, you can replay the
discussion directly. The reader rebuilds every cited path in inventory order and
streams the same assessment bytes into SHA-256. It returns the same comparison as
`h.discuss`. The expected pins are the hashes of the **complete assessments** from
`--review` or `h.review_pin(**draft)`. A hash of the draft itself will fail.

```python
from pathlib import Path
from itl_inference import Ledger, decode

def compare(head, first_pin, second_pin, scratch, through=None):
    first = decode(Path("first-draft.json").read_bytes())
    second = decode(Path("second-draft.json").read_bytes())
    with Path("history.jsonl").open("rb") as stream:
        with Ledger.spool(stream, expected=head, directory=scratch) as h:
            return h.discuss_drafts(first, second, expected=[first_pin, second_pin],
                                    through=through)
```

A reviewer can compute their pin with `--review-pin` and send it separately
with their draft. As the recipient, set `first` and `second` to the pins
you received. For two drafts on the current inventory run

```sh
python3 itl_inference.py history.jsonl --pin "$head" --review-pin first-draft.json
python3 itl_inference.py history.jsonl --pin "$head" --spool "$HOME/.cache/in-the-loop" \
  --discuss-drafts first-draft.json "$first" second-draft.json "$second"
```

The default uses the current inventory for both drafts. For earlier cuts, pass
`through=[first_count, second_count]` using the original observation counts,
earlier first. The reader checks each draft's optional `revision` at its cut.
To check the bytes of a received assessment file itself, use `h.verify` or
`h.discuss` with that file.

The draft comparison keeps the answers and the positions for one path at a time.
It caches up to 8 MiB of encoded rows per assessment plus their parent positions.
A [regression test](test_inference.py) checks 20 cited observations that share
one chain of 400 ancestors. The 420 distinct rows occupy 8,020 path entries
in the complete v1 assessment. Streaming preserves every one of those entries
in the hash, including the order of the paths and every repeated field citation.
A large answer, a single large row or a large history index can still require
substantial memory. Use `h.trace(id)` to inspect a cited path at the current head.
