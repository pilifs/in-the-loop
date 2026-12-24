# Compress the older part of an itl history, and check all of it

In the second format itl history pack compresses whole blocks of events and payloads into packs that never change, itl history pack --free removes what they replace, and itl history check reads everything. All commands about the format of a history also take --all. Snapshots keep the format, and the daily backup copies packs.

- [pack.rs](../../../../engine/local/src/pack.rs)
- [tests.rs](../../../../engine/local/src/pack/tests.rs)
- [upkeep.rs](../../../../engine/local/src/upkeep.rs)
- [power_cut.py](../../../../engine/tools/power_cut.py)
- [backup.py](../../../../factory/services/backup.py)

```json
{
  "evidence": {
    "engine/local/src/pack.rs": "353d485fe8731f1ad4fa7b6f8a453131f2fc9d322b9af277d8362887a43594db",
    "engine/local/src/pack/tests.rs": "79c326622c052516ec019ca9529aae7a79ada016dee4048d765baad654e60902",
    "engine/local/src/upkeep.rs": "a1eb860062c0d4812ba046f208a8b7c6d6d9207a741293198edd22c5cebefdbc",
    "engine/tools/power_cut.py": "29635c81222382a6283fd117b9fd96448a947f32411c96a8ca94f78d92ed819e",
    "factory/services/backup.py": "b43b57fa2ff46041f9addd3933696caf1c350dd0cbeb1e18efd72ba2999b67ad"
  },
  "id": "itl-packed-history",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "In the second format itl history pack compresses whole blocks of events and payloads into packs that never change, itl history pack --free removes what they replace, and itl history check reads everything. All commands about the format of a history also take --all. Snapshots keep the format, and the daily backup copies packs.",
  "title": "Compress the older part of an itl history, and check all of it"
}
```
