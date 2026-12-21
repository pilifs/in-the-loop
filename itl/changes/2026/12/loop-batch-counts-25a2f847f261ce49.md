# Acknowledge loop batches with the count applied under lock

Read and apply a batch under one state lock, including a legacy empty batch. Ignore blank publications and diagnose missing receipts and watch files. Use the configured scratch locations or create private scratch in the home cache for a new loop.

- [conductor.py](../../../../llm-dlc/tools/conductor.py)
- [feature-loop.sh](../../../../llm-dlc/tools/feature-loop.sh)
- [test_conductor.py](../../../../llm-dlc/tools/test_conductor.py)
- [test_feature_loop.py](../../../../llm-dlc/tools/test_feature_loop.py)

```json
{
  "evidence": {
    "llm-dlc/tools/conductor.py": "265145761b5a6d61c86f0547be4fa9f76ec8eae511bb79efda992271632b7238",
    "llm-dlc/tools/feature-loop.sh": "8400596ec6d6ea51bb271add56cfa5b1ec91d46c70e9d76c1565c90bfb36f716",
    "llm-dlc/tools/test_conductor.py": "bd82b38010067bd89bb0c5d2587947c4104e42750c299cf90057b9179dcc71ab",
    "llm-dlc/tools/test_feature_loop.py": "077a9b91fbd6018f91c1f543f0f8e7e74b90896cca8c3b685e90bae03712b04f"
  },
  "id": "loop-batch-counts",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Read and apply a batch under one state lock, including a legacy empty batch. Ignore blank publications and diagnose missing receipts and watch files. Use the configured scratch locations or create private scratch in the home cache for a new loop.",
  "title": "Acknowledge loop batches with the count applied under lock"
}
```
