# Renew the rehearsal grant before resuming a paused campaign

In three rehearsal scripts the dispatcher resumes only after fresh permission. Selective review records the revoked return as unsent and submits a newly reviewed freeze.

- [campaign_rehearsal_runs.py](../../../../factory/services/campaign_rehearsal_runs.py)
- [test_campaign_rehearsal.py](../../../../factory/test_campaign_rehearsal.py)
- [campaign-rehearsal-revocation.md](../../../../llm-dlc/loops/campaign-rehearsal-revocation.md)

```json
{
  "evidence": {
    "factory/services/campaign_rehearsal_runs.py": "05e2a8062a4d561a1dbc92f08d26b9a678bd6e7bccab7d182926cabddd065753",
    "factory/test_campaign_rehearsal.py": "557d8aa6b413e102e6782184a19b18034442fff4e7a80efba511ae91486c2fc8",
    "llm-dlc/loops/campaign-rehearsal-revocation.md": "d6d817e99e809ff3841707968bfa2ab96edb762fdda3a756390b0c715db7fd7e"
  },
  "id": "campaign-rehearsal-renewal",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "In three rehearsal scripts the dispatcher resumes only after fresh permission. Selective review records the revoked return as unsent and submits a newly reviewed freeze.",
  "title": "Renew the rehearsal grant before resuming a paused campaign"
}
```
