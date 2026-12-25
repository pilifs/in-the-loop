# Choosing and comparing tests

Separate tasks on `cfb8c9d3baa97789d523df7f4ff54e9ef8518721`, one commit each. The tests and the before and after
tables use made-up trees, runs and times. Where a number was measured on this repository or this machine, the text says so.

## A history that can't be read is no success (C209)

`replay.py run --history` asks every recorded run besides the saved cases. If a component's history couldn't be read, it printed
"not run, RuntimeError" and still ended with 0. It now ends with 3, also when records have disappeared since the last run on the machine.
Status 1 still means that a component's saved cases couldn't be asked.

| Made-up component | Before | After |
| --- | --- | --- |
| All records read | exit 0 | exit 0 |
| Its history raises an error | exit 0, "not run" in the text | exit 3, the same text |

The [record of a test run](../../lib/tools/run_evidence.py) keeps the two apart. Saved cases that were all asked stay complete, so a linked guard among them
still counts. For `test_costs.py run` an incomplete history remains a warning. Its line now begins with "incomplete".

## The quick tests of a file (task 4 of the log review)

`python3 factory test run FILE ...` runs the quick tests of the Python test files you name. Before, the command only knew the current change. Whoever
wanted to check one file started it directly, with all its slow tests.

| `llm-dlc/tools/test_single_run.py` | Time |
| --- | --- |
| Started directly, by the log review | 183 s |
| `factory test run` with the file | 1 s, says how many tests it left out |

- `test_costs.py run FILE ...` does the same. Files go without `--changed`, `--from`, `--slow`, `--only`, `--test` and `--tier`.
- Such a run never counts as a whole default run, and it asks no replays.
- A slow test stays out here even if its own text has changed. `run --changed` is for that.
- `factory test run` and `change check` now say how many slower tests were left out.
- The [page for pairs](../../.claude/skills/pairs/pair.md) names the command, and says that "quick tests only" also rules out one slower test by its name.

## An agent says `--whole` before it starts every test (task 5)

`test_costs.py run` without `--changed` takes the whole default run, with every slow test. In an agent's session it now stops, names the quick
commands and asks for `--whole`.

| Call | In an agent's session | Everyone else |
| --- | --- | --- |
| `run`, `run --only python`, `run --test NAME` | stops with exit 2, starts nothing | as before |
| `run --whole` | runs | runs |
| `run --changed`, `run FILE ...`, `run --only rust --test NAME`, `--dry-run` | as before | as before |
| In a queued job or a promotion | as before | as before |

- `default_run.py` and `tests_leave_nothing.py` pass `--whole` along, because somebody has already decided when they run.
- A promotion doesn't pass it. It can start the runner of an older commit, which doesn't know the option. The runner recognizes the promotion by the
  `ITL_TEST_CONTEXT` that it has always set.
- `--test NAME` only limits the Rust tests. Without `--only rust` every Python test would run as well.
- `run --tier unit` doesn't ask. It leaves out the tests that start other programs, but it also has unit tests over 0.2 seconds.

## A test counts as slow only after three times (task 6)

The quick run leaves a test out if its least time on this machine is over 0.2 seconds. Whoever is left out gets no new time. So one first run on a
busy machine, or one that had to compile something once, was enough to shut a test out for good. It now takes three times.

| Known times of a made-up test, in seconds | Before | After |
| --- | --- | --- |
| 0.5 | left out | runs |
| 0.5, 0.6 | left out | runs |
| 0.5, 0.6, 0.7 | left out | left out |
| 0.5, 0.1, 0.7 | runs | runs |

On this machine 146 tests had one or two times, all over the limit. The first check with the new rule ran 110 of them and took 45 seconds
instead of 10. 15 turned out to be quick, and 29 had their third time and were out again. The others go through the same in the next runs.

## An import that names its package means that package (31)

The quick run follows the imports of each test file to the changed one. It only kept the last part of a name. `from pkg1.same import x` in a folder
that has a `same.py` of its own was read as an import of that neighbor, so a change to `pkg1/same.py` chose no test. The
[selection](../../lib/tools/test_costs.py) now keeps the package that an import names, also a relative one, and takes the module there. If the
repository has no such file, everything is as before.

