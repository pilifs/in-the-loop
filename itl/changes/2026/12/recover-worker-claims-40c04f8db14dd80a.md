# Keep interrupted worker claims out of the machine budget

A process exit during a claim or download update leaves either no reservation or one complete reservation. A replacement runner can reconcile a dead local owner.

- [assembly_capacity.py](../../../../jobs/assembly_capacity.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_family_gate.py](../../../../jobs/test_family_gate.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "jobs/assembly_capacity.py": "6d02d0aa5bb9e601b02419de88791b372fafd833c57355a572cd5e51ea5d7f40",
    "jobs/pipeline.py": "0ec66a98c8cae1473350811267b3d0ff06e489c63c24f7742c3301be03601e1c",
    "jobs/test_family_gate.py": "ee5910d4ba6b7f594b7788ae1201255d917e60466420643a7f09a46595c810b7"
  },
  "id": "recover-worker-claims",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A process exit during a claim or download update leaves either no reservation or one complete reservation. A replacement runner can reconcile a dead local owner.",
  "title": "Keep interrupted worker claims out of the machine budget"
}
```
