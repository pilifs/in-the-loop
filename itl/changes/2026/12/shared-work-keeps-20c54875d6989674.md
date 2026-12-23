# Never lose or deny what the shared journal confirmed

One flipped bit in the length of an entry made it and everything after it look like an unfinished write, and the next question dropped all of that without a word. The journal is refused now, for every single flipped bit. A repeated request that claimed or renewed work is no longer answered as refused once that work is gone. The advice for a missing journal led to an empty one for every checkout, and init could overlook a journal that belongs to the repository. It finds that journal now and asks when it is not sure. An independent review found all of these.

- [work.rs](../../../../engine/local/src/work.rs)
- [repository.rs](../../../../engine/local/src/work/repository.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)
- [README.md](../../../../engine/work/README.md)
- [rules.rs](../../../../engine/work/src/rules.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "d1ccc5ee3d3c62587af711584585625b0a82eaf797ef22ec48184cfb467e58d0",
    "engine/local/src/work/repository.rs": "9a89720ad075be99bee9f5fc000b51c8e0e14dd91497bf1853484420fccb9b6a",
    "engine/local/src/work/tests.rs": "24113fb46f472550833e2adb3e6d85727d840e0d9bb361a579408214f6fb4752",
    "engine/python/check_work.py": "bfe982cd02219be6260bb7d8683e1567bab7e36862efcc6275b4c50ecb77db2f",
    "engine/src/journal/segments.rs": "548e037485df8e57feb21ba67acf6c0c94891005e530048968843e38d68b5a05",
    "engine/tests/event_engine.rs": "0031104a271b17672924b52b67c7385c2e7b57f1cae776faba765db4096bc9aa",
    "engine/work/README.md": "d87d04a6da68f7771d0f9797a14302606c41f7c4fa482b48e199e0628b718b8f",
    "engine/work/src/rules.rs": "bc0b3d2aa638460adddbc11c5a1cdd826faeb75fcb54974ad6476c3d9b8ce1cc",
    "engine/work/tests/rules.rs": "31f03d8e92e4eb752fcfc6539efcbea21e1821073bf453140a9d6273a33d64e4"
  },
  "id": "shared-work-keeps",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "One flipped bit in the length of an entry made it and everything after it look like an unfinished write, and the next question dropped all of that without a word. The journal is refused now, for every single flipped bit. A repeated request that claimed or renewed work is no longer answered as refused once that work is gone. The advice for a missing journal led to an empty one for every checkout, and init could overlook a journal that belongs to the repository. It finds that journal now and asks when it is not sure. An independent review found all of these.",
  "title": "Never lose or deny what the shared journal confirmed"
}
```
