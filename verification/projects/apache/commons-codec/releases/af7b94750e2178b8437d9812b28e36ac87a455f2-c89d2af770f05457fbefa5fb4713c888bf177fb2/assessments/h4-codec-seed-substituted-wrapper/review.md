# codec-seed-128/v1

```text
Model        codec-seed-128/v1 · 4/4 checked · proofs/models/00b4e4877f3aac9b8ba66505ca23747539472a64d43efb1c644a7ae34362e2c3.json
Application  parent af7b94750e21 · open · proofs/applications/d91b4d733ceeae64c6e51f45b06212a64f237516e89f9bcfc684963b62527e86.json
Application  fix c89d2af770f0 · open · proofs/applications/41490073cfb6c449d3929a00c3778fcd61d1d7e26658e2b40bdd2fd72dadcb23.json
Next         release 1.14 wrapper bytecode (1.14-unsigned-delegate) and archive bindings verified; arbitrary-length Java loop correspondence to Seed128.output remains open · runs/20261213-062800-h4-codec-seed-substi-first-48c67be0/model.json
```

**Parent**. Arbitrary 16-byte block sequences and 32-bit signed vs unsigned seed extension; arbitrary-length Java loop correspondence open [open application](proofs/applications/d91b4d733ceeae64c6e51f45b06212a64f237516e89f9bcfc684963b62527e86.json)

**Fix**. Negative trial: 1.14 wrapper supplied for 1.15-locked Seed128 binding [open application](proofs/applications/41490073cfb6c449d3929a00c3778fcd61d1d7e26658e2b40bdd2fd72dadcb23.json)

| Declaration | Qualification | Transitive dependencies |
|---|---|---|
| `Seed128.step_inj` | checked | Quot.sound (foundational), propext (foundational) |
| `Seed128.avalanche_inj` | checked | Quot.sound (foundational), propext (foundational) |
| `Seed128.output_inj` | checked | Quot.sound (foundational), propext (foundational) |
| `Seed128.signed_seed_boundary` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |

[Attempt 20261213-062800-h4-codec-seed-substi-first-48c67be0.001.a8419c and diagnostic files](runs/20261213-062800-h4-codec-seed-substi-first-48c67be0/model.json)

[Machine-readable review](review.json)
