# xxh32-stripe-stream/v1

```text
Model        xxh32-stripe-stream/v1 · 61/61 checked · proofs/models/145e382b3060b64675d34f592e7c9b8a7da5220ab50d2fbf8046f2984bafeadb.json
Application  parent 45639f68a3c4 · qualified · proofs/applications/719c3445ee5e85cad55e04f60f6f256aa1534167e95e51f5aee36eb780deb432.json
Application  fix 78eae489e816 · qualified · proofs/applications/38d95e3b225988a7dd1d26cf05d3cbf7e491c003b42ebaca6c83ca01b5728090.json
Next         No unmet premise in the registered domain · runs/20261214-014000-stripe-boundary-lz4-first-27454a7b/model.json
```

**Parent**. every selector 0 <= code < 262144 of streams.Partitions#history(int): seed 0 or -1, a payload of 0 through 17 bytes, every ordered partition of it into non-empty chunks, after a 15-byte update, a read, a reset and an empty update on the same receiver, in a JVM where an earlier XXHashFactory.safeInstance() has returned [qualified application](proofs/applications/719c3445ee5e85cad55e04f60f6f256aa1534167e95e51f5aee36eb780deb432.json)

**Fix**. every selector 0 <= code < 262144 of streams.Partitions#history(int): seed 0 or -1, a payload of 0 through 17 bytes, every ordered partition of it into non-empty chunks, after a 15-byte update, a read, a reset and an empty update on the same receiver, in a JVM where an earlier XXHashFactory.safeInstance() has returned [qualified application](proofs/applications/38d95e3b225988a7dd1d26cf05d3cbf7e491c003b42ebaca6c83ca01b5728090.json)

| Declaration | Qualification | Transitive dependencies |
|---|---|---|
| `StripeStream.fold_stripes` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.update_scan` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.all_partitions` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.stream_digest` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.reset_digest` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.folded_iff_length` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.lane_digest` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.total_digest` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.length_test_digest` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `StripeStream.empty_vector` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.boundary_vector` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeStream.neighbour_vectors` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.byte_mask` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.byte_store` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.long_byte_mask` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.sign_twice` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.unsigned_widening` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `StripeWords.long_count` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `StripeWords.low_mask` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `StripeWords.low_or` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.low_shift` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.low_zext` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.count_width` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `StripeWords.count_step` | checked | propext (foundational) |
| `StripeWords.unit_laws_32` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `StripeWords.unit_laws_64` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `StripeWords.widening_differs` | checked | propext (foundational) |
| `StripeWords.rotation` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.load_shape` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.round_shape` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.stripe_shape` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.seeded_shape` | checked | empty set |
| `StripeWords.converge_shape` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.unfolded_shape` | checked | empty set |
| `StripeWords.tail_word_shape` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.tail_byte_shape` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.avalanche_shape` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_0` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_1` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_2` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_3` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_4` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_5` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_6` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_7` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_8` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_9` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_10` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_11` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_12` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_13` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_14` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.consume_shape_15` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.stripes_shape_16` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.stripes_shape_17` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.stripes_shape_32` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.stripes_shape_33` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.lane_read` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.flag_read` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.total_read` | checked | Quot.sound (foundational), propext (foundational) |
| `StripeWords.length_read` | checked | Quot.sound (foundational), propext (foundational) |

[Attempt 20261214-014000-stripe-boundary-lz4-first-27454a7b.001.5bca8c and diagnostic files](runs/20261214-014000-stripe-boundary-lz4-first-27454a7b/model.json)

[Machine-readable review](review.json)
