# Comparing an ordinary round with the opt-in mailbox

These checks use disposable ITL journals, throwaway signing processes, invented
seats and local Git histories. No installation, real client or user instruction
was tested. The [participant guide](../../factory/mailbox.md) gives the
proposed commands and rollback.

## Observations

| History | Existing evidence | Mailbox comparison |
| --- | --- | --- |
| Peer and mixed traces | [Q188 examples](../../factory/contracts/pairs_mailbox_v1/examples.json) specify hints, offers, delivery states and exact writes. | Each recipient step matched the journal sequence and open IDs. An interrupted checkpoint retained the original cutoff. Retrying through the old interface created no second boundary. |
| Signed start, reports and review | A signed standing start follows the previous close. The start still requires an explicit acknowledgment and join per seat. | Each participant found the instruction while the previous assignment was closed. The reviewer saw a draft, offered feedback and matched two successive ranges. The worker decided the checkpoint and handoff items before reporting. The later candidate needed a new review. |
| Close with one seat left | The protected reader requires a matching review and inclusion. | The outside note stayed held until stop. The remaining editor could collect the close only after the exact candidate reached the disposable line. The closed seat had no close to collect. |
| P-35 | A dispatch-only wait cannot see checkpoint advice. A named peer wait can repeatedly signal the same note. | An active foreground watch saw the note first, the signed work first, and both together. A line change alone made the pending instruction collectible. Unrelated writes and unchanged conditions stayed quiet. A completed stop left no listener. |
| Interrupted presentation | A native read receipt can precede output. A timed Codex wait omits prior reads. | The mailbox reports reads still awaiting acknowledgment. Direct recovery presented the same signed delivery with no new read receipt. It still required a separate acknowledgment. |
| Transport evidence | The client may miss, repeat or delay a notice. A relay may remain uncertain. | All three simulated clients could discover work before transport. The Codex notice remained neutral. The uncertain Claude relay had one attempt. The Antigravity wait kept its lock, grace interval and manual paste fallback. |
| Gaps and competing changes | A direct empty list cannot explain a lookup failure. Eligibility can change before collection. | A reader outage left peer advice readable. A missing assignment still allowed protected discovery. An owner change during observation suppressed stale output. Withdrawal and expiry preserved eligible neighbors. |

## What participants still do

The two readers use one procedure with separate outputs. Only the direct
protected command collects one signed item. The checkout probes metadata.
A watch opens neither source. A later explicit check can reread outstanding
items. Follow each native continuation independently, including the
protected collection cursor. Q188's interleaved locator examples remain
the comparison for ordering within a bounded projection. This interface
renders peer obligations and protected counts separately so no protected
locator, body or attribution enters the peer result.

The operator still checks environment and version compatibility.
Participants still verify the current assignment, acknowledge, join,
decide, report, review, confirm actual inclusion, sync and close. The
tests use a writer stand-in for peer progress. The signed landing check
uses the disposable Git line. A test of the bundled reader cannot establish
that a particular live client can invoke it.

## Reproduce in isolation

Use the normal quick-test timing history in an isolated cache. Inspect
the preview and keep slower methods excluded. [Round and metadata
checks](../../factory/test_pair_inbox.py) and [watch and client
checks](../../factory/test_pair_inbox_clients.py) make their own stores.
The [metadata replay](../../replays/pair-inbox/made-up-retained.json)
models an interrupted scan, a verified neighbor, an unmet condition and
outstanding reads.

```sh
python3 lib/tools/test_costs.py run --dry-run factory/test_pair_inbox.py factory/test_pair_inbox_clients.py
python3 lib/tools/test_costs.py run factory/test_pair_inbox.py factory/test_pair_inbox_clients.py
python3 lib/tools/replay.py run pair-inbox
```

## First review

Review of `660d527ecc226af3a00f2cfe5b375142c8a2bf6d` found a difference when
a valid unread delivery and an older ticket gap fell on separate pages.
One page reported one available item and partial coverage. With two pages
the second result was unavailable, and the mailbox lost the earlier
verified count and collection step. A timeout on the second request
had the same effect. A changed owner must still invalidate both pages.

Run `afd170d5f0fc4ddc99ffff58ddfb97d9` reproduced the loss through
the page reducer, a simulated exit 3 and a subprocess timeout. The same
guard passed in `fd364483840f426fad93e759a440020b`. The mailbox now
reports the verified count as partial on a terminal ticket gap or
timeout. A first-page failure still supplies no count. An ownership
change, inconsistent exit code or malformed failure page invalidates
the scan. The metadata replay now includes this split ticket gap.
