# Refuse ambiguous types in recorded publisher comparisons

The replay and candidate must agree on each observation and on control prediction identity before the reviewer can use a v1 comparison. Keep the original signed program, reader and regression digests reproducible.

- [control_cases.py](../../../../llm-dlc/tools/loop_review/control_cases.py)
- [controls.py](../../../../llm-dlc/tools/loop_review/controls.py)
- [controls_v1.py](../../../../llm-dlc/tools/loop_review/controls_v1.py)
- [finite_calls.py](../../../../llm-dlc/tools/loop_review/finite_calls.py)
- [finite_calls_v1.py](../../../../llm-dlc/tools/loop_review/finite_calls_v1.py)
- [test_publisher_history.py](../../../../llm-dlc/tools/test_publisher_history.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "llm-dlc/tools/loop_review/control_cases.py": "27f3e10d59ee6a348cca43cfff850a800edcabb034accfbe9bcbff2ee072fa7a",
    "llm-dlc/tools/loop_review/controls.py": "d6a8793c712ed236382eec83b56d3b9166d6310042b06857361bbfbc36404712",
    "llm-dlc/tools/loop_review/controls_v1.py": "02ecb41dc9335fc12933b557c1147be712487d2f88a243ad813bcfed1efed0b7",
    "llm-dlc/tools/loop_review/finite_calls.py": "8caf0825719991ac12f9c5fd9b4da41d14770fadb8acc3975252c2e51d3e2f3d",
    "llm-dlc/tools/loop_review/finite_calls_v1.py": "1a14c2ceafd9d641243e70a813d29cd177903e60074a2d7b80a758921357f87b",
    "llm-dlc/tools/test_publisher_history.py": "f6f76b8af8a6af3fb5a61ead2a1ad839ce393bce27aa576e606020cb23511196"
  },
  "id": "typed-publisher-comparisons",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The replay and candidate must agree on each observation and on control prediction identity before the reviewer can use a v1 comparison. Keep the original signed program, reader and regression digests reproducible.",
  "title": "Refuse ambiguous types in recorded publisher comparisons"
}
```
