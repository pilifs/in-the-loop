# Say what is wrong in three answers that agents rely on

factory job list refuses a state that no open job can have, instead of answering 0 open. doc_links.py --changed also checks the report of a run, for the links that the change adds. writer upcoming calls its list stale only if one of the listed rows has changed: it compares the content of its sources instead of their time stamps, and asks the ledger about the listed deliveries. An incomplete source is called INCOMPLETE and named, and --json lists every source that moved.

- [upcoming_work.py](../../../../factory/briefs/upcoming_work.py)
- [writer_upcoming.py](../../../../factory/briefs/writer_upcoming.py)
- [jobs.py](../../../../factory/commands/jobs.py)
- [doc_links.py](../../../../factory/older/doc_links.py)
- [test_commands.py](../../../../factory/test_commands.py)
- [specification.md](../../../../llm-dlc/specification.md)
- [test_architecture.py](../../../../llm-dlc/tools/test_architecture.py)
- [test_writer_upcoming.py](../../../../llm-dlc/tools/test_writer_upcoming.py)

```json
{
  "evidence": {
    "factory/briefs/upcoming_work.py": "77b1fa4fd30ff90f96cfced4a94f5b210e5c02b2f3defc4aa46c1fc685e6938b",
    "factory/briefs/writer_upcoming.py": "8d461676ec1a6cf179832797f68ca2231637e742bc5afb94b7d42df4dfd3bdf7",
    "factory/commands/jobs.py": "accdbf40c7ad9350a10e3b60c82048695030c40659c4aee2490d7d6f9251a4a7",
    "factory/older/doc_links.py": "fbd4882dbcfd37095d9eb036117541d8549c0fff09a5e2029768e3aafaa327e7",
    "factory/test_commands.py": "e8fcf60d53e013a10d72725ed936d507344df75b1e929543c2b9dce7e806a2f1",
    "llm-dlc/specification.md": "d7501d10efec38bfe671f8c824a38dc5c07fa4b929da0e514838871782d201db",
    "llm-dlc/tools/test_architecture.py": "8c8fc0728cd2bd7d1e41390fe994f499c5b321de9c6bb5576be726e6d901153d",
    "llm-dlc/tools/test_writer_upcoming.py": "67b8f433731cae06ce1c6471b9bccbf0aabce03fd7f3d29b7a3f555c581ee546"
  },
  "id": "three-small-answers",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "factory job list refuses a state that no open job can have, instead of answering 0 open. doc_links.py --changed also checks the report of a run, for the links that the change adds. writer upcoming calls its list stale only if one of the listed rows has changed: it compares the content of its sources instead of their time stamps, and asks the ledger about the listed deliveries. An incomplete source is called INCOMPLETE and named, and --json lists every source that moved.",
  "title": "Say what is wrong in three answers that agents rely on"
}
```
