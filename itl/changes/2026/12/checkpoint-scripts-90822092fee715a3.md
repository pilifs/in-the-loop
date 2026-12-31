# Declare individual and parallel develop checks in the toolchain manifest

Factory lists and runs named actions. Preflight checks a single revision without publication. Checkpoint requires an explicit publishing invocation, five fresh passing results and the existing watcher controls.

- [checkpoint_scripts.py](../../../../factory/services/checkpoint_scripts.py)
- [claim_review.py](../../../../factory/services/claim_review.py)
- [test_scripts.py](../../../../factory/test_scripts.py)
- [script_targets.py](../../../../lib/tools/script_targets.py)
- [made-up-gates.json](../../../../replays/checkpoint-scripts/made-up-gates.json)
- [toolchains.toml](../../../../toolchains.toml)

```json
{
  "evidence": {
    "factory/services/checkpoint_scripts.py": "59e39ed52d5170d9a925f4d048aaa8ee56219342bc365edfcd46463d1bc40df5",
    "factory/services/claim_review.py": "15c2e0358ab66dd5accca4bb1105b0c69de2648b15c44b091e168e96c9fb0b23",
    "factory/test_scripts.py": "4a854ee000284c42a38afb5096247db5221cff41626e7f04bd0a74137e0817d6",
    "lib/tools/script_targets.py": "858dbd665a884fe48d2eb0c4cfbd19b93b9305d5216ae240e03857c2f2ec56bc",
    "replays/checkpoint-scripts/made-up-gates.json": "4ed4e2b1953bc40fe15efb73f90662eca3c33539c76fdb0de9bebdd9daee5f91",
    "toolchains.toml": "a2eae2ddeb73ceaecd4754fa2168b13ebe8d991a45f80e472279752ac5009e64"
  },
  "id": "checkpoint-scripts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory lists and runs named actions. Preflight checks a single revision without publication. Checkpoint requires an explicit publishing invocation, five fresh passing results and the existing watcher controls.",
  "title": "Declare individual and parallel develop checks in the toolchain manifest"
}
```
