# Replay editorial decisions across long Pelican sessions

The simulator keeps stochastic handoffs, missing replies, retries and the inputs to each vote. A cold comparison checks the entire history, incremental selection and both ballot rules with zero model calls.

- [dialogue-batch.json](../../../../loops/pelican-swarm-benchmark/dialogue-batch.json)
- [dialogue.py](../../../../loops/pelican-swarm-benchmark/dialogue.py)
- [test_dialogue.py](../../../../loops/pelican-swarm-benchmark/test_dialogue.py)

```json
{
  "brief": "getintheloop-discovery-north-star",
  "evidence": {
    "loops/pelican-swarm-benchmark/dialogue-batch.json": "3542b322ba175ac9bc0aabdacf4cad89f37d3ebe5b1fa55893e02ee5c8c63429",
    "loops/pelican-swarm-benchmark/dialogue.py": "182ac9091bfa065a206564c084a8f379654995c6426faf9c9505461173f36438",
    "loops/pelican-swarm-benchmark/test_dialogue.py": "2c85bbad6f6a6ddaaf93e7e4a3a5aa10e1985abd7ad833bf81c6e305140caa63"
  },
  "id": "pelican-dialogue",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The simulator keeps stochastic handoffs, missing replies, retries and the inputs to each vote. A cold comparison checks the entire history, incremental selection and both ballot rules with zero model calls.",
  "title": "Replay editorial decisions across long Pelican sessions"
}
```
