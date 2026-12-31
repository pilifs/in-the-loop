# Explain which plugins a repository exposes without loading them

The itl plugins commands read one root catalog, its component manifests and interface contracts. They show the selected provider and the origin of every setting. Codex and Pi planning and the Java and Pelican run reviews are listed. Every existing launcher keeps its own path.

- [catalog.rs](../../../../engine/cli/src/catalog.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_plugins.py](../../../../engine/python/itl_plugins.py)
- [test_plugins.py](../../../../engine/python/test_plugins.py)
- [harness_plugins.py](../../../../factory/clients/harness_plugins.py)
- [restructure.md](../../../../restructure.md)

```json
{
  "evidence": {
    "engine/cli/src/catalog.rs": "3c5883f4e4e679dc85399e5488b85e972d4b4177d43b9b0b8f29d01a4d145ce4",
    "engine/cli/tests/adoption.rs": "2fa195b14a5685b3ca473e9d9416edb78008804d7b137b2cf95a5791880af2fe",
    "engine/python/itl_plugins.py": "d7a74dba0ad2e713207ec4fb9daab54502fc11bb625171cfa6e19d08d8620edf",
    "engine/python/test_plugins.py": "eee64762b78bbd83a2cbfba14549cdfb811a94e3fd19cc046c37ebad72339b94",
    "factory/clients/harness_plugins.py": "0ca54802118796988549f47fc9057cd61d6fd2dc7d803b4916feff6ba7444f0f",
    "restructure.md": "6d5d97753cad4f6cf323773dda40771383c861c27a222607f0ba4fb7f7296558"
  },
  "id": "plugin-catalog",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The itl plugins commands read one root catalog, its component manifests and interface contracts. They show the selected provider and the origin of every setting. Codex and Pi planning and the Java and Pelican run reviews are listed. Every existing launcher keeps its own path.",
  "title": "Explain which plugins a repository exposes without loading them"
}
```
