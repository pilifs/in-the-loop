# Keep agent setup and recording consistent across failures and resumes

Publish private switches and queued events only after a complete write. Check setup paths and keep user wrapper commands intact. Count repeated prompt IDs once, keep late results with their original calls and distinguish hook observations from application declarations. A pinned report leaves live events queued. Counting a queue no longer sorts its paths, and draining it reads only the first usable file twice.

- [settings.rs](../../../../engine/cli/src/agents/settings.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [turns.rs](../../../../engine/cli/src/events/turns.rs)
- [report.rs](../../../../engine/cli/src/report.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [agents.rs](../../../../engine/local/src/agents.rs)

```json
{
  "evidence": {
    "engine/cli/src/agents/settings.rs": "49445226c3353d177651ee2a197d366433cfa91bb1c81a75943f009f5e6d37d5",
    "engine/cli/src/events/hooks.rs": "61a0d65ad52760861dfd0035aea537644fda5b65312fb0f68f1d99a49b8235b0",
    "engine/cli/src/events/turns.rs": "7fb41b16d22df2b42ef4befb0473eddbffad7b2707c1ecf88aacdd60be8279c5",
    "engine/cli/src/report.rs": "0d12acd1a72f8904bfb23c1a1d2b800feb88763e269a2f5b7f6708675e56eb49",
    "engine/cli/tests/agents.rs": "40c8752d5867fe119cb281dcde92b97d5dcb8e78a35b2f35480860ee47591417",
    "engine/local/src/agents.rs": "7ed5504516358200110833a8ee8c5b3a33044ed7167e0773f722eb00fee5b3f8"
  },
  "id": "agent-hook-review",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Publish private switches and queued events only after a complete write. Check setup paths and keep user wrapper commands intact. Count repeated prompt IDs once, keep late results with their original calls and distinguish hook observations from application declarations. A pinned report leaves live events queued. Counting a queue no longer sorts its paths, and draining it reads only the first usable file twice.",
  "title": "Keep agent setup and recording consistent across failures and resumes"
}
```
