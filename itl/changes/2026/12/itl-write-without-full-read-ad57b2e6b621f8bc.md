# A write to a checkout's itl history no longer reads all of it

itl events append, the agents' queue, plain itl run, itl events changes and itl events lookup find what they need through checked rows beside the journal. An interrupted append is finished by the next command. The journal's files and digests stay the same.

- [README.md](../../../../engine/local/README.md)
- [lookup.rs](../../../../engine/local/src/lookup.rs)
- [tests.rs](../../../../engine/local/src/lookup/tests.rs)
- [power_cut.py](../../../../engine/tools/power_cut.py)

```json
{
  "evidence": {
    "engine/local/README.md": "c0da1d54868ba49646ff0f5328165f22fd115d6e331378234dbacc3538bd9b0d",
    "engine/local/src/lookup.rs": "89847ff90cd5a9fc8642b091d267287243312d226ab03f56571a9a94fd0cd352",
    "engine/local/src/lookup/tests.rs": "d403db34f7ba869c04697aa09134f44a802e791eabc00d1f1a7d16750013b67f",
    "engine/tools/power_cut.py": "c591c18dce6579147ebbcd330d4155a21188cc30255b0e7d0c4507e85762fa46"
  },
  "id": "itl-write-without-full-read",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl events append, the agents' queue, plain itl run, itl events changes and itl events lookup find what they need through checked rows beside the journal. An interrupted append is finished by the next command. The journal's files and digests stay the same.",
  "title": "A write to a checkout's itl history no longer reads all of it"
}
```
