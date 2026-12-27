# Verify a pinned session history in bounded pages

The opt-in offline reader checks the entire copy against independent evidence before resolving historical links. A fresh disk index keeps replay state out of memory. Existing whole-session approval limits still apply.

- [session-pages.md](../../../../factory/session-pages.md)
- [session_pages_fixture.py](../../../../factory/session_pages_fixture.py)
- [test_session_pages.py](../../../../factory/test_session_pages.py)

```json
{
  "evidence": {
    "factory/session-pages.md": "4ce72bfea3e02ec88328dfb30b8fd5cfc5a331c42fa1391b9505de30b103b964",
    "factory/session_pages_fixture.py": "1f407003fd47d4368839c2c3c9d033b8e7b229073cc193381796fbd8497f7a38",
    "factory/test_session_pages.py": "1ba8747da9890baf2b063035a7dd92d52e05338ee61c2d9369f41a773877314e"
  },
  "id": "session-history-pages",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The opt-in offline reader checks the entire copy against independent evidence before resolving historical links. A fresh disk index keeps replay state out of memory. Existing whole-session approval limits still apply.",
  "title": "Verify a pinned session history in bounded pages"
}
```
