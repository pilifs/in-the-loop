# murmur3-x86-32-chunks/v1

Model        murmur3-x86-32-chunks/v1 · 5/17 checked · proofs/models/85063f73e2e7fc3733193884ebad8519bc50f0ea6f9eb71aec4f3756462d0aa2.json  
Application  parent af7b94750e21 · open · proofs/applications/1ed42443f981b5471a95c31620e85de7dbba23d28e97e681779efce916d99d75.json  
Application  fix c89d2af770f0 · open · proofs/applications/a012d8b2ac2f860aa02e3d2480f2ae51c703733babfbe3117efb79ee7e1fe209.json  
Next         ReleasedStream.rot13: additional dependency (ReleasedStream.rot13._native.bv_decide.ax_1_5) · runs/20261210-160000-lean-codec-first-use-first-00461451/model.json

**Parent**. For every non-null byte array of length at most eight, valid offset and length, every admitted split and int seed, two updates agree with one-shot on both end calls and preserve the whole input. Invalid slice or split returns true as in the caller. [open application](proofs/applications/1ed42443f981b5471a95c31620e85de7dbba23d28e97e681779efce916d99d75.json)

**Fix**. For every non-null byte array of length at most eight, valid offset and length, every admitted split and int seed, two updates agree with one-shot on both end calls and preserve the whole input. Invalid slice or split returns true as in the caller. [open application](proofs/applications/a012d8b2ac2f860aa02e3d2480f2ae51c703733babfbe3117efb79ee7e1fe209.json)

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

[Attempt 20261210-160000-lean-codec-first-use-first-00461451.001.8ee342 and diagnostic files](runs/20261210-160000-lean-codec-first-use-first-00461451/model.json)

[Machine-readable review](review.json)
