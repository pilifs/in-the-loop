# Joint briefing rehearsal · Factory checks on 27 December 2026

The [isolated source](../../factory/pair-briefing-requests.md) has the words that the
joint rehearsal still lacked. `restart` reopens the same private files, `briefing off` and
`briefing on` remove and return only the Briefing's socket, and `published` names the
current document by version and digest. No HTTP operation, contract or pin has changed.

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

## A client that is ended itself

The viewer's script sends SIGTERM to its source when it is interrupted. The launcher at
`2cfed89bc08bc6f8027562944cfa1cf090779fa0` handled only SIGINT and the end of its input.
SIGTERM and SIGHUP ended it at once and left the temporary home with its invented data
behind. Both now take the same way out as SIGINT.

The new check starts two launchers and sends one signal to each. It failed on the landed
launcher with exit status -15 and a remaining home, and passes on the change.
SIGKILL can't be handled and still leaves the home behind.
