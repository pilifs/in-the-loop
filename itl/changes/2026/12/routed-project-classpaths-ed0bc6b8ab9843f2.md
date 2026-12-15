# Recover project classpaths from routed readiness receipts

The project worker receives the runtime inventory it can use offline. Host admission and publication check the same inventory against the full receipt behind the Git reference.

- [classpath.py](../../../../jobs/classpath.py)
- [project_environment.py](../../../../llm-dlc/tools/project_environment.py)
- [project_evidence.py](../../../../llm-dlc/tools/project_evidence.py)
- [project_worker.py](../../../../llm-dlc/tools/project_worker.py)
- [test_project_classpath.py](../../../../llm-dlc/tools/test_project_classpath.py)

```json
{
  "brief": "spring-05-data",
  "evidence": {
    "jobs/classpath.py": "f58d142b2a751e54f955114919c393af9e5d649a133a6b1d215790c6c1f8474c",
    "llm-dlc/tools/project_environment.py": "70b041f9bb0bc77659e191bded2c27987b7e30da184e7fab246a71873d3769e7",
    "llm-dlc/tools/project_evidence.py": "2550d339e2d303bf0fe770a4b62f48906800622489686cbe36452dbd2aa7b1a3",
    "llm-dlc/tools/project_worker.py": "d03fb1cb6724d517f3c88c0b238eadafb8d595b98b1bd56c7c3da79ccbf648d0",
    "llm-dlc/tools/test_project_classpath.py": "6b9c0dc4577de4c3317f05504935d224fb1f81e607fb13d4590cdc44078f276c"
  },
  "id": "routed-project-classpaths",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The project worker receives the runtime inventory it can use offline. Host admission and publication check the same inventory against the full receipt behind the Git reference.",
  "title": "Recover project classpaths from routed readiness receipts"
}
```
