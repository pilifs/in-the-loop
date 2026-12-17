# Carry stable files across a conversation split

Find complete file observations upstream of a removed conversation input. Require chosen handoffs in the proposal and compare the actual inputs on a later branch. The Maven review recovered both checks when editing the interpretation and only one when editing the measurement itself.

- [fresh.rs](../../../../engine/cli/src/impact/fresh.rs)
- [protect.rs](../../../../engine/cli/src/impact/protect.rs)
- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [fresh.rs](../../../../engine/standard/src/workflow/fresh.rs)
- [getintheloop-causal-graph-north-star-results.md](../../../../llm-dlc/loops/getintheloop-causal-graph-north-star-results.md)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/src/impact/fresh.rs": "833fec413f628550dcab63813edd83592417bb33947845e6e560d31c055a9967",
    "engine/cli/src/impact/protect.rs": "f70895a61e1ae12cb4b9c9869f9a3f5b98592e7cdf57c628e09aa89bb81c2434",
    "engine/python/check_queries.py": "6cdb309f030b2f676572c779f7da23c3fa4c443592cf816aeb25d99d5275f503",
    "engine/python/itl.py": "e1de39d3cd07ea62081a02e9e4c0ff66ba317a4d082d8f37dd3f2eb09c1b002f",
    "engine/standard/src/workflow/fresh.rs": "5f903ad228dee723ec9f79b59ba668b225a6d3542371a7e46f16accef5a4bcd4",
    "llm-dlc/loops/getintheloop-causal-graph-north-star-results.md": "fcfff34a934f9e962e4bfde11cadf12ed85e5a925de8ce95d35d533d6f38bef8"
  },
  "id": "file-handoffs-on-fresh-starts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Find complete file observations upstream of a removed conversation input. Require chosen handoffs in the proposal and compare the actual inputs on a later branch. The Maven review recovered both checks when editing the interpretation and only one when editing the measurement itself.",
  "title": "Carry stable files across a conversation split"
}
```
