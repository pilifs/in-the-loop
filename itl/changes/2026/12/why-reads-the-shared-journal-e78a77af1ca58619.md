# Say who asked to land a commit

If a repository has a journal that all its checkouts share, itl why COMMIT also says who asked to land the commit, in which session, and what came of it. The commit that was prepared and the one that landed tell the same story. itl show SESSION lists what the agent asked for or decided there. Sessions and commands come with what opens them, whichever checkout recorded them. Without such a journal every answer stays as it was. If it cannot be read, the rest of the answer stays and one line says why.

- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [shared.rs](../../../../engine/cli/src/shared.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [view.rs](../../../../engine/work/src/view.rs)

```json
{
  "evidence": {
    "engine/cli/src/sessions.rs": "2169edde934232d26296b9a2ea64f04b2545c782aa5d7f6e04a16f8a6652c832",
    "engine/cli/src/shared.rs": "b11ef2e5776f919e8f58e8bbe260c589c25f67aa3016973df564bfcea10c2aec",
    "engine/cli/tests/agents.rs": "e628c60aedcb731f08af554b152073136781275166e792b4ce90405e3f76314d",
    "engine/local/src/lib.rs": "bb7ad336923a8543b4e167d1113ea5db4bd385244144dca6ea017e8dd3127c61",
    "engine/work/src/view.rs": "1907d1819182bcfa515b9951c31a5ebd860bbb142339655797d5fc85fe76161a"
  },
  "id": "why-reads-the-shared-journal",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "If a repository has a journal that all its checkouts share, itl why COMMIT also says who asked to land the commit, in which session, and what came of it. The commit that was prepared and the one that landed tell the same story. itl show SESSION lists what the agent asked for or decided there. Sessions and commands come with what opens them, whichever checkout recorded them. Without such a journal every answer stays as it was. If it cannot be read, the rest of the answer stays and one line says why.",
  "title": "Say who asked to land a commit"
}
```
