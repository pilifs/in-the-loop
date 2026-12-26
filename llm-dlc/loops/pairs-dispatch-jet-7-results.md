# Pairs dispatch with a standing work list

The starting revision accepted ordinary numbered approvals and landing conditions.
It had no way to sign work once and let the actions advisor select eligible pairs.
The [work list](../../factory/pairs.md#sign-a-standing-work-list) leaves ordinary
approval separate. A signature identifies the stored list, eligible seats and session
owners. Each standing selection has its own signature domain and journal event.

## Disposable trial

One foreground signature with a password-protected temporary key covered three
invented queue entries. The trial used a private repository, a private journal and
stand-ins for queue acceptance and relay. It compared the actual approval screen
and deliveries. The two teams received and acknowledged four individual notices.

| Change | Observation |
|---|---|
| Request the first and second assignments | The first team received a start. The second team's inbox was empty |
| Land the second team's revision and run two waits | The second team received one start |
| Change a page, request an unlisted entry or change to a disallowed pair | Separate ordinary groups, no standing send |
| Add a supposed instruction to push | No automatic offer |
| Replace the list, sender or recipient, close, stop or expire | A pending start stayed unsent |
| One client result is unknown | Automatic offers stopped. The daily view named the seat |
| A new report follows a handoff | The old handoff cannot trigger the close |
| Reopen an older signed message after registering the new kind | The earlier reader and the new reader both collected it |

The first stop exercise rejected a line of prose as a journal value. The correction
records a digest and keeps the reason in the private vault. A repeat stopped the other
notices. A reviewer can collect an offered message while its partner is syncing.
A competing first read and permission replacement cannot both take effect under
the old generation. Under a new signature a retired assignment can return to
the queue only when nobody read it. The old notice can no longer be collected.

## Time at work

Three seats with open turns spent an hour without acknowledging in a simulated
clock. That did not stop delivery. After the seats declared stops, three overdue
messages did. The [saved case](../../replays/standing/made-up-busy.json) includes
two intervals of work. The first idle period contributes ten minutes. The second
must reach twenty minutes before the third message counts as late. Repeating the
last observation gives the same decision.

The journal observes reported activity. A stalled client that never reports a stop
can remain busy indefinitely. The daily view flags long waits for inspection.

### Same session round change

On `b19e5cc8bb31` both seats of a team joined a different round while a start
waited for a commit. Neither owner changed. The daily view reported a recipient
change and the wait stopped automatic sends to every team.

### Expired ordinary work

On `b19e5cc8bb31` an ordinary approval for an excluded team expired before either
seat read it. An eligible team under a new grant could not take the entry. Its
status still showed the previous team and zero acknowledgments.

### Missing event declaration

On `b19e5cc8bb31` a separate journal still using the previous declarations
accepted a standing signature. Its first query for `DispatchStandingApproval`
reported that the kind was undeclared.

The declaration check now stops before reaching the key. An empty journal with
the right declaration reaches the signing step.

### Results of the corrections

The same-session guard now reports “pair has other work” for both pending seats.
The private trial reassigned the entry to the other eligible team, with no new
signature. A changed owner still stops automatic offers. In the ordinary case,
an expired entry with zero reads could be scheduled, and a read kept the work
reserved. Each focused guard failed on the first handoff and passed after repair.

### Unread offers after a change of round

On `76fbcac54213` both clients accepted the start before either session collected
it. When one member took a different round, both notices still counted as outstanding
and the other member could still see the old one. When the second member joined,
a fresh question about the new round waited for confirmation of that obsolete offer.

After correction the same case removed both outstanding flags, hid the old notice
and offered the new question. An earlier first-read check could not write a receipt
after the change. A notice already read can still be acknowledged. Work that was
offered but never read remains reserved until a new signature.

### Unrelated journal writes

On `fe4a5c83721f` a temporary journal received an unrelated write between reading
an accepted notice and recording its first receipt. Five retries with the same
interleaving exhausted the reader. None of the permission or pair bindings changed.

The correction pins the partner's assignment and ownership alongside the reader's
own bindings. The same case read and acknowledged the notice on the first try
with the independent write still present. A partner switching rounds continued
to invalidate a stale receipt. Initial offers and a first collection directly
from pending still check the whole head at the effect boundary.

### Unreported relay

A disposable Claude sender passed on a notice and omitted the outcome. On
`28f140cd7d74` a wait in the same situation was silent at two minutes. The
ten-minute deadline would stop further automatic sending. The review added
a requirement to remind the original sender once before that stop.

The focused clock check now gives no reminder at 119 seconds, one at 120 and
none on a repeated wait. A queue offer does not qualify. In a separate journal
the same relay remained unreported, produced no duplicate notice and stopped
automatic sending at ten minutes.

### Standing attribution

The review of `28f140cd7d74` found that a test record naming the person as
scheduler still produced exactly the approved selection. No text or recipients
changed. A focused check now asks separately whether the actor in a standing
approval agrees with the session that scheduled the signed work.

The in-process guard failed before the comparison. After the change it kept
the enrolled scheduler and rejected both the person and a different session.
Ordinary terminal and chat approvals keep their existing checks.
