# Check setup paths before adding files

A directory or dangling link could count as a kept guide or settings file. Setup now verifies both destinations against the catalog's regular file and link rules before adding either. It checks guide references in local files within the same 1 MiB limit as the committed copies and reports a missing command if the file on PATH has no execute bits.

- [README.md](../../../../engine/cli/README.md)
- [init.rs](../../../../engine/cli/src/init.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "evidence": {
    "engine/cli/README.md": "d1b04a0b314a4b411e68d9ce5b0c4b6e5023deb03ac42d9ea036430f8bceb8f5",
    "engine/cli/src/init.rs": "f5a7eda0664177c6ba94abb34c3358f83c9e6cd424f4dcab58f1b96cc5164483",
    "engine/cli/tests/adoption.rs": "726be86a77f709cc1efb3b0897c6d58ba5b76293900343758c363f6afc344135"
  },
  "id": "itl-setup-paths",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A directory or dangling link could count as a kept guide or settings file. Setup now verifies both destinations against the catalog's regular file and link rules before adding either. It checks guide references in local files within the same 1 MiB limit as the committed copies and reports a missing command if the file on PATH has no execute bits.",
  "title": "Check setup paths before adding files"
}
```
