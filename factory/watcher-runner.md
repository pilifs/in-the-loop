# Rehearse ordinary Pairs admissions

**Manual ownership remains the default.** The [runner](../build/landing/service/watcher_runner.py)
has no production entry point. Only the [disposable lab](../build/landing/service/watcher_runner_lab.py)
creates its target. The operator in each exercise is synthetic. No installation,
activation, standing grant, scheduling or publication follows from this work.

## What the pilot checks

1. The off state returns immediately. Shadow uses the [collector](watcher-collector.md)
   to propose work. It cannot freeze a request, run a check, prepare a conflict,
   issue a notice or move the line. A proposal carries no authority.
2. In the exercise the fixture owner separately delegates the exact handoffs to
   one runner. A nonblocking file lock admits a single drain of at most three
   members. The grant covers one repository, writer generation, policy, roster,
   edition and time window. The maintenance grant is separate. The runner checks
   the keeper's idle interval before each member and repeats the check at admission.
3. Each member keeps its own SHA. A forward candidate uses it directly. Otherwise
   the [writer](../build/landing/writer_workspace.py) privately prepares a two-parent
   candidate against the current line. Only ordinary documents directly under
   `docs/` with approved modes can enter. Campaign, managed, instruction, policy,
   runner, service and maintenance changes stay outside the pilot. So does everything below
   the folders that the [checks](../build/landing/service/watcher_runner_checks.py) name, also after a move. The pilot
   excludes generated changes too. The incoming tree supplies no executable checks.
4. [Candidate checks](../build/landing/service/watcher_runner_checks.py) inspect Git objects with
   replacements disabled. The receipt records the line-to-result comparison and
   every introduced commit against each parent. No rename folding or inference
   from an empty working change. A path changed and reverted still counts.
   A difference against the other parent can describe an already admitted change.
   Preserve that comparison, but classify incoming work against the admitted side.
5. Run the trusted guard preview for the baseline and each integration parent.
   The fixture's entire quick suite checks text lint, headings and duplicate
   headings across the combined documents. Its isolated process gets immutable
   input bytes, a fresh empty directory and interpreter libraries. It has no
   repository, writer, credentials, active caches or network. Preview selection
   first. Persist the first attempt before starting the checks. A failure,
   missing result or unavailable isolation cannot be retried for a pass.
6. Freeze the exact writer request. Use the real scanner, integrity and segment
   custody checks on an invented capture. A legacy cut that would require sealing
   cannot take this route. The [evidence adapter](../build/landing/service/watcher_runner_evidence.py)
   reads the [explicit verdict](pair-verdicts.md) and [ordinary gates](watcher-gates.md)
   after the request is frozen and again during admission. The first answer is
   provisional. The existing writer still checks ownership, the line, campaign
   protection and the generation. The fixture holds its control lock across the
   last observation and the ref transaction. An unavailable guarantee stops delegation.
7. Verify the actual writer receipt and reconcile the downstream ledger. Each tip
   has its own checked tree, parent list, custody and decision evidence before it
   can become visible. A subsequent member starts from that actual line. There is
   no group merge and no end-of-group release.

## Stop and return to manual ownership

In a disposable exercise use `Runner(trial).handback()`. It removes the fixture
grant first, then obtains exclusive ownership. A busy owner must finish the
protected interval before handback can complete. Check the return value and keep
the control state, drain record, private [exception book](watcher-exceptions.md),
original Git requests, custody and receipts together.

- Stop the whole group for unreliable controls, missing authority, stale line,
  loss of the protected interval, uncertain custody or an unconfirmed effect.
  A keeper that has just become active must finish its required idle interval.
  A push stop stays separate and cannot be lifted here.
- A known refusal, hold, test failure or authored conflict leaves a question for
  its owner. Defer dependencies and overlapping scopes. Proceed only when the
  independent scope is known. A committed resolution goes through a new reviewed
  handoff, grant, both parent comparisons, checks and gates. A watcher response
  alone cannot clear the question.
- After interruption, use the saved intent and the writer's original receipt
  and ancestry. Retain accepted, satisfied, indirect, refused and uncertain
  outcomes separately. An unanswered decision at handback stays uncertain.
  Preserve the evidence and reconcile with the writer before considering any
  further action. Never replay an effect just because the reply was lost.
- Already admitted tips remain on the line. Handback is not a history rewrite.
  Recheck every unfinished member under the ordinary manual procedure. Existing
  holds, failed checks and operator decisions stay in force.
- `checkpoints()` returns pinned local admissions in writer order. It grants no
  right to push. The [checkpoint controller](watcher-checkpoint.md) owns its own
  restrictions, mapping, verification and decision.

No live operator action is available here. Before considering any live activation
Filip would need to approve the scope, installation, identities, grant, clocks,
idle policy and rollback. A trusted source would have to fence all actual owners,
holds, cancellations and policy changes through the writer transaction, including
recovery paths. The local fixture lock provides that guarantee only for cooperating
fixture inputs. Keep the manual procedure whenever a final check cannot be made.

## Reproduce the isolated exercises

