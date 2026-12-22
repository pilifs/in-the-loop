# Keep each setup decision with its own complete job view

A failed runner read or a missing merge parent now prompts a retry. A later setup polled at the same time cannot replace the evidence used to check an acknowledged limitation.

- [early_dispatch.py](../../../../llm-dlc/tools/early_dispatch.py)
- [machine_budget.py](../../../../llm-dlc/tools/machine_budget.py)
- [preparation_withheld.py](../../../../llm-dlc/tools/preparation_withheld.py)
- [test_early_setup.py](../../../../llm-dlc/tools/test_early_setup.py)

```json
{
  "evidence": {
    "llm-dlc/tools/early_dispatch.py": "1dc58488ee9f740d639d364d54e5a12903e7fbf3f700fadeb70c0e5115d92686",
    "llm-dlc/tools/machine_budget.py": "30697843ceba9b1c17df982200ba6451737125f80db8057f6c1146003a610757",
    "llm-dlc/tools/preparation_withheld.py": "53f34d697d60bc503799e59e1ca4df631acb9475e00bf6b30c8d383b6fe28464",
    "llm-dlc/tools/test_early_setup.py": "fda6995679cdd82e4f57a73eada72971a02bc330a51f4dc90de7678ce556fa0d"
  },
  "id": "early-setup-job-evidence",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A failed runner read or a missing merge parent now prompts a retry. A later setup polled at the same time cannot replace the evidence used to check an acknowledged limitation.",
  "title": "Keep each setup decision with its own complete job view"
}
```
