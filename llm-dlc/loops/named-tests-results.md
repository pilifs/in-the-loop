# Ask one saved run about a test by its name

Round ink-q132, 27 December 2026. `python3 factory test named` answers what a run recorded about Python tests that somebody names. They
need no regression record.

## Why

A reviewer who can't run a test needs to know whether the worker's run did. `test guards` only takes tests that a record links, and a
file that passed doesn't say which of its methods ran.

## What it does

It joins what was there. The name and tier come from the test register and the source, as for a guard. The commit's definitions, the tree
of the run and the verdict come from the checks behind `test guards` and `test compare`, so a linked test has the same verdict in all of
them. What each attempt recorded comes from the reader behind `test failures`.

| Answer | Needs |
|---|---|
| `first pass` | a clean first attempt at the file in which this very test passed, in a run for its tier |
| `passed on retry` | its failure in the first attempt and a clean retry |
| `failure`, `skip` | that result in every attempt that has the test |
| `case absent` | a clean attempt at its file without this test |
| `file absent` | a run that didn't select the file |
| `unknown` | anything else, with what is missing |

An unknown name, a changed test file or an unreadable attempt only affects its own test. If the run doesn't cover the commit, no
attempt is shown. The answer never says why a test is absent or which lines ran.

## Worked example

The real runner ran a made-up file in a made-up Git repository. One test fails the first time, one belongs to the slower tier.

| Test | Run for `unit`, file `verified-retry` | Run for `tool`, file `clean-pass` |
|---|---|---|
| `test_reads` | unknown, it passed and another test failed in that attempt | first pass |
| `test_once` | passed on retry | first pass |
| `test_baseline`, tier `tool` | skip | first pass |
| `test_gone`, not registered | unknown | unknown |

## Found on the way

in-r found that a test's full name was taken from today's packages. With an `__init__.py` more or less than in the commit, a test that
had passed looked absent, in `test guards` as well. Both now refuse the test then.
[esc-798abc5fbd0147ffb6cadf7311c55484](../regressions/esc-798abc5fbd0147ffb6cadf7311c55484.json)

## How it was checked

- Eight new tests ask made-up runs whose receipts the real runner wrote. They swap the method at equal counts and cover both tiers, a
  namesake, retries of the test and its siblings, a changed source, register and package, an unreadable attempt and other trees.
  One watches which files are opened: the receipt and the attempts at the named files, no log and no other run.
- In each of them the linked test has the verdict of `test guards`.
- On `324a56b4d330` `test guards` calls the linked test `left out` as soon as such a file appears. Without the comparison the new test fails.
- Deliberate faults are all noticed.
