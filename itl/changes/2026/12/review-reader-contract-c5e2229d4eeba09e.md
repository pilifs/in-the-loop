# Test any run reader with one set of cases

The cases for loop-review/v1 are a plain module that needs only the shared reader. The Java and Pelican adapters pass them, and so does a third reader in a project outside this checkout that has only the exported files. The shared reader refuses a repeated ID and a malformed source digest from any adapter. The Java adapter gets the queue's history from the application as an optional argument and keeps its documents without it.

- [component.toml](../../../../loops/java-formal-verification/runs/component.toml)
- [java_runs.py](../../../../loops/java-formal-verification/runs/java_runs.py)
- [queue_reader.py](../../../../loops/java-formal-verification/runs/queue_reader.py)
- [plugin_review.py](../../../../loops/plugin_review.py)
- [queue-history.toml](../../../../loops/queue-history.toml)
- [review_cases.py](../../../../loops/review_cases.py)
- [run_review.py](../../../../loops/run_review.py)
- [test_review_contract.py](../../../../loops/test_review_contract.py)

```json
{
  "evidence": {
    "loops/java-formal-verification/runs/component.toml": "49f618fe660075d65cf2ecf130a87f492cf7e0e2d20b2526dcf37635f047da78",
    "loops/java-formal-verification/runs/java_runs.py": "bb43a57308482c4c5c167dd99d1015dda7f0e67a17cc11eb7476870bc2dbf86a",
    "loops/java-formal-verification/runs/queue_reader.py": "554b45cbf78152489cbb535b2f96624a86860430864c1fdc7a007a54f446ca34",
    "loops/plugin_review.py": "d164335640f05520364cc49511799a112d1d946fb9c5c395c796d296e4de0313",
    "loops/queue-history.toml": "ed01c90efb07725e411d73523affaa2bc40d9bacc7ef99bd0850cebbbdc5cbac",
    "loops/review_cases.py": "001b95ff1004d5416f1415a317eaf63a4e4db4365e0a0fd4627d0eaeae7c6fa0",
    "loops/run_review.py": "d83aad14f24cd5166346df23ae1a2e23090a179fc8520363ac9adb9d45c09251",
    "loops/test_review_contract.py": "c841638eeab8e774a0e5b4938b1a80e28bdd4443c8f823a7120e4db42e23b53b"
  },
  "id": "review-reader-contract",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The cases for loop-review/v1 are a plain module that needs only the shared reader. The Java and Pelican adapters pass them, and so does a third reader in a project outside this checkout that has only the exported files. The shared reader refuses a repeated ID and a malformed source digest from any adapter. The Java adapter gets the queue's history from the application as an optional argument and keeps its documents without it.",
  "title": "Test any run reader with one set of cases"
}
```
