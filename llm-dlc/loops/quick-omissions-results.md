# Which timing names correspond to omitted tests?

The old count included every timing name left in the [selector](../../lib/tools/quick_tests.py)
after the draw. A name can outlive the test. The new report compares those
same names with the register and the rows already supplied by selection.
It does no further discovery. Keep the filter intact, since a name missing
from the register can still identify a runnable method.

## A controlled comparison

Two runs used the same invented files with one controlled draw. The comparison
repeated both runs without the draw. The input to the earlier runner came
from `3555ad7de277`. In each pair the worker plan, passed and skipped methods,
exit code, guard classifications and selection facts agreed.

| Filtered file and method names | With the draw | Without the draw |
|---|---:|---:|
| Earlier count | 8 | 9 |
| One default-tier registration | 3 | 4 |
| One other-tier registration | 1 | 1 |
| Duplicate registration | 1 | 1 |
| Seen only during selection | 0 | 0 |
| Unmatched timing name | 3 | 3 |

The three unmatched names were a removed method, the earlier name of a
renamed method and an inherited method. Only the fixture author knew which
was which. The inherited method would have failed if the filter had dropped
its name. The new name and an unlisted method with no timing history both
ran and passed. Another case reported a skip. Both versions exited zero.
Drawing the eligible method added exactly one pass.

## Guard omissions

Four record links named three distinct filtered guards. The comparison
also matched a guard that ran. The three filtered selectors had these
least times across three samples.

| Test file | Minimum | Would the timing filter still exclude this guard at one second? |
|---|---:|---|
| `test_alpha.py` | 1.00 s | No. Two records shared this guard. |
| `test_beta.py` | 1.01 s | Yes |
| `test_gamma.py` | 0.70 s | No |

Only `test_beta.py` still had a guard above the hypothetical ceiling.
The comparison neither grants permission nor estimates the duration of a run.
The threshold remains 0.2 seconds.

The [draw controls](../../lib/tools/test_quick_draw.py) also cover a completely
filtered file and a discovery row in a named file. The [guard controls](../../lib/tools/test_guard_evidence.py)
cover a missing comparison. [Factory](../../factory/commands/tests.py) keeps
older counts in their original wording. The compact answer and private
selection receipt retain their original fields. Neither can reconstruct
unmatched timing names from an earlier run.
