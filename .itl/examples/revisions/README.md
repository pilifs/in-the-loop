# Did two batches disagree about the same commit?

Two batches report verifying the signature of Spring Framework commit
`ef3426f033060917e38d519c43dc47f30c036774`. A [third batch](../../../verification/setups/spring-02-web/input-lock.json#L306)
says `not-checked`. If you're reviewing differences in setup coverage,
flag this commit. If you're looking for conflicting findings about
the signature, the third batch has no finding to compare.

## Prepare the records

From a trusted full checkout with the Git history, Python 3.11+ and
`itl` on PATH, review and explicitly run [project.py](project.py). It
reads the pinned input locks under `verification/setups` at two local
revisions. No mirror, signing key or setup tool is needed. A recipient
who already has the inventories can start at `git init` with the
[manifest](project.toml) and [proposed patch](review.patch).

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/revisions.XXXXXXXX")
mkdir "$work/modules"
itl python --inference "$work/modules"
python3 -I -S -B .itl/examples/revisions/project.py "$work/modules" "$work"
git init -q "$work/repo"
mkdir "$work/repo/.itl" "$work/repo/service"
cp .itl/examples/revisions/project.toml "$work/repo/.itl/"
cp .itl/examples/revisions/review.patch "$work/"
cd "$work/repo/service"
itl questions bind locks "$work/early.jsonl" --input early
itl questions bind locks "$work/later.jsonl"
```

## Start privately

```sh
itl questions fields --project locks
itl questions fields --project locks --template revision state --by commit \
  --repeats --draft signatures trial
itl ask locks/signatures --draft trial --save coverage
itl questions fields --project locks --template revision finding --by commit \
  --repeats --draft findings trial
itl ask locks/findings --draft trial --save findings
itl questions compare coverage findings
itl questions diff locks/findings trial
```

There are 596 commits. Of the 133 that recur, 12 have different
reported statuses. Across all 179 unordered pairs, 16 differ.
The second question treats `not-checked` as a gap and keeps
`missing` as [a report of no signature](../../../projects/java-proof-workflow/workloads/setup.py#L1158).
It resolves 102 repeated commits, all agreeing. The other 31 lack a
finding in at least one batch. Both questions leave 463 singletons
unresolved. Repeated batches can use the same sources and tools.

## Review a later observation

The patch keeps the two questions from a reader's trial and adds
assumptions and approved examples. It includes no evidence or bindings.
Apply it only in the disposable project after review.

```sh
git -C "$work/repo" apply --check "$work/review.patch"
git -C "$work/repo" apply "$work/review.patch"
itl questions list
itl ask locks/signatures --input early --save old
itl ask locks/findings --save now
spring=ef3426f033060917e38d519c43dc47f30c036774
itl questions compare old now --cross --case "$spring"
itl questions where "spring-02-web/$spring" --answer now
itl questions verify coverage
```

| Input | Batches | Commits | Status disagreements | Agreements with findings from every batch |
| --- | ---: | ---: | ---: | ---: |
| `979da07596` | 54 | 455 | 4 of 105 repeated | 87 |
| `970785e0e0` | 68 | 596 | 12 of 133 repeated | 102 |

Both [Java PR](../../../verification/setups/java-pr-fast-follow/input-lock.json#L374)
and [replay](../../../verification/setups/vf097-replays/input-lock.json#L529)
entries say `verified` at both cutoffs. The new Spring entry changes
agreement into a disagreement on status and into uncertainty on findings.
The lock says the key was unavailable to that batch. A reviewer could
look into why its verification inputs differed before questioning the source.

Try a third measure on the same evidence.

```sh
itl questions fields --project locks --template revision tree --by commit \
  --repeats --draft trees trial
itl ask locks/trees --draft trial --case "$spring"
```

All three entries report tree `eb51973724e29f93a1809b35f16976c8972502dd`.
These readings verify neither the actual trees nor the signatures.

## Check the calculations

From the original trusted checkout run
`python3 -I -S -B .itl/examples/revisions/check.py "$(command -v itl)"`.
The [check](check.py) recovers commits from entry IDs, enumerates every
pair, checks the cited lock positions and gap explanations and replays
all four readings. The separate top-level `pins.json` files contain
567 of the 573 earlier revision entries and 739 of the 751 later ones.
The remaining entries have only the lock check here. The two files can
share a producer.
