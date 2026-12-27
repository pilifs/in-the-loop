# Joint Briefing rehearsal · 27 December 2026

The [isolated source](../../factory/pair-briefing-requests.md) has the words that the
joint rehearsal still lacked. `restart` reopens the same private files, `briefing off` and
`briefing on` remove and return only the Briefing's socket, and `published` names the
current document by version and digest. No HTTP operation, contract or pin has changed.

## What to compare

Factory supplied `07df864849b8f4f4691062dc990e46034436ce42` as a private
export of the launcher, its dependencies and the two frozen contracts.
SHA-256 of the export's `FILES.sha256` manifest was
`91c3996a10a38660935c13ac13b3ef272f5176ec33208f31e9e3331e8e63f1ac`.
The manifest covers the revision marker and all source files in the export.
It is specific to this rehearsal. The [operator guide](../../factory/pair-briefing-rollout.md)
keeps browser approval and live service decisions separate.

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

Across 142 exchanges the maximum observed socket time was 119 ms. These
are source and socket checks. They cannot establish what a browser rendered.
See the [64-pair timings](pairs-briefing-mat-10-results.md#measurements)
for the earlier source. Those measurements exclude browser polling.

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
The clients are Factory's own. This says nothing about the viewer or a browser.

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
SIGKILL can't be handled and still leaves the home behind.
