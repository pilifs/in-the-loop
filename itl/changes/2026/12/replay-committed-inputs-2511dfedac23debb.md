# Replay project verdicts and setup records from one committed tree

Read the listed Git objects in batches so later edits cannot change a historical answer or make a recorded setup disappear. Share the existing rule for tasks renamed by a plan revision.

- [setup.py](../../../../jobs/setup.py)
- [replay_inputs.py](../../../../lib/tools/replay_inputs.py)
- [test_replay.py](../../../../lib/tools/test_replay.py)
- [component.py](../../../../replays/setups/component.py)
- [component.py](../../../../replays/verdicts/component.py)

```json
{
  "evidence": {
    "jobs/setup.py": "00594df546aa5461c11b43b3c326081823e423dff635ce41eba218853b61b904",
    "lib/tools/replay_inputs.py": "77a321541957d0728e69874c81a86131164c36967274366a23d902a5e499e642",
    "lib/tools/test_replay.py": "02ce06e85e827920259d731c754db8e2ccc1eeaf4d527c77f3672c1c22ac6e01",
    "replays/setups/component.py": "25741f730b92383472d5ab8cedf1b8890405e1073adc73f63cb2803ce2835834",
    "replays/verdicts/component.py": "3754e40b19951f7f6383a668873d5d0da6896b425375afc64088d7500a624746"
  },
  "id": "replay-committed-inputs",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Read the listed Git objects in batches so later edits cannot change a historical answer or make a recorded setup disappear. Share the existing rule for tasks renamed by a plan revision.",
  "title": "Replay project verdicts and setup records from one committed tree"
}
```