Use an installed local ITL, jj, Git, Python and bubblewrap with working namespaces.
Run from the checkout root. One invocation exercises one scenario. Use the
[quick-test procedure](../lib/README.md#tests) for the [registered checks](test_watcher_runner.py).
Keep only the approved test timing file in an otherwise fresh cache and preview
selection before running. Leave any selection containing slower tests unstarted.

```bash
set -eu
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
D=$(mktemp -d "$TMPDIR/runner.XXXXXXXX")
mkdir -p "$D"/{bin,home,tmp,config,cache/in-the-loop,state,store,archive,lists,transfers,data,remotes}
cp "$HOME/.cache/in-the-loop/python-case-seconds.json" "$D/cache/in-the-loop/"
for cmd in itl jj; do ln -s "$(command -v "$cmd")" "$D/bin/$cmd"; done
python3 lib/tools/experiment.py -- env -i PATH="$D/bin:/usr/bin:/bin" \
  HOME="$D/home" TMPDIR="$D/tmp" XDG_CONFIG_HOME="$D/config" XDG_CACHE_HOME="$D/cache" \
  XDG_DATA_HOME="$D/data" XDG_STATE_HOME="$D/state" ITL_DEFAULT_CHECKOUT="$D/remotes" \
  ITL_ORIGINALS_STORE="dir:$D/store" ITL_ORIGINALS_HOME="$D/archive" ITL_ORIGINALS_CACHE="$D/lists" \
  ITL_TRANSFERS_HOME="$D/transfers" ITL_ORIGINALS_UPLOAD=manual ITL_HOOKS=off ITL_LANDING_RELAY=off \
  GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_ALLOW_PROTOCOL=file \
  python3 -B -m factory.watcher_runner_fixture burst
```

Replace the final word with `blocked`, `conflict`, `interruption` or `competing`.
The [exercises](../build/landing/service/watcher_runner_fixture.py) use fresh disposable repositories,
verify an empty archive listing and accept no repository or destination argument.
The interruption exercise exits a child process after freezing, before admission
and after the ref transaction. Each case recovers one checked result and receipt.
The competing exercise covers a manual win, stale line, satisfaction, indirect
inclusion and a missing reply without a proven effect.

## Fixture observations and limits

| First pass | Proposed | Admitted | Private questions | Drain time |
|---|---:|---:|---:|---:|
| Ordinary burst | 3 | 3 | 0 | 4.148 s |
| Reserved sibling and dependent | 3 | 1 | 1 | 1.318 s |
| Authored conflict | 2 | 1 | 1 | 1.827 s |

Five of eight initial proposals passed in this deliberately mixed sample.
The clean burst used zero model calls. Its individual processing times were
1.190, 1.357 and 1.452 seconds. The conflict was later resolved in the actual
Q167 workspace, checked against both parents and admitted with a new review.
The table excludes fixture creation, synthetic queue time and waiting for people.
It records the integrated exercise at `586c122e40dcc8cf8b00a5989b739e1ca2ef2ccf`.
After the checkpoint ordering and deferred-scope corrections, the documented burst
again admitted all three with zero questions in 3.788 seconds.

The separate sequential manual control matched the three receipts on state,
parent count, affected paths, integrity and trace obligations. Each path retained
three pending deliveries per consumer for private transfer, projections and notify.
No consumer ran. Fewer watcher questions do not remove normal downstream work.
The actual Q169 controller in shadow used a synthetic Git mapping bound to each
local result digest. It retained the first selection after later admissions and
refused it under a global push stop. No delivery occurred.

The fixture uses invented owners, workspace attribution, signed-source answers,
time, policy, grant, series receipts and documents. Its checks are specific to
that repository. A future integration still needs authoritative readers, actual
workspace and grant verification, isolated full project selection and first-run
evidence, recovery of the protected control state and the actual local-to-public
mapping. Do not extrapolate these measurements. A later authorized field comparison
would measure eligible share, routine notifications, time to admission and human
wait separately. Targets are at least 90% fewer routine notifications, median
below five minutes and p90 below ten, with no wrong admissions or missing receipts.

## Implementation pins

The implementation is pinned at `4e5d6a68792132c65494be48bb1eb7c82e7306b6`
on `eade98198b2824190c5d5251d51e54ccf634721f`. Its reviewed inputs are
Q164 `e5b2d4e493df518f37e64b42473e467ad36bfc8c`,
Q165 `3e01317e161b7a8fe640a93b20e38d19994cede8`,
Q166 `bc1fbebe13bc69c9dc88e576e348ed38620d1e15`,
Q167 `d5985a0babde8e48d58159bb98c857299ec9f971` and
Q169 `c05700a5b47e75c1323b0d5bfbdca5641e596832`.
The campaign protection at Q112 `5dd66160897d4be3741fd98351501ab374ab8bcf`
and the release work through `89ca3c5778e9ad32f7fe0b2b4fe7040bbf601bda`
remain in place. Q103 capture ownership through `416e55ec12816bf91712abf805625b08422ea523`
and the later archive-source change at `fe75a0dbd6b721665ef13ec9dcbcf8b3b3e9117e`
remain separate. The fixture uses the writer's real segment verification against one
pre-existing synthetic cut. It does not exercise live provider capture.
