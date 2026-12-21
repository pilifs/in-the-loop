# Compile the embedded catalog and load only the requested command

Embed optional Python bytecode with interpreter and source checks. Compile the sources on a mismatch. Parse the selected command and defer rarely used imports. Keep the standard help formatter.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [build.rs](../../../../engine/cli/build.rs)
- [catalog.rs](../../../../engine/cli/src/catalog.rs)
- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [itl_workspace.py](../../../../engine/python/itl_workspace.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "4b7521e67d5d9074cd951abd24d01554b0c3a9e0ab3c816b8c4970c9f61211fc",
    "engine/cli/build.rs": "24988168d27b884b4ea3a60def25ee38f3de306841611332814ca8f47119d3ec",
    "engine/cli/src/catalog.rs": "7be90cf83df51a8fd98e48f5c26d3e6c8899fd39ca99c07e9ea7834527431c7f",
    "engine/python/itl_catalog.py": "744a9658c18a5d30b878bf8f6e5cabd9b9e414abbc502d8a3d486c791bbd7a1c",
    "engine/python/itl_inference.py": "85da3cf8c9b6358ee919d09a9879a53d5f28327ffeedf591f7050117b31d5974",
    "engine/python/itl_workspace.py": "04684bb4da84839c1fcb52542a46edb90abb46cf9a87ed318617ecca89f123de",
    "engine/python/test_catalog.py": "47d4191d4d051843867338c2af6453f89b450811f4d542b76a47cd731e4b824d"
  },
  "id": "catalog",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Embed optional Python bytecode with interpreter and source checks. Compile the sources on a mismatch. Parse the selected command and defer rarely used imports. Keep the standard help formatter.",
  "title": "Compile the embedded catalog and load only the requested command"
}
```
