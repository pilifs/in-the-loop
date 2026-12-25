# Provide Java to isolated jobs without a Rust requirement

Routed jobs can request a Java runtime or compiler directly. Preparation selects one read-only installation for the requested commands. Verification jobs requesting TLC also get its Java runtime. Jobs with readiness keep their declared inputs.

- [README.md](../../../../jobs/README.md)
- [pipeline.py](../../../../jobs/pipeline.py)
- [rust_tools.py](../../../../jobs/rust_tools.py)
- [step_tools.py](../../../../jobs/step_tools.py)
- [test_step_tools.py](../../../../jobs/test_step_tools.py)

```json
{
  "evidence": {
    "jobs/README.md": "03449cd7f71b4f07232ce5a72e943435eebb5078cb140e4fecb806a421e5ff12",
    "jobs/pipeline.py": "949a7d47e7e730dd952e3203be6cb91c33f1e8ac5c7cab398d7414b03e1d839a",
    "jobs/rust_tools.py": "ea6374579c9f58cfcf80b056e78c4edddc9b50e75b761ec526511769ff635cf9",
    "jobs/step_tools.py": "7c539be2003d8f586d048ff0b6db4b90bf58a14516fcfbb15b66526a1f7d5b00",
    "jobs/test_step_tools.py": "6c120198c99e90c8b40928de9ef3c3ff0a77cd78a66dfc38330d32ca53eb1acf"
  },
  "id": "queued-java-tools",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Routed jobs can request a Java runtime or compiler directly. Preparation selects one read-only installation for the requested commands. Verification jobs requesting TLC also get its Java runtime. Jobs with readiness keep their declared inputs.",
  "title": "Provide Java to isolated jobs without a Rust requirement"
}
```
