# Make declared Rust tools available in isolated job steps

An ordinary routed job that requires Cargo can use the installed toolchain and public crates.io downloads with private writable scratch. Preparation reports missing tools before any step runs. Jobs with readiness keep their declared input view.

- [README.md](../../../../jobs/README.md)
- [pipeline.py](../../../../jobs/pipeline.py)
- [rust_tools.py](../../../../jobs/rust_tools.py)
- [test_rust_tools.py](../../../../jobs/test_rust_tools.py)

```json
{
  "evidence": {
    "jobs/README.md": "ba3cdf841f1002374d54c617fb27de765d13e10c3d6bca3fbdd75cdc94d97bc4",
    "jobs/pipeline.py": "b4f62b7d9615907b1dcd3730270141b76e287a94b8fe7407e92ab8a91e675cf3",
    "jobs/rust_tools.py": "c3010a17ecc9cb2c6829625e3905c50e366e10c4cecbca5e37e3bfe90d686620",
    "jobs/test_rust_tools.py": "61d09f93a04f58f881a967beebc1b47e5cd4c9afa411372a7dc0ff9c7669f16a"
  },
  "id": "queued-rust-tools",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An ordinary routed job that requires Cargo can use the installed toolchain and public crates.io downloads with private writable scratch. Preparation reports missing tools before any step runs. Jobs with readiness keep their declared input view.",
  "title": "Make declared Rust tools available in isolated job steps"
}
```
