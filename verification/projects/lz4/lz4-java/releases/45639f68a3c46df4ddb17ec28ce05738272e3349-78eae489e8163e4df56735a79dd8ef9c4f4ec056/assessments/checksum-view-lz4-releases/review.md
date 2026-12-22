# xxh32-checksum-view/v1

```text
Model        xxh32-checksum-view/v1 · 71/71 checked · proofs/models/08cc8ae853072d9b1bd8b1292e485d7cdb75f44b7f69e6975ae7eb861290b73b.json
Application  parent 45639f68a3c4 · qualified · proofs/applications/bfac6995ba804bf9c72b08f684066b497eb5e783e9276b32492a3267f696bf2f.json
Application  fix 78eae489e816 · qualified · proofs/applications/296f192af107b7fade10f37ff33b120b4285e530e088f10853cfdec4dc7d6788.json
Next         No unmet premise in the registered domain · runs/20261222-151800-checksum-view-lz4-re-first-d0a7c6f3/model.json
```

**Parent**. every StreamingXXHash32JavaSafe receiver constructed after XXHashFactory.safeInstance(), its live StreamingXXHash32$1 Checksum view from asChecksum(), all 16 tail lengths, chunk updates 0..33 at offsets 0..1, single-byte update(int), interleaved stream/view updates, and bidirectional resets [qualified application](proofs/applications/bfac6995ba804bf9c72b08f684066b497eb5e783e9276b32492a3267f696bf2f.json)

**Fix**. every StreamingXXHash32JavaSafe receiver constructed after XXHashFactory.safeInstance(), its live StreamingXXHash32$1 Checksum view from asChecksum(), all 16 tail lengths, chunk updates 0..33 at offsets 0..1, single-byte update(int), interleaved stream/view updates, and bidirectional resets [qualified application](proofs/applications/296f192af107b7fade10f37ff33b120b4285e530e088f10853cfdec4dc7d6788.json)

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
| `ChecksumView.view32_widening` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `ChecksumView.low_sext32` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `ChecksumView.mask28_widening` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `ChecksumView.view32_digest` | checked | Quot.sound (foundational), propext (foundational) |
| `ChecksumView.view28_digest` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `ChecksumView.high_nibble_preserved_iff` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `ChecksumView.update_int_low_byte` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `ChecksumView.view_reset_digest` | checked | Classical.choice (foundational), Quot.sound (foundational), propext (foundational) |
| `ChecksumView.vector_seed0_byte00` | checked | Quot.sound (foundational), propext (foundational) |
| `ChecksumView.vector_seed0_byte07` | checked | Quot.sound (foundational), propext (foundational) |

[Attempt 20261222-151800-checksum-view-lz4-re-first-d0a7c6f3.001.fbfb72 and diagnostic files](runs/20261222-151800-checksum-view-lz4-re-first-d0a7c6f3/model.json)

[Machine-readable review](review.json)
