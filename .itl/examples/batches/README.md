# Did the setup job keep its promise?

For **five tasks with multiple submissions**, start with
[which receipts would restore the answer](retries.md) on the history input.
The four tasks below come from a separate batch.

Copy this directory as `.itl` in a fresh Git project. With the installed CLI and
Python 3.11+, ask about the first job submitted for each of four setup tasks.
Then follow the same tasks to the jobs marked current in the batch map.
Use fresh save names and keep the printed pins separately.

```sh
itl ask setup/outcomes --input first --save early
itl ask setup/outcomes --save late
itl questions compare early late
itl questions verify early --show
```

| Task | First job | Current job |
| --- | --- | --- |
| Codec | Failed | Passed |
| LZ4 | Receipt missing here | Passed |
| Jackson releases | Failed | Passed |
| Jackson tip | Passed | Same job, passed |

Of three known first outcomes, two were unexpected under the [pass requirement](projects/setup/questions/outcomes.json).
All four current jobs passed. Count one job per row, even if the row has several
replacements. The first LZ4 job has no receipt in the source checkout. Its later
success leaves the first outcome unknown.

## Did the same cases stay in each group?

```sh
itl ask setup/outcomes --input first --group-by exit --save before
itl ask setup/outcomes --group-by exit --save after
itl questions compare before after
```

The zero-exit group goes from one failure in two to none in four.
Codec changed status within the group. Jackson releases entered from
exit one. LZ4 entered from the unassigned group as a result became
available. The first missing receipt still cannot tell us an exit code.

## Would checking the exit code be enough?

Each available receipt has one step. Make a private copy with
`itl questions copy setup/outcomes exits`. In the printed file set
`question.measure` to `"exit"`, `expected` to `[0]`, replace `"exit"` with
`"status"` in `context`, and update the title and
assumptions to describe the single step's exit code. Keep the first input fixed.

```sh
itl ask setup/outcomes --input first --draft exits --save codes
itl questions compare early codes
itl ask setup/outcomes --draft exits --save later-codes
itl questions compare late later-codes
itl questions compare codes later-codes
itl ask global/trace --project setup --input first --id 20261213-100000-proof-follow-ups-codec-xxh32-codec-xx-fa555ac7
itl ask global/trace --project setup --id 20261213-100000-proof-follow-ups-codec-xxh32-codec-xx-26a6d3f7
```

If you received just the first exit reading and the current job status,
try both rules on both inventories in one command.

```sh
itl questions compare codes late --cross --case codec-xxh32-codec-xxh32
```

Both saved readings classify Codec as expected. On the first inventory,
switching from exit to status flags Codec. On the current inventory
neither rule flags it. The missing first LZ4 receipt remains unresolved
under both rules. Use `--case lz4-pr181-lz4-pr181` to see the gap.

Only Jackson releases exited nonzero. Codec exited zero but its first receipt
credited 8 tests against a minimum of 40. The later job credited 55 from JUnit XML.
The code and status rules agree for every current job. Follow the two links to different
work digests. Both failures and the missing result have replacements with changed
work. These records cannot establish that rerunning an unchanged job would help.
The job status concerns setup only. No command here runs the jobs.

## Check the source

The offline questions use the two projections pinned in [project.toml](project.toml).
For a separate source check run the following from the full trusted in-the-loop
checkout. This explicitly runs [check.py](check.py) and repository Python.
It checks `verification/batches/proof-follow-ups.json`, the selected job definitions,
their work digests and receipt bindings. A combined pin covers the seven distinct
job files, six receipts and one absent receipt. Both projections must reproduce
byte for byte. The source explanation for Codec is in
`verification/setups/proof-follow-ups/setup-record.md` under J13.

```sh
mkdir -p "$HOME/.cache"
modules=$(mktemp -d "$HOME/.cache/batch-reader.XXXXXXXX")
itl python --inference "$modules"
itl python --questions "$modules"
python3 -I -S -B .itl/examples/batches/check.py "$PWD" "$modules"
```
