# VF-150 and the first pin

`python3 factory test escapes VF-150` checks the current reader and shows the original and fixed outcomes.
**Pass the first object a producer emits to its real consumer before retrying. Include an invalid sibling.**

An escape counts from the worker's final handoff. The [original change](../../jobs/setup.py) reported 38 setup
tests passing. A [later setup](boot-u06-u10-json-conversion-setup.md#what-was-decided) found the defect before
landing. Completing a shallow mirror produced `unshallowed`, which the lock refused. A retry found the mirror
complete and wrote `held`. [VF-150](../../verification/findings.md#vf-150-a-pin-job-that-completes-a-shallow-mirror-writes-a-word-the-input-lock-refuses)
records the repeat failures and stays open.

## What the saved case checks

Starting at `d9a104f2d4e4d7759a46e234478a46a27ad40a4f`, `5391cb247a227c2df2dd584980a0bf0fe21c2b50`
added the [record](../../lib/tools/escapes.py) and [saved case](../../replays/setups/made-up-vf-150.json).
No complete public first pin was available. We used `replay.py save setups vf-150 --made-up` with an
independent `--answer`. Only `how` varies in the made-up pinned lock. The [adapter](../../replays/setups/component.py)
loads `jsonschema` before timing and calls `jobs/setup.py::lock_problems` for each value.

```sh
python3 lib/tools/replay.py run setups --code aca4df77ca7ba435f3b6409b6558a660f15b84fc
python3 lib/tools/replay.py run setups --code da185afa0a3212e0f41b28d67b34b199cf3f781f
python3 factory test escapes VF-150
```

| Revision | First pin, `unshallowed` | Retry, `held` | Invalid, `other` | Time for all three |
|---|---|---|---|---|
| Original `aca4df77ca7b` | Rejected at `entries/0/how` | Accepted | Rejected at `entries/0/how` | 2.07 ms |
| Fix `da185afa0a32` | Accepted | Accepted | Rejected at `entries/0/how` | 1.37 ms |
| Working tree on `d9a104f2d4e4` | Accepted | Accepted | Rejected at `entries/0/how` | 1.57 ms |

Single observations on 25 December 2026 with Python 3.14.4 and jsonschema 4.19.2. For each revision we
checked the function's source filename, traced all three schema opens during the saved answer and matched
the file bytes against the following Git blobs. Each historical run used its own extracted tree.

| Revision | `jobs/setup.py` | `jobs/schema/input-lock.schema.json` |
|---|---|---|
| Original | `4d6d4314408d177ff4c0c71f4e4e6d92fa63cff9` | `7be075440c55026b704cff451d5338680fd2edf7` |
| Fix | `50383566a273cd9706c70da2780ab783176fea18` | `878a315c727f042eaff208e6bf4fdb878d61b2ba` |
| Working tree | `1057ede90327522fe461951925224315f6afa7e4` | `878a315c727f042eaff208e6bf4fdb878d61b2ba` |

## What caught the faults

All intentional changes used `python3 lib/tools/experiment.py` with 1 GiB, no swap and 60 seconds for the
whole process group. File substitutions used read-only mounts in a private view.

- Replacing just the schema with the original made one of eight setup cases differ.
  Ordinary replay printed `setups/made-up-vf-150: unshallowed: + entries/0/how` and exited zero.
  The named check returned `reproduced` and exited 1. It requires the exact three answers. A missing
  validator, accepted invalid sibling, missing file or different error leaves the check `unverified`.
- Reusing today's imported setup module when asking the original revision in the same Python process
  first gave a false match. The setup component now refuses a reader or schema folder from another checkout.
- `d92cc13f14df3749d6560eaa50be6c5c63352bc7` added
  [`TheRequestAndTheRecord.test_first_mirror_entries_pass_the_lock_reader`](../../jobs/test_setup.py).
  Eight scripted Git situations combine mirror presence, shallow history and a missing commit. The real
  `_obtain` hands its first entry to the real reader. All four values survived, including `cloned` and
  `fetched`. Changing only the producer's `fetched` to `producer-only` failed exactly the missing-commit
  example at `entries/0/how`. The unchanged control passed. The two isolated processes took 1.50 and 1.41 s
  including startup and peaked below 76 MiB each.

Quick run `9a8e73222d85427a9ad4700b0b16af86` passed 1,723 tests. The structural change's quick run
`c5b93e3a319541b8aac041d77ca67e4c` passed 83, including the new unit in 12 ms. Both matched all 193 saved
cases in 20 components. The test inventory, guide links and retired names passed.

## Remaining work in priority order

1. Leave the field check open. At the next natural setup with a shallow mirror, confirm that its first pin
   produces the accepted lock without another job. A later `held` entry cannot establish this.
2. Keep `jobs/test_setup.py::WhatThePinJobFinds.test_shallow_mirror_is_unshallowed_or_flagged_and_gradle_rebuild_names_gradle_properties`.
   It checks what local Git actually produces. The quick selector omitted it. No slow, full default, timing,
   proof or live setup run was started for this round.
3. When a new mirror outcome is added, include its Git situation and check its first entry. The scripted
   cases cover today's successful outcomes and cannot establish which new branches a future producer adds.
