# Work updates · Factory provider · mat-3

25 December 2026 · MAT and ma-r · starting revision `1a056a778ef8ce0276374deff1e4cae0b5fff15f`

## What was on the line

The v2 producer in `061a48522983` was already on this line. It has a scheduled reader, a single
SQLite publisher, a guarded CLI, an operator switch and a same-user Linux socket. Since mat-2
this provider serves only `GET /v2/pairs`. The v1 overview therefore has no live source from
this provider. The frozen v1 contract and the viewer on port 4680 remain untouched.
The [operator guide](../../factory/operational/pairs.md) covers the commands. No changes to the
viewer, the terminal board, access choices or either contract were needed. The pinned
[v2 contract](../../factory/contracts/pairs_board_v2/README.md) passed all file checks,
17 examples and 40 rejected inputs. Its SHA-256 of `SHA256SUMS` is
`a27aba7275fe8183cd031159e1414c2f829cd587b0c9d2fc3df6ad3cd9477690`.

## A busy writer

The follower could leave a ready pair observation waiting through an entire backlog. I simulated
50 seconds of writer catch-up, with a safe point every second, invented sources and an independent
read of temporary SQLite state. The 60-second observation must still have at least 20 seconds left
when served. The table shows HTTP status and version.

| Elapsed | Before | After |
|---|---|---|
| 1 s | 200, v1 | 200, v1 |
| 15 s | 200, v1 | 200, v2 |
| 30 s | 200, v1 | 200, v3 |
| 41 s | 503 | 200, v3 |
| 50 s | 503 | 200, v4 |

Revision `751d751cd0f7` fixed the writer path. During review ma-r found that a follower also
building the briefing could still stall publication while reading activity history. I moved
the same 50 seconds of work into the briefing and reproduced the **Before** column on
`751d751cd0f7`. Revision `76d0796e27d7` gave the **After** column for that case too.

The follower checks the reader when due between transactions on both paths. It still checks
the running code at each event. With a one-second delay in the simulated reader, the
[regression test](../regressions/esc-f34d871877c048079cac7676f42746e3.json) detects both
missed schedules under the bounded experiment runner. A one-shot ingest still takes one
observation. A single long local reading or blocked operation without a checkpoint can
still delay publication. The old board becomes unavailable on schedule even then.

## Verification with invented data

The temporary Unix socket was `/home/filip/.cache/in-the-loop/m3.yruPoJBc/board.sock`, scope
`33333333333333333333333333333333`. The same absolute address worked across a restart.
The directory was private. The socket itself had mode 0600 and no symlink. A second hard link
in that directory identifies the socket for crash recovery. The listener has stopped and the
socket is gone. No viewer or TCP port was started.

All 24 responses matched the guarded Factory command and passed the standalone checker, including
14 successes, four refusals and six unavailable responses. The same 24 checks passed again
on `76d0796e27d7` with disk synchronization enabled. Median socket time in the repeat was
4.84 ms and the maximum was 8.18 ms. The trial used invented desk and writer facts, local test
permissions, a controlled clock and the real publisher, CLI handler, guarded reader and listener.
It measured no live journal or viewer. Only the quick access and publication fixtures skip
disk synchronization to keep these checks fast. Production durability is unchanged.

- A matching review alone stayed outside. Only the writer moved for the merge receipt.
  The version and writer pin changed while the work pin and round ID stayed fixed.
- Indirect inclusion carried no direct admission. Missing and contradictory evidence produced
  their own gaps. A closed worker kept its verified inclusion and the other seat remained open.
  The new socket test also replaces a handoff and checks the new base, incoming, review and receipt.
- Repeated requests preserved the complete publication. An earlier permit for v1 could not authorize
  v2. Pending holds and explicit denial withheld the next answer. The quick tests also check
  that a pending hold blocks republication and a failed refresh removes the prior good answer.
  Future and expired observations,
  overflow, an unreadable or inconsistent work cut and a missing post-rebuild observation returned 503.
  The next publication after the rebuild started a fresh epoch at version 1.

## Operator handoff

Keep the service off until both owners adopt the pin, independent review is complete and the
user authorizes activation. There is no live scope. Provision one fresh 32-digit lowercase hex
scope as in the [startup guide](../../factory/operational/pairs.md#authorize-and-start).
Use a dedicated private directory and the proposed socket
`$HOME/.cache/in-the-loop/pairs-provider/board.sock`. Use the same scope across restarts.

After approval, grant loopback access with `--kept independent`, start the single follower with
`python3 factory store ingest --pairs --follow` and run
`python3 factory store serve-pairs --socket "$PAIRS_SOCKET"` separately.
The normal interval is 15 seconds. Validity starts at verification and lasts at most 60 seconds.
A read starts no refresh. Use `python3 factory store pairs` to compare scope, epoch, version,
`workPin` and `writerPin` with the page's source pins. If a publication intervenes compare again.

The viewer owner supplies the separate v2 launcher. Give that instance the same
`PAIRS_SOCKET` and `PAIRS_SCOPE` and an unused `PAIRS_PORT`, for example 4795 on 127.0.0.1.
Leave the existing viewer on 4680 alone. The v2 operation is `GET /v2/pairs`.
Use `python3 factory store pairs-access deny` to refuse on demand. Stop the separate foreground
processes with Ctrl-C. The provider also accepts SIGTERM. Viewer adoption and a joint browser
trial remain with the web side. No run-loop pause is needed for the Factory change.
