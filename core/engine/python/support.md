# Which conclusions still have support?

Start with `itl questions list`. A support question needs a named inventory, a roster and a rule.
It has no power to run code. To see one change in a prepared checkout, try
`itl ask pelican/winner --without 1326`. The two visible votes disagree. Try hiding 1325 instead.

## Inspect a plan

With a checked inventory, [draft the first question](../cli/README.md#start-with-a-plan)
even if nobody has proposed a rule yet. In Python, use the same operations on
a ledger `h` such as the one in [the color example](#bring-your-own-records).

```python
from itl_questions import fields
from itl_support import profile

print(fields(h)["case"]["support_groups"])
plan = profile(h, "color")
print(plan["widths"], plan["empty"], plan["excluded"])
print(plan["values"], plan["first_gap"])
```

The first line shows group names and case counts. The group
profile can reveal IDs, values and citations. It uses the ordered IDs
in `groups` even when a missing ID has no link. Widths count required
slots per nonempty case. The distribution counts each distinct ID once,
including separate counts for JSON `false` and `0`. Origins are counted
across the values in the group. Each case must meet its own minimum.
With an existing study, `study.profile()` reuses the index at its original
cutoff. Both forms read the intact plan by default. To inspect the
visible evidence before applying a rule, pass `without=[id]` or
`without_origin=[name]` as for `study.answer`. The full plan and widths
remain fixed. For a nonempty withdrawal, `withheld` counts distinct
required IDs hidden in this group, even those already illegible.
The profile counts those separately from remaining `gaps`. Only visible
records contribute to values, origins and example citations.

Explain the group in the project manifest if its name needs context.
For another input use `[projects.lab.inputs.redo.group_notes]`.
These notes appear during exploration only. Put the assumptions needed
to interpret a result in the question itself.

```toml
[projects.lab.group_notes]
color = "One reading per original instrument record. Copies share an origin."
```

## Challenge a ballot without a checkout

Suppose a colleague saved the full tally with a single vote withheld. You
have their answer, an independently obtained answer pin and permission
to read the entire original inventory. Work in a new private folder.
Set `expected` to that pin and use the filenames below.

```sh
umask 077
set -C
itl questions challenge --file result.json --pin "$expected" --inventory votes.jsonl \
  --template --case story-0423/repeat > winner.json
```

Read the visible codes and gaps printed beside the template. In `winner.json`
change the title and assumptions to describe the winner rule. **Replace
the whole `rule` value** with this object. Describing the rule in prose
alone leaves the completeness check in place.

```json
{"type":"threshold","choices":["KEEP","TAKE"],"outcomes":["critic","defender"],"minimum":2}
```

The order matters. Count the first choice toward the minimum for the
first outcome. The second choice leads to the other outcome when the
minimum cannot be reached. A different spelling leaves a gap.

```sh
itl questions challenge --file result.json --pin "$expected" --inventory votes.jsonl \
  --with winner.json --case story-0423/repeat
```

If line 1325 was withheld, lines 1326 and 1564 both say TAKE. The tally
stays incomplete and the new question returns `determined defender`.
If line 1326 was withheld instead, the two possible completions disagree.
Check which view your colleague actually saved. A withdrawal restricts
the calculation. Anyone holding the full inventory can still read that vote.

Keep only the reviewed declaration for adoption. It carries the voting
rule and the logical input name. Repeating a hypothetical withdrawal
after adoption still requires explicitly selecting that view.

## Bring your own records

Run `itl init` inside your Git project. Make a private directory outside it, then run
`itl python --inference DIR` and `itl python --support DIR`. Put your trusted reader in that
directory and run it explicitly with Python 3.11+. This example uses two independent reports.

```python
from itl_support import Projection, Study, compare
import json
from pathlib import Path

p = Projection()
p.evidence("lab", "report.pdf#page=1", "blue", origin="spectrometer")
p.evidence("log", "log.csv#17", "blue", origin="observer")
p.evidence("note", "book#3", gap="ink faded")
p.case("sample-a", "plan#1", {"color": ["lab", "log"]})
p.case("sample-b", "plan#2", {"color": ["note"]})
p.case("sample-c", "plan#3", {"color": []})
h = p.ledger
with Path("observations.jsonl").open("xb") as stream:
    h.write(stream)
print(h.revision)
spec = dict(schema="itl-support/v1", operation="support", title="Can we report a color?",
            input="default", group="color", rule=dict(type="agreement", minimum=2),
            examples=["sample-a", "sample-b"], assumptions="Count independent legible reports only.")
print(json.dumps(spec, indent=2))
study = Study(h, spec)
baseline = study.answer()
print(compare(baseline, study.answer(without=["lab"]))["lost"])
```

Keep the printed JSON as `.itl/questions/color.json` for a shared question or
`.itl/projects/lab/questions/color.json` for a lab-specific one. Add the table below to
`.itl/project.toml`. Keep the expected SHA-256 from a reviewed projection.
For a portable approved sample place the inventory in `.itl/projects/lab/fixtures/`.

```toml
[projects.lab]
fixture = "observations.jsonl"
sha256 = "<inventory digest>"
```

For private data omit the fixture line and run `itl questions bind lab FILE` with an outside path.
Another logical input uses `[projects.lab.inputs.redo]` and `"input":"redo"` in the declaration.
Use `--input redo` to try a different registered cutoff without editing a question.
Bind it with `--input redo`. Keep old inventories to replay prior cutoffs.
Review the projector and independently check the source before adopting the question.
Never allow a received projector or an answer to choose a command.

```sh
itl ask global/color --project lab --save original
itl ask global/color --project lab --without lab --save missing
itl questions compare original missing
itl questions verify original --show
itl questions copy global/color trial
# Edit minimum and assumptions in the printed file.
itl ask global/color --project lab --draft trial --save alternative
itl questions compare original alternative --json
itl questions diff global/color trial --as provisional
```

Save names are private and write-once. Repeat `--without ID` to hide several records.
Use `--case ID` to focus the text display, `--json` to see every citation, gap and case.
For a later cutoff change the inventory and its manifest pin. Rebind a private source with
`--replace`. Use `questions verify NAME --inventory OLD --show` or
`questions compare OLDNAME NEWNAME --left-inventory OLD` after a pin changes.
Comparison replays both answers. It reports membership and conclusion changes separately from changes to citations.
When several things move, rerun the other declaration on the original data before assigning a cause.

## What if a whole source disappears?

In the color example the spectrometer is one origin. Try another reading
of the same instrument, or add a second sample from it. Withhold the
origin once to hide all its records together.

```python
print(study.origins())  # inventory counts, including attributed gaps
away = study.answer(without_origin=["spectrometer"])
print(away["view"]["without"])
print(compare(baseline, away)["lost"])
assert study.answer() == baseline
```

`itl ask global/color --project lab --without-origin spectrometer` makes
the same selection. The origin is the exact nonblank string the projector
assigned to an evidence row. A filename, citation, similar spelling or
unnamed report cannot establish attribution. Unattributed values stay
visible and can contradict other values. Unknown origin names fail the ask.

The view records the requested names in order, then expands each to IDs
in inventory order, including gaps and records used only by other groups.
That keeps the same evidence out of a challenge even if you change the
group or the meaning of a valid observation. Use the study inside its
ledger context when spooling. A new study at a later cutoff resolves the
names again. In a comparison, `same.without_origin` compares the names,
`same.withdrawal` compares the ordered IDs, and `different_values` lists
cases supported on both sides with different reported values.

An outage can conceal a disagreement. Always compare to the intact
answer. Anyone receiving the inventory for replay can read all the
originals. [Try the museum ledger correction](../../../.itl/examples/exhibition/README.md#what-if-the-ledger-is-unavailable).

## Find the smallest restorations

With the color study above, explicitly consult the intact records.
Use this only when you have permission to see the withheld values.

```python
table = study.recovery(without_origin=["spectrometer"])
assert table["view_sha256"] == away["view_sha256"]
row = table["cases"]["sample-a"]
assert row["minimum"] == 1 and row["restore"] == ["lab"]
assert row["after"]["value"] == row["intact"]["value"] == "blue"
assert table["cases"]["sample-b"]["minimum"] is None  # still illegible
```

Add `case="sample-a"` to limit the calculation and its citations to
one case. The view still identifies the full set of withdrawals.
`current` shows the restricted reading and `intact` uses all available
records. For a supported intact case, `restore` gives one smallest set
of IDs in case order and `after` checks the result with only that set
restored. Cost is one per record, including when the withdrawal named
an entire origin. A shared record may serve several cases. Adding up
per-case minima can overstate the work.

| Status | Meaning of the minimum |
| --- | --- |
| `retained` | Zero. The saved reading already establishes the intact conclusion. |
| `recoverable` | The fewest additional original records needed to establish that conclusion. |
| `masked_conflict` | None. A withdrawal concealed a disagreement that defeats the saved answer. |
| `unresolved` | None. Even the intact case lacks support. Check its reason and gaps. |
| `excluded` | None. This case is outside the selected review. |

To get any other minimum set, pick `minimum` different lists in
`options` and one ID from each. With `all`, every withheld requirement
is necessary. With `agreement`, only a new named origin counts. Two
reports by that origin are alternatives in the same list. The intact
reading must already rule out conflicts. With a binary threshold of
*k* among *n* planned votes, either *k* first choices or *n − k + 1*
second choices settle the result. When *k* exceeds *n*, no votes are
needed to rule out the first outcome on a nonempty ballot.

The implementation counts visible contributions and groups candidate
records in case order. Work scales with the withdrawal list, the selected
case memberships and the values read and returned. It never enumerates
combinations. Only declared rules have these guarantees. For an experiment
with a custom rule, evaluate your proposed restorations explicitly.

## Return one record across cases

Use the same index to ask what each withheld ID would change on its own.
As with `recovery`, the calculation reads the intact originals.

```python
result = study.restorations(without_origin=["spectrometer"])
assert result["summary"]["leaders"] == ["lab"]
assert result["trials"][0]["counts"] == {"restored": 1}
assert result["view_sha256"] == away["view_sha256"]
```

The ordered `trials` include each withheld ID, even an unused one
with no cases or an original gap that stays unreadable. Each trial
starts at `view` and removes just its `restore` ID from the expanded
`without` list. To repeat that trial directly, pass the remaining IDs
to `study.answer(without=...)`. Pass `record="lab"` to `restorations`
to restrict the calculation and its summary to that ID. The returned
`roster` lists only cases that use the selected IDs. `total` gives
the full case count.

Each hit has a case ID, a change and the verdict after that return.
Look up `cases[id]` for the saved and intact readings with their inputs.
New support matching the intact conclusion is `restored`. Other gains
are `provisional`. A return can also cost support (`lost`), keep it
(`retained`), change the answer (`revised`) or leave it `unsupported`.
The summary keeps every tie for the most restored answers, or no
leaders when none return. `distinct_cases` counts each case once per
effect, even when several IDs can produce that effect.

The built-in rules scan the selected plans and share counts or the
first two gaps across trials. The calculation stores the two starting
readings once per case. A [custom policy](../../../.itl/examples/zones/README.md#change-the-standard)
receives full copies of the visible evidence and gaps separately for
each reading. A wide case can then cost quadratic time. Only use
deterministic, case-local policies. These results are marked unchecked.

## Decide what qualifies

Each case has a stable ID, a source reference, and an ordered list of distinct evidence IDs per group.
The reader decides the cutoff, resolves copies, corrections and source identity, and selects eligible records.
Include only active originals as evidence when copies cannot substitute for them.
Preserve copy references as case context if needed. Include every planned case, even with an empty group.
An empty group is incomplete unless you add `excluded={"color": "outside this protocol"}` to the case.
Repeated links can cite one input multiple times. The group counts it once.
Add evidence before cases. `Projection.case` records one direct citation per group
for each ID already in the ledger, in the order supplied. A recorded gap can be cited.
An absent ID stays in the plan without a link. Later appends cannot rewrite older links.
Use the [references question](../../../.itl/questions/references.json) to find those citations
or call `h.references("lab")` directly. A citation alone says nothing about eligibility.
Keep the recorded outcome out of evidence for a challenge to that outcome.

* `{"type":"all"}` requires every named value to be present. It checks availability. Qualify the content in the reader first.
* `{"type":"agreement","minimum":2}` requires at least two distinct nonblank `origin` strings and no conflicting legible value. An unattributed value can contradict the others. It cannot count toward the minimum. Gaps provide no value. Use one origin per independent source.
* `{"type":"threshold","choices":["yes","no"],"outcomes":["accept","defer"],"minimum":2}`
  returns the first outcome if at least two votes are yes, the second otherwise. Missing and invalid choices remain gaps.
  A conclusion holds only if all binary completions agree. Supply one ID per planned vote.

Read a previously approved inventory anywhere with `Ledger.read(stream, expected=pin)` from
`itl_inference`. Iterate `study.trials()` for each individual withdrawal and just the cases
using that input. For an experiment pass `policy=your_function, implementation=source_bytes`
to `study.answer`. The function receives copies of the rule, visible citations keyed by ID,
and gap reasons keyed by ID. Return a dict with state, reason and optional value.
Compare the result to the baseline using `compare`. Custom code has ordinary Python permissions.
Its reported digest is informational. Only the built-in policies replay in the catalog.

## Explain persistent uncertainty

Take two declared answers, such as the full [jury readings](../../../.itl/projects/pelican/jury.md#why-did-the-reading-stay-unresolved)
with the two-model rule. No inventory access is needed here.

```python
from itl_support import agreement_evidence, compare_uncertainty

same_state = compare_uncertainty(once, twice)
print(same_state["unresolved"]["reason_changed"])
for change in same_state["unresolved"]["conflicts"]:
    print(change["before"], change["after"], len(change["ids"]))
evidence = agreement_evidence(twice, "pitch-048")
for origin, pair in evidence["within"].items():
    print(origin, [twice["citations"][key] for key in pair])
```

`compare` includes a nonempty result under `uncertainty`. Each state
(`unresolved` or `incomplete`) appears only if at least one shared case
stays in it. `both` counts those cases. `reason_changed` compares reason
text exactly. `gaps_changed` compares the map from input ID to gap reason,
including withdrawals. A change in order or citation alone leaves that
map equal. These lists can overlap. State changes and roster changes
stay separate. For a custom policy `compare_uncertainty` returns `None`.

When both rules test agreement, `conflicts` groups unresolved cases
whose kinds of disagreement changed, in left roster order. The kinds
are unequal visible values from the same named origin (`within`),
from distinct named origins (`between`) or involving at least one
unattributed value (`unidentified`). They can coexist. A change of
author or value can leave the kinds unchanged. Inspect `details` and
`evidence` in the full comparison for those changes.

`agreement_evidence` takes one declared agreement answer and a case ID.
It returns the number of named origins with visible values, the minimum,
one conflicting pair per disagreeing origin and one example each for
`between` and `unidentified` when present. An empty or excluded plan
returns `None`. Focused case readings include this under `agreement`.
The projector owns the attribution. Distinct names cannot establish
independence.

## Compare threshold results

Use two declared threshold answers with matching case IDs and ordered
choices. For the [opening ballot example](../cli/README.md#did-the-result-change-or-just-its-name),
let `left` and `right` be the results of `Study.answer()` on the two views.

```python
from itl_support import compare_thresholds, threshold_bounds

tests = compare_thresholds(left, right)
print(tests["determined"], tests["met_only_left"], tests["met_only_right"])
print(tests["same_result_new_label"], tests["same_label_new_result"])
print(threshold_bounds(right, "story-0423/repeat"))
```

`compare(left, right)["thresholds"]` includes the same lists. They use
left roster order. Of the cases determined on both sides, each rule
returns its first outcome exactly when its own minimum is met. The
comparison uses that position. It reads no evidence again.
`determined_only_left` and `determined_only_right` list shared cases
settled on just one side. Added and removed IDs remain separate.
The helper returns `None` for other rule types and an `unavailable`
reason for custom calculations or different choices.

`threshold_bounds` counts visible first choices in one case, then adds
one per gap to get the upper bound. The result includes `met`, which is
`None` when the two extremes disagree. An empty or excluded plan has no
test and returns `None`. The caller must supply a declared threshold answer.
The bounds also appear in focused case readings under `threshold`.

In `itl_questions.crossed`, `thresholds.by_question` gives both comparisons
in evidence order. `thresholds.masked` lists cases where the two saved
tests agree on meeting or missing their minima but another combination
differs or cannot decide. A case must belong to all four rosters.
The original labels, states and result pins are unchanged.

## Which records matter most?

Use `study.answer(withdraw_each=True)` or `itl ask global/color --project lab --withdraw-each`.
The result includes the selected baseline, with its visible citations, and an ordered
`impact.trials` list. Share it only with someone entitled to the whole inventory.
Each trial hides one visible record from the policy. The `view_sha256` matches a direct
`study.answer(without=[record])` call. Missing and already unusable inputs stay in the
baseline. A gap with a recorded source can be followed in `gap_sources`.

```python
original = study.answer(withdraw_each=True)
alternative = Study(h, dict(spec, rule=dict(type="agreement", minimum=1))).answer(withdraw_each=True)
for row in compare(original, alternative)["impact"]["trials"]:
    print(row["without"], row["lost_left"], row["lost_right"], row["lost_all"])
```

The compact report shares counts across a case's trials. For the built-in rules, work
scales with case and input memberships plus the data read and written. Use `study.trials()`
when you need each full list of remaining inputs. For a case with many inputs, returning
all those lists can take quadratic time. Custom policies still receive the full visible
data on every call.

Count transitions over record and case pairs. A shared record contributes once per case. A case retains its answer, loses it, gains one, remains unsupported or revises
its value. A gain can expose an important conflict that the withdrawal hid.
For a custom policy, use `covered` or `determined` for supported states and keep it
deterministic and local to a case.

Comparison aligns the union of visible records on the same pinned inventory and ordered roster.
`lost_either` counts a case once even if it loses two answers. `lost_all` requires at least
one prior answer and none remaining. `gained_either` records gains separately. The caller
decides whether one question can substitute for another. A mismatch in cutoffs or a missing
set of trials returns an `unavailable` reason alongside the ordinary baseline comparison.

### Test each origin

With the [jury question](../../../.itl/projects/pelican/jury.md) as `spec`
and its checked inventory as `h`, compare losing a reader with losing
just one mark.

```python
from itl_support import Study

study = Study(h, spec)
effects = study.origin_impact()
print(effects["summary"])
for trial in effects["trials"]:
    print(trial["origin"], trial["counts"], trial["only_together"])
    for hit in trial["cases"]:
        if hit["change"] == "lost" and not hit["alone"]:
            print(hit["case"], hit["withdrawn"], hit["after"])
```

Each trial starts from the same view. Use `without` or `without_origin`
to keep a previous loss in place. Supply `case="pitch-017"` to study
just one pitch. The [CLI](../cli/README.md#what-if-an-entire-source-disappears)
shows the original reading and citations alongside these effects.
In Python, use `study.answer()` with the same starting view to get them.

Only origins with remaining requirements in the selected cases get
trials, in inventory order. Each trial hides all remaining evidence
for its origin, including attributed gaps. The trial's `view_sha256`
matches `study.answer(without=ids)["view_sha256"]` where `ids` starts
with the baseline's ordered `view["without"]`, followed by the origin's
remaining IDs across the inventory in their recorded order. The table
also pins the starting view and rule. A case's `withdrawn` list gives
just the affected requirements, in plan order. Unattributed values
remain in the calculation and can still contradict another reading.

A loss or gain carries the list of IDs producing that same transition
alone. An empty list means single withdrawals miss the transition.
`only_together` counts such cases per origin. The comparison concerns
support, even if the value or reason differs. Use a deterministic,
case-local `policy=` to test custom Python. It receives fresh visible
evidence and gaps on each call. The built-in rules share counts across
the trials, with work proportional to inventory size, case memberships
and the data read and returned.

### Test a further loss

On the [jury inventory](../../../.itl/projects/pelican/jury.md) with the
condition declaration loaded as `spec`, try the following.

```python
from itl_support import Study, compare, impact_summary

study = Study(h, spec)
view = dict(without_origin=["Luna"])
print(study.uses("pitch-020/Haiku.duplicate", **view))
limited = study.answer(withdraw_each=True, **view)
print(impact_summary(limited["impact"]))
full = study.answer(withdraw_each=True)
effects = compare(full, limited)["impact"]["by_view"]
print(effects["changed"][:3], effects["unpaired"][:3])
```

Choose `without=[...]` or `without_origin=[...]` for the starting view.
Each trial's `without` is one **additional** ID. Its `view_sha256` matches
`study.answer(without=[*limited["view"]["without"], item])` at that cutoff.
The starting view retains the origin selector and ordered expansion.
The compact calculation hashes that shared list once. For full case
details or a local policy, iterate `study.trials(**view, policy=decide)`
with your own function or the installed `itl_support.decide`.

`impact_summary` counts a shared record once under `with_loss` if it
costs any answer and once under `with_gain` if any case becomes answerable.
These counts can overlap. The `transitions` counts are over record and
case pairs. Only identical starting views can yield a joint loss table.
With different withdrawals on the same inventory and roster, `by_view`
reports changed transitions and unpaired trials in separate lists.
An unpaired side is `None`. Two `retained` transitions can refer to
different values. Compare those readings separately.

To find the most consequential IDs under one rule, use
`impact_summary(full["impact"], include_leaders=True)["leaders"]`.
For each of `lost` and `gained`, the result gives the `maximum`
number of cases affected by one withdrawal and the `records` tied
at that maximum in trial order. Zero gives an empty list. A record
can appear in both lists. A negative threshold result counts as an
answer too. [Try a change of minimum](../../../.itl/examples/windows/README.md).

### Group single withdrawals

Pass an intact answer with trials and the same checked ledger.
For example, on the [opening ballots](../cli/README.md#which-vote-would-we-miss-most)
load the winner declaration as `spec` and its votes inventory as `h`.

```python
from itl_support import Study, impact_breakdown

answer = Study(h, spec).answer(withdraw_each=True)
table = impact_breakdown(h, answer, group_by=["arm"], by_link="uses")
for group in table["groups"]:
    print(group["key"], group["records"], group["counts"])
    for case, record in group["pairs"].get("lost", [])[:1]:
        print(case, record, answer["citations"][record])
```

Choose case fields, a direct link relation or both. Each `key` has
the typed case values in field order, followed when requested by
the list of matching labels in link order. For example, a chair vote
can have key `["repeat", ["chair"]]`. Repeated labels stay in the list.
An empty list means no matching link. An unavailable field contributes
`None` and the case's reason appears in `gaps`. An unknown field name
throughout the selected roster is an error. This reads additional facts
and labels that may contain derived results. Use a view without withdrawals.

The reader indexes existing trials by case and visits each case row once.
It runs no policy. `records` counts distinct IDs per group. Each
`counts` entry counts the corresponding `[case, record]` pairs in
`pairs`. One shared ID can occur under several keys. `untested`
lists cases with no usable records. For a declared threshold,
`lost_threshold` splits losses by whether the intact result met the
minimum or fell below it. This interpretation does not extend to
custom policies.
