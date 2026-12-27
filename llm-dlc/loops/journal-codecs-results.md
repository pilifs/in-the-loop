# Test the Rust journal codecs on their own

The [journal test target](../../engine/tests/journal_codecs.rs) uses only the
`journal` feature of `itl-engine`. Run from the checkout root with cached dependencies.

```sh
cargo test --manifest-path engine/Cargo.toml --locked --offline -p itl-engine --no-default-features --features journal --test journal_codecs
cargo build --manifest-path engine/Cargo.toml --locked --offline -p itl-engine --no-default-features --lib
cargo test --manifest-path engine/Cargo.toml --locked --offline --workspace --tests -- --list
cargo test --manifest-path engine/Cargo.toml --locked --offline -p itl-bridge --lib -- --exact adapter_rejects_missing_or_unrepresentable_transfers_before_borrowing
```

## Discovery and behavior

At `95f31e46021fcc4ad7086d220942b2520ba01b96` the [bridge](../../engine/bridge/src/lib.rs)
held the raw fragment case. The [application test target](../../engine/tests/event_engine.rs)
required Factory, series and delivery. The move kept each name and assertion.
The three tests now share the raw fragment test's in-memory store.

| Case | Previous location | Current location | Assertions |
| --- | --- | --- | ---: |
| `multiline_fragments_cannot_obtain_a_snapshot_pin_or_input_receipt` | bridge | journal_codecs | 5 |
| `journal_inputs_decode_once_on_recovery_and_must_round_trip_on_commit` | event_engine | journal_codecs | 8 |
| `a_codec_that_changes_signed_zero_cannot_issue_a_receipt_or_snapshot_pin` | event_engine | journal_codecs | 3 |
| `adapter_rejects_missing_or_unrepresentable_transfers_before_borrowing` | bridge | bridge | 11 |

The locked workspace listed 466 tests in 23 binaries, one occurrence per name.
Registration moved from 163 to 161 in `event_engine`, from two to one in the
bridge and from zero to three in `journal_codecs`. All three passed together
in an isolated package build. The transfer check passed in the bridge.

Literal line feeds in raw fragments prevented snapshots, input receipts,
rule creation and commits emitting malformed decisions, effects or state.
Recovery at the previous head succeeded. The other cases checked decode counts,
fallback to ordinary decoding, skipped fields, signed zero and recovery of the
prior state. The existing `retained_requests_keep_nonclone_values_and_escaped_line_breaks_at_every_boundary`
also passed in `event_engine`, including restoration of ordinary escaped newlines.

## Features and bridge identity

The [engine manifest](../../engine/Cargo.toml) adds `serde_json/raw_value` only as
a development dependency. Cargo metadata showed unchanged production dependencies
and package features. Normal and build feature graphs matched byte for byte
for the minimal, journal-only and default selections. The minimal build used
only `itl-sha`. The journal test build had `raw_value` and built neither the
C adapter nor the application.

The [bridge build script](../../engine/bridge/build.rs) includes the engine
manifest and bridge source among 97 inputs. The source fingerprint changed
from `6e4605e970645eb224d0cebb95c6f2d5fe0ed473ee54be0081e6c91beb26e342`
to `5316c5cd71cbd5a27af0186502160db4abf4388c3e1cfa4d431d0518da4b87fb`.
The freshly built library returned the latter through `itl_sources_v1`,
matching an independent digest calculation. The stale-build guard, lockfile,
ABI and existing pins were left in place.
