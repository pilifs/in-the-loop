# Tag managed loop decisions and report every matched receipt outcome

Keep closed categories for cycle, compaction and result events. Mark the policy so earlier cursors cannot omit them. Report execution statuses separately from the readiness verdict and recheck the enriched export metadata.

- [evidence_coverage.py](../../../../llm-dlc/tools/evidence_coverage.py)
- [evidence_tags.py](../../../../llm-dlc/tools/evidence_tags.py)
- [loop_events.py](../../../../llm-dlc/tools/loop_events.py)
- [recording_archive.py](../../../../llm-dlc/tools/recording_archive.py)

```json
{
  "evidence": {
    "llm-dlc/tools/evidence_coverage.py": "a90322ce41315300c1fb90a83f3f5e2872b097d29d88f3ceb0e7f6afcda97e41",
    "llm-dlc/tools/evidence_tags.py": "d423cfdf8bf555194aae8ed4f8b6620b0fce7854c5bf9d524d9195a7cbdc68aa",
    "llm-dlc/tools/loop_events.py": "834a925910588147ce056b10feb17cd1b1f150d1dae322bd5d1098636d0dbc9e",
    "llm-dlc/tools/recording_archive.py": "251d924964f8fe198944b3f00dc7e33576e9dbfd92385fde3567239b68d681e5"
  },
  "id": "factory-coverage-loop-tags",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Keep closed categories for cycle, compaction and result events. Mark the policy so earlier cursors cannot omit them. Report execution statuses separately from the readiness verdict and recheck the enriched export metadata.",
  "title": "Tag managed loop decisions and report every matched receipt outcome"
}
```
