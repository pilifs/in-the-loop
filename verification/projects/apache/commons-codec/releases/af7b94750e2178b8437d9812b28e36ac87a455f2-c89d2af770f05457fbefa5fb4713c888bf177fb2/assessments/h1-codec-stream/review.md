# murmur3-x86-32-chunks/v1

```text
Model        murmur3-x86-32-chunks/v1 · 5/17 checked · proofs/models/b211644a63ff0e7e69769289c03b7b85aadb3ba42699a92e6a2d65fd44bf5ce4.json
Application  parent af7b94750e21 · open · proofs/applications/8e5c664265d01aa664a2dcb373f4db324cd3a2ff16b6d9b60bf2e82a3fc98930.json
Application  fix c89d2af770f0 · open · proofs/applications/f09d350da82fd557a28f710d3d7d37ee9beb14c6ea8caa0225f03c1a57245613.json
Next         ReleasedStream.rot13: additional dependency (ReleasedStream.rot13._native.bv_decide.ax_1_5) · runs/20261213-053800-h1-codec-stream-first-e5b1d58c/model.json
```

**Parent**. For every non-null byte array of length at most eight, valid offset and length, every admitted split and int seed, two updates agree with one-shot on both end calls and preserve the whole input. Invalid slice or split returns true as in the caller. [open application](proofs/applications/8e5c664265d01aa664a2dcb373f4db324cd3a2ff16b6d9b60bf2e82a3fc98930.json)

**Fix**. For every non-null byte array of length at most eight, valid offset and length, every admitted split and int seed, two updates agree with one-shot on both end calls and preserve the whole input. Invalid slice or split returns true as in the caller. [open application](proofs/applications/f09d350da82fd557a28f710d3d7d37ee9beb14c6ea8caa0225f03c1a57245613.json)

| Declaration | Qualification | Transitive dependencies |
|---|---|---|
| `StreamHash.fold_blocks` | checked | Quot.sound (foundational), propext (foundational) |
| `StreamHash.all_partitions` | checked | Quot.sound (foundational), propext (foundational) |
| `StreamHash.arbitrary_stream` | checked | Quot.sound (foundational), propext (foundational) |
| `StreamHash.reset_stream` | checked | Quot.sound (foundational), propext (foundational) |
| `StreamHash.empty_negative_byte` | checked | Quot.sound (foundational), propext (foundational) |
| `ReleasedStream.rot13` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.rot13._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.rot15` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.rot15._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.pack1` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.pack1._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.pack2` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.pack2._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.pack3` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.pack3._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.pack4` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.pack4._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.keyed` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.rot15._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.mixed` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.pack4._native.bv_decide.ax_1_5 (native evaluation), ReleasedStream.rot13._native.bv_decide.ax_1_5 (native evaluation), ReleasedStream.rot15._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.end0` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.end0._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.end1` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.pack1._native.bv_decide.ax_1_5 (native evaluation), ReleasedStream.rot15._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.end2` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.pack2._native.bv_decide.ax_1_5 (native evaluation), ReleasedStream.rot15._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |
| `ReleasedStream.end3` | additional dependency | Classical.choice (foundational), Quot.sound (foundational), ReleasedStream.pack3._native.bv_decide.ax_1_5 (native evaluation), ReleasedStream.rot15._native.bv_decide.ax_1_5 (native evaluation), propext (foundational) |

[Attempt 20261213-053800-h1-codec-stream-first-e5b1d58c.001.2291a1 and diagnostic files](runs/20261213-053800-h1-codec-stream-first-e5b1d58c/model.json)

[Machine-readable review](review.json)
