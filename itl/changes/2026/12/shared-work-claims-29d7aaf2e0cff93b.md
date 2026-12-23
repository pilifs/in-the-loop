# Check shared work leases after the writer gets the lock

The CLI checks the lease clock after taking the lock and again after rebuilding rows. Grouped claims include matches by kind and item, and a renewal lists each event once even when a caller repeats a name.

- [work.rs](../../../../engine/cli/src/work.rs)
- [work.rs](../../../../engine/local/src/work.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [rules.rs](../../../../engine/work/src/rules.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/cli/src/work.rs": "708175ca74b7a9c00c2ddc9fe718cbeda7835124fcafc7f3e017b79199a9f47f",
    "engine/local/src/work.rs": "ffbcd1a51e41c8deb611a2ab9eef50b49b256a1d1e0cc923bd022671f1bc1ca5",
    "engine/local/src/work/tests.rs": "d0d6b080dca816d8fad5f0bc58b97b68323a6672145ff8e215c5ff00a7ac29e0",
    "engine/work/src/rules.rs": "c65dbd78df93f07fb38ac2d50f5fb849c53c5113c363cdaf006d3a2e0e207834",
    "engine/work/tests/rules.rs": "5f6e3e833f06ea27b14170a4daa07f76240fb9de6536c7e25bc8035c0c698984"
  },
  "id": "shared-work-claims",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The CLI checks the lease clock after taking the lock and again after rebuilding rows. Grouped claims include matches by kind and item, and a renewal lists each event once even when a caller repeats a name.",
  "title": "Check shared work leases after the writer gets the lock"
}
```
