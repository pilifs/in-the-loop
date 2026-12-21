# Follow only validated turns when opening a named run

A matching run label alone cannot attach an action to a controller. Select the requested run and its validated bindings before resolving plan summaries. Ignore unrelated execution pins in focused reads and keep full evidence checks strict.

- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [round_plans.py](../../../../llm-dlc/tools/round_plans.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "evidence": {
    "llm-dlc/tools/factory_events.py": "a42be14e7687f046f45ff449a993f5bb6407a58f13f398fcd101a0d0bb64155b",
    "llm-dlc/tools/round_plans.py": "5a745f8321a5718af3fd0cc1302c7811512622ff25370f9f5eec50b033832f14",
    "llm-dlc/tools/test_factory_events.py": "5db8285fd4fe674b00b035010b810e8a9a54576470d51f3028c67575f411aaac"
  },
  "id": "selected-leg-plans",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A matching run label alone cannot attach an action to a controller. Select the requested run and its validated bindings before resolving plan summaries. Ignore unrelated execution pins in focused reads and keep full evidence checks strict.",
  "title": "Follow only validated turns when opening a named run"
}
```
