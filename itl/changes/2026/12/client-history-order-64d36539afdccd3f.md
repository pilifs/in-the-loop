# Order a history's nodes as the standard sorter does, on two dictionaries

The Python client's History spent a quarter of its build in graphlib's TopologicalSorter and a quarter checking names. _static_order gives the sorter's exact order from two dictionaries and asks the sorter itself when there is a cycle; _names checks in a loop of its own. The existing cross-language contract now holds the order to the standard sorter on 720 graphs in 16 ms. Same inventory, pin and orders on 14 stores; the build takes 31 to 50% less than before either pass.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/python/check_queries.py": "7d72adb04da72e510c39703e1c197edc18c46dbc7b6c5ce5bd2f541ee620cd70",
    "engine/python/itl.py": "11b1464616e235af289868dcbb2371b8c69c29a781680161fd5c28cae9f490e4",
    "llm-dlc/loops/events-review-refactor-results.md": "a28cb28323314c174bcb33a76c8e8870a961e2e7f78c6484bf8091604a3eae32"
  },
  "id": "client-history-order",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Python client's History spent a quarter of its build in graphlib's TopologicalSorter and a quarter checking names. _static_order gives the sorter's exact order from two dictionaries and asks the sorter itself when there is a cycle; _names checks in a loop of its own. The existing cross-language contract now holds the order to the standard sorter on 720 graphs in 16 ms. Same inventory, pin and orders on 14 stores; the build takes 31 to 50% less than before either pass.",
  "title": "Order a history's nodes as the standard sorter does, on two dictionaries"
}
```
