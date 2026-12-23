# Keep project setup suggestions on ordinary checkout files

When README.md was a dangling link or pointed outside the checkout, itl init suggested creating a file at the occupied path. Ask where to add the pointer instead. Skip shared files, repository metadata, setup files and names that could split the checklist into extra lines. Check each candidate path in the commit just once.

- [README.md](../../../../engine/cli/README.md)
- [init.rs](../../../../engine/cli/src/init.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "evidence": {
    "engine/cli/README.md": "4ee70d006e32728840a8fa27b8fb976bd42997e27d759c2f0602d31771405e98",
    "engine/cli/src/init.rs": "bb5271d7c420e043c6092fe757d06d7133628af26670d2bdf818cff199327760",
    "engine/cli/tests/adoption.rs": "03bd12d51003e8a052327ef72cb97be445446716cd8fb500f2bb889577968c2d"
  },
  "id": "itl-setup-instruction-destinations",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "When README.md was a dangling link or pointed outside the checkout, itl init suggested creating a file at the occupied path. Ask where to add the pointer instead. Skip shared files, repository metadata, setup files and names that could split the checklist into extra lines. Check each candidate path in the commit just once.",
  "title": "Keep project setup suggestions on ordinary checkout files"
}
```
