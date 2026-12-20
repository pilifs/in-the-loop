# Keep the standard view's records in a list and their positions in the table

The standard view kept every first delivery in one hash table of 176-byte buckets, 102 MB of a reading command's 236 MB at 32,000 steps and 42 MB more while it doubled. It now keeps the records in arrival order and a position in the table. Same decisions and views on 186,000 random records, same bytes on the three batteries. Peak memory of itl inference 61 to 48 MB at 8,000 steps and 235 to 180 MB at 32,000; the view's replay 15 to 26% faster in a new process; a whole command 1 to 5%.

- [view.rs](../../../../engine/standard/src/view.rs)
- [observations.rs](../../../../engine/standard/tests/observations.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/standard/src/view.rs": "c17104f871af9ff9f74560605bfc74acd0083302fe8cbdb5309b3e62b072be87",
    "engine/standard/tests/observations.rs": "3007c0d7e06df4654c3ec0bdd5d94cf55b539f5af071da753f686c591e25946b",
    "llm-dlc/loops/events-review-refactor-results.md": "7f6f4cacda216876c98ea4cb55b004bb9a03d73609356454804f7941cab2b7b9"
  },
  "id": "view-records-by-position",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The standard view kept every first delivery in one hash table of 176-byte buckets, 102 MB of a reading command's 236 MB at 32,000 steps and 42 MB more while it doubled. It now keeps the records in arrival order and a position in the table. Same decisions and views on 186,000 random records, same bytes on the three batteries. Peak memory of itl inference 61 to 48 MB at 8,000 steps and 235 to 180 MB at 32,000; the view's replay 15 to 26% faster in a new process; a whole command 1 to 5%.",
  "title": "Keep the standard view's records in a list and their positions in the table"
}
```
