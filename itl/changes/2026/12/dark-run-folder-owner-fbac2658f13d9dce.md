# Keep the dark run tied to its checkout after a lost status file

An unreadable status made the folder look unused. A second checkout could then replace the journal. Record ownership under the folder lock before the first pass, and check it independently of the last status. Tests keep the journal in place with a missing or truncated report while still allowing the owner to rebuild after a format change.

- [README.md](../../../../factory/README.md)
- [dark_run.py](../../../../factory/services/dark_run.py)
- [test_dark_run.py](../../../../factory/test_dark_run.py)

```json
{
  "evidence": {
    "factory/README.md": "df90fc36a993974566faf5c60bdafcbf98d057b4812809262699e2ed600c93d4",
    "factory/services/dark_run.py": "8e7c6ea2132f599e5704bde548ddf0a0d0646dfa5f46125860b73afe8c480943",
    "factory/test_dark_run.py": "2cc6b606bc4104c334398995fe8783f15dd8521aed5562cc0d8ee93f4a085bde"
  },
  "id": "dark-run-folder-owner",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An unreadable status made the folder look unused. A second checkout could then replace the journal. Record ownership under the folder lock before the first pass, and check it independently of the last status. Tests keep the journal in place with a missing or truncated report while still allowing the owner to rebuild after a format change.",
  "title": "Keep the dark run tied to its checkout after a lost status file"
}
```
