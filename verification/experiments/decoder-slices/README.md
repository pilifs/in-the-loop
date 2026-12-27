# Exhaustive Two-Byte Slice Differential Check Across Three Native Charset Decoders

Bounded, repeatable differential verification of `jvmcontract`'s symbolic byte-slice selection ([`Blaster::shift_cells`](../../../lib/src/bmc/bits.rs)) and string decoding ([`Engine::decode_bytes` and `decode`](../../../lib/src/bmc/decode.rs)) against a pinned physical OpenJDK across explicit `StandardCharsets.UTF_8`, `StandardCharsets.US_ASCII`, and `StandardCharsets.ISO_8859_1`, combining Q118's live-JVM `.class`-verified differential oracle ([`verification/experiments/lean-trial-jvm/README.md`](../lean-trial-jvm/README.md)) with Q179's zero-subprocess Boolean gate-DAG reconstruction ([`verification/experiments/deferred-queries/verify_deferred.py`](../deferred-queries/verify_deferred.py)).

## Exhaustive Two-Byte Domain and Separate Targeted Controls

- **Exhaustive 2-byte domain (`1,179,648` comparisons)**:
  - `3` explicit charsets: `StandardCharsets.UTF_8`, `StandardCharsets.US_ASCII`, `StandardCharsets.ISO_8859_1`.
  - `65,536` ordered 2-byte buffers `(b0, b1) in [0..255]^2`.
  - All `6` legal `(offset, length)` pairs at length `2`: `(0, 0)`, `(0, 1)`, `(0, 2)`, `(1, 0)`, `(1, 1)`, and `(2, 0)` (the empty slice at the end), enumerated in lexicographic `(buffer, offset, length)` order (`393,216` unique cases per charset, multiplicity `== 1` verified via an explicit `393,216`-slot multiplicity table; `1,179,648` comparisons overall).
  - Both the physical JVM and `jvmcontract`'s `Engine` execute the **same** compiled bytecode methods in [`DecoderSliceOracle.java`](DecoderSliceOracle.java) (`DecoderSliceOracle.class` SHA-256 verified on disk, in Rust `ClassPath`, and via `Class.getResourceAsStream` inside the live JVM).
  - One symbolic `Engine` execution per charset emits one Boolean gate DAG over `(b0: 8, b1: 8, off: 32, len: 32)` with live counters confirming both symbolic `shift_cells` bit selection and symbolic cursor conditional writes (`decode::write` when `constant_value(cursor) == None`). In [`DecoderSliceOracle.java`](DecoderSliceOracle.java), every one of the `1,179,648` physical-JVM calls verifies its call-point `(charset, b0, b1, off, len)` ordinal against a `1,179,648`-slot multiplicity bitmap and writes an 8-byte bound input+output record into [`captures/jvm-reference-2byte.bin.gz`](captures/jvm-reference-2byte.bin.gz). [`verify_decoder_slices.py`](verify_decoder_slices.py) verifies all `1,179,648` bound input headers and evaluates all `1,179,648` tuples in bit-parallel `65,536`-lane batches with zero per-input JVM, solver, or graph rebuilds.
  - Compares `String.length()` and every active UTF-16 code unit in order while excluding inactive backing storage (`cells[k]` for `k >= length`), and exhaustively proves outside-slice bytes cannot influence the visible result.
- **Separate 4-byte targeted controls & `UTF_16` refusal (`18` cases, excluded from the `1,179,648` count)**:
  - Retained in [`captures/targeted-4byte-and-boundary.capture.json`](captures/targeted-4byte-and-boundary.capture.json): malformed continuations (stray leading `0x80`, non-continuation interruption `C3 41` and `E2 82 41`, overlong `C0 80` and `E0 80 AF`, above-`U+10FFFF` `F4 90 80 80`), truncated prefixes (`C3 A9` at `(0,1)`, `E2 82 AC` at `(0,2)`, `F0 9F 8C 8D` at `(0,3)`), complete supplementary characters (`U+10000` `F0 90 80 80 -> D800 DC00`, `U+1F30D` `F0 9F 8C 8D -> D83C DF0D`, `U+10FFFF` `F4 8F BF BF -> DBFF DFFF`), and CESU-8 surrogate encodings (`U+D800` `ED A0 80 -> FFFD` as one 3-byte malformed group, `U+DFFF` `ED BF BF -> FFFD`, vs BMP boundary `U+D7FF` `ED 9F BF -> D7FF`).
  - Confirms `StandardCharsets.UTF_16` continues to refuse cleanly at the engine boundary with `"String with StandardCharsets.UTF_16 requires a UTF-16 decoder"`.

## Direct `decode.rs` Scope vs Public Callers

