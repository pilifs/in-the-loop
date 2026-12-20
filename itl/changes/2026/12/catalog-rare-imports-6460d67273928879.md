# Load the catalog's rarely used modules when they are used

itl questions, itl ask and itl init print and accept what they did and start about 12 ms sooner: argparse's help formatter is set up when it first formats, not for every declared argument (which loaded colour support and shutil since Python 3.14), and subprocess and tempfile are imported at their four uses. Declaring one command takes 1.0 to 1.3 ms where it took 8.7 to 9.0, and a plain command loads 91 modules where it loaded 131.

- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/python/itl_catalog.py": "efc64a8368dbb397731fa3142f80dffdb63e0ae31b227eb7b8fe8a615086f95d",
    "engine/python/itl_inference.py": "85da3cf8c9b6358ee919d09a9879a53d5f28327ffeedf591f7050117b31d5974",
    "engine/python/test_catalog.py": "905377ea8a98ef550ea109c66825a7e9fa022ff290d4d40d3e3d43f064671285",
    "llm-dlc/loops/events-review-refactor-results.md": "c393d0c2ddaec101c6729fa08d6a8ad7417f48ed390b80997a5d9e94bdb031b3"
  },
  "id": "catalog-rare-imports",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl questions, itl ask and itl init print and accept what they did and start about 12 ms sooner: argparse's help formatter is set up when it first formats, not for every declared argument (which loaded colour support and shutil since Python 3.14), and subprocess and tempfile are imported at their four uses. Declaring one command takes 1.0 to 1.3 ms where it took 8.7 to 9.0, and a plain command loads 91 modules where it loaded 131.",
  "title": "Load the catalog's rarely used modules when they are used"
}
```
