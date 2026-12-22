# Install itl from source in another project

One page takes a person or an agent from nothing to a project that records its checks, without opening the rest of this repository. It fetches only the engine folder from develop, under 40 MB, builds it and hands over to itl init. itl version names the commit behind a release build. The page's own commands were run on a clean Ubuntu 24.04 with its Git 2.43.0 and no Python.

- [build.rs](../../../../engine/cli/build.rs)
- [install.md](../../../../engine/install.md)

```json
{
  "evidence": {
    "engine/cli/build.rs": "a7d221e9709e2150101d21f1febb97b27e55b2ced4848a3cc7eb2140046608d5",
    "engine/install.md": "82049d4267a129459058c0495a0462c4acb0734f331651dc8d30076eedd37a35"
  },
  "id": "itl-install-page",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One page takes a person or an agent from nothing to a project that records its checks, without opening the rest of this repository. It fetches only the engine folder from develop, under 40 MB, builds it and hands over to itl init. itl version names the commit behind a release build. The page's own commands were run on a clean Ubuntu 24.04 with its Git 2.43.0 and no Python.",
  "title": "Install itl from source in another project"
}
```
