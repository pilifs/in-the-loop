# Require current evidence before setting a network failure aside

A stale report or another failure with the same test name could hide an assertion. Check only the observations counted for this step. A parent that ran nothing cannot confirm an exclusion. Preserve changes inside strings and give ambiguous test names to a person to review.

- [case_task.py](../../../../jobs/case_task.py)
- [evidence.py](../../../../jobs/evidence.py)
- [network_tests.py](../../../../jobs/network_tests.py)
- [test_case_task.py](../../../../jobs/test_case_task.py)
- [test_network_tests.py](../../../../jobs/test_network_tests.py)

```json
{
  "evidence": {
    "jobs/case_task.py": "d788224ae411a052a274b999623e1c040d75db1a7b7e1c3eea2c2188df36c2e5",
    "jobs/evidence.py": "6e37a73f42109404d8d6a5fb6fef076e8147ce171f9c4b7b44e2f9091b601139",
    "jobs/network_tests.py": "28ecd3ec976e4f8257272bf9d1745ab1fde0953d500d365adc59d4fa8ac6c2d1",
    "jobs/test_case_task.py": "252787b2c9fa37a73e1e11aac1cd961fb7b9ee9633661944e54e0673b1947cbc",
    "jobs/test_network_tests.py": "1db4c41c07bd737eb624ad82d37969fa6c403f6ab9fdfc658a5efa25a1679ec9"
  },
  "id": "setup-test-exclusions",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A stale report or another failure with the same test name could hide an assertion. Check only the observations counted for this step. A parent that ran nothing cannot confirm an exclusion. Preserve changes inside strings and give ambiguous test names to a person to review.",
  "title": "Require current evidence before setting a network failure aside"
}
```
