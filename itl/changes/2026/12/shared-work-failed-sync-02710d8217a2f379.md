# Write a shared event again if its sync may have failed

Linux reports a failed sync once and then takes the data for saved. A repeated request was confirmed after a second sync that did nothing. Whoever finds an entry that nobody has confirmed now writes it again before the sync. A single flipped bit can no longer pass for an unfinished write. The tool that cuts the power also lets syncs fail, asks a question after each kill, and counts refused journals as failures.

- [work.rs](../../../../engine/cli/tests/work.rs)
- [work.rs](../../../../engine/local/src/work.rs)
- [copies.rs](../../../../engine/local/src/work/copies.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)
- [power_cut.c](../../../../engine/tools/power_cut.c)
- [power_cut.py](../../../../engine/tools/power_cut.py)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/cli/tests/work.rs": "810248849d132d848326f1c1593b672b339251f7684fd582a1ec59098b365945",
    "engine/local/src/work.rs": "e042165f13dcd869d97856841e4bcbecc8481b2317b00dfe3601a8480ae7a55f",
    "engine/local/src/work/copies.rs": "73b70079956dc1b27253e10fe2d64caae24825c017f77772041ed4143b929d91",
    "engine/local/src/work/tests.rs": "4879d00e085ae10220c8950be59cdb30f3129d2a2f61926188e270f93a13b87c",
    "engine/src/journal/segments.rs": "fe116619bb3ca5c002dbe1aeb43be178f1941b272c09b794489628631ab3b061",
    "engine/tests/event_engine.rs": "dc3ff35fc4da6fbd7efdb4209efa072b0528db72fb27024e694345337049e9ec",
    "engine/tools/power_cut.c": "68931fc2a5ed00e935cd93523eead590021e74ab27dbf1bbeaa0d57d93fef770",
    "engine/tools/power_cut.py": "cd79165673bfe0ace21563a30b5a1311a381fdcec69e5fa71965b8e26436bd14",
    "engine/work/README.md": "06f22785e1ef3e33ea7294c7726dbfe927fdeb75c965e471ff41cb25e8ff9236"
  },
  "id": "shared-work-failed-sync",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Linux reports a failed sync once and then takes the data for saved. A repeated request was confirmed after a second sync that did nothing. Whoever finds an entry that nobody has confirmed now writes it again before the sync. A single flipped bit can no longer pass for an unfinished write. The tool that cuts the power also lets syncs fail, asks a question after each kill, and counts refused journals as failures.",
  "title": "Write a shared event again if its sync may have failed"
}
```
