# Give disposable pipeline repositories their own shared helpers

After the runner imported factory.base, both entry points failed with ModuleNotFoundError in the test fixture with a clean Python path. Copy the shared helpers alongside the runner. Both entry points now report their format and the isolated submission test passes.

- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "verification/test_pipeline.py": "5d59e2c3e6a058524196aa75f7e67a01c95d95a28bba597909da357948b45529"
  },
  "id": "pipeline-fixture-base",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "After the runner imported factory.base, both entry points failed with ModuleNotFoundError in the test fixture with a clean Python path. Copy the shared helpers alongside the runner. Both entry points now report their format and the isolated submission test passes.",
  "title": "Give disposable pipeline repositories their own shared helpers"
}
```
