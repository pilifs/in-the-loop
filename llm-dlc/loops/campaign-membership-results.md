# Campaign membership in a disposable journal

The first handoff at `daf30d06af32cd1fc4781a94277325de70be0f32` exposed three gaps during independent review on 27 December 2026.
All inputs below are invented. The [fixture](../../build/orchestration/campaigns/campaign_fixture.py) uses a disposable Git repository and ITL journal.
The three new checks in [test_campaigns.py](../../factory/test_campaigns.py) failed against that implementation
in quick run `0b51111ade4f4aa3b445845a372eab91`. All three passed on their first attempt after the corrections
in quick run `90acd0cf5ce043c7ad87388501c6b5ea`. The runs cover these checks only.
No live operation was exercised.

## Prior round reservation

The previous Ash worker and reviewer had closed. A standing start reserved their two assignment IDs.
A proposal paired the Ash reviewer with the Elm worker. Admission succeeded because only the proposed pair keys were checked.

The same standing reservation prevented admission of the regrouped reviewer. A proposal without that reviewer succeeded.

## Recording a stop

After start, dispatch was stopped with the journal still writable. Opening new work failed as intended.
Recording a pause, a hold or abandonment also failed. The campaign could appear active again after dispatch restarted.

The stopped sender could not take fresh work. Pause, hold and abandonment succeeded. Restoring dispatch left the protections expired, the hold present and the roster intact.

## Commission conflicts

A second, disjoint proposal reused a commissioned parent Q or a frozen edition digest.
The write failed with a generation conflict even though the prior claim was already visible before the decision.

Two simultaneous proposals for one parent produced one winner and one conditional refusal. Reusing either occupied identity after inspection raised a commission conflict without reserving a seat.
