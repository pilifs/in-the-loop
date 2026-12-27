# Keep checker attempts and native evidence in example results

The example reader retains the checker’s search fields and checks their types. Two reduced replays reproduce the earlier refusals without rerunning the proofs.

- [result.schema.json](../../../../examples/schema/result.schema.json)
- [checker_output.py](../../../../examples/tools/checker_output.py)
- [test_search.py](../../../../examples/tools/test_search.py)
- [checker-result-schema.md](../../../../llm-dlc/loops/checker-result-schema.md)
- [made-up-attempt.json](../../../../replays/searches/made-up-attempt.json)
- [made-up-jvm.json](../../../../replays/searches/made-up-jvm.json)

```json
{
  "evidence": {
    "examples/schema/result.schema.json": "32592f2e1944d74e51229bb5e739ff6150b8c5da156f243660ccc05e155668ee",
    "examples/tools/checker_output.py": "176045225b260f84c8d83eaf6c3fda482a95eb52f41476ca13a8e244702959c5",
    "examples/tools/test_search.py": "f020ef7acb3e1a9aa68e724eae23f44573963eb6010c8c33ef8670a2ff6f4968",
    "llm-dlc/loops/checker-result-schema.md": "a9960665384f83ba8cbcbc4842f3099a61b734de0a8b917edecfaa8bc86a6892",
    "replays/searches/made-up-attempt.json": "822361f6a30cb00e6676fd57eb2431a075426099ec40832766304179ff87e66d",
    "replays/searches/made-up-jvm.json": "6a8ac009c151d0e8f1b9e3c6d8c36dc577190c231cc7139f4d2d626210340682"
  },
  "id": "checker-search",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The example reader retains the checker’s search fields and checks their types. Two reduced replays reproduce the earlier refusals without rerunning the proofs.",
  "title": "Keep checker attempts and native evidence in example results"
}
```
