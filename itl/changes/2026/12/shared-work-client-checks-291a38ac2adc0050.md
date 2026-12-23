# Check shared work replies and conflicting list filters

Python retries a missing or mismatched write receipt with the same request. If the journal then becomes unavailable, the caller keeps that request for recovery. The CLI refuses conflicting values for a list key, including kind and item.

- [work.rs](../../../../engine/cli/src/work.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [itl_work.py](../../../../engine/python/itl_work.py)
- [test_work.py](../../../../engine/python/test_work.py)

```json
{
  "evidence": {
    "engine/cli/src/work.rs": "75cb1cf034fdc372846ac46e762aa1db4198645f787867791bb020f988ba8aec",
    "engine/python/check_work.py": "e2015fa2b1b81d071d3072fe85fe045a8962c84d00e85ad9b817d2e6c5a477b2",
    "engine/python/itl_work.py": "f04dad4d5bcc24b431e02e740878efef92a4d2f150027560f17b8d1fbd4db8bc",
    "engine/python/test_work.py": "db697f89f7305db90a8238777ac68e2c874712f141191184bbc62d2b52d15eff"
  },
  "id": "shared-work-client-checks",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Python retries a missing or mismatched write receipt with the same request. If the journal then becomes unavailable, the caller keeps that request for recovery. The CLI refuses conflicting values for a list key, including kind and item.",
  "title": "Check shared work replies and conflicting list filters"
}
```
