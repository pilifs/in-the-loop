# Can we trust a vote count that was right twice?

The [late critic on story 0029](../../../loops/pelican-swarm-benchmark/witness-study/witness.csv#L7)
reported `BFFBBFFF` twice. That gives three votes for Brief. The
[original ballots](../../../loops/pelican-swarm-benchmark/duet-study/duet.csv#L3)
also give Brief three votes, on positions 3, 5 and 6. The critic named
1, 4 and 5. Before quoting a ballot, check its identity.

## Start from public evidence

From the trusted checkout root with Git, Python 3.11+ and `itl` on PATH,
review and explicitly run [project.py](project.py). It verifies two public
CSV pins and writes two separate inventories. A recipient with these
inventories can start at `git init`. Keep the manifest and patch at hand.

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/ballots.XXXXXXXX")
mkdir "$work/modules"
itl python --inference "$work/modules"
python3 -I -S -B .itl/examples/ballots/project.py "$work/modules" "$work"
git init -q "$work/repo"
mkdir "$work/repo/.itl" "$work/repo/service"
cp .itl/examples/ballots/project.toml "$work/repo/.itl/"
cp .itl/examples/ballots/review.patch "$work/"
cd "$work/repo/service"
itl questions bind audit "$work/first.jsonl"
itl questions bind audit "$work/second.jsonl" --input second
itl questions fields --project audit
```

Each of 54 stories has a critic and a defender in each of two displays.
In the early display the report request includes the checked total.
In the late display the number comes afterwards. The two copies of
a given report have different record IDs. Scheduling was shuffled.
See the [study design](../../../loops/pelican-swarm-benchmark/witness.md#what-did-the-workers-see).

## Ask privately

Compare each report with the panel it references. Keep the story, peer
and display fixed. Counting just by story would leave four records for
each case. Adding the copy number would put the two answers on disjoint
rosters. A breakdown with `--group-by` cannot repair either problem.

```sh
itl questions fields --project audit --template report total \
  --by story --by peer --by display --matches references ballots total --draft totals trial
itl ask audit/totals --draft trial --save counts
itl questions fields --project audit --template report labels \
  --by story --by peer --by display --matches references ballots labels --draft ballots trial
itl ask audit/ballots --draft trial --input second --save choices
itl questions compare counts choices --cross
itl questions compare counts choices --cross --case '["story-0029","critic","late"]'
itl questions compare counts choices --cross --case '["story-0049","critic","early"]'
```

`--cross` also runs the total check on copy 2 and the ballot check on
copy 1. The first copy of the early critic's report on 0049 is unclear
([line 19](../../../loops/pelican-swarm-benchmark/witness-study/witness.csv#L19)).
Even with an intact panel, its correctness stays unresolved.

| Check | Copy 1 correct | Copy 2 correct | Both correct |
| --- | ---: | ---: | ---: |
| Brief total | 71 of 206 | 77 of 210 | 41 of 202 |
| Ordered ballots | 28 of 206 | 30 of 210 | 13 of 202 |

Of 216 pairs, 12 have one unclear report and two have two. Of the 41
pairs with both counts correct, **15** have the wrong ballots twice,
**13** get them right once and **13** get them right twice. Try story
0390 with the same peer and display. The first report reverses all
eight ballots and the second gets two wrong. Both preserve the tie.

Try adding `--where sameInput true` to **both** template commands with
fresh draft and save names. It removes just the early critic on 0431,
where one copy had a retry. The 41 and 13 stay fixed. The flag is a
published comparison of the last client inputs. The projection cannot
establish delivery, influence, identical private contents independently,
or why a worker answered as it did. These pairs share stories and votes.

## Keep a question and reopen the original

Review the generated diffs against [review.patch](review.patch). The
reviewed version adds assumptions, titles and two example IDs. Only
the manifest and two question files need to travel in Git. Each reader
binds the inventories separately. In the disposable project, run

```sh
itl questions diff audit/totals trial
itl questions diff audit/ballots trial
cd "$work/repo"
git apply --check "$work/review.patch"
git apply "$work/review.patch"
itl questions list
itl ask audit/ballots --save adopted
itl questions compare counts adopted --case '["story-0029","critic","late"]'
itl questions where story-0029 --answer adopted
itl questions verify counts
```

Here the references identify the panel consulted for the check.
They make no claim about the worker's dependencies. The comparison
above holds copy 1 fixed. Switching the rule flags 43 more cases on
that input. To verify the earlier answer against an independent pin,
add `--pin SHA256` using the digest retained when saving `counts`.

## Check it against the sources

From the full trusted checkout, run

```sh
python3 -I -S -B .itl/examples/ballots/check.py "$(command -v itl)"
```

The [check](check.py) uses [Witness's separate reader](../../../loops/pelican-swarm-benchmark/witness-study/quick.py)
to enumerate reports from its pinned selection. It checks all 432 Duet
positions against the cited lines, with Brief in positions `11221122`.
It compares every report ID, source, reading and classification with the
[exported Python calculation](../../../core/engine/python/inference.md#count-one-outcome-per-case)
and the installed four-way comparison. It also checks the private answer
after adoption. No live calls or reconstruction of the private requests
are involved.
