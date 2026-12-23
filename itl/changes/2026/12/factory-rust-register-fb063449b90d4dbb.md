# Recognize Rust test modules in factory registration and checks

The filename filter refused 192 of the 193 registered Rust files, and 115 skipped the register check. The CLI now accepts Rust test sources in lib and engine and leaves test membership to the existing tag command. All 193 Rust and 314 Python files reached both steps with the underlying tools replaced by stand-ins.

- [changes.py](../../../../factory/commands/changes.py)
- [tests.py](../../../../factory/commands/tests.py)
- [test_commands.py](../../../../factory/test_commands.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "82bf1f083fa365d2b66563b75646a629b84eed0c6da8f3a771eef2cb1e318d24",
    "factory/commands/tests.py": "3d4f60f80bcd180bcfa68c8db873b6471b3423ee1f6581422aa04601def1fcdb",
    "factory/test_commands.py": "8cff6ba1fa28c0d9fbcad3938a04c250e564e9ac7e6652ded6258958b56df1bf"
  },
  "id": "factory-rust-register",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "The filename filter refused 192 of the 193 registered Rust files, and 115 skipped the register check. The CLI now accepts Rust test sources in lib and engine and leaves test membership to the existing tag command. All 193 Rust and 314 Python files reached both steps with the underlying tools replaced by stand-ins.",
  "title": "Recognize Rust test modules in factory registration and checks"
}
```
