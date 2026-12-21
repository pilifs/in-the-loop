# What if both workers check the same vote?

On [0086](../duet-study/duet.csv#L61) both workers opened vote 4.
All four replies with a checked name correctly said Brief. Vote 3
came from the same prepared reader input. It chose File. Both
opening reports had assigned it to Brief. **Checking the selected
vote perfectly can still leave a false impression of agreement.**

I would keep the checked name and offer a link to the other
response to the same reader input. Try `python3 quick.py 86`,
then `python3 quick.py 440`. Both show the same choice of ballot
and the same pair of conflicting original votes.

## A prediction that failed

I [predicted](forecast.md) that workers would cover a larger
fraction of the votes they disputed than of the ones they both
misidentified. I restricted that comparison to stories containing
both kinds of vote. I counted a vote only once per story, even if
both workers requested it.

| Opening reports | Stories | Dispute | Both wrong | Both correct | Invalid requests |
|---|---:|---:|---:|---:|---:|
| Both kinds present | 33 | 17/103 | 16/73 | 17/88 | 3 |
| Other clear reports | 16 | 7/26 | 1/5 | 17/97 | 1 |
| At least one unclear | 5 | — | — | — | 0 |

The first row gives **16.5%** coverage of disputes and **21.9%**
coverage of shared mistakes. Even assigning all three invalid
requests to different unopened disputes would give only 20/103,
below 16/73. The possible difference runs from −9.52 to −2.50
percentage points. These bounds describe the recorded selection.
The workers' reasons for looking remain private. On the five
unclassified panels they reached eight distinct ballots out of 40.

## What changed when a name appeared?

I matched on story, worker and copy. The requested vote was
fixed before either display. Each cell below gives correct,
wrong and abstaining replies in that order. Copies and workers
share material.

| Stories | Raw | Named |
|---|---:|---:|
| 33 in forecast | 64 / 15 / 47 | 120 / 0 / 6 |
| Other 16 clear | 30 / 8 / 24 | 60 / 0 / 2 |
| Five unclear | 8 / 2 / 10 | 19 / 0 / 1 |

Of 208 matched pairs on valid lookups, 78 went from abstaining
in Raw to correct in Named and 23 from wrong to correct. Four
went from correct to abstaining. On [0440](../duet-study/duet.csv#L237)
both workers opened 4. With its name the defender got it right
twice and the critic abstained twice. I would preserve separate
challenges even when the workers request the same source.

The four invalid requests received no vote in either display.
On **0528** the defender still answered Brief twice in Raw.
The two Named replies abstained. Neither display supplied a
name here. No selected ballot exists to grade those answers.

## An alternative to a wider search

Across all 54 stories the workers chose the same valid ballot 21
times. Pair that ballot with its other Duet response. In five
cases the original reader changed choices. In five cases both
opening reports got the other response wrong. These groups overlap.
On [0503](../duet-study/duet.csv#L251) both peers chose 2 and all
eight answers were correct. Vote 1 also chose File, yet both
opening reports put it in Brief.

These additional ballots exist in the ledger. Their effect on
workers is unknown. Keep the workers' requests and independently
compare the current offer with an optional link to the paired
response and a link to another agreement chosen without seeing
the answer. Check openings, additional shared errors exposed,
counterarguments, cost and the scene each worker pursues. A
correct reference leaves the editor free to reject the advice.

*Independent reading from public choices. Run `python3 decisions.py`
to recompute the counts and inspect every duplicate. The
[review](independent.json) reopens requests for vote 4.*
