# The checkpoint tests' repository is made once a process and copied for each test

Sandbox.setUp in llm-dlc/tools/test_checkpoint.py copies a repository and its remote made once a process (prepared_sandbox) where it built them with four jj commands for each of 89 tests in eight files. The eight files take 69 s where they took 88, the fixture 2.6 s where it took 22.5, with the same tests passing in file order and in shuffled orders. jj and git give the same answers about a copy as about a built one. No product file changed; the practice is in the operating notes.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [test_checkpoint.py](../../../../llm-dlc/tools/test_checkpoint.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "38e01b93caae0b83c33b93c952d7e95516fd52e792f82479a66cdf3807eef50c",
    "llm-dlc/operating-notes.md": "a2a14ce40170d05fd1a8ae89c680d464372dd6942290865e80713ccbad5367ba",
    "llm-dlc/tools/test_checkpoint.py": "ee17be09857d691c23c383f1ef34ba3ca736910548ca7ddbcb0f2e796f9303ee"
  },
  "id": "tests-copy-one-prepared-repository",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Sandbox.setUp in llm-dlc/tools/test_checkpoint.py copies a repository and its remote made once a process (prepared_sandbox) where it built them with four jj commands for each of 89 tests in eight files. The eight files take 69 s where they took 88, the fixture 2.6 s where it took 22.5, with the same tests passing in file order and in shuffled orders. jj and git give the same answers about a copy as about a built one. No product file changed; the practice is in the operating notes.",
  "title": "The checkpoint tests' repository is made once a process and copied for each test"
}
```
