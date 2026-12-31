# Free the import name build for the planned folder

The example runner keeps its command, examples/tools/build.py, and its code is now example_build.py. Python finds a root folder build/ in the same process, which every planned move into it needs. No folder has moved.

- [build.py](../../../../examples/tools/build.py)
- [example_build.py](../../../../examples/tools/example_build.py)
- [test_build.py](../../../../examples/tools/test_build.py)
- [test_layout.py](../../../../factory/test_layout.py)
- [restructure.md](../../../../restructure.md)

```json
{
  "evidence": {
    "examples/tools/build.py": "4a34fc813772dc1336f0e48d33c77adbc13e39ea71365def67a67fe61a2fc204",
    "examples/tools/example_build.py": "4bcacbdc5640734c9ae81f3cdce8d3761d87d442c377aebbc94d7e8715f40f6f",
    "examples/tools/test_build.py": "6d514cc1528d371fd0bb8b3c2764433c01b2a12339b8d7f4e71a827db74ae691",
    "factory/test_layout.py": "d18b35b587c78e0acf7eb9274a7b896e22ddc2cce0446d2c6b5f88b94a8c878e",
    "restructure.md": "887042c57bc252da241f9eb13c7d31233fca4a7873cd385aadfa49f851555538"
  },
  "id": "build-import-name",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The example runner keeps its command, examples/tools/build.py, and its code is now example_build.py. Python finds a root folder build/ in the same process, which every planned move into it needs. No folder has moved.",
  "title": "Free the import name build for the planned folder"
}
```
