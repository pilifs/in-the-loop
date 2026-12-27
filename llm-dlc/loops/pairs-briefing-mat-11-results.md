# Joint Briefing rehearsal · 27 December 2026

**Passed on invented data.** The viewer team completed 28 steps in each of
Chromium 160, Firefox 162 and WebKit 27.2 with Playwright 1.66. The final run
took 88 seconds. Each engine had its own [isolated source](../../factory/pair-briefing-requests.md),
viewer and disposable profile. The advisor was a script. No HTTP operation,
contract or pin changed. [Live use and rollback](../../factory/pair-briefing-rollout.md)
still require separate decisions.

## Tested revisions

| Input | Revision or SHA-256 |
|---|---|
| Factory source | `07df864849b8f4f4691062dc990e46034436ce42` |
| Viewer and rehearsal script | `677c01997d25f76418dfe08c0b137d07ccaca098` |
| Factory export manifest, `FILES.sha256` | `91c3996a10a38660935c13ac13b3ef272f5176ec33208f31e9e3331e8e63f1ac` |
| Briefing v1 manifest | `b9ac7235d0ecc2026546261adefd66017265c944be04c58284b05aaf0726c1a7` |
| Board v2 manifest | `a27aba7275fe8183cd031159e1414c2f829cd587b0c9d2fc3df6ad3cd9477690` |

The viewer verified the export and ran its own browser script. Factory checked
the revision marker and all 131 exported files against the handoff. The
following browser results come from the viewer team's 27 December report
`VIEWER-REHEARSAL.md` (SHA-256
`4e58f861239bd4ad1bfb6b7a2db61afece871ab5a554954498f79c4be86f4329`).

## Source to page

For each visible briefing, the viewer compared the document in the tab with
the source's digest for the same publication. It then read the rendered fields
back against that document. **All 99 comparisons matched**, with no misses
or unchecked documents. Four times a version advanced between
reads and the viewer obtained a fresh pair. The checks covered ordering, seats,
words, marks, times, reasons, ownership, gates, groups, coverage and the advisor.
Overview and Work updates matched the same v2 board after every step.

| Case | What the viewer observed |
|---|---|
| Two tabs, double click, lost answer | One review per gesture. The competing tab was refused and the lost answer was recovered by ID. |
| New report during review | A `partial` receipt with `changed-again` left the warning in place. |
| Seat replacement | Before submission, `selection-changed` prevented a request. During review, `superseded` gave the successor no credit. |
| Read-only pairing, logout and pause | The read-only tab had a distinct epoch, an empty list and no refresh control. Logout returned 204 and the accepted review published. A paused advisor stayed present with refresh disabled. |
| Rebuild and revocation | Rebuild kept the pairing but changed epoch and cleared the list. Revocation ended both kinds of pairing. |
| Restart during review | The old session received 401. Re-pairing restored the same scope, epoch and prior receipts. The interrupted review appeared once as failed. Repeating its ID returned that receipt with 200 and started nothing. |
| Withdrawal and listener restart | Both tabs cleared. Denial persisted while Briefing went off and on. Reopening required fresh pairing. Both board pages continued. |
| Viewer rollback | With only the v2 settings, `npm run live` served both board pages. The Briefing page, script and three API paths returned 404 for GET, POST and DELETE. |

### Browser timing and limits

Times below cover successful answers observed by the tabs in the final run.
The upstream deadline was two seconds.

| Operation | Answers | Median by engine | Maximum |
|---|---:|---:|---:|
| Read Briefing | 119 | 12 ms | 22 ms |
| List reviews | 154 | 10–11 ms | 22 ms |
| Accept a review | 36 | 41–43 ms | 69 ms |
| Pair | 33 | 5 ms | 7 ms |
| End a session | 8 | 3–4 ms | 4 ms |

