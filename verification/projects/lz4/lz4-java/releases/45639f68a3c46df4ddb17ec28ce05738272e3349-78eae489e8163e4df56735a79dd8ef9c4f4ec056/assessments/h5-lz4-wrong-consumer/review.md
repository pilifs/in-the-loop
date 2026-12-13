# murmur3-x86-32-chunks/v1

```text
Model        murmur3-x86-32-chunks/v1 · 5/17 checked · proofs/models/b211644a63ff0e7e69769289c03b7b85aadb3ba42699a92e6a2d65fd44bf5ce4.json
Application  parent 45639f68a3c4 · inapplicable · proofs/applications/6b97499a858128fde46f838435e6280ffc14c2aace16c4d5ba523d2ad52e7cc7.json
Application  fix 78eae489e816 · inapplicable · proofs/applications/0e25d16e790b5726662dbc86d191249052e9305813f2ce946680b36bbec6a123.json
Next         inapplicable: side requests algorithm 'xxh32' (net/jpountz/xxhash/StreamingXXHash32#update([BII)V) against registered recipe murmur3-x86-32-chunks/v1 (murmur3-x86-32); typed proposition, algorithm, implementation and transition bridge do not match · runs/20261213-060100-h5-lz4-wrong-consume-first-7ce48bd3/model.json
```

**Parent**. lz4-java 1.7.1 and 1.8.0 streaming XXH32 updates (wrong-consumer refusal against murmur3-x86-32) [inapplicable application](proofs/applications/6b97499a858128fde46f838435e6280ffc14c2aace16c4d5ba523d2ad52e7cc7.json)

**Fix**. lz4-java 1.7.1 and 1.8.0 streaming XXH32 updates (wrong-consumer refusal against murmur3-x86-32) [inapplicable application](proofs/applications/0e25d16e790b5726662dbc86d191249052e9305813f2ce946680b36bbec6a123.json)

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

[Attempt 20261213-060100-h5-lz4-wrong-consume-first-7ce48bd3.001.c6cf8a and diagnostic files](runs/20261213-060100-h5-lz4-wrong-consume-first-7ce48bd3/model.json)

[Machine-readable review](review.json)
