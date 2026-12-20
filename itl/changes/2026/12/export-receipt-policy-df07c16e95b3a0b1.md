# Keep export acknowledgment independent of event recording

The approved E43 exception retains the existing receipt field even when event recording is disabled. A successful export remains acknowledged through a later failure. An absent field leaves export unknown. This decision adds no new recording or backfill.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../jobs/README.md)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "e17003a80be8a8c9988e35f3fec7d96694b8478bc0603a7f6613c8c4ffde27af",
    "jobs/README.md": "a272705ae445575dc3b873a05457eb278d341e0e102b8d1ee769945ca7bbb04f"
  },
  "id": "export-receipt-policy",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "The approved E43 exception retains the existing receipt field even when event recording is disabled. A successful export remains acknowledged through a later failure. An absent field leaves export unknown. This decision adds no new recording or backfill.",
  "title": "Keep export acknowledgment independent of event recording"
}
```
