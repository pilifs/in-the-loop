# Refuse stale journal reads when recovery cannot finish

After a power cut both slots can be intact but behind an acknowledged append. The live checkout and shared journal readers now report an unfinished write if they cannot reconcile the extra events. They can still read a clean journal without rebuilding missing lookup tables.

- [tests.rs](../../../../engine/local/src/ends/tests.rs)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [past.rs](../../../../engine/local/src/past.rs)
- [work.rs](../../../../engine/local/src/work.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)

```json
{
  "evidence": {
    "engine/local/src/ends/tests.rs": "9146d3c5b189ad490c1df48b8d61b9f7770b18cfa0e5dcfe652813bb17653796",
    "engine/local/src/lib.rs": "1e47a61655dd04afb635df924e04c908b63151178a0c4c2c83d9bf11560f400a",
    "engine/local/src/past.rs": "ed3d24876491d04794e48ec737c8a3a057d9316a63400394fd6974872347e653",
    "engine/local/src/work.rs": "159bf834c51fb33fdcd02e7a9a3acb76f0adb1459c2b9c88355d620179e9ba61",
    "engine/local/src/work/tests.rs": "77ebd089a06a34f1676b6363192b149ffac244bca669c4241e46d05ebc926b45"
  },
  "id": "itl-confirmed-read",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "After a power cut both slots can be intact but behind an acknowledged append. The live checkout and shared journal readers now report an unfinished write if they cannot reconcile the extra events. They can still read a clean journal without rebuilding missing lookup tables.",
  "title": "Refuse stale journal reads when recovery cannot finish"
}
```
