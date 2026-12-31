# Check nested Python ownership and Rust crate boundaries in both layouts

The quick border suite checks nested production modules and both Cargo workspaces. It compares area ownership with the pinned reader and checks declared features and dependency edges offline.

- [area_map.py](../../../../factory/base/area_map.py)
- [borders.py](../../../../factory/borders.py)
- [rust_borders.py](../../../../factory/rust_borders.py)
- [test_borders.py](../../../../factory/test_borders.py)
- [made-up-layouts.json](../../../../replays/build-boundaries/made-up-layouts.json)
- [made-up-rust.json](../../../../replays/build-boundaries/made-up-rust.json)

```json
{
  "evidence": {
    "factory/base/area_map.py": "def3107e082d00081ff75014c1e91724eef240ddb3c268b978d49d51b09b02f0",
    "factory/borders.py": "392aae6375a540ce19a522230bfaf10e6d6c570f7c41aadbcb34a1b7729dff4e",
    "factory/rust_borders.py": "701b8cdc824020aeebdf5b9e76008ec6d889a7c5eba46be0cd8dc51a230b2814",
    "factory/test_borders.py": "ae2f961ad9ab8dad6c1b862714d73defd8b6e5e068b7abb1fd663d4cc8125bec",
    "replays/build-boundaries/made-up-layouts.json": "9b8a4199865c11a53640dc876b1e340d71f659608be37cc7bebd5dd6b9afb1ab",
    "replays/build-boundaries/made-up-rust.json": "e2ffff066e284cdaae65f9aac01e129af700b77c8451314d2466cad2c1168a52"
  },
  "id": "nested-build-boundaries",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The quick border suite checks nested production modules and both Cargo workspaces. It compares area ownership with the pinned reader and checks declared features and dependency edges offline.",
  "title": "Check nested Python ownership and Rust crate boundaries in both layouts"
}
```
