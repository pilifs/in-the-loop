# Keep value display options separate from a review reason

A display switch on its own could crash review. Removing the checkpoint arguments could also make the parser discard the first word of a reason that looked like an option. Parse only the remaining options before --reason, preserve the reason and return usage on an incomplete command. Tests use synthetic findings and decline the prompt.

- [review.py](../../../../factory/older/sync_commands/review.py)
- [test_review.py](../../../../llm-dlc/tools/test_review.py)

```json
{
  "evidence": {
    "factory/older/sync_commands/review.py": "d86b3fe8ed2a200fba0171c29a7c079dd69c60b655b9f96ffa4b8802f3631c80",
    "llm-dlc/tools/test_review.py": "14109ef0373645b95290c140f6ae59e3cfa669856ddf2c82581fc7286db58dd1"
  },
  "id": "finding-review-options",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A display switch on its own could crash review. Removing the checkpoint arguments could also make the parser discard the first word of a reason that looked like an option. Parse only the remaining options before --reason, preserve the reason and return usage on an incomplete command. Tests use synthetic findings and decline the prompt.",
  "title": "Keep value display options separate from a review reason"
}
```
