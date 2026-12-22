# Catch broken setups that the release test let through

The release test ran itl init before it looked at the project, and init adds a missing file again. So a setup with a deleted file passed, and so did wrong committed settings under a corrected checkout and a CLAUDE.md that had lost its rules. The test now looks first and compares whole lines. For a local commit the machines get a copy with only what the install page downloads, instead of the object store of the whole repository. A machine that hangs is a failed case in the report and no longer ends the run without one.

- [release_test.py](../../../../engine/release-test/release_test.py)
- [test_release_test.py](../../../../engine/release-test/test_release_test.py)

```json
{
  "evidence": {
    "engine/release-test/release_test.py": "ac20cde85ee7ad7bc8c3e9e0a8b70179953371a648cfd97ed2d835ffa490b1a5",
    "engine/release-test/test_release_test.py": "a08a3bd375e66bd30f5288566585794ae4e135cfcf7303a4511011d31273d333"
  },
  "id": "itl-release-test-review",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The release test ran itl init before it looked at the project, and init adds a missing file again. So a setup with a deleted file passed, and so did wrong committed settings under a corrected checkout and a CLAUDE.md that had lost its rules. The test now looks first and compares whole lines. For a local commit the machines get a copy with only what the install page downloads, instead of the object store of the whole repository. A machine that hangs is a failed case in the report and no longer ends the run without one.",
  "title": "Catch broken setups that the release test let through"
}
```
