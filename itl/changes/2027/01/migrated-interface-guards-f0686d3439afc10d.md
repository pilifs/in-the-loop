# Recognize moved interfaces and guard legacy entry points

Carry the marking-cleanup changes from 9ba8d0ed03c6 to the current module and rule locations. Explain the engine and project forwarders, close the old engine tree to additions and check new direct uses. A synthetic replay distinguishes a launcher called without a verb from a computed operation.

- [engine-legacy-tree.json](../../../../build/checks/deprecations/engine-legacy-tree.json)
- [engine-python-old-imports.json](../../../../build/checks/deprecations/engine-python-old-imports.json)
- [llm-dlc-tools-moved-forwarders.json](../../../../build/checks/deprecations/llm-dlc-tools-moved-forwarders.json)
- [loops-shared-review-old-paths.json](../../../../build/checks/deprecations/loops-shared-review-old-paths.json)
- [area_map.py](../../../../build/libs/area_map.py)
- [dependencies.py](../../../../build/libs/dependencies.py)
- [deprecation.py](../../../../build/libs/deprecation.py)
- [references.py](../../../../build/libs/references.py)
- [borders.py](../../../../factory/borders.py)
- [deprecation.md](../../../../factory/deprecation.md)
- [interfaces.py](../../../../factory/services/interfaces.py)
- [test_deprecation.py](../../../../factory/test_deprecation.py)
- [test_interfaces.py](../../../../factory/test_interfaces.py)
- [made-up-engine-tool.json](../../../../replays/deprecations/made-up-engine-tool.json)

```json
{
  "evidence": {
    "build/checks/deprecations/engine-legacy-tree.json": "05bb9df7d49f958b317f73a3dbb92c10cf657b378562db872b1284031d6f30fb",
    "build/checks/deprecations/engine-python-old-imports.json": "4bbbfa09b3254a1e458f38c9ec32ada7e574660c2558faddc7d8e18889aacfc3",
    "build/checks/deprecations/llm-dlc-tools-moved-forwarders.json": "f5bd23d1c1a64276e729182a4739f661eae1cda650f492fe94874de6a709b3a6",
    "build/checks/deprecations/loops-shared-review-old-paths.json": "d4aa7072ff4c96e7416fbdb287387fdf60242600e1e4c54abfb12248b26d0edd",
    "build/libs/area_map.py": "1ed5ec389d3ad8ecf672e351bf5e0fee03bd8f726767695aa40491a9826e2571",
    "build/libs/dependencies.py": "2b91b5440e8a7973daa9c319f31d90ddab681b78508ea13d359cd2bfdc18f360",
    "build/libs/deprecation.py": "c0cb373a9e5c1359129facb7ac189fb364d0cc61a0c462c9b957c20d45669ee2",
    "build/libs/references.py": "8423153e8b5b422ea8f8545886ac7c2c2dcb793be0702bc33d9abaac2c862ec6",
    "factory/borders.py": "23b0fb773abc9b23898574c4addd50c43116d4f83d47e157b539e9367bec7a46",
    "factory/deprecation.md": "b3d30f69b9eb12df68c7ae3872a3f5bf757702b5ea6628235f8af9400efac418",
    "factory/services/interfaces.py": "6489eb8d0fb20a73c60032d519c5db413e2c367bc35d9fab89721263c5df46a8",
    "factory/test_deprecation.py": "618e3dd3bb55e4c7d316cdc482a8056f460a7131c524c22c2a8f7776f9281213",
    "factory/test_interfaces.py": "b8fd7dbdef5bfceffbd1bfef03d649fef9d9d700453190ba7a1bc1b67a46f14d",
    "replays/deprecations/made-up-engine-tool.json": "e74316ab74c8fe57d8d8cb3a00ced7704da63b9e260ec7c98f1806399b6b04c1"
  },
  "id": "migrated-interface-guards",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Carry the marking-cleanup changes from 9ba8d0ed03c6 to the current module and rule locations. Explain the engine and project forwarders, close the old engine tree to additions and check new direct uses. A synthetic replay distinguishes a launcher called without a verb from a computed operation.",
  "title": "Recognize moved interfaces and guard legacy entry points"
}
```
