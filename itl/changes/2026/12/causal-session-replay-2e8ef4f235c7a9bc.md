# Trace a changed handover across shared contexts in Rust

The causal transition shares propagation with prompt forks, preserves read-only parents and restores checked prefixes. The original 179-start review and both linked job comparisons reproduced. Independent scalar replay matched 2,000 generated restarts covering 71,695 starts.

- [causal.rs](../../../../engine/src/causal.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [sessions.py](../../../../llm-dlc/tools/loop_review/sessions.py)
- [test_loop_causal.py](../../../../llm-dlc/tools/test_loop_causal.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/src/causal.rs": "2d23966f5de9b07df5ff1a87bb63867c7e2858f30f6d229d7e57a6ef41b5053a",
    "lib/tests/event_engine.rs": "6d8de5873d99dbd21485b0c0bbc1f0368742062d0d21f05248e27379dc0530cb",
    "llm-dlc/tools/loop_review/sessions.py": "6c825c076ca066ed6f2bb3579c38b59f4c4aed3392d6f1dd73dba207a0df9791",
    "llm-dlc/tools/test_loop_causal.py": "35a7c814e921607d9bc7a2855dbe7dcb9fada9d02e36e4eb2392218cd824c09c"
  },
  "id": "causal-session-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The causal transition shares propagation with prompt forks, preserves read-only parents and restores checked prefixes. The original 179-start review and both linked job comparisons reproduced. Independent scalar replay matched 2,000 generated restarts covering 71,695 starts.",
  "title": "Trace a changed handover across shared contexts in Rust"
}
```
