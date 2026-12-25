# Let jobs allocate storage during a capacity report

Read journal holds under lock, then check owner eligibility and measure allocation contents without blocking new jobs. Release and purge still recheck the live generation under lock.

- [storage.py](../../../../jobs/storage.py)
- [storage_capacity.py](../../../../jobs/storage_capacity.py)
- [test_storage.py](../../../../jobs/test_storage.py)

```json
{
  "evidence": {
    "jobs/storage.py": "10d35dd76e49cc2e024dd204d7aebc4e57375fa24c04b904c7dd0e3555a879ef",
    "jobs/storage_capacity.py": "9612f97dcc701812af1dda9a6a678ba05d861d4c642c18cc5b5e4482881fe128",
    "jobs/test_storage.py": "857b7131316abe55893acb8ece48b448543416f5ed963d695a53e7420f8f0bd3"
  },
  "id": "storage-plan-measurements",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Read journal holds under lock, then check owner eligibility and measure allocation contents without blocking new jobs. Release and purge still recheck the live generation under lock.",
  "title": "Let jobs allocate storage during a capacity report"
}
```