It also follows the `__init__.py` of every package above a module, as Python does, and no longer only the innermost.

Checked on this repository's sources, without running a test:

| 395 test files | Before | After |
| --- | --- | --- |
| Files that Python really loads when it imports them, and that the selection doesn't follow | 294 | 4 |
| Of these, missed only by one of the two | 290 | 0 |
| Pairs of a test file and a file that chooses it | 152,713 | 142,110 |

- `factory/operational/open_jobs.py` had missed 227 test files, because `factory/commands` has a file of the same name.
- About 17,000 pairs are gone and 6,600 are new. No pair that is gone was among the files really loaded.
- The four that remain are loaded in ways that the source doesn't show. An import inside a function follows the same rule, but this check didn't cover it.

## Records alone need no look at the sources (32)

A change of traces, decisions, job results or findings alone always chooses the same three test files, the ones that read the whole repository.
To find that out, the selection read and parsed every test and what it imports. It now stops before that if nothing else has changed.

| 100 made-up tests with a module each, one trace changed | Before | After |
| --- | --- | --- |
| Chosen | 3 files | the same 3 |
| Sources read, parsed | 503, 300 | 0, 0 |

On this repository such a selection took 0.8 seconds, and over 10 if the sources hadn't been analyzed before. It now takes 0.01. Ten changes gave the same
answer before and after, among them records beside a module, beside a guide and beside a Rust test, and a Python file in a folder of records. All but
the records alone are looked up as before.

## One run on the unchanged code for each test of a comparison (35)

`replay.py break COMPONENT --tests FILE --kept FILE` shows which changes only the tests to be removed notice. Each test first has to pass on the unchanged
code. The comparison ran that twice for every file, once to see which tests it has and once more before the changes. It now remembers the first run
for the length of one comparison.

| 4 tests to remove, 4 to keep, made up | Before | After |
| --- | --- | --- |
| Runs on the unchanged code | 16 | 8 |

- Every named test still has to run and pass on the unchanged code, also a kept one that has nothing left to notice.
- A kept test isn't tried on a change that an earlier one has noticed. If nothing is left, the remaining kept tests aren't tried at all.
- Nothing is remembered from one comparison to the next.

## What changed in a list (36)

When a replay gives another answer, it shows the places that differ. In lists it looked each entry up in the other list with Python's `in`. There `1`
and `true` are the same, and `[1, 1, 2]` holds nothing that `[1, 2, 3]` lacks. The entries are now matched as the check itself compares them, as
often as they occur.

| Before the change → after it | Shown before | Shown now |
| --- | --- | --- |
| `[1, {"a": true}, 2]` → `[1, {"a": 1}, 3]` | `rows[2]: 2 → 3` | both: `- {"a": true}`, `- 2`, `+ {"a": 1}`, `+ 3` |
| `[1, 1, 2]` → `[1, 2, 3]` | `rows: + 3` | `rows[1]: 1 → 3` |
| `[1, 1]` → `[1]` | `rows: another order or count` | `rows: - 1` |
| The same entries in another order | `rows: another order or count` | `rows: another order` |

Where both sides would show the same text, a string gets its quotes: `null → "null"`.

Two lists of 1,000 entries with nothing in common took 2,000,000 comparisons of entries, and 500 took 500,000. Now each entry is written out once, 2,000 and
1,000 times. Only the explanation has changed. Whether an answer differs, the accepted answers and their digests stay as they were.

## Leftovers (task 7)

- `test_costs.py tag` put a second import of `cost` into a file whose own import is spelled another way. It now finds any import of `cost` from
  `cost_tier`. Seven registered files have one of their own. The 35 files that already have it twice stay as they are.
- `llm-dlc/tools/test_prune_workspaces.py` and `factory/test_dark_jobs.py` can be started directly, one path each. Of the 308 test files that end
  in a plain `unittest.main()`, only `examples/tools/targets/test_case_pack.py` still can't, and it says how to start it.
- The [benchmark's guide](../../lib/benchmark/README.md) now says 161 claims, as many as `conformance.json` has.
