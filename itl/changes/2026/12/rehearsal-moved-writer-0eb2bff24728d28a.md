# Check the rehearsal launcher and load the fixture test runner

After the move the initialized rehearsal checked the implementation but could still start a changed launcher. Compare both paths with the requested revision before launch and on receipt. Bring the test runner's missing dependencies into the small rehearsal checkout. The isolated dry run now selects the fixture test, and either edited path stops the stand-in.

- [test_rehearsal.py](../../../../llm-dlc/tools/test_rehearsal.py)
- [rehearse.py](../../../../verification/experiments/event-driven-commits/rehearse.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_rehearsal.py": "b62ebfb45df1bf45943849a26d7fded066f2ef234e7b2dee14f0123225ce367a",
    "verification/experiments/event-driven-commits/rehearse.py": "343930d5b9c86ed1db182b4411112b03b3aeaf6f5f071b91319c7c68060621a2"
  },
  "id": "rehearsal-moved-writer",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "After the move the initialized rehearsal checked the implementation but could still start a changed launcher. Compare both paths with the requested revision before launch and on receipt. Bring the test runner's missing dependencies into the small rehearsal checkout. The isolated dry run now selects the fixture test, and either edited path stops the stand-in.",
  "title": "Check the rehearsal launcher and load the fixture test runner"
}
```
