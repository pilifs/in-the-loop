# Start itl questions without compiling its catalog again

The build compiles the six embedded catalog modules once. The launcher takes that code only under the interpreter build that made it and for the same source digest, and compiles at start otherwise. itl questions, ask and init start in about 50 ms where they took about 150.

- [build.rs](../../../../engine/cli/build.rs)
- [catalog.rs](../../../../engine/cli/src/catalog.rs)

```json
{
  "evidence": {
    "engine/cli/build.rs": "4b517c8f1a199a733d68680827698de855830c1a24708b5306386c88cd34bb0c",
    "engine/cli/src/catalog.rs": "f0c9761e02a9976809905fb719ad9402e1e45e037ce0af3b60a7574ce77466bd"
  },
  "id": "catalog-build-compile",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The build compiles the six embedded catalog modules once. The launcher takes that code only under the interpreter build that made it and for the same source digest, and compiles at start otherwise. itl questions, ask and init start in about 50 ms where they took about 150.",
  "title": "Start itl questions without compiling its catalog again"
}
```
