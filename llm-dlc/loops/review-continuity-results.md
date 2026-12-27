# Who picks up a review

Q157 compares the worker receipt, desk and one-round update on the same
invented facts. The first observation is from
`324a56b4d3302406cb26d975d87f3f47a87d7867`. The [saved replay](../../replays/pairs/made-up-review-return.json)
contains an incomplete report from Oak, a declared stop five minutes later
and Cedar's handoff another five minutes after that.

## What the short views said

Before the change, Cedar received only `part  handoff  h`. The desk offered
two checks for Oak, to check the uncovered range and identify the outstanding
check. Its one-round update said that Oak had reported blocked or incomplete
work. None identified who should check whether Oak needed a return.
An initial working report before the candidate even placed the review in the
desk's in-progress category.

The receipt now keeps that first line and the same JSON event ID. It adds
the team, round, short revision, review obligation and a route to the full
evidence. The desk and update display the same explanation.

> wood/first  bbbbbbbbbbbb  Matching review due from Oak. Oak reported incomplete before handoff (10m ago). Oak declared a stop (5m ago). Actions should check whether a return is needed.

The desk groups those two checks on one row and retains both subjects.
A new report can change the next check. Age alone never changes it.
When the report matches, the desk still leaves verdicts and readiness open.

## Other controls

- With just the worker's initial working report, a long build and an
  interrupted build have identical evidence. Cedar owns the next update.
- A review may come first on the same assignment. A later revision, different
  phase, replaced base, resumed work or a missing current owner prevents the
  earlier observation from clearing a new request. The full range is used even
  when two printed prefixes coincide.
- A required decision belongs in the affected person's private blocked report
  with its owner, effect and resume condition. An unfinished check can be
  reported as incomplete. A routine wait carries no implied decision.
- The [invented cases](../../factory/test_review_continuity.py) check each
  reviewer separately, loss of observation just after the write, repeated
  reads, a restarted watch, hidden rows and an unchanged handoff event.
  The private report body, live availability and the cause of silence remain
  outside the observation. No reminder, client action or new permission is
  created.

## Missing detail on the first handoff

The first submitted implementation `a68bf0d29d1201be8ad09ca57b346b2b19e09fad`
recorded the handoff and returned the ordinary fallback to the full desk.
The short receipt lacked the reviewer. The observation gave no cause.
The worker did not repeat the write. The follow-up check uses invented
records to distinguish a moving unrelated round from an actual change
to the assignment being checked.

In run `b33aba0e3ed748ea83fc3a09f497a609` an unrelated change on every read
reproduced the missing reviewer on the original implementation. The same
invented round in `8a2340dd5cff4b52bf742b70f97257cd` showed the missing
review. Changing the owner instead left a request to verify the assignment.
The observer now checks just this team's roster and this round's progress
against the latest immutable events. It reads the current owners, reverse
session bindings, workspaces and declared boundaries in one observation.
The general desk retains its independent evidence checks.

## Active stop

After a declared stop, later waiting, incomplete or review reports removed the return check on an outstanding revision. A stop survives nonworking reports until a new boundary, closure or a working or testing report.

## Blocked stop

A reported blocker hid the separate stop and any later start from the short explanation. Show the blocker, resume condition and current watch evidence independently.

## Observation version

A missing reviewer binding hid a stop from the desk comparison key. Adding a missing report also left it unchanged. The desk comparison changes when the explanation changes, independently of time and the chosen action label.

## Contradicted range

A one-round update asked for a review and a possible return even though the base was known to be unrelated. Keep the blocker and the base check while withholding the return suggestion until the range is usable.

## Independent review checks

The four cases above were reported against the first handoff
`a68bf0d29d1201be8ad09ca57b346b2b19e09fad`. The three rule files were
unchanged in the intervening reader correction. Quick run
`ccff64c1f1124f4bb5ab8573e9eb3aa6` reproduced all four on those rules.
After the correction, all four and their controls passed in
`46e76eeb014e48a8bb48f25535a3b8bb`. This also checks that a closed
participant moving a workspace in a later round leaves the original
round's current review visible.