1. **Internal `decode(b, bytes, size, charset)` ([`lib/src/bmc/decode.rs`](../../../lib/src/bmc/decode.rs))**: Operates on pre-shifted `bytes: &[Bits]` and `size: &Bits`. It performs no `(offset, length)` range check, no `NullPointerException` or `unknown`/`assumed` array check, and treats any `charset` string other than `"UTF_8"` and `"US_ASCII"` as Latin-1 zero-extension (`zext(v, 16)`), leaving `cells.len() == bytes.len()` with inactive slots at indices `>= length` (for `US_ASCII` and `ISO_8859_1`, inactive slots hold unmasked `ite`/`zext` values of trailing bytes).
2. **Engine boundary `Engine::decode_bytes` & public BMC caller ([`lib/src/bmc/decode.rs`](../../../lib/src/bmc/decode.rs), [`lib/src/bmc/mod.rs`](../../../lib/src/bmc/mod.rs))**: Dispatched only on `invokespecial java/lang/String.<init>` with descriptors `([BLjava/nio/charset/Charset;)V` and `([BIILjava/nio/charset/Charset;)V` (platform default-charset constructors `([B)V` and `([BII)V` are excluded). Requires non-`Choice` `Val::R` array and charset arguments (throwing `NullPointerException` on `null`), refuses `Literal::Charset("UTF_16")` explicitly, matches only `Literal::Charset("UTF_8" | "US_ASCII" | "ISO_8859_1")` (see [`lib/src/bmc/bytes.rs`](../../../lib/src/bmc/bytes.rs)), refuses `unknown` or `assumed` byte arrays, shifts via `Blaster::shift_cells`, and branches on `bad = (off < 0) || (size < 0) || ((a.length - off) <s size)` to throw `StringIndexOutOfBoundsException`.
3. **Concrete witness interpreter ([`lib/src/interp/natives.rs`](../../../lib/src/interp/natives.rs))**: Used during concrete contract derivation and counterexample replay; currently accepts only `StandardCharsets.UTF_8` and delegates to `bytes::utf8_slice_units`, which permits leading stray continuations and one trailing truncated prefix but refuses interior malformed UTF-8 sequences (`"interior malformed UTF-8 sequence"`), whereas native BMC `decode.rs` handles all three charsets and arbitrary malformed sequences.

## Failures Explained by the Disposable Faults

- **Continuation overread past slice end ([`captures/fault-overread-continuation.capture.json`](captures/fault-overread-continuation.capture.json))**: Omitting `active.get(at)` from `prefix` in `decode.rs` allows a 2-byte UTF-8 leader at the end of a 1-byte slice `(offset = 0, length = 1)` to consume a valid continuation byte sitting outside the slice at `buf[1]`. Across all `393,216` `UTF_8` cases, `1,920` cases (`30` leaders `0xC2..0xDF` $\times$ `64` continuations `0x80..0xBF` at `(0, 1)`) change; the first lexicographic failure is `buffer = [0xC2, 0x80]`, `offset = 0`, `length = 1`, unit `0` (`0xFFFD -> 0x0080`), while the valid ASCII control with the same outside suffix `[0x41, 0x80]` at `(0, 1)` still yields `[0x0041]`.
- **`US_ASCII` high-byte Latin-1 leak ([`captures/fault-ascii-latin1.capture.json`](captures/fault-ascii-latin1.capture.json))**: Omitting the `v[7] -> 0xFFFD` replacement in `US_ASCII` changes `114,688` of `393,216` cases; the first lexicographic failure is `buffer = [0x00, 0x80]`, `offset = 0`, `length = 2`, unit `1` (`0xFFFD -> 0x0080`).

## Repeatable Commands

Run the **compact unit-tier named regression** (`< 0.2 s` across all four unit tests, zero subprocesses; selected by `test_costs.py run --changed` on edits under `verification/experiments/decoder-slices/`, and runnable by name after editing `decode.rs` or `bits.rs`, following [`lib/README.md`](../../../lib/README.md) and [`lib/tests/random_programs.rs`](../../../lib/tests/random_programs.rs) tier conventions):

```sh
python3 factory test run verification/experiments/decoder-slices/test_decoder_slices.py
```

Run the **separate zero-subprocess exhaustive `1,179,648`-comparison, full 230-file crate manifest, and 18-control check** (`~10 s`):

```sh
python3 -B verification/experiments/decoder-slices/check_decoder_slices.py --check
```

Regenerate all physical-JVM and disposable Rust captures outside the checkout under `~/.cache/in-the-loop/lc-4-q207/` (within the 5-minute, 4 GB inline probe bound) and rewrite [`results/decoder-slices-summary.json`](results/decoder-slices-summary.json):

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/decoder-slices/check_decoder_slices.py --generate
```

## Inputs That Reopen This Evidence

[`verify_decoder_slices.py`](verify_decoder_slices.py) and [`test_decoder_slices.py`](test_decoder_slices.py) require cross-capture provenance equality and bind the saved captures ([`captures/production-2byte.capture.json`](captures/production-2byte.capture.json), [`captures/targeted-4byte-and-boundary.capture.json`](captures/targeted-4byte-and-boundary.capture.json), [`specs/decoder-slices-spec.json`](specs/decoder-slices-spec.json)) to [`lib/src/bmc/decode.rs`](../../../lib/src/bmc/decode.rs), [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs), [`lib/src/bmc/bytes.rs`](../../../lib/src/bmc/bytes.rs), [`lib/src/bmc/mod.rs`](../../../lib/src/bmc/mod.rs), [`DecoderSliceOracle.java`](DecoderSliceOracle.java), `Cargo.lock` (`cadical`), `Cargo.toml` (`profile.test-fast`), and the pinned OpenJDK runtime (`bin/java`, `bin/javac`, `lib/modules`, `lib/server/libjvm.so`, and `release` SHA-256 digests), while `check_decoder_slices.py --check` / `verify_decoder_slices.py` additionally walk and hash the full 230-file Rust crate and embedded `.class` manifest and decompress [`captures/jvm-reference-2byte.bin.gz`](captures/jvm-reference-2byte.bin.gz). Offline replay remains self-contained and distinct from live regeneration; any edit to those pinned core dependencies fails `test_decoder_slices.py` and `verify_decoder_slices.py` until regenerated via [`capture_decoder_slices.py`](capture_decoder_slices.py) / `check_decoder_slices.py --generate`.
