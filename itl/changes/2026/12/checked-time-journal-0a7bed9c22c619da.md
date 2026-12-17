# Keep observed samples independent across runner revisions

Detach both levels of the live sample list and reject malformed clocks before replay. Verify the original and revised observation implementations separately. Carry an old edit onto the current baseline only after checking the questions and typed responses against the locally rebuilt program. Reproduce the original case separately before sharing a new checkout report.

- [timeout_policy.py](../../../../jobs/timeout_policy.py)
- [combination.py](../../../../llm-dlc/tools/loop_review/combination.py)
- [impact.py](../../../../llm-dlc/tools/loop_review/impact.py)
- [proposal.py](../../../../llm-dlc/tools/loop_review/proposal.py)
- [proposal_writer.py](../../../../llm-dlc/tools/loop_review/proposal_writer.py)
- [review_patch.py](../../../../llm-dlc/tools/loop_review/review_patch.py)
- [scope_case.py](../../../../llm-dlc/tools/loop_review/scope_case.py)
- [test_loop_conditional.py](../../../../llm-dlc/tools/test_loop_conditional.py)
- [test_runner_history.py](../../../../llm-dlc/tools/test_runner_history.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "jobs/timeout_policy.py": "b74ee688aed1dd2da4ece9ca69b331b2c09196444472db9494b21dca7b0c7982",
    "llm-dlc/tools/loop_review/combination.py": "c6784c6e31b4f1a00a520f02d8ebb5685d4f5e8762cef56a4e33bf44b7a4296f",
    "llm-dlc/tools/loop_review/impact.py": "e21d5333217e9c3dd046021e0d01e12818ccce9d476dd445d056a2da3b121743",
    "llm-dlc/tools/loop_review/proposal.py": "7c8ce5d619f2d86b6aebb2e4f22b6f2c3e2b14de7ee51168df3765054fbcbf2f",
    "llm-dlc/tools/loop_review/proposal_writer.py": "0ff8d9b1f074658e8ab051311f9b66c5e1d9b3cfbbef681966dde887765ae1d0",
    "llm-dlc/tools/loop_review/review_patch.py": "7006271ff3d8265f0503a2342c9b0422e08fe6f59ee9310be8dc3a716ec92464",
    "llm-dlc/tools/loop_review/scope_case.py": "94a6844335ae723cc3213a60011e3aae212b703b92fca7db6b6e909fff60ae1e",
    "llm-dlc/tools/test_loop_conditional.py": "1d0fe234cbada641eda7f541dc1a3976e03a2d7e3ab273971266fa5779c5a49d",
    "llm-dlc/tools/test_runner_history.py": "479041362d99ed717366982cd51766d06da183b43c7dbad93b75b2b42d5191d4"
  },
  "id": "checked-time-journal",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Detach both levels of the live sample list and reject malformed clocks before replay. Verify the original and revised observation implementations separately. Carry an old edit onto the current baseline only after checking the questions and typed responses against the locally rebuilt program. Reproduce the original case separately before sharing a new checkout report.",
  "title": "Keep observed samples independent across runner revisions"
}
```
