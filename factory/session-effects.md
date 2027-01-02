# Compare local session effects after a commit

This is an inactive exercise with invented sources. The
[runner](../build/publication/sessions/session_effects_example.py) creates a child in a fresh directory,
isolates its home, caches, journals, archives and stores before importing
the implementations and checks for an empty list. Each side gets a new
disposable checkout. There is no live reader, network destination, release
decision or change to the ordinary writer.

## Run one case

From the checkout with Git, jj, Python and ITL already available, choose
one case from the table. Keep the 60 second and 1 GiB experiment limits.
No case accepts a source or destination path.

```sh
export TMPDIR="$HOME/.cache/in-the-loop"
umask 077
python3 lib/tools/experiment.py -- python3 -B -m factory.session_effects_example missing
```

A successful negative control has `expectedOutcomes` true and at least one
stage with `verified` false. Look at each stage's `rows`, then the gap count
and `next` instructions under each column. Zero exit means the observed
states matched the exercise. Never treat it as permission or proof of
remote custody. A stopped comparison leaves the obligation open.

## Effects matrix

| Case | Legacy observation | Event observation |
|---|---|---|
| `explicit` | Named writer submission, manifest, local segments and raw archive | Matching authored bytes, protected binding, local segments and private original |
| `automatic` | Writer selects the submission | Adapter derives its own submission |
| `ordinary` | Plain commit hook, then its already-landed branch | Ordinary snapshot and repeated admission through the adapter |
| `partial` | Only the selected file and generated trace path | Only the selected authored file |
| `satisfied` | Real already-reachable submission followed by the receipt-return path | A second attempt satisfied by the existing commit |
| `merge` | Both parents and the private parent's manifest | Both parents, exact member cut and satisfaction at the merge |
| `replace` | Rewritten sibling retains the old manifest binding | Rewritten sibling carries the earlier occurrence in protected evidence |
| `missing` | Accepted, one run stream absent | Same omission detected independently. Both replay once more without duplicating the result |
| `failure` | Two siblings sealed, one warned and owed | Same. The commit stands and repeating the retry adds no second occurrence |
| `rewrite` | The first bytes were lost before retry | Same. The physical read differs from the earlier requirement. The new version cannot complete it |
| `interrupts` | Stop after admission and on both sides of the run hook, seal call and stream write | Same, plus interruptions around recording and joining the Git outcome |
| `originals` | A missed original is logged locally. The comparison shows the missing bytes | The original is owed and warned. Both readers check before and after retry |
| `providers` | Private backfill retains helper and silent originals without a new binding | Private census also captures the silent session's unbound redacted cut. Neither publishes a helper. The unknown entry stays unavailable |
| `siblings` | The private backfill reports one unreadable input and keeps two siblings | Independent reconciliations keep the two healthy streams available. Both retry after access returns |
| `readback` | Shared run hook seals one occurrence across two calls | Shared control rejects an altered pack read |

## What counts as evidence

The [comparison](../build/publication/sessions/session_effects.py) pins the schedule before the
action. The two input columns must agree on the case, logical occurrences,
order, generations and expected byte digests. Each side has its own physical
store and binding destination. A missing effect fails even when both sides
omit it. An intentionally excluded effect fails if observed. A failed
predecessor blocks later credit only in that stream.

The [local fixture](../build/publication/sessions/session_effects_lab.py) checks a durable Git receipt,
the candidate and selected tree, activity link, stored descriptors and actual
redacted bytes. It reads the restricted inventory and packed member back,
verifies its exact destination, reconstructs every prefix in predecessor order
and checks the digest at each boundary. The event owner stores private
originals in a separate database. The exercise reads those suffixes in order
and verifies the materialized cut against the admission and the journal.
A local spool receipt supplies no evidence of a remote copy.

The [fault controls](../build/publication/sessions/session_effects_cases.py) interrupt calls in the fixture
process. They reuse the same durable submission and reopen the stores. They
do not simulate a power loss. The three independent captures in `siblings`
are separate requests. A joint request with an unavailable input remains a
different obligation. Neither repeating a receipt nor clearing a folder
retry note proves that a file overwritten in the meantime was ever archived.
The independent schedule keeps that loss visible. Nothing here reconstructs
lost bytes, changes the normal operator warnings or grants authority to
accept loss.

The legacy backfill uses invented provider roots. The event census sees
the same helper metadata. Provider names, records, file contents, warning
details and physical paths stay out of the matrix. It contains fixed labels,
aggregate counts and digests of the selected evidence. This complements the
[offline session preflight](session-preflight.md), whose pending decisions
alone cannot prove a physical write.
