# Find disagreements across repeated observations

The catalog counts cases and unordered pairs separately. One conflict survives a gap. Agreement needs at least two records and no gaps. Of 133 commits recorded by several setup batches, twelve have differing signature statuses. None of the available findings conflict.

- [README.md](../../../../engine/cli/README.md)
- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [itl_questions.py](../../../../engine/python/itl_questions.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)
- [test_questions.py](../../../../engine/python/test_questions.py)
- [getintheloop-questions-north-star-results.md](../../../../llm-dlc/loops/getintheloop-questions-north-star-results.md)

```json
{
  "brief": "getintheloop-questions-north-star",
  "evidence": {
    "engine/cli/README.md": "f435a6643a4212d9608bc1a74e6248e165542e38e58d0b1fd1ada206da3ed687",
    "engine/python/itl_inference.py": "32f6a83ff8662746643d03750c4a6ccefed6c0a162c795175f6ac85175c7fef2",
    "engine/python/itl_questions.py": "ba0a1130b88962b10ebda364c3131e774c9f2fbaddc357434a2ba5c9db831700",
    "engine/python/test_catalog.py": "07a90c9df34c81bb3a367ecf4c5e829991c7da9b3479b9572379a523fa4dd6fc",
    "engine/python/test_questions.py": "4dcc359373c1c2e3e2c8a0f29d9b9e4823e11c2af04e587c26db5a3af73de408",
    "llm-dlc/loops/getintheloop-questions-north-star-results.md": "26adf4ead6274a69650ddc8fceb3952e35d302865b54b3ab8acaad7cb0edc877"
  },
  "id": "question-repeats",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The catalog counts cases and unordered pairs separately. One conflict survives a gap. Agreement needs at least two records and no gaps. Of 133 commits recorded by several setup batches, twelve have differing signature statuses. None of the available findings conflict.",
  "title": "Find disagreements across repeated observations"
}
```
