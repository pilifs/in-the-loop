# Trace a commit request through landing and review

The opt-in commit writer records the original attempt before admission. The offline submissions view connects declared inputs, the two receipts in a landed collection and the accepted review while keeping a satisfied request separate.

- [commit_writer.py](../../../../llm-dlc/tools/commit_writer.py)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/commit_writer.py": "e79b0b4f24a8a7d164b1c48b03363616fee1be47e1b5f4b6ff8c8021967c961a",
    "llm-dlc/tools/event_demo.py": "454cfffe430e7c9847edf84d08f737c5ce5e00fd2a0ede618980354cc979b3f1",
    "llm-dlc/tools/test_factory_events.py": "66477490d8eaf6c6cab283dc26f5cafc206f06017414dc3ef853713821894b4a",
    "llm-dlc/tools/writer_events.py": "c1b72acad2b626c85c98815af21c56c68dd829730d3b446f3da335ed4abc79bc"
  },
  "id": "writer-submission-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The opt-in commit writer records the original attempt before admission. The offline submissions view connects declared inputs, the two receipts in a landed collection and the accepted review while keeping a satisfied request separate.",
  "title": "Trace a commit request through landing and review"
}
```
