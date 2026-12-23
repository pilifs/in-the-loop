# Hold a possible security problem until a person has looked at it

An agent stops a case with python3 factory result hold. Until a person decides, the case can't land, nothing its jobs measured is pushed and no session log is uploaded. A kept case stays private except for the parts that person names.

- [writer_checks.py](../../../../factory/landing/writer_checks.py)
- [checkpoint.py](../../../../llm-dlc/tools/checkpoint.py)
- [held_results.py](../../../../llm-dlc/tools/held_results.py)
- [test_held_results.py](../../../../llm-dlc/tools/test_held_results.py)
- [trace_uploader.py](../../../../llm-dlc/tools/trace_uploader.py)

```json
{
  "evidence": {
    "factory/landing/writer_checks.py": "b8c62c7ab5e8e2b4a4a9659b240b47071f0da8e96eef38ad93a073a4d87f6698",
    "llm-dlc/tools/checkpoint.py": "3df4d1679411e5d9581defe88d29e8107ef785950205474d46b6290190ba288b",
    "llm-dlc/tools/held_results.py": "37b0b5c63987d005defaf01ccd22f820419f19afd5db9cb4ff083b501a4db77b",
    "llm-dlc/tools/test_held_results.py": "327ae78d1dca2f0600df4521125b3d12549f54331dbc8686ad9341ee6c4b4f73",
    "llm-dlc/tools/trace_uploader.py": "062bd798d12f74fc6a4d1abe33d7251f96ad5a01fefc5dadf3edef61b5a16353"
  },
  "id": "held-proof-results",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An agent stops a case with python3 factory result hold. Until a person decides, the case can't land, nothing its jobs measured is pushed and no session log is uploaded. A kept case stays private except for the parts that person names.",
  "title": "Hold a possible security problem until a person has looked at it"
}
```
