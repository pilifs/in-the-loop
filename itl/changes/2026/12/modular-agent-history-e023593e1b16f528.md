# Track and compare local agent sessions on the Rust event engine

A standalone Linux command associates sessions with commits through explicit evidence, compares optional instruction fingerprints and replays private journals. Independent Rust packages expose the same observations and a dependency-free execution loop. A scripted swarm checks ordered recovery across local partitions.

- [README.md](../../../../engine/cli/README.md)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [guide.md](../../../../engine/guide.md)
- [observations.rs](../../../../engine/standard/tests/observations.rs)
- [swarm.rs](../../../../engine/swarm/tests/swarm.rs)
- [core.rs](../../../../engine/tests/core.rs)

```json
{
  "evidence": {
    "engine/cli/README.md": "ecb7aae390ae004189becba85f5b5e484edff650e572e0f207200ffecd0bcec8",
    "engine/cli/tests/adoption.rs": "a1c1124ff0d597c3a6fa6cc028c864400bc792a96a918dd29a5775a4cf592979",
    "engine/guide.md": "a5dd094f2d5f72622d276a8d66b2a256b434c6f184161e5ca275e53a9d076938",
    "engine/standard/tests/observations.rs": "f24529495d58a0c9c5045fee2ca3225b0a7975221eaca7b4fc40f13f37ef9e59",
    "engine/swarm/tests/swarm.rs": "cb274d495ad5dfe0883c5896b74858826857665d6f0c90455961d8910b912244",
    "engine/tests/core.rs": "a59a90399d885595bef4f669bcc6b57e16b6756a3ee723a21490118ad001bcac"
  },
  "id": "modular-agent-history",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A standalone Linux command associates sessions with commits through explicit evidence, compares optional instruction fingerprints and replays private journals. Independent Rust packages expose the same observations and a dependency-free execution loop. A scripted swarm checks ordered recovery across local partitions.",
  "title": "Track and compare local agent sessions on the Rust event engine"
}
```
