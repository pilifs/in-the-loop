# Show the outstanding reviewer at handoff and on the Pairs desk

A worker and an observer can distinguish an incomplete watch, a declared stop, an earlier range and a later report. Only current matching reports cover the range. The observation makes no decision about availability, approval or landing.

- [pairs.py](../../../../factory/commands/pairs.py)
- [pair_updates.py](../../../../factory/rules/pair_updates.py)
- [pairs.py](../../../../factory/rules/pairs.py)
- [review_continuity.py](../../../../factory/rules/review_continuity.py)
- [test_review_continuity.py](../../../../factory/test_review_continuity.py)
- [review-continuity-results.md](../../../../llm-dlc/loops/review-continuity-results.md)
- [made-up-review-return.json](../../../../replays/pairs/made-up-review-return.json)

```json
{
  "evidence": {
    "factory/commands/pairs.py": "8e1b045e66b01bf17a863ed4d5a694da36bc7f0908b01d0e69978416c47d9b77",
    "factory/rules/pair_updates.py": "61bd167022205d820416192eac506202f73f558b7df5224cba53f45d5970b245",
    "factory/rules/pairs.py": "09774b30e7e7317b5985dcb705303e82f49ac699ad7038e695844ffc5c08dd42",
    "factory/rules/review_continuity.py": "93d8d724eea18f27382faf20e571dac6353b6515cf78ac83f916a4ebfc2c2326",
    "factory/test_review_continuity.py": "7a0b847f4ca39e6ae14967bd95bd86477d2437bd35e2a751b0adf53657d3e35c",
    "llm-dlc/loops/review-continuity-results.md": "ec05c2ea66a30e0ece6b5a39e2e43f9f77637f953e99c05621562ba912038fb6",
    "replays/pairs/made-up-review-return.json": "d2e893707379cac9c8a2596b8bc02e7fd39341acb426d710d036d3e38134d7ff"
  },
  "id": "review-continuity",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A worker and an observer can distinguish an incomplete watch, a declared stop, an earlier range and a later report. Only current matching reports cover the range. The observation makes no decision about availability, approval or landing.",
  "title": "Show the outstanding reviewer at handoff and on the Pairs desk"
}
```
