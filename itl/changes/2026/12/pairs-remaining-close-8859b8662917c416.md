# Send a reviewed close to the Pairs member still open

The dispatcher checks both original assignments and retires an unread close for a member who has already finished. Separate approval paths share a reservation.

- [dispatch_close.py](../../../../factory/services/dispatch_close.py)
- [test_dispatch_standing.py](../../../../factory/test_dispatch_standing.py)
- [pairs-dispatch-jet-11-results.md](../../../../llm-dlc/loops/pairs-dispatch-jet-11-results.md)

```json
{
  "evidence": {
    "factory/services/dispatch_close.py": "000993752707189ef2223c4ea176e0714b645a9e43240f025cacb4630f5709e6",
    "factory/test_dispatch_standing.py": "2ab168d4281d429963e862041edf487f3db44f48b35630a9f822195953e2fd93",
    "llm-dlc/loops/pairs-dispatch-jet-11-results.md": "5605b02771eef31af1df4dde70674e288db0e6b5bd24c8e1e6851f3ff04dadeb"
  },
  "id": "pairs-remaining-close",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The dispatcher checks both original assignments and retires an unread close for a member who has already finished. Separate approval paths share a reservation.",
  "title": "Send a reviewed close to the Pairs member still open"
}
```
