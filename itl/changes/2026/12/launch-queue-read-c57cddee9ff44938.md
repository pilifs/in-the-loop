# Let the launch check read its queue exactly once

A reservation or dispatch that hits a failed queue read stops even when the next read would have allowed it. Earlier refusals and repeated starts need no queue. Selection records the run already read by the rule. Recording alone never creates a ledger.

- [launch_look.py](../../../../factory/briefs/launch_look.py)
- [writer_runs.py](../../../../factory/briefs/writer_runs.py)
- [test_writer_cutover.py](../../../../llm-dlc/tools/test_writer_cutover.py)

```json
{
  "evidence": {
    "factory/briefs/launch_look.py": "3a3cb74778eb3872cbb122a1185056fcb170d09c439ade15b356c3c77c6f0eab",
    "factory/briefs/writer_runs.py": "aec6c1b66ace8c04afd754a1d9c024098723e9ed586256df8cdecfdb1a09d941",
    "llm-dlc/tools/test_writer_cutover.py": "0b38056ed75c324232e2dae98191bd204144bc86c02724235c3e20688ab35696"
  },
  "id": "launch-queue-read",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A reservation or dispatch that hits a failed queue read stops even when the next read would have allowed it. Earlier refusals and repeated starts need no queue. Selection records the run already read by the rule. Recording alone never creates a ledger.",
  "title": "Let the launch check read its queue exactly once"
}
```
