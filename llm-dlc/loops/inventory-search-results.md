# Search for script callers in the admitted tree

On 27 December 2026 the [writer](../tools/writer_projections.py) found all
19,708 matches in 4.628 seconds with a single Git search. The complete
`script_outputs` call took 26.954 seconds elapsed and 50.327 CPU seconds in
a disposable directory. This includes selection, materialization and both
renders. It excludes service scheduling and publication.

## Same revision and inputs

Git 2.53.0 read `acd0da2a3587c0a9cdd7e7cb85b218462b7e88c9` offline.
Its 511 scripts had 392 distinct basenames. The old command gave Git one
`-F -e` pattern per basename. The new command uses one escaped POSIX extended
expression so Git can pick the leftmost, longest match across all names.
Both use `-o -I -z`, the same revision, page extensions and exclusions.

Each row times just the Git command once per implementation with `LC_ALL=C`
and Python UTF-8 mode. Elapsed seconds use a monotonic clock. CPU seconds
sum child user and system time across Git threads.

| Search | Hits | Old elapsed | New elapsed | Old CPU | New CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| `lib/tests/costs.json` | 1,196 | 49.644 | 0.165 | 49.697 | 1.316 |
| `llm-dlc/index.json` | 55 | 8.759 | 0.189 | 9.050 | 1.055 |
| All other eligible pages | 18,457 | 23.403 | 3.836 | 130.094 | 26.359 |
| Sum of three separate commands | 19,708 | 81.806 | 4.190 | 188.841 | 28.730 |

An initial old search of the costs file in `C.UTF-8` reached the probe's
55-second cap after 54.151 CPU seconds. It yielded no accepted answer.
The comparison used three disjoint selections to bound each measurement.
The sum includes three startups and gives no single-process baseline.
The new unpartitioned search took 27.104 CPU seconds in `C`. In `C.UTF-8`
it took 3.584 seconds elapsed and 27.509 CPU seconds with identical bytes.
Host load and filesystem cache state can change these timings.

## Byte comparison

Each old stream was in Git tree order. Merge the disjoint file groups in
`git ls-tree -r -z` order, retaining every hit within a file in its original
position. The new command matched each group and the combined stream over
5,112 paths byte for byte. Feeding the combined old stream to the original
projection produced the same two files as the new full call.

| Output | Bytes | SHA-256 |
| --- | ---: | --- |
| Git matches | 2,674,390 | `a6d076484f1db53febe32a3a7e8174bb668c66964328a4e2a6fceb6579735d9c` |
| Inventory JSON | 534,365 | `3dda0748ebe994312f0b7bf85c610b613cd7e2832fa74fd395b88ce27d6099cd` |
| Inventory Markdown | 154,098 | `dac27990547625f6be024a88749ca6e075bbc7609c6fe9805d0d340bfe2139fd` |

The [quick comparison](../../jobs/test_script_inventory_commit.py) pins a
small tree and checks explicit ordered matches, both renders, empty inputs
and failures. Ten further invented trees agreed in each locale, including
overlaps, punctuation, invalid bytes and repeated hits. One fixture with a
newline in an executable name reproduced the same `KeyError` on both sides.
Git splits such a pattern. The writer retains the original arguments for
that case and for expressions of 64 KiB or more to avoid a large single
argument. These cases retain the original cost. No failed search is retried
as a different query. The [test strategy](../regressions/strategies/inventory-search.json)
describes which inputs the saved landing cases lack.