All 1,171 document comparisons across twelve runs matched. Three runs stopped
early. The viewer team corrected two script errors involving a retired ID and
a previous tab document. WebKit stalled opening a board page in another run.
One earlier list request took 1.9 seconds. The step was unknown and the delay
did not recur in the next nine runs. Factory investigated
[waiting for a write](#a-read-behind-a-slow-write) as one possible cause.

The joint run did not exercise 429 or timed session and review expiry against
Factory. The viewer tested those with its own stand-in. The page computes the
count line and countdown locally, so neither had a source field to compare.
No screen reader or Safari on macOS participated.

## Factory socket checks

Factory's client launched three instances from outside the checkout. It compared
the full SHA-256 of each parsed response with the matching `published` or
`published read` answer from the same source. The serialization is compact
ASCII JSON with recursively sorted object keys, unchanged array order and no
trailing newline. Comparisons used the same scope, epoch and version.

| Factory client check | Observed |
|---|---|
| Refresh-capable and read-only publications | 24 and 3 matches, no differences |
| Two sessions presenting one ID | One review in each of three installations |
| Restart after delivery | Three single failures, no repeated delivery, old sessions refused |
| Report after the review began | Three partial receipts, each with a change warning |
| Lost answer | Three requests recovered from the list and published once |
| Withhold, switch off, switch on | The socket disappeared, denial survived reopening, access required fresh pairing |
| Board beside Briefing | 12 valid v2 replies on the original sockets |
| Exit | SIGINT, SIGTERM and SIGHUP each left no temporary home |

Across 142 exchanges the maximum observed socket time was 119 ms.
See the [64-pair timings](pairs-briefing-mat-10-results.md#measurements)
for the earlier source. Those measurements exclude browser polling.

### A read behind a slow write

The listener gives each exchange 1.9 seconds. Reads and writes of the
publication share a lock. A write calls `fsync` about six times. The reviewer
added a delay to each call while a client kept reading the invented source.

| Added to each wait | Longest read during a write | What the reader got |
|---|---|---|
| nothing | 0.14 s | the document |
| 0.1 s | 0.92 s | the document |
| 0.4 s | 1.92 s | nothing, or 503 |

The delayed write could exhaust the listener's budget. The cause of the earlier
browser delay remains unknown. The client received no stale content. With
0.4 or 1 second added per call, no read started after `access withheld`
received any briefing content.

In a separate check, Factory held the first ledger sync during withdrawal.
The broker had already set access to withheld, but the control call was still
pending. A read submitted at that point and another after the call completed
both returned 403.

## Restarts and switching off

Six sources ran side by side for 60 seconds each with a review that takes 2.5 seconds.
A client asked for reviews and restarted the source or switched it off at random moments,
while a second reader polled the board's socket every 50 ms.

| Observation | Count |
|---|---|
| Reviews accepted | 53 |
| Ended as failed, because a restart met the advisor at work | 36 |
| Published or partly published | 17 |
| Reviews that ended twice, went back a step or stayed open | 0 |
| Board reads, all with the same scope, epoch and socket | 7,890 |

After every restart the old session was refused, scope and epoch stayed, and the version
never went back. Each digest from `published` matched the document that a session received
in the same version. The longest restart took 0.44 seconds.
These figures come from Factory's clients, separately from the browser run.

A command can take longer than its caller waits. An earlier draft of `restart` gave up on
such a command after four seconds and opened the ledger again. The late command then wrote
over the newer state, and an ended review showed as queued after the next restart. MAT found
this with an acceptance delayed by 5.5 seconds. A restart now waits for every command and for
the supervisor before it opens the ledger. The same delay then took 5.7 seconds, and the
review kept its one result through the next restart.

## Interrupted client cleanup

The first launcher reached the writer line in merge
`7f8a7d6a85e3117c6003cc97c5c2ca2fc12eb3dd` at 02:22 UTC on
27 December, before the joint rehearsal. The fix is
`b817e22342ea7784a92a49e100cbdcdcd62ba33c`.

The viewer's script sends SIGTERM to its source when it is interrupted. The launcher at
`2cfed89bc08bc6f8027562944cfa1cf090779fa0` handled only SIGINT and the end of its input.
SIGTERM and SIGHUP ended it at once and left the temporary home with its invented data
behind. Both now take the same way out as SIGINT.

The new check starts two launchers and sends one signal to each. It failed on the landed
launcher with exit status -15 and a remaining home, and passes on the change.
A second signal during cleanup can interrupt removal. The reviewer observed
this in 5 of 80 trials. SIGKILL also bypasses cleanup.
