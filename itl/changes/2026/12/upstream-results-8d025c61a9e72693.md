# List what could be told to other projects, with the text of each report

python3 factory upstream says how far every result is on its way to another project, and what it needs next. A report or question needs a small program. The release check runs that program on the published JARs, and on the tested ones while no release has the change. The text and the project's filled-in form come from the case. Nothing is sent. No release check has run as a real job yet.

- [upstream.py](../../../../factory/commands/upstream.py)
- [release_check.py](../../../../llm-dlc/tools/release_check.py)
- [test_release_check.py](../../../../llm-dlc/tools/test_release_check.py)
- [test_upstream_results.py](../../../../llm-dlc/tools/test_upstream_results.py)
- [upstream_results.py](../../../../llm-dlc/tools/upstream_results.py)
- [upstream-projects.json](../../../../verification/upstream-projects.json)

```json
{
  "evidence": {
    "factory/commands/upstream.py": "497aabc0fcc9bb7d8927721f0fb6b78b9d827b3339561ac088f80a2142778c58",
    "llm-dlc/tools/release_check.py": "7fd2da40db2a9ba8b5cccbda924b33ce8ce8edc5a3ff327fdd7e66785b544ee0",
    "llm-dlc/tools/test_release_check.py": "ed460aafdcad58cf76de4f5b611aad940ead27fb1999a623115139353fe9f89a",
    "llm-dlc/tools/test_upstream_results.py": "2842eb6cebadba85ac0f58166c4eb22dc1a6de148a3fb3f620ed8073bf10c545",
    "llm-dlc/tools/upstream_results.py": "f117285124aebb03ba2b73617ce03c25f1463a877fd8970696ea4889c08657c0",
    "verification/upstream-projects.json": "efd44c18b5f5522a8fa55199bd0fcd8d5198961b18200a5e42aab4d82dff3130"
  },
  "id": "upstream-results",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "python3 factory upstream says how far every result is on its way to another project, and what it needs next. A report or question needs a small program. The release check runs that program on the published JARs, and on the tested ones while no release has the change. The text and the project's filled-in form come from the case. Nothing is sent. No release check has run as a real job yet.",
  "title": "List what could be told to other projects, with the text of each report"
}
```
