# Replay and fork inference histories in a Rust event engine

One writer per partition can recover committed decisions, fork a verified history and compare changed requests. The timeout and prompt examples check Python behavior. Separate benchmarks measure decoded replay and synchronized local commits.

- [README.md](../../../../engine/README.md)
- [storage.rs](../../../../engine/examples/storage.rs)
- [throughput.rs](../../../../engine/examples/throughput.rs)
- [turns.rs](../../../../engine/examples/turns.rs)
- [mod.rs](../../../../engine/examples/workload/mod.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [lib.rs](../../../../engine/src/lib.rs)
- [timeout.rs](../../../../engine/src/timeout.rs)
- [turns.rs](../../../../engine/src/turns.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "evidence": {
    "engine/README.md": "ab3e9e3757b4028eebcd64b696d534bb91189880395190773feba0377a7bd3f5",
    "engine/examples/storage.rs": "df5a617374e4fd29aadb35fa874a1a7ab3c14e6b13d6e7bae685f1635fa9bd69",
    "engine/examples/throughput.rs": "ae4b3fb039f498895b128be3423f57e15fb2f790850d8cfb8a54d3aaf5dc64fd",
    "engine/examples/turns.rs": "240ac8123482e9e10499cc508131775c708ce0d22ea5f122070e3d7759f61f2e",
    "engine/examples/workload/mod.rs": "15dd06e522820e04206ed04f7bf63b865ea27f3b38937b86f8cc78173283a2cf",
    "engine/src/journal.rs": "c8b83ed070ca6c71c3c0c7086ff20612f19c0651422983437b16cc2c5d98d5ed",
    "engine/src/lib.rs": "01f08a41b47349e1f687918ddd795b3fa2b441eb89b0dd167b088bea2f210326",
    "engine/src/timeout.rs": "f5f9a93e3b8de4b51e03fa8abf0c693853870cd27e1b5d6a7cd5d5eda44524b0",
    "engine/src/turns.rs": "2b974aa34520dbc16cb7331ddce29909c0a6a50c853327e56ecea39ea73d3198",
    "lib/tests/event_engine.rs": "d71cece5ace5ed9e5952aae1162ebafb58ea40fe660ac0517d548bdfb3c51b43"
  },
  "id": "inference-engine",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One writer per partition can recover committed decisions, fork a verified history and compare changed requests. The timeout and prompt examples check Python behavior. Separate benchmarks measure decoded replay and synchronized local commits.",
  "title": "Replay and fork inference histories in a Rust event engine"
}
```
