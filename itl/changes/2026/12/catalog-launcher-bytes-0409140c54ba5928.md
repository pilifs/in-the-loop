# Send the catalog's sources and code to Python as bytes

itl questions, itl ask and itl init start about 4 ms sooner: the launcher hands the interpreter the six sources and the build's code as bytes behind two short lines, where it sent one JSON document of 1.7 MB with the sources escaped and the code in base64. The run-time checks are the same (the interpreter build that made the code, and the digest of the source that crossed the pipe). 146 runs through the binary print the same bytes; eleven commands take 430 ms where they took 471.

- [build.rs](../../../../engine/cli/build.rs)
- [catalog.rs](../../../../engine/cli/src/catalog.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/cli/build.rs": "24988168d27b884b4ea3a60def25ee38f3de306841611332814ca8f47119d3ec",
    "engine/cli/src/catalog.rs": "a2cb193b1a21918f56edbf4ad2b307dbb3c056603a35a346f4791db1a3aced85",
    "llm-dlc/loops/events-review-refactor-results.md": "60ebc2418019bdfaf8fd62e31b7520e610e586ea181db41721665cf661601587"
  },
  "id": "catalog-launcher-bytes",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl questions, itl ask and itl init start about 4 ms sooner: the launcher hands the interpreter the six sources and the build's code as bytes behind two short lines, where it sent one JSON document of 1.7 MB with the sources escaped and the code in base64. The run-time checks are the same (the interpreter build that made the code, and the digest of the source that crossed the pipe). 146 runs through the binary print the same bytes; eleven commands take 430 ms where they took 471.",
  "title": "Send the catalog's sources and code to Python as bytes"
}
```
