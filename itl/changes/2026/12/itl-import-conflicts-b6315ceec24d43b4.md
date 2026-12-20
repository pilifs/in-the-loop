# Identify conflicting events and preserve older factory citations

Report the conflicting ID on a refused append. Job and Java imports check earlier request and evidence links by ID and let the writer verify the revised batch together.

- [events.rs](../../../../engine/cli/src/events.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [job_events.py](../../../../jobs/job_events.py)
- [claim_events.py](../../../../llm-dlc/tools/claim_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "47f581249cd6ad70df89281bdc38956371e332f92b85bff66a99dbae8a6274ac",
    "engine/python/itl_events.py": "687d0b57755d0018764a227b8cef34d977c7abca1593174cffae865ff180614d",
    "jobs/job_events.py": "83b54530ce3ada78ee337f698b9b2953378990cc68d462fada309699447a450e",
    "llm-dlc/tools/claim_events.py": "a856611cd960c97816243ac30af1e423afe71e90c9b396808f5e8182aaf37846",
    "llm-dlc/tools/test_factory_events.py": "6e44dfff5074cb63ae41f9c1b1d109b5a98fed29c33aeab6b8faf084dfb610f6"
  },
  "id": "itl-import-conflicts",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Report the conflicting ID on a refused append. Job and Java imports check earlier request and evidence links by ID and let the writer verify the revised batch together.",
  "title": "Identify conflicting events and preserve older factory citations"
}
```
