# Show a missing guard comparison beside the test verdict

A successful quick check can lack guard results. The first line now distinguishes that gap from matched guards and from an empty comparison with nothing linked. Failed tests stay visible ahead of recovered retries. The advisory never changes the exit code.

- [changes.py](../../../../factory/commands/changes.py)
- [tests.py](../../../../factory/commands/tests.py)
- [README.md](../../../../lib/README.md)
- [test_escapes.py](../../../../lib/tools/test_escapes.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "880fea79549125cf73d081039be819b43dabf6c677665eabda4a50a5d36fca3d",
    "factory/commands/tests.py": "fde0691856b43754bf7cbe94fc9e56e27ad9bfd42d9374cd0332ad174b9415e3",
    "lib/README.md": "6140a96d5abaa47c186ad881fb15b469d3339a6cdf266cb32992bf88f830ea8b",
    "lib/tools/test_escapes.py": "a4f318dc8fe83da74102b63e76a44a5e5717ae560c3345ceefa1781861469333"
  },
  "id": "missing-guard-comparison",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A successful quick check can lack guard results. The first line now distinguishes that gap from matched guards and from an empty comparison with nothing linked. Failed tests stay visible ahead of recovered retries. The advisory never changes the exit code.",
  "title": "Show a missing guard comparison beside the test verdict"
}
```
