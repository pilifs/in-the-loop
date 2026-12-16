# Verify zero gaps against recorded job sources

Count unpaired results and indexes across the full import, including reported zero gaps. Validate duplicate digests, embedded specifications and factory locators in the checkout and the standalone reader.

- [admissions.py](../../../../llm-dlc/tools/loop_review/admissions.py)
- [gates.py](../../../../llm-dlc/tools/loop_review/gates.py)
- [portable.py](../../../../llm-dlc/tools/loop_review/portable.py)
- [test_loop_gates.py](../../../../llm-dlc/tools/test_loop_gates.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "llm-dlc/tools/loop_review/admissions.py": "d9d407393bdb530e1425b2afdd2a1ae9ecc2f382cee6d03f44e52b4ea4c84c55",
    "llm-dlc/tools/loop_review/gates.py": "bfa4f7d13127814af6753404aeee43c13c08d95589066fae2e11822b08ec9a57",
    "llm-dlc/tools/loop_review/portable.py": "74bba74ea39f2286256789a5f165e883de2f695f6a35205a2f2614509cf992fa",
    "llm-dlc/tools/test_loop_gates.py": "a7d045bf605da3ae535397f9022e605679cc74c616c052747bd63633b1219727"
  },
  "id": "check-admission-source-inventory",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Count unpaired results and indexes across the full import, including reported zero gaps. Validate duplicate digests, embedded specifications and factory locators in the checkout and the standalone reader.",
  "title": "Verify zero gaps against recorded job sources"
}
```
