# Check worker exit and clock types across review attachments

A Boolean exit could count as zero in a generic test. The shared check rejects malformed exits, flags, positions and wall times while retaining explicit interruption evidence. The original generic failure, handover test, Tika counts and four Hop observations reproduced from Git.

- [jvm_comparison.py](../../../../llm-dlc/tools/loop_review/jvm_comparison.py)
- [observation.py](../../../../llm-dlc/tools/loop_review/observation.py)
- [prepared_logs.py](../../../../llm-dlc/tools/loop_review/prepared_logs.py)
- [prepared_test.py](../../../../llm-dlc/tools/loop_review/prepared_test.py)
- [session_worker.py](../../../../llm-dlc/tools/loop_review/session_worker.py)
- [test_loop_review.py](../../../../llm-dlc/tools/test_loop_review.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "llm-dlc/tools/loop_review/jvm_comparison.py": "ea52450e59f9ea8b7d5d9bb0a4c2ede57f0b9bd6caeb2b3c2f3b70434a78ac39",
    "llm-dlc/tools/loop_review/observation.py": "ccce92258a7d8deecadc4e6dd369b1e94c99af70ace6d0e791284d5880d3f76a",
    "llm-dlc/tools/loop_review/prepared_logs.py": "5ba630850a7263c8d93abf83c4efb4aa704ae7a53a85bbedca86954fc3d08b9b",
    "llm-dlc/tools/loop_review/prepared_test.py": "74d88b58439139681ef1dbc579427f3bed479c21bd09a930af28d6d2c48a62f5",
    "llm-dlc/tools/loop_review/session_worker.py": "2626301b3f34253e139ee6b3b0046c7d551028bb48573f37e51eadf3c79522ab",
    "llm-dlc/tools/test_loop_review.py": "70e08c529d9a033f0579b044780e09cbaa7c0a87f2df5a5f1ed33915ce56a529"
  },
  "id": "worker-step-types",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A Boolean exit could count as zero in a generic test. The shared check rejects malformed exits, flags, positions and wall times while retaining explicit interruption evidence. The original generic failure, handover test, Tika counts and four Hop observations reproduced from Git.",
  "title": "Check worker exit and clock types across review attachments"
}
```
