# Let itl setup follow how projects already work

The review of project setup is applied, with three adjustments. A passing check from just before a commit is offered for that commit again, because many projects test first and commit then. Older checks are not. Instruction files that link to another file in the project are followed, so a CLAUDE.md that points to docs/agents.md no longer leaves setup unfinished for good. The install page returns to the project after the build and updates with git pull instead of a second download.

- [init.rs](../../../../engine/cli/src/init.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [install.md](../../../../engine/install.md)

```json
{
  "evidence": {
    "engine/cli/src/init.rs": "7df1f0f9e3540537250ce4d14d04256ea1d41e9a41122b6b7092b611dc8856f5",
    "engine/cli/tests/adoption.rs": "005b15aecdf1f3c083d8e05cbeb56e1dec5861574f15a9ac1ac567788c480ff4",
    "engine/install.md": "b88f63f803fe12f467d7108b49eefc7f4f2a445eb5c56e299b507bc7b4e6d893"
  },
  "id": "itl-setup-review",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The review of project setup is applied, with three adjustments. A passing check from just before a commit is offered for that commit again, because many projects test first and commit then. Older checks are not. Instruction files that link to another file in the project are followed, so a CLAUDE.md that points to docs/agents.md no longer leaves setup unfinished for good. The install page returns to the project after the build and updates with git pull instead of a second download.",
  "title": "Let itl setup follow how projects already work"
}
```
