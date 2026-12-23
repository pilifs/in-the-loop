# Keep the original admission and storage checks in order

An early setup refusal, a full budget and insufficient spool space stop before later probes. A stale release or a disabled purge never consults references. Only the observations used by the rule enter the saved row.

- [admission_look.py](../../../../jobs/admission_look.py)
- [assembly_capacity.py](../../../../jobs/assembly_capacity.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [storage.py](../../../../jobs/storage.py)
- [test_setup_permits.py](../../../../jobs/test_setup_permits.py)
- [test_storage.py](../../../../jobs/test_storage.py)

```json
{
  "evidence": {
    "jobs/admission_look.py": "223e602695e7ce75ae3f6d64d0233ac5c8ce36bbeef67bcd91c3c71b4e6a7c44",
    "jobs/assembly_capacity.py": "7a32c7ec9cd892c44876ccf1f57507bd3c7401fb172fc0bf2f1790d282a0c4c0",
    "jobs/pipeline.py": "2b5e4371fff61416dda410a589c87fbb7b92b85b83583f6a2b985bf6082008bf",
    "jobs/storage.py": "371bea1a0c85c8b7d74444e8bfe94fb376834d1ff4cd444238c21761acd76b0f",
    "jobs/test_setup_permits.py": "48431cbfaaf86e6cfb417683df1292b66ae404be4e9d28e62cb7f54bcc31a375",
    "jobs/test_storage.py": "981f13da999eb2e7cf17df42ce8f7232ff4875f69f508942b6e4c8575c48f9c8"
  },
  "id": "admission-probe-order",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An early setup refusal, a full budget and insufficient spool space stop before later probes. A stale release or a disabled purge never consults references. Only the observations used by the rule enter the saved row.",
  "title": "Keep the original admission and storage checks in order"
}
```
