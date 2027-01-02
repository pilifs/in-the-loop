# Pairs Briefing · going live and going back

**Keep Briefing off for real data.** Factory ships a [disposable source](pair-briefing-requests.md)
for invented data. It has no production permit, attended pairing terminal or
independent service manager. The [joint checks](../llm-dlc/loops/pairs-briefing-mat-11-results.md)
confer no permission. To end a trial, [withdraw first](#go-back).

## What is missing

- Factory needs a service for approved real inputs, pinned code, status,
  pause, denial, independent shutdown and an unrecorded pairing terminal.
- The operator needs to demonstrate isolation, or agree with Filip which
  programs on the account are trusted. Filip decides on browser access.
- Refresh needs a separate restricted advisor, approved wording, a budget and
  a sign of life from that advisor. The current interpreter is a script.

## Decisions for Filip

| Decision | What to specify |
|---|---|
| Read-only pilot | Operator, audience, exact origin, browser authorization, trusted viewer and terminal. Approve browser access separately. |
| Content | Sources, authors, names, words, retention, removal and private custody. Recheck holds at input and disclosure. Unclear permission withholds the whole view. No v2 permit or kept-case exception carries over. |
| Installation | Reviewed revisions and dependencies, owner, separate scope and socket, status checks, key rotation, who can withdraw and how to reverse each step. |
| Refresh, separately | Interpreter identity and generation, evidence, permitted results, call and cost ceilings, rate, deadline and expiry. Count all tabs, retries and refresh-all against one operator budget. |

The interpreter may read one frozen packet and return one result. It cannot
send, sign, approve, assign, start work or change a dispatch group. Never use the
session that sends approved work. Separation protects against mistakes and
misleading reports. **A malicious program sharing the OS account can still
read or change the browser, terminal, software or session.** Loopback and file
modes cannot prevent that. Filip must approve isolation or explicitly identify
the trusted programs and accept the residual exposure.
[Authorization requirements](contracts/pairs_briefing_v1/README.md#authorization-boundary-for-a-future-pilot)

## Rehearse with invented data

The [27 December rehearsal](../llm-dlc/loops/pairs-briefing-mat-11-results.md#tested-revisions)
passed in three browsers, including the return to board-only mode. Repeat the
checks when either side changes. A future live implementation needs its own
rehearsal with the exact versions proposed for use.

1. From the reviewed Factory tree check both pins against the independently
   approved releases. Stop on a mismatch. Check the quick test report for
   tests actually run. The quick broker checks can run without the three
   process and socket checks. Record any deferred cases for Filip to schedule.
   An empty selection is not a pass.

   ```sh
   sha256sum --check factory/contracts/pairs_board_v2.sha256
   sha256sum --check factory/contracts/pairs_briefing_v1.sha256
   (cd factory/contracts/pairs_board_v2 && sha256sum --check --quiet SHA256SUMS && python3 -B check.py)
   python3 -B factory/contracts/pairs_briefing_v1/check.py b9ac7235d0ecc2026546261adefd66017265c944be04c58284b05aaf0726c1a7
   python3 factory test run factory/test_pair_briefing_requests.py factory/test_pair_briefing_rehearsal.py --full
   ```

2. Only the viewer owner runs the browser script. Use a disposable test
   environment without live settings and a free test port other than 4680.
   In the viewer checkout, take the absolute export path `FACTORY_ROOT`,
   `FACTORY_REV` and `MANIFEST_SHA256` from the handoff. Keep the command path free of shell metacharacters and spaces.

   ```sh
   git rev-parse HEAD
   (
     set -e
     cd "${FACTORY_ROOT:?}"
     test "$(cat REVISION)" = "${FACTORY_REV:?}"
     printf '%s  FILES.sha256\n' "${MANIFEST_SHA256:?}" | sha256sum --check -
     sha256sum --check --quiet FILES.sha256
   )
   ```

   Match the viewer revision. Only after every check passes, run

   ```sh
   PAIRS_REHEARSAL_SOURCE="python3 -I -B $FACTORY_ROOT/factory/services/pair_briefing_rehearsal.py" npm run rehearse:briefing
   ```

3. Each engine gets two private sockets and distinct scopes. Use the
   [control pipe](pair-briefing-requests.md#drive-the-fixture) only within the
   test client. Compare the actual response to the rendered fields and to
   `published` or `published read` for the same capability, scope, epoch and version.
   Compare full SHA-256 of compact ASCII JSON with recursively sorted keys,
   unchanged array order and no newline. The control reply is `published VERSION SHA256`.
   Use a reader that recognizes it. If versions differ, take a fresh pair.
   Record counts, revisions, timing and gaps only. Never log proofs, sessions,
   bodies or screenshots.

4. Check the following before exercising rollback.

   | Action | Required observation |
   |---|---|
   | Pair with `code read`, then use two separately paired refresh tabs | Read-only has an empty list. One gesture produces one ID and one review. After `lose`, check the list and reuse the same ID. Absence cannot prove rejection. |
   | `late PAIR` before a selected review, or `replace PAIR` while it runs | Warnings persist. Unselected marks stay. A successor receives no old words or credit. A published receipt follows the document. |
   | `restart` during a review | Same scope and epoch, old session gets 401. Pair again. Queued work can proceed. A delivered review without a saved answer fails without redelivery. A stored result reconciles. |
   | `rebuild` | New projection epoch, paired tab retained, old receipts gone. A crossing read can get 503. |

## Before a real pilot

**Stop at step 1 today.** Each missing Factory operation needs a reviewed
command, expected status and independent reversal before proceeding.

1. **Install disabled.** Require trusted installation, status, pause, deny
   and stop commands. Verify executable, dependencies, schemas and grant
   against the integrated revision. [Current pins](../build/observability/revision.py)
   omit this service. `python3 factory pairs briefing status NAME` only inspects
   an invented register. `python3 factory store ingest --briefing` concerns
   the Factory overview. If checks fail, leave the new service disabled.
   Keep the board's `pairs-access`, listener and ingester unchanged.

2. **Check event kinds.** The [fixture declaration](../build/orchestration/pairs/pair-briefing-events.toml)
   registers `BriefingRequested` and `BriefingAnswered` only in a temporary
   Work repository. A future installation needs a reviewed declaration, real
   service actor, dedicated consumer and private custody. Its operator would
   inspect `itl work kinds check`, stop on unrelated changes, and only after
   separate approval run `itl work kinds update` on the landed checkout.
   Then run `itl work kinds check` again and require agreement.
   **Registration is permanent.** [Work keeps every version](../engine/work/README.md#say-what-an-event-may-hold).
   On failure, leave the kinds unused, disable the new producer and preserve
   the journal. Unused declarations start no work and do not change v2.

3. **Read-only first.** Require an attended grant outside the writable checkout,
   a preconfigured exact origin, separate scope and a 0600 Unix socket in its
   own 0700 directory outside the checkout. Use an absolute path without links,
   at most 107 bytes. Check identity, publication time, holds and denial before
   connecting. Refuse uncertain disclosure. Verify under load that reads can
   proceed without waiting for disk writes and that withdrawal still blocks
   disclosure. [A slow write in the rehearsal](../llm-dlc/loops/pairs-briefing-mat-11-results.md#a-read-behind-a-slow-write)
   could exhaust the read deadline. If any check fails, keep the board-only
   viewer, withdraw the new read grant and stop only the new source.

4. **Viewer, after browser approval.** Its owner keeps the previous viewer
   configuration and supplies `PAIRS_V2_SOCKET`, `PAIRS_V2_SCOPE`,
   `PAIRS_BRIEFING_SOCKET`, `PAIRS_BRIEFING_SCOPE` and `PAIRS_PORT` through the
   approved launch environment. Start the reviewed viewer with `npm run live:briefing`.
   Check the exact origin and an empty locked page. Use the attended terminal
   for a one-use proof valid at most 60 seconds. No session or proof in shell
   arguments, environment, logs, URLs or persistent browser storage. Verify
   read-only access and withdrawal before considering refresh. If either
   fails, deny access and restore the board-only viewer below. Session limits
   are two hours absolute and 30 minutes since pairing or the last new review.
   Polls and retries cannot extend them.

5. **Refresh only after its own approval.** The script has one fixed new sentence.
   Its 30 starts per minute and 256 per fixture are trial limits. Require a real
   budget and independent interpreter liveness. A silent advisor can hold the
   slot up to five minutes if the supervisor keeps renewing its 60-second lease.
   Verify one outstanding review, durable acceptance within two seconds,
   publication before success, no second call after timeout and zero messages
   or approvals. Pause on any discrepancy. Preserve reads only while
   disclosure remains authorized. Otherwise withdraw as well.

## Go back

These pipe words exercise reversal in a fixture. Production needs equivalent
operator controls. If access is in doubt, begin with denial.

| Step | Command or action | Check |
|---|---|---|
| Pause reviews | `advisor paused` | Reads remain available if authorized. New requests get 503 paused, open work ends and late results cannot publish. |
| Deny access | `access withheld` | Both tabs clear on 403. No late answer restores content. New pairing is blocked. Verify v2 independently. |
| Stop Briefing alone | `briefing off` | Its socket disappears. The same v2 socket and scope keep serving both board pages. |
| Restore the viewer | Stop the dedicated Briefing viewer with Ctrl-C. Use the previous reviewed viewer and v2 settings with the command below. | Both board pages work. Briefing route and API are absent. A stale tab should clear and may ask for a reload. No change to board permission or ingestion. |

```sh
env -u PAIRS_BRIEFING_SOCKET -u PAIRS_BRIEFING_SCOPE -u PAIRS_REHEARSAL_SOURCE npm run live
```

In the disposable trial, try `briefing on`. A withdrawal must still give 403.
Only `access open` and fresh pairing restore reads. A pause still requires
`advisor ready`. Logout, `access down`, `revoke` and `rebuild` cannot enforce
sustained denial. Require a fresh decision and verified publication after
withdrawal. Never restore an old grant from a backup. Preserve history. If
denial or board continuity fails, keep Briefing off and report the failed step.

After the board checks, close the fixture's stdin or send its child one SIGINT.
Wait for exit and verify both synthetic sockets and the temporary home
disappear. A second stop signal during cleanup or SIGKILL can leave the home
behind. Report the interrupted cleanup and use a fresh fixture.
