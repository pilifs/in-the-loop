# itl finds the job runner's queue and its answers by itself

From what the runner saw in a pass (commits, permits, limits, free memory and disk, what its store of receipts said, which attempts had ended), itl finds the same queue in the same order, the same state for each job and the same starts. Every pass of every runner test checks that. The saved pass now names attempts instead of jobs, keeps each answer of the receipt store, and says which jobs the runner had set aside. The runner decides nothing differently. Nothing runs in the live dark run yet.

- [dark_jobs.py](../../../../factory/services/dark_jobs.py)
- [test_dark_jobs.py](../../../../factory/test_dark_jobs.py)
- [admission_look.py](../../../../jobs/admission_look.py)
- [attempts.py](../../../../jobs/attempts.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [scheduling.py](../../../../jobs/scheduling.py)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "factory/services/dark_jobs.py": "615bf7653951f7d978d47974ef72aa8d2a1616a073072217ff45750b704e7a5d",
    "factory/test_dark_jobs.py": "552392a18951417177d9e871e1c0a541d376711d09e36ca800acb5839b36bd43",
    "jobs/admission_look.py": "9ecb4aefbfabf70a1a72a5ae28ba2b4a89e6cf5d8150e99084a2d5bd385914db",
    "jobs/attempts.py": "6575f2d8df5a436a85624b0c34f090401d8b23c20cf10246ae51e5ec58d009e2",
    "jobs/pipeline.py": "9083378e340d486238e2ea76f2b99c8bb03c3216931fdc9247153aa6949a799b",
    "jobs/scheduling.py": "65a05c59c7236f63d37c464519faa801f77272c500ea8ed72bea0abc63536c9f",
    "verification/test_pipeline.py": "9bb0a239822e532c338c37514e1c5fa4ba43be06f11b4862b1e26dd36e225b27"
  },
  "id": "itl-own-job-queue",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "From what the runner saw in a pass (commits, permits, limits, free memory and disk, what its store of receipts said, which attempts had ended), itl finds the same queue in the same order, the same state for each job and the same starts. Every pass of every runner test checks that. The saved pass now names attempts instead of jobs, keeps each answer of the receipt store, and says which jobs the runner had set aside. The runner decides nothing differently. Nothing runs in the live dark run yet.",
  "title": "itl finds the job runner's queue and its answers by itself"
}
```
