# Give a new repository no journal of a deleted one

itl work init took a journal for its own if the path and the inode of the Git folder matched, but a new folder often gets the inode of a deleted one. The journal now also remembers when the folder was made, and init asks if that differs or is unknown. All versions of itl skip what they do not know in that file. A backup makes missing rows again, like every other command.

- [work.rs](../../../../engine/cli/src/work.rs)
- [repository.rs](../../../../engine/local/src/work/repository.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/cli/src/work.rs": "fee9c6856311cd70220666c8e884fed14e48c5b9cf723d646c8b983ed2afbb37",
    "engine/local/src/work/repository.rs": "ce54c46571fed27d1a475d7464214d02f952613f8c6243bbcf55904c3b17a276",
    "engine/python/check_work.py": "1002707068c4606d73c2c06850779232b9ba2d3a781dbca8aaa5c08942ed3860",
    "engine/work/README.md": "06f22785e1ef3e33ea7294c7726dbfe927fdeb75c965e471ff41cb25e8ff9236"
  },
  "id": "shared-work-deleted-repository",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "itl work init took a journal for its own if the path and the inode of the Git folder matched, but a new folder often gets the inode of a deleted one. The journal now also remembers when the folder was made, and init asks if that differs or is unknown. All versions of itl skip what they do not know in that file. A backup makes missing rows again, like every other command.",
  "title": "Give a new repository no journal of a deleted one"
}
```
