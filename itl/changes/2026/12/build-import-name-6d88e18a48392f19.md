# Free the import name build for the planned folder

The example runner keeps its command, examples/tools/build.py, and its code is now example_build.py. A script beside it that imports build gets the package at the root, with its __init__.py, and older code still finds the names it knew. No folder has moved.

- [build.py](../../../../examples/tools/build.py)
- [example_build.py](../../../../examples/tools/example_build.py)
- [test_build.py](../../../../examples/tools/test_build.py)
- [test_layout.py](../../../../factory/test_layout.py)
- [restructure.md](../../../../restructure.md)
- [Previous change](../../2026/12/build-import-name-0da3c3bffcd1186e.md)

```json
{
  "evidence": {
    "examples/tools/build.py": "d0becd571d35747b47fc36f0723a492c0e938b4c24687a7d306e9cba551357c0",
    "examples/tools/example_build.py": "4bcacbdc5640734c9ae81f3cdce8d3761d87d442c377aebbc94d7e8715f40f6f",
    "examples/tools/test_build.py": "0662f18cf7082ad806b85bc90097514d9c0e92979b03a25db8fd6206e1975b26",
    "factory/test_layout.py": "6bb3bbe18674d294f8bb0046378c843305f0d2dc009ee52b1ed0f2d57d4e3560",
    "restructure.md": "f3b8657ef53e4f453871260714a53da348558cf809c0b4f2f3b0ecdbd06e04d4"
  },
  "id": "build-import-name",
  "kind": "capability",
  "previous": "itl/changes/2026/12/build-import-name-0da3c3bffcd1186e.md",
  "schema": "itl-change/v1",
  "scope": "The example runner keeps its command, examples/tools/build.py, and its code is now example_build.py. A script beside it that imports build gets the package at the root, with its __init__.py, and older code still finds the names it knew. No folder has moved.",
  "title": "Free the import name build for the planned folder"
}
```
