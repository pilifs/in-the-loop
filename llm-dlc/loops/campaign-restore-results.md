# A cold restore of the invented Atlas campaign

The [rehearsal](../../factory/campaign-restore.md) wrote a separate local copy
and discarded the source workshop before opening it. The example used an ITL Work
journal and real private Git objects. The invented assignment and trial history
uses the [CAM-05 evidence format](../../build/orchestration/campaigns/campaign_integration.py).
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

## First review

Review of `6611bde4a35cfe28ca3ecbdebc0433293b49b1e8` exposed two missed cases before landing.

### Reuse the same process

After leaving the source workshop, a second temporary directory could fail with
`FileNotFoundError`. Python had cached the already removed scratch directory.
The earlier check repeated the destination restore, leaving source teardown
untested.

### Refuse an incomplete source

A reservation blob missing Birch-W still produced a copy and a pin.
Only the subsequent restore rejected it. The parent check for trial merges
also ran only on the destination. The earlier controls damaged a copy
after a successful capture.

### Check both boundaries again

On the handed-off implementation the three new checks failed in run
`1cae5c1ee94440e0bc1252dbe73e9108`. The source left a deleted path cached.
Both the absent reservation and an empty parent observation still yielded pins.
The reservation control replaces a real Git blob in the disposable repository.
The parent control withholds the result of the parent query.

The source now restores the caller's temporary directory cache even on exit
through an exception. Both capture and restore check the reservation document
and both parents of each trial candidate. All 25 checks passed in run
`fc86377be2fe44dba480d785f60680a5`. Two further rehearsals in one process
each restored 55 events and allowed a new temporary allocation. The combined
file sizes were 162,017 and 162,015 bytes. Work records include varying times.
