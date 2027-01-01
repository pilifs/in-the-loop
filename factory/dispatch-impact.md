# Checking the effect of a blanket replacement

The protected dispatcher shows the consequences of replacing the selected
blanket window before asking for a signature. The same evidence is available
privately from the [existing dispatcher](pairs.md#use-the-separately-installed-dispatcher)
under the same history access check. Client adoption and installation remain
separate. Example commands for a disposable trial are below.

```sh
./dispatch show blanket --impact
./dispatch show B1 --impact --page 2
```

Use the exact window number to revisit the same approvals after a restart
or a new opening. The view shows **current evidence** about that window.
An acknowledgment recorded later can change what it shows. It never
reconstructs the time of a replacement from an approval timestamp.

The original pending total counts unexpired, selected, unoffered deliveries,
including waits. Read the consequences with that total. A previous window
may already have ended. The other counts include completed, cancelled and
expired work so that each verified delivery ID can be located. Follow
the page numbers for the original group, message, section, approved name,
role and delivery ID. Each page rechecks the window. Compare the short
view value across pages and start again if it changes. The value is only
a comparison of the displayed facts. A missing detail leaves a partial
count and a warning. The impact view omits message text, private pages,
paths and raw verification errors.

| Recorded evidence | Effect of replacement |
| --- | --- |
| Pending, including a missing landing | The old permission cannot deliver it. Obtain a fresh request if the work is still needed. A later landing alone cannot restore the grant. |
| In progress, uncertain, client acceptance or paste offered | There is no verified read. Never resend an uncertain notice. Ordinary prior attempts can retain their original read path. Enrolled intake and unattended windows still check the grant at first read. |
| Read | The receipt remains. Use the original conversation and delivery ID, subject to the original checks. Acknowledge separately. |
| Acknowledged | The receipt remains. No new assignment follows. |
| Cancelled, withdrawn, expired or retired | Opening a different window cannot revive this work. |

A changed owner inherits nothing. A moving recipient needs another check.
An entry describes the effect of the window change alone. Only a [verified
read](dispatch-mailbox.md) can establish current access. Other approvals,
chat and standing lists retain their own authority. A landing hold can
outlast expiry or replacement when a start was offered. For unattended
work an accepted notice or offered paste alone cannot start work once the
window ends. A verified read, an attempt in progress or an unknown outcome
keeps the hold. Check the actual holds independently. No impact output permits a landing.

## Confirmation and limits

The operator sees the summary and first twelve deliveries before signing.
The protected program checks the same signed decisions, commands, receipts,
current recipients and conditions again before writing. An incomplete
observation or changed result stops replacement. The final write also
requires the same journal head. Busy unrelated writers can require a
fresh preview. The operation neither retries a signature nor issues a
replacement delivery. It adds no event, permission or signature format.

[Focused tests](test_dispatch_impact.py) cover the decision and both sides
of the write boundary. Disposable trials exercised the bundled reader,
two windows, multiple groups, a missing proof and a restart. Checking a
window reads the signed history again even for a later page. The page
limit bounds the display. It does not cap the work to verify all counts.

## Checking a stopped window

Review of `a9ea53a050acc4d12df43e9a5e17ebe549217775` before integration
found that applying the current delivery check to the historical
recipient could hide intact information. A stop or a changed workspace
made the preview incomplete, even for a replacement excluding that seat.

The corrected view compares recorded assignment, owner and workspace
facts independently of permission to deliver. A missing assignment still
leaves a gap. In a two-pair trial a changed home appeared on the affected
seat alone. The operator could open the next window for the other pair.
After a stop, the operator could still inspect the earlier entries and
the original reader refused delivery. No receipt was created.
