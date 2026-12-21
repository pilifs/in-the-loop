# Which receipts would restore the answer?

Copy the batches folder as `.itl` in a fresh Git project. Use an installed
`itl` with Python 3.11+ from anywhere inside it. Each save needs a new name.
The [question](projects/setup/questions/repeated.json) counts setup jobs
whose recorded status was failed. A resubmission is another job.
Deciding that a task had **fewer** than two failures also counts as
a determined outcome. A job could fail before any test ran.

Start with the five tasks in the history of the preservation-bytecode batch.
Suppose you can see only the current receipt for each task. The history input
tags all earlier slots with the origin `prior`. One slot has no receipt in
this checkout, even before any withdrawal.

```sh
itl ask setup/repeated --without-origin prior --save last
itl questions recovery last
itl questions recovery last --case 539-landed-tests
itl ask setup/repeated --save submissions
itl questions compare last submissions
```

Recovery uses the original values explicitly. This is a retrospective
calculation for each task. It never fetches a file or reruns a job.
Compare the minimum column with the count of visible results.
Try `--case 538-landed-tests` to distinguish a source gap from a withdrawal.

## Does a resubmission count twice?

```sh
itl questions copy setup/repeated work
```

Change `group` in the printed private file from `submissions` to `registered`.
Update the title and assumptions to count only the first job per work ID
in the batch map, even if a resubmission added a source pin. Leave
`minimum` at two. The other possible group, `specified`, takes the first
job per work identity recomputed from the submitted definition.

```sh
itl ask setup/repeated --draft work --without-origin prior --save firsts
itl questions recovery firsts --case 539-landed-tests
itl questions compare submissions firsts --cross --case 539-landed-tests
itl questions diff setup/repeated work --as registered
itl questions verify last
```

Inspect the IDs included in each reading. To check the grouping, look at
`facts.jobs` for the case in [the inventory](projects/setup/fixtures/history.jsonl).
The [example patch](registered.patch) proposes one alternative. To try it in
a disposable copy after review, run `git apply --check .itl/registered.patch`
and `git apply .itl/registered.patch` at its Git root. Ask
`itl ask setup/registered` to see its intact result. The private withdrawal
and your saved answers stay out of the patch.

For 539 the first two jobs both failed. The second job kept the first
job's registered work ID and added source revision `d0822b55214c`.
Counting submissions needs both receipts to show repeated failure.
Counting first submissions per **registered** ID leaves two jobs in the
plan. The current pass already rules out two failures. Counting by
**specified** work puts the resubmission back. Hold the withdrawal fixed
when comparing those answers. Withholding the current job instead also
gives a minimum of zero, this time because both failures remain visible.

If you try a minimum of one, change the outcome labels too. The word
`repeated` would be misleading for a single failure.

## Check the source

The [reader](retries.py) checks the [batch map](../../../verification/batches/preservation-bytecode.json),
each job specification and each available receipt, including fulfillment.
The combined pin includes the absence of a receipt. For a separate check in
the trusted source checkout, run the following explicitly from the root.

```sh
mkdir -p "$HOME/.cache"
modules=$(mktemp -d "$HOME/.cache/itl-retries.XXXXXXXX")
itl python --inference "$modules"
itl python --support "$modules"
python3 -I -S -B .itl/examples/batches/retries.py "$PWD" "$modules"
```

These historical resubmissions kept the registered work ID even when they
added a source pin. The [work digest](../../../jobs/batch.py) includes the pin.
Today [`resubmit`](../../../jobs/README.md#a-batch-from-a-manifest) preserves
the pin and directs changes through the manifest. The [setup record](../../../verification/setups/preservation-bytecode/setup-record.md)
describes the failures. These statuses cannot establish repeated failure
of the same test or that the added pin caused a difference.

## Start from the receipts alone

Even with no saved question to copy, the plan lists three ways to
count attempts. In a fresh copy, inspect the values across the
`submissions` group first. The eight failed receipts belong to several
tasks. To ask about each task, run both drafts with `ask`.

```sh
itl questions fields --project setup --input history
itl questions fields --project setup --input history --support submissions
itl questions fields --project setup --input history --support submissions \
  --threshold 2 failed passed --draft failures all
itl ask setup/failures --draft all --save jobs
itl questions fields --project setup --input history --support registered \
  --threshold 2 failed passed --draft failures first
itl ask setup/failures --draft first --save work-ids
itl questions compare jobs work-ids
itl questions compare jobs work-ids --case 539-landed-tests
itl questions verify jobs --show
```

Tasks 539, 551 and 451 meet the threshold only when every submission
counts. Task 457 stays below. At 538 a failure and a pass leave the
first missing receipt decisive under both rules. For a comparison with
the adopted `setup/repeated` use `--outcomes repeated below-two` when
creating the draft to express the same conclusions with the adopted names.

## Which jobs count as the same work?

Start with the saved answer `jobs` above. Inspect the notes under
`setup/history` in the current checkout and check the inventory pin.
Then read the actual IDs in `detail.record.facts.jobs` from the saved
input. That last check requires the intact view.

```sh
itl questions fields --answer jobs --support specified
itl questions inspect --project setup
itl questions fields --answer jobs --id 539-landed-tests --json
itl questions fields --answer jobs --support specified \
  --threshold 2 failed passed --draft setup/specs trial
itl questions challenge jobs --draft setup/specs trial --save specs
itl questions compare work-ids specs --case 539-landed-tests
```

At 539 the two failed jobs share registered ID `443eaccc…`. The retry
adds source revision `d0822b55214c`. Its computed ID starts with
`aedf992f`, so both failures count under `specified`. This group gives
the same determinations as `submissions` on these five tasks. An exact
resubmission with the same computed identity would only count once
under `specified`. Nothing here shows that the added pin caused a failure.

## Which receipts would we miss most?

Start with `jobs` and `work-ids` from the two drafts above. Both
settle four of the five tasks. Imagine losing all current receipts,
then separately all earlier ones.

```sh
itl questions impact jobs --by-origin
itl questions impact work-ids --by-origin
itl questions impact jobs --by-origin --case 539-landed-tests
itl questions impact work-ids --by-origin --case 539-landed-tests
itl questions verify jobs
```

| What counts as an attempt? | Cases lost without prior receipts | Cases lost without current receipts |
| --- | --- | --- |
| Each submission | 539, 551, 451 | 457 |
| First submission per registered work ID | None | 539, 551, 451, 457 |

At 539 the two earlier failures establish repeated failure even if
the current pass is unavailable. They share one registered work ID.
Counting just its first submission leaves a two-job plan. The current
pass alone rules out two failures. Without it, either outcome is possible.

The [source check](#check-the-source) tests both outages by trying
every possible completion of the unknown results. Counting distinct
job specifications gives the same losses as counting submissions.
Task 538 is already unresolved. Neither outage can cost that answer.
The choice of what to preserve depends on the question. No job ran
again and no actual receipt was withdrawn.
