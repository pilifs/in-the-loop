# Fail the supersession cycle test on a repeated traversal

A mutation that disabled the visited check grew the two-job cycle without bound. The test now rejects a second traversal of either list of successors before it can exhaust the host. Production scheduling is unchanged.

- [test_scheduling.py](../../../../jobs/test_scheduling.py)

```json
{
  "evidence": {
    "jobs/test_scheduling.py": "98cd32b31198fff422fdc6af70ab4d220377cfb9904ae205bbf8c95aae43ddea"
  },
  "id": "scheduling-cycle-test-memory",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A mutation that disabled the visited check grew the two-job cycle without bound. The test now rejects a second traversal of either list of successors before it can exhaust the host. Production scheduling is unchanged.",
  "title": "Fail the supersession cycle test on a repeated traversal"
}
```
