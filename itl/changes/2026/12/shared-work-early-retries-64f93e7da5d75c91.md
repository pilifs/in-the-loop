# Recognize earlier shared work requests and declared paths

Exact retries still find the original replies when the earlier writer counted checks in the request. Declarations with the same choices in a different order stay equivalent. Lists and checks accept declared paths that are valid but not short ASCII names.

- [kinds.rs](../../../../engine/cli/src/work/kinds.rs)
- [facts.rs](../../../../engine/work/src/facts.rs)
- [request.rs](../../../../engine/work/src/request.rs)
- [rules.rs](../../../../engine/work/src/rules.rs)
- [view.rs](../../../../engine/work/src/view.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/cli/src/work/kinds.rs": "3e2c52ff998015f80a68d03a4742b872294bc98729602eebba9835679b20bb14",
    "engine/work/src/facts.rs": "eec8b74def6f1d0510291ae79eb33facaa8e8c91ae377105a8e631f625f506c6",
    "engine/work/src/request.rs": "29bcd3daab1bc518ab6f3a2f891e9c6af82e2fc81d27f654d659b9c551009ed6",
    "engine/work/src/rules.rs": "2b870ec58249184d5936a976cec9dd8260073e5484435483afc10a47941a9d0e",
    "engine/work/src/view.rs": "0ace350460cb9cbeaf88aa0ef8e6e03f07acc4ff0adcc01d246705c070408c22",
    "engine/work/tests/rules.rs": "103d3c9220bb0f5030f8a3e3d1d915f532e31df1572f33110305a75ecaac9327"
  },
  "id": "shared-work-early-retries",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Exact retries still find the original replies when the earlier writer counted checks in the request. Declarations with the same choices in a different order stay equivalent. Lists and checks accept declared paths that are valid but not short ASCII names.",
  "title": "Recognize earlier shared work requests and declared paths"
}
```
