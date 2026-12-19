# Which release record would we miss most?

An archive lists the interval from each distribution release to its
base end date. Call it **long** at 365 elapsed days or more. Look at
each run of three consecutive releases in the same distribution.
Did at least two have long intervals? If a duration goes missing, keep
the release in the window and try both possible answers for that duration.

## Try the reader's question offline

Use Git, Python 3.11+ and an installed `itl`. From this checkout's root,
copy the [manifest](project.toml), [approved inventory](projects/archive/fixtures/spans.jsonl)
and [proposal](windows.patch) to a disposable project. Read the patch
first. It adds one question and checks a known positive, a known negative
and a case that must abstain with one duration missing.

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/windows.XXXXXXXX")
git init -q "$work/repo"
cp -R .itl/examples/windows "$work/repo/.itl"
mkdir "$work/repo/service"
cd "$work/repo/service"
root=$(git rev-parse --show-toplevel)
git -C "$root" apply --check .itl/windows.patch
git -C "$root" apply .itl/windows.patch
itl questions check archive/windows
itl ask archive/windows --save two
itl questions impact two
itl questions impact two --id ubuntu/saucy
```

The intact inventory has 61 series and 57 windows. The rule finds
32 that meet the minimum and 25 that fall below it. All 57 have an
answer. Hiding Saucy alone costs three, more than any other single loss.
All three were **below** the minimum.

| Window ending at | Oldest | Middle | Newest |
| --- | --- | --- | --- |
| Saucy | Quantal, long | Raring, short | Saucy, short |
| Trusty | Raring, short | Saucy, short | Trusty, long |
| Utopic | Saucy, short | Trusty, long | Utopic, short |

Saucy is on line 20 of the Ubuntu table. With its duration hidden,
each row could have one long interval or two. Dropping the missing
record from the plan and counting only visible long intervals would
incorrectly give three definite negatives.

```sh
itl questions impact two --group-by distribution --by-link uses
itl ask archive/windows --without ubuntu/saucy --save missing
itl questions compare two missing
itl questions recovery missing --restore-each
```

Each of the 61 trials hides one record everywhere it is used.
Across the 171 pairs of window and record, 42 answers become uncertain.
Of the 40 Ubuntu losses, only two were positive. The other 38 are
two losses in each of 19 different windows. The two Debian losses both
belong to one window, ending at Bo. Group totals count pairs. A position
alone cannot identify a release or tell you how many windows it affects.

## Change the minimum and keep the same evidence

```sh
itl questions fields --answer two --support spans \
  --threshold 1 long short --draft archive/one trial
itl questions challenge two --draft archive/one trial --save one
itl questions impact one
itl questions compare two one --id ubuntu/saucy
itl questions compare two one --id ubuntu/trusty
itl questions verify two --case through/ubuntu/trusty
```

Now 51 of 57 windows meet the minimum. Saucy costs no answers.
Trusty, Xenial, Bionic, Focal, Jammy and Noble each cost three.
Try the window through Trusty. With both short intervals visible,
losing Trusty cannot change the original negative answer. Under the
new rule that same loss makes the positive answer uncertain.
Neither rule changes the archived dates or selects a recovery action.

## Check the source separately

The [projector](project.py) checks the exact Ubuntu and Debian CSV
pins from `distro-info-data` version `2026.10.12-0ubuntu0.26.04.1`.
It includes releases dated through 2025-12-31. It uses the base
`eol` column, ignoring extensions. Dates can extend beyond the cutoff.
This is a retrospective question about the listed intervals. It
cannot tell us what was known at release, whether maintenance
actually lasted that long or whether any version is supported today.

With the matching public tables, run this explicitly after reviewing
the code. It creates another disposable checkout. The [check](check.py)
compares the inventory byte for byte, independently sorts the releases
by date, checks the source lines and tries both completions of every
single withdrawal under each rule.

```sh
python3 -I -S -B "$root/.itl/check.py" "$(command -v itl)" /usr/share/distro-info
```

To study different dates or a different definition of long, keep the
old inventory for replay. Review a separate projection and pin its bytes
as a new input. Changing the threshold in this question changes only
the number of long releases required.
