# A damaged list of notices no longer hides new briefs

The watcher's local list of announced drafts is checked row by row and rebuilt when it is damaged. Each affected draft is named once more. A file that can't be read or written is reported beside the drafts.

- [brief_inbox.py](../../../../factory/briefs/brief_inbox.py)
- [test_brief_intake.py](../../../../llm-dlc/tools/test_brief_intake.py)

```json
{
  "evidence": {
    "factory/briefs/brief_inbox.py": "cf86c4539f46448788d74c452248929b303168bfe0a0372d2813db1cb8673763",
    "llm-dlc/tools/test_brief_intake.py": "93061e3c86100ab199764459f51a035c1fe16e151bcb4c40a1a54a39538c2331"
  },
  "id": "inbox-notice-recovery",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The watcher's local list of announced drafts is checked row by row and rebuilt when it is damaged. Each affected draft is named once more. A file that can't be read or written is reported beside the drafts.",
  "title": "A damaged list of notices no longer hides new briefs"
}
```
