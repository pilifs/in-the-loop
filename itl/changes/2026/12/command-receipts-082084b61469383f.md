# Track command batches through application by the intended leg

Keep the ordered lines with their run leg until the shell acknowledges the updated cycle count. A lost acknowledgement stops further work without replaying a relative increment. Preserve the stop request for dispatch and serialize watcher and controller updates.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [conductor.py](../../../../llm-dlc/tools/conductor.py)
- [feature-loop.sh](../../../../llm-dlc/tools/feature-loop.sh)
- [run_common.py](../../../../llm-dlc/tools/run_common.py)
- [single_run.py](../../../../llm-dlc/tools/single_run.py)
- [test_conductor.py](../../../../llm-dlc/tools/test_conductor.py)
- [test_feature_loop.py](../../../../llm-dlc/tools/test_feature_loop.py)
- [test_run_common.py](../../../../llm-dlc/tools/test_run_common.py)
- [test_single_run.py](../../../../llm-dlc/tools/test_single_run.py)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "3a16e9f0817e6a1c5e757d172dfd946e2a3c5a4a38508e66085855ea64da3540",
    "llm-dlc/tools/conductor.py": "991a77415c8f99e66213eebdc6e5e7ba46bf0e08beeb2559f5f9797bf71c374f",
    "llm-dlc/tools/feature-loop.sh": "a47a168909aa724bf9f498c0b8fbb8ffa8215e47f1257c07cd605d863498fcc9",
    "llm-dlc/tools/run_common.py": "ecd585ba66d8a2a7c25445338ce353d730feb560c917bde0e2ef4413b17dc162",
    "llm-dlc/tools/single_run.py": "dcccf1543078d13cb108e4a501ce060cfdecfe38fa4bb0dde9225d60c1bcc50a",
    "llm-dlc/tools/test_conductor.py": "f7384bba081241d6bbcc81f22d8521455ac6aadf46374ff218ea9fb2cca2e4c8",
    "llm-dlc/tools/test_feature_loop.py": "048abb28b229a2e97a4c2668ed99616dd02bb3bd748ce13849f57dee5f371e43",
    "llm-dlc/tools/test_run_common.py": "60b308cd6646a69f4f54aea3134835610fe8719f77daa9254b77b21f8d0ec044",
    "llm-dlc/tools/test_single_run.py": "90404406cda7bf0b012e607afc51765bddd8f1108b847b5cf94288d5ba26ef45"
  },
  "id": "command-receipts",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Keep the ordered lines with their run leg until the shell acknowledges the updated cycle count. A lost acknowledgement stops further work without replaying a relative increment. Preserve the stop request for dispatch and serialize watcher and controller updates.",
  "title": "Track command batches through application by the intended leg"
}
```
