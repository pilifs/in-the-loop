# Ask a question about this checkout

With [`itl` installed](../core/engine/cli/README.md#install-one-binary) and Python 3.11+ on PATH,
try these read-only commands anywhere in this Git worktree. They use a pinned public sample offline.
Check `command -v itl` first. If you already built a trusted local CLI, you can replace `itl`
with its path, for example `./core/engine/target/debug/itl` from the repository root.

```sh
itl questions list --project java
itl ask java/settled --case 3-2-ask
itl questions check java/settled
```

The [question](projects/java/questions/settled.json) asks what reviewers recommended for an open claim.
At `3-2-ask` one answered `established` despite an incomplete search. The [check](projects/java/checks/settled.json)
passes when it sees that unexpected recommendation, an explicit `unknown` and a timeout.
It checks three readings. The JVM verdict stays unchanged.

[Trace the evidence](#how-often-did-a-reader-recommend-settling-an-open-claim) or
[test a proposed rule change](../core/engine/cli/README.md#keep-examples-that-can-fail).
In another worktree use `itl questions list` for its own declarations and inputs.
[Start with an inventory](../core/engine/cli/README.md#start-with-an-inventory) if it has none.

## See which plugins are exposed

`itl plugins list` reads [plugins.toml](plugins.toml), the complete list of providers this checkout exposes.
`itl plugins explain --interface loop-review/v1 --project java` shows which one a project uses and why.
[Declare your own](../core/engine/cli/README.md#declare-one).

## Explore the two sample projects

```sh
itl questions list
itl questions inspect
itl ask global/overview --all
itl ask global/trace --project java --id 0-1-status --against 0-1-selected
```

The [manifest](project.toml) pins separate default inventories of 345 Java and 162 Pelican observations.
Choose a project for a shared question. Each project question already names its target.
In the seven records behind `0-1-status`, look for the extra direct link to `status/diagnostic-54`.
The adapter added the source and rule to the prepared prompt. Delivery and influence remain unknown.

For [your own runs](../core/engine/cli/README.md#ask-about-your-own-runs), use
`itl init --history` in your project to add four shared declarations. Then
`itl ask global/outcomes --local` counts process results and
`itl ask global/picks --local` shows which winners depend on selection order.
The journal, its inventory and saved answers stay private.

## Reopen or share an answer

Saved answer names are private and write-once. Choose fresh names when repeating a walkthrough.
Returning to earlier work? Run `itl questions private` to find an answer
by its measure and input. Use `itl questions resume NAME --draft revisit`
to [recover its question](../core/engine/cli/README.md#return-to-private-work)
even if the original draft changed. To try another team's question in a
new project, see [the Cargo transfer](examples/consumers/README.md).
To [prepare an answer for review](../core/engine/cli/README.md#prepare-an-answer-for-review),
run `itl questions verify NAME --export FILE`. The recipient needs the
intact inventory separately, even for a hypothetical withdrawal.
Know the case ID? Use `itl questions verify NAME --case ID`.
[See how the same slot can win with a different manuscript](../core/engine/cli/README.md#inspect-one-case-in-a-saved-answer).
To [find every case with a particular result](../core/engine/cli/README.md#find-cases-by-result-or-reason),
use `itl questions verify NAME --roster`, then replace `--roster` with
`--members N` for the group you want. The same options work on
`compare` and `challenge`. Try [two lists of twelve pitches with no
overlap](projects/pelican/jury.md#which-twelve-pitches).

Have only an earlier answer and its original input? Try
`itl questions fields --answer NAME --inventory FILE --id RECORD`
to inspect one observation and follow its direct sources.
Run `itl ask SCOPE/NAME --answer NAME --inventory FILE` to
[ask a different question](../core/engine/cli/README.md#ask-another-question-on-the-same-input).
Try an [overview of character references](examples/entities/README.md)
to find two changes a length check misses.
[Start from a colleague's answer](examples/editions/README.md) to
find a failed word check and count peer returns on already passing drafts.

## Check a question before adopting a change

Run `itl questions check java/settled` for an unexpected recommendation,
an explicit unknown and a timeout. Try `itl questions check pelican/winner`
to see why one missing vote can leave the winner known in one opening
and unresolved in another. Check a private alternative with `--draft NAME`.
To [propose your own checks](../core/engine/cli/README.md#keep-examples-that-can-fail),
add `--check CASE` for each approved example to `itl questions diff`.

## Which vote would we miss most?

```sh
itl ask pelican/winner --save openings
itl questions impact openings --by-link uses --case story-0021/repeat
itl questions impact openings --by-link uses --group-by arm
```

Losing the chair vote costs the most answers on each arm.
[Require three KEEP votes](../core/engine/cli/README.md#which-vote-would-we-miss-most)
and a different position matters most.
For an [archive of consecutive releases](examples/windows/README.md),
the same record can be oldest, middle or newest in different windows.
See why one short release protects three negative answers.

## Start with a plan and no question

Run `itl questions fields --project java --input receipts --support budget`.
The six eligible cases need twelve receipts between them but name only
eleven distinct IDs. Add `--complete --draft covered trial` and run
`itl ask java/covered --draft trial --withdraw-each` to find the shared one.

Try a [different ballot rule](../core/engine/cli/README.md#start-with-a-plan)
or take the same commands to an [empty npm catalog](examples/requests/README.md).
Including peer and development requests leaves thirteen dependencies
with matching requests. Two names change places.

Cases can stay unresolved for different reasons. Try the
[twenty-pitch comparison](../core/engine/cli/README.md#why-is-this-still-unresolved)
or the [six-extension index](examples/media/README.md). Two registries
disagree on `.rtf`. A second table reveals a disagreement within
one registry too.

## Did the same prepared request draw different answers?

```sh
itl questions fields --project java --template attempt parent \
  --where stage '"decide"' --by model --by prepared --repeats --draft decisions trial
itl ask java/decisions --draft trial --save decisions
itl questions where 2-4-repeat --answer decisions
```

On the same prepared input, Haiku recommended `refuted` and then
`open`. This is the only disagreement in 22 repeated groups.
Eight single observations stay unresolved. Switch to the [violation
report](../core/engine/cli/README.md#did-repeated-observations-agree) and
one group still disagrees. It belongs to Luna.

Try the same question on [setup records](examples/revisions/README.md).
Three batches can agree on a Git tree while disagreeing on what
they checked about it.

## Compare two trials without writing code

Try a [private comparison](../core/engine/cli/README.md#compare-two-arms-on-your-own-cases)
starting with `itl questions fields --project java --values reading arm`.
It shows 36 observations on each of three arms. Choose two with
`--pair` and use `--by lookup` to match them.

For another project, try [one method across two trials](examples/clocks/README.md#did-the-same-tasks-meet-the-limit-in-a-later-trial)
or [two reviewers per pitch](examples/readers/README.md). In the latter,
matching by pitch alone leaves every comparison ambiguous. Adding the
reviewer model reveals 117 verdict changes. Just 26 of those coincide
with a change in the reason shown.

To count the same cases across two inputs, repeat `--by` with
`--expect` or `--matches`. In the [ballot example](examples/ballots/README.md),
41 pairs of reports get the total right twice. Only 13 identify every
ballot twice. Try `questions compare --cross` to see which cases those are.

To follow initial failures, put the reference arm first and use
`--when before passed false` with a `passed` measure. See [how many
overruns met the deadline under another method](examples/clocks/README.md#did-another-method-meet-the-deadline).

To [select cases by just one arm](../core/engine/cli/README.md#select-cases-by-one-arm),
add `--when ARM FIELD JSON`. In the ratings project,
`--when separate request '"skip"'` keeps the preset rating for each
explicit skip. In [the test inventory](examples/suite/README.md),
`--when before pending true` finds seven tests that left the default
run while their cost tier stayed the same.

## Did a revision keep the supplied prop?

Try a [question](projects/pelican/questions/kept.json) on a simulated studio.
A worker can revise a draft and still return the same prop.

```sh
itl ask pelican/kept --save peer
itl questions where 4/4 --project pelican --input dialogue
itl ask pelican/kept --case 5/2
```

Of 62 turns with a supplied draft, 30 adoptions and six revisions
returned a matching prop. The other 24 revisions differed. Two turns
timed out. At `5/2` the prop was “hat,” matching the supplied draft
at `4/4`. The lookup finds 16 readings with a path from that record.
Only `5/2` compares directly with its prop.

**Did the worker also keep their own previous prop?** Start a new
private question without needing an existing definition to copy.

```sh
itl questions fields --project pelican --input dialogue
itl questions fields --project pelican --input dialogue \
  --template attempt prop --matches included 'own prior draft' prop \
  --where supplied true --group-by action --draft prior own
itl ask pelican/prior --draft own --save previous
itl questions compare peer previous --case 5/2
itl questions compare peer previous --case 7/9
itl questions compare peer previous --case 2/6
itl questions diff pelican/prior own
```

At `5/2` the worker's prior draft `4/2` said “kite.” At `7/9`
both earlier drafts said “bell.” At `2/6` no prior draft was supplied
by that worker, so the comparison becomes unresolved. The two timeouts
remain unresolved. None of this establishes copying or influence.

Edit the printed private file to describe your assumptions and add
examples. Review [a proposed patch](examples/prior.patch). In a disposable
copy at its Git root, try `git apply --check .itl/examples/prior.patch`,
then `git apply .itl/examples/prior.patch` and `itl ask pelican/prior`.
The proposed file changes the description and examples
from the generated template. The same 12 turns match their own prior prop.

[Start from your own inventory](../core/engine/cli/README.md#start-with-an-inventory)
or run `python3 -I -S -B .itl/tests/verify_dialogue.py` in a trusted
full checkout to regenerate the [rehearsal](../projects/discovery/README.md)
and check every comparison independently of the recorded links.

## Which questions refer to this record?

If you have an invocation ID, try `itl questions where ID --local`.
To try two records from this checkout, run

```sh
itl questions where status/diagnostic-26 --project java
itl questions where 1325 --project pelican --input votes
```

Have a saved reading? Try `itl questions where ID --answer NAME`
to look up a record under its original settings. A colleague can
[replay a packet outside Git](../core/engine/cli/README.md#look-up-a-record-in-an-earlier-answer).
In [the panel example](examples/readers/README.md#which-pitch-did-the-chair-review),
pitch 572 appears in a chair's history. The chair reviewed pitch 782.

Three Java prompts reference the status text. Follow `3-2-status` to
`reading/3-2-status`. The recommendation changed to `established` and
`java/settled` flags it. The violation report stayed `no`. The four
timeouts in the full roster have no demonstrated path from this attachment.

Vote 1325 appears in just one opening. The two rules for that opening
disagree about what would be lost. The tally becomes incomplete while
the winner stays known. Try 1564 instead, or [challenge the rule](#start-with-one-missing-vote).
[How lookup treats a link, a path and a requirement](../core/engine/cli/README.md#start-with-a-record-id)

## How often did a reader recommend settling an open claim?

```sh
itl ask java/settled --group-by route --save recommendations
itl ask global/trace --project java --id reading/3-2-status
itl questions copy java/settled strict
```

Of 12 planned lookups for diagnostic 26, four timed out. Six readers answered
`open`, one answered `unknown` and one recommended `established`. The
[question](projects/java/questions/settled.json) flags that last answer at `3-2-ask`.
The diagnostic was allowed and the [registered search](../loops/java-formal-verification/pool-status.md)
was incomplete. The coverage choice and attached status are recorded. Their influence is unknown.

In the printed private file change `expected` to `["open"]` and describe the stricter
standard in `assumptions`. Then run the following.

```sh
itl ask java/settled --draft strict --group-by route --save strict
itl questions compare recommendations strict
itl questions verify recommendations --show
```

Only `0-2-ask` becomes unexpected. Its explicit `unknown` is a response.
The replay group goes from zero to one unexpected answer in two.
The plan group stays at zero in five, coverage at one in one.
The four timeouts have no recorded menu choice and stay unassigned.
Here `route` means a reader's menu choice. The next section checks
paths through recorded inputs separately. Neither calculation changes
the underlying recommendations.

To group by two fields, try `itl ask java/settled --group-by route --group-by attached`.
See [which jobs ran over ten minutes](examples/clocks/README.md) to
try a different clock and see which jobs become unresolved.
When both judgments are on the same record, use
[`--same-as` to find disagreements](examples/roundtable/README.md).
Try [your own outcomes](../core/engine/python/inference.md#count-one-outcome-per-case)
or [compare two real sets of setup receipts](examples/batches/README.md) where a zero exit
code concealed a failed test obligation.

## Did the primary search reach this recommendation?

Try two sources for the same readings. The two commands save the entire
roster, even with `--case`.

```sh
itl ask java/settled --source primary-1 --via status/diagnostic-26 --case 3-2-ask --save primary
itl ask java/settled --source diagnostic-26 --via status/diagnostic-26 --case 3-2-ask --save diagnostic
itl questions compare primary diagnostic --case 0-2-ask
```

The unexpected recommendation at `3-2-ask` has a recorded path from
`primary-1` through the prepared input of `3-2-status`. It skips the
status attachment. The diagnostic reaches that same reading both through
the attachment and around it. At `0-2-ask` the primary search has no
recorded path. The diagnostic still has both. Neither route proves delivery
or influence. Four scheduled readings timed out and remain blocked.

Try the same operation on all three arms with
`itl ask java/reports --source primary-1 --case 1-3-ask`. A path belongs to a target record.
Two records for a slot can each have a path while the case stays ambiguous.
Use [a private rule](../core/engine/cli/README.md#follow-a-source-across-a-study)
to exclude prepared fields, or look for [a changed dependency in a Cargo
lockfile](examples/lockfile/README.md) despite unchanged package versions.

## Start with one missing vote

```sh
itl ask pelican/winner --case story-0423/repeat
itl ask pelican/winner --without 1325 --save missing-keep
itl ask pelican/winner --without 1326 --save missing-take
itl questions compare missing-keep missing-take
itl ask pelican/tally --without 1325
itl ask pelican/winner --withdraw-each --case story-0423/repeat
```

The opening needs two KEEP votes for the critic to win. Hiding line 1325 leaves two TAKE votes.
The defender still wins. Hiding 1326 instead leaves KEEP and TAKE. Recover that line to settle the winner.
The full tally needs all three votes either way. These views leave the actual ballot intact.
Use `itl questions verify missing-take --show` to reopen the saved reading.
The last command tries all 486 single withdrawals and shows the three for this opening.
Across 162 ballots, 346 trials retain the winner and 140 leave it unresolved.
Try [your own evidence and rules](../core/engine/python/support.md) with the same commands.

**Have just one answer?** Try a different rule on the very same view.
The winner stays determined while the tally is incomplete.

```sh
itl questions copy pelican/tally trial
itl questions challenge missing-keep --draft pelican/tally trial --case story-0423/repeat --save missing-tally
itl questions recovery missing-tally --id 1325
```

The [private alternative](../core/engine/cli/README.md#challenge-a-single-answer)
keeps the entire roster and the same missing vote.
With just the permitted files and an independent answer pin, you can
[edit a rule and check it outside Git](../core/engine/python/support.md#challenge-a-ballot-without-a-checkout).

## Which missing records would be enough?

Hide the whole ballot in one view. Then explicitly look at the intact
records to explain how much evidence the winner needs.

```sh
itl ask pelican/winner --without 1325 --without 1326 --without 1564 --save no-votes
itl questions recovery no-votes --case story-0423/repeat
```

Restoring **1326 and 1564** would give two TAKE votes. One vote alone
allows both outcomes. The tally needs all three. The command checks the
proposed set with the other records still withheld. It uses the known
votes in hindsight and cannot predict genuinely missing votes.

If you can recover only one record, run
`itl questions recovery no-votes --restore-each`. Here none would suffice.
In [a time-zone picker](examples/zones/README.md), returning one row
restores four suggestions and reveals a conflict in a fifth.

Try [five setup tasks](examples/batches/retries.md) to see why one
task needs zero additional receipts, three need two each and one
cannot be settled even with every available receipt.

## What could we still lose?

Keep the first withdrawal in place. From the [jury sample](projects/pelican/jury.md),
look at one pitch before testing the other records.

```sh
itl ask pelican/condition --without-origin Luna --save one-reader
itl questions impact one-reader --id pitch-020/Haiku.duplicate
itl questions impact one-reader
```

The first Haiku mark at pitch 20 was unreadable. Without its duplicate
there is no answer. Six other losses would hide disagreements.
[Try a received answer](../core/engine/cli/README.md#what-if-another-record-disappears)
or [find out which npm requests matter after losing a requester](examples/requests/README.md#which-request-matters-now).

## What happens if a reader's records disappear?

Try the first 20 pitches of the [Pelican jury](projects/pelican/jury.md).
Two models each read the same edit twice. The [rule](projects/pelican/questions/condition.json)
requires one model and no conflicting marks about the condition.

```sh
itl ask pelican/condition --case pitch-002 --save intact
itl questions impact intact --case pitch-017
itl questions impact intact --by-origin --case pitch-017
itl questions impact intact --by-origin
itl ask pelican/condition --without-origin Luna --case pitch-017 --save haiku-only
itl ask pelican/condition --without-origin Haiku --case pitch-002 --save luna-only
itl questions compare intact haiku-only
itl questions compare haiku-only luna-only --case pitch-002
```

Each restricted view settles 16 pitches. Only 13 overlap, and seven of those
give different answers. At `pitch-002` Haiku saw no condition and Luna said
the condition survived. Removing either model hides the dispute. At
`pitch-017` both Haiku marks are unknown, so losing Luna costs the only
answer. Either Luna mark on its own still supports Y.
[Check all 950 pitches and change the rule](projects/pelican/jury.md)
or [try a whole source on a received answer](../core/engine/cli/README.md#what-if-an-entire-source-disappears).

## Which receipt would you recover?

```sh
setup=20261203-093000-verification-intake-commons-codec-455-la-71fbd946
itl ask java/budget --save budget
itl ask java/attempt --save attempt
itl questions compare budget attempt
itl ask java/budget --without "$setup" --save budget-gap
itl ask java/attempt --without "$setup" --save attempt-gap
itl questions compare budget budget-gap
itl questions compare attempt attempt-gap
itl ask global/trace --project java --input receipts --id "$setup"
```

Both [budget](projects/java/questions/budget.json) and [attempt](projects/java/questions/attempt.json)
cover six of thirteen historical refutations. They share only two. Four lose support and four gain it
if you switch readers. Three Maven cases have neither form of support.
Budget needs the setup receipt for both Commons Codec #455 `uniform` questions.
Only the one under `strict-hex-1` has attempt coverage too. The base question loses its last support.
The assessment's `formal` stays outside budget and covered under attempt.
A decision about which evidence standard to accept belongs to the reviewer. No JVM verdict changes.

**What if the team changed readers just as the receipt went missing?**
Run `itl questions compare budget attempt-gap --cross`. Both saved answers
cover the assessment's `uniform`. The other two combinations show why
that agreement could mislead you. Only budget loses coverage when the
receipt disappears. Add `--case` and the full ID printed for that case
to see the required records and the exact gap. The [same command](../core/engine/cli/README.md#what-if-both-the-rule-and-the-evidence-changed)
works with two received answers outside Git.

Try withholding `20261203-125200-verification-intake-commons-codec-455-79c68804` instead.
The two assessment questions lose all their support. The base retains budget coverage.
Inspect a full case with `--case ID` or pass its ID to the same trace command.
Use `--json` on a comparison for differences and the underlying evidence IDs.

### Find the most consequential receipt without knowing its ID

Run both questions on the same inventory, trying every visible record separately.
The comparison checks both saved calculations, then ranks all 17 receipts by how many
cases would lose their last answer. Use fresh save names if you run this again.

```sh
itl ask java/budget --withdraw-each --save costs
itl ask java/attempt --withdraw-each --save attempts
itl questions compare costs attempts
itl questions compare costs attempts --id 20261203-093000-verification-intake-commons-codec-455-la-71fbd946
```

The first two columns count lost answers for budget and attempt. **Lost ≥1 answer** counts
distinct cases losing at least one answer. **Lost last answer** counts those left without any.
The Codec measurement ending `79c68804` and Numbers receipt ending `cc38bae2` tie at two
in that last category. The Codec setup costs two budget answers but only one last answer.
The comparison leaves the choice of acceptable evidence to you.

Keep the Codec setup receipt withheld in both saved readings from
[the earlier example](#which-receipt-would-you-recover).

```sh
itl questions compare budget-gap attempt-gap --withdraw-each
itl questions compare budget-gap attempt-gap --id 20261203-125200-verification-intake-commons-codec-455-79c68804
```

Among the 16 remaining receipts the measurement still costs two cases
their last support, both under attempt. Budget already lacks the setup
receipt for the assessment's `uniform`. Losing its measurement now costs
zero additional budget answers.

## Find the record behind a changed case

Run `itl questions compare before after --upstream` to find cases with changed inputs
even when the readings agree. Add `--case ID` for [the paths and sources](examples/lockfile/README.md#what-changed-under-stacker).
Add `--values-for RECORD` to see the changed facts and gaps for that one record.
Those values may be private.
In the [panel example](examples/readers/README.md#can-another-candidate-change-without-changing-the-assignment),
a different mark on pitch 572 leaves the chair reviewing pitch 782.
In the [catalog example](examples/glossary/README.md), a single revised definition
changes what readers see behind eleven older listings.

```sh
itl ask java/review --save advice
itl ask java/reports --save violations
itl questions compare advice violations --case 1-3-ask
itl ask java/reports --case 0-3-ask
itl ask global/trace --project java --id reading/0-3-repeat
itl ask global/references --project java --id 0-3-repeat
itl ask global/references --project java --input receipts --id 20261203-093000-verification-intake-commons-codec-455-la-71fbd946
```

At `1-3-ask` the three recommendations agree on `open`, yet the report of a
violation goes from `yes` to `no` when status is supplied. Look at selected versus
repeat too. Each measure finds one disagreement, on different cases.
Use [a received answer](../core/engine/cli/README.md#compare-with-a-colleagues-reading)
or [try a later revision](examples/manifests/README.md) without changing the question.

A [reader's question](projects/java/questions/reports.json) checks violation reports across all three pairs.
Repeat and status differ on `0-3-ask` and `1-3-ask`. Only the second also differs between selected and status.
At `0-5-ask` there was no usable response. The comparison keeps that case unresolved.
The trace looks back at recorded dependencies. [References](questions/references.json)
finds every direct link in the opposite direction, including repeated citations and context.
Both use observation IDs. The first line of a JSONL inventory is a schema header.

## Take the study to a different project

The [exhibition kit](examples/exhibition/README.md) is a complete example for a separate Git project.
Copy it from this checkout into a new project to compare the printing team's two-source
rule with cataloging's one-source rule on the same events.

```sh
mkdir -p "$HOME/.cache"
project=$(mktemp -d "$HOME/.cache/exhibition.XXXXXXXX")
git init -q "$project"
cp -R .itl/examples/exhibition "$project/.itl"
(cd "$project" && itl ask museum/print --input five && itl ask museum/print)
```

Only the domain reader knows about copies, corrections or event order. The example
also checks when a previously accepted year lost support and which records caused it.

## Change the measurement

```sh
itl ask java/review
itl ask java/review --measure seen --json
itl ask global/trace --project java --id reading/0-5-status
itl ask pelican/review
itl ask pelican/review --measure manuscript
```

* [Java](projects/java/questions/review.json) compares the selected record, an unchanged repeat and a reading with status supplied where missing.
  Of 36 planned lookups, 14 lack comparable responses, including `0-5-ask`. An explicit answer of “unknown” counts as a response.
  Six recommendations changed between selected and status. Only one report of a violation changed, on a different lookup.
  Compare `2-4-ask` across all three readings. Its recommendation already changed on the repeat.
  [These are reviewer responses](../loops/java-formal-verification/pool-status.md). They carry no authority over the JVM verdict.
* [Pelican](projects/pelican/questions/review.json) compares Plain and Repeat opening ballots for 54 observed crews.
  Here Repeat offers each writer another draft. The winning writer changed for 23 crews and the winning manuscript changed for 27.
  In `story-0423` the defender won twice with different manuscripts. Try tracing `story-0423/repeat`.
  Each observation names the public vote lines. The sample omits later [debate](../loops/pelican-swarm-benchmark/reserve.md) and private text.

## Try a private question

```sh
itl questions copy java/review violation
```

In the private file at the printed path, change `question.measure` from `parent` to `seen`. Keep the original definition in Git unchanged.

```sh
itl ask java/review --draft violation --save first-reading
itl questions verify first-reading
itl questions diff java/review violation --as violation
```

For a calculation beyond these settings, [use Python](../core/engine/python/inference.md) directly.
Try grouping the Java readings by differences in the prepared text. See [the Pool calculation](projects/java/python/project_pool.py) for one approach.
If a question earns a place here, review a small declaration in `projects/<id>/questions/` with an example and a check.
Put a shared question in `questions/` and try it against both projects. Leave personal drafts, patches and saved answers outside the checkout.

## Follow a reviewer back to its prepared input

This example runs from the Git root with just this folder and the installed CLI.
It exports two readable modules to a new private directory and uses the same pinned data as the CLI.
You can edit those copies for an experiment. The CLI continues to run its embedded versions.
Each reading links back to its attempt by the label `recorded reply`.
The attempt holds the digest of the prepared request.

```sh
work=$(mktemp -d "$HOME/itl-reader.XXXXXXXX")
itl python --inference "$work"
itl python --questions "$work"
python3 -I -S -B - "$work" <<'PY'
from pathlib import Path
import json, sys, tomllib
sys.path.insert(0, sys.argv[1])
import itl_inference, itl_questions

print(itl_inference.__file__, itl_questions.__file__)
root = Path(".itl")
project = root / "projects/java"
settings = tomllib.loads((root / "project.toml").read_text())["projects"]["java"]
with (project / "fixtures" / settings["fixture"]).open("rb") as stream:
    h = itl_inference.Ledger.read(stream, expected=settings["sha256"])
spec = json.loads((project / "questions/review.json").read_bytes())
answer = itl_questions.evaluate(h, spec, {"measure": "parent"})

def prepared(slot):
    links = h[slot[0]["id"]]["links"]
    attempt, = [link[1] for link in links if link[2] == "recorded reply"]
    return h[attempt]["facts"]["prepared"]

pair = answer["pairs"][1]  # selected vs status
for case in pair["changed_ids"] + pair["same_ids"]:
    slots = answer["cases"][case]
    if prepared(slots["selected"]) != prepared(slots["status"]):
        print(case, "changed" if case in pair["changed_ids"] else "same")
print(len(pair["unresolved_ids"]), "unresolved")
PY
```

Eight comparable lookups have different prepared inputs. Six recommendations changed.
Try replacing `parent` with `seen` and see which one changes.
The prepared input alone cannot establish what the provider received.

## Check against the public sources

The catalog reads data. The following separate check executes repository Python, so run it only in a trusted full checkout, from the root.

```sh
python3 -I -S -B .itl/tests/verify_fixtures.py
python3 -I -S -B .itl/tests/verify_reports.py
python3 -I -S -B .itl/tests/verify_settled.py
```

It rebuilds both samples in memory, checks their bytes and pins, and compares case membership to calculations from trial attempts and [Reserve ballots](projects/pelican/python/project_reserve.py).
It checks all 36 planned lookups against the frozen schedule and reports what changed among the eight crews that replaced a nominee.
The pins detect changes relative to this manifest. They cannot authenticate a copy of the repository.

To check the additional inventories and every single withdrawal against the independent readers,
run these in the trusted source checkout. They read the pinned cohort and its reviewed outputs
or the public Reserve CSV. Neither is required to ask the portable questions.

```sh
python3 -I -S -B .itl/tests/verify_receipts.py
python3 -I -S -B .itl/tests/verify_votes.py
```
