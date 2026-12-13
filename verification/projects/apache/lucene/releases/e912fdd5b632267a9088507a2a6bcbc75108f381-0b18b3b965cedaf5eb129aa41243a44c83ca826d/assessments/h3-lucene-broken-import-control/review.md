# lucene-wire-records-broken-import-control/v1

```text
Model        lucene-wire-records-broken-import-control/v1 · 0/5 checked · proofs/models/35d52edd23662449caaeeedadfa22172ff686ac451a4679c0a00f7695f3cc106.json
Application  parent e912fdd5b632 · open · proofs/applications/984f358d09e01e0a08d614026be7662fa4a5c77aba6957551f63c504e8aebd17.json
Application  fix 0b18b3b965ce · open · proofs/applications/dd05db2a6ee8764fa257a230e54df506ef06de52d969081d5081b115833e22e0.json
Next         negative control failed on missing import, not falsification; see control.stdout · runs/20261213-070000-h3-lucene-broken-imp-first-895b3b95/model.json
```

**Parent**. WireRecords negative control with broken import MissingWireImport [open application](proofs/applications/984f358d09e01e0a08d614026be7662fa4a5c77aba6957551f63c504e8aebd17.json)

**Fix**. WireRecords negative control with broken import MissingWireImport [open application](proofs/applications/dd05db2a6ee8764fa257a230e54df506ef06de52d969081d5081b115833e22e0.json)

| Declaration | Qualification | Transitive dependencies |
|---|---|---|
| `WireRecords.fourCompositions` | unresolved proof | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `WireRecords.compatible` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), WireRecords.compatible._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `WireRecords.palindromeBijection` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), WireRecords.palindromeBijection._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `WireRecords.wrongIdentity` | unresolved proof | Quot.sound (foundational), propext (foundational) |
| `WireRecords.finiteRecords` | unresolved proof | propext (foundational) |

[Attempt 20261213-070000-h3-lucene-broken-imp-first-895b3b95.001.fe3f33 and diagnostic files](runs/20261213-070000-h3-lucene-broken-imp-first-895b3b95/model.json)

[Machine-readable review](review.json)
