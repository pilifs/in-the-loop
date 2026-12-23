# Find an earlier journal after a repository move

An earlier owner record may lack the Git folder creation time. When the path changes and the ID is lost, a matching device and inode still call for a choice before init creates an empty journal. Only a complete identity can restore the pointer automatically.

- [repository.rs](../../../../engine/local/src/work/repository.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/local/src/work/repository.rs": "5fae2410447a9d98ad777eb2e53102272da06db58bf4350096ee0524dca483eb",
    "engine/python/check_work.py": "72ac1e19acaade077a075ca34a139012c796910e559c9b71e99f76608b9518c0",
    "engine/work/README.md": "548de7a6df23c956322a0e3f7442bfac11c6ccecb932e653aac0a1979a9f4253"
  },
  "id": "shared-work-moved-journal",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An earlier owner record may lack the Git folder creation time. When the path changes and the ID is lost, a matching device and inode still call for a choice before init creates an empty journal. Only a complete identity can restore the pointer automatically.",
  "title": "Find an earlier journal after a repository move"
}
```
