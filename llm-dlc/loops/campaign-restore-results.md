# A cold restore of the invented Atlas campaign

The [rehearsal](../../factory/campaign-restore.md) wrote a separate local copy
and discarded the source workshop before opening it. The example used an ITL Work
journal and real private Git objects. The invented assignment and trial history
uses the [CAM-05 evidence format](../../factory/services/campaign_integration.py).
The original integration reader returned all seven documents. The original queue,
membership and branch readers agreed with the recovered history.

| Observed in the disposable run | Result |
| --- | --- |
| Work events, private refs, reachable Git objects | 55, 8, 14 |
| Integration documents and private reports | 7 and 6 |
| Copy and restored regular files | 70,338 and 91,672 bytes |
| Peak while both file sets were present | 162,010 bytes, excluding source, Git temporaries and filesystem overhead |
| Outside coverage | Birch-W's unfinished edits and 20 references without separate payloads |

Ash's first revision and negative verdict survived under a private pin. The later
reviewed revision reached the private head. Its lost reply matched a single recorded
advance on two independent restores. Birch's failed combination retained the exact
pair, check results, pending correction and hold. The destination stayed paused
and ineligible for dispatch.

The [checks](../../factory/test_campaign_restore.py) compare the source before
and after capture. They reject missing or mismatched refs, damaged evidence,
an incomplete journal tail and incomplete objects, including a valid pack of
the ordinary line alone. A new hold during capture invalidates the copy. Its
new pin also excludes an older consistent copy. The ordinary writer still
selects only its own refs and refuses the separate campaign format.

```sh
python3 -m factory.services.campaign_restore_lab
python3 lib/tools/test_costs.py run factory/test_campaign_restore.py --dry-run
python3 lib/tools/test_costs.py run factory/test_campaign_restore.py
python3 lib/tools/replay.py run campaign-restore
```

The [saved case](../../replays/campaign-restore/lost-reply.json) covers a repeated
request and an unresolved write. This exercise checks recovery of the recorded
facts. It does not run the full trial, test an operational restore or authorize
storage, delivery or activation.
