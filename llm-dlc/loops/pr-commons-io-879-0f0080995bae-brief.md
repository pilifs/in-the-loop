# Resetting a byte-order-mark stream can change which remaining bytes a caller reads

## Project comparison

Resetting a byte-order-mark stream can change which remaining bytes a caller reads. Compare the public stream against an independent byte table on both original versions. [Submitted PR](https://github.com/apache/commons-io/pull/879) · [Pinned pair](https://github.com/apache/commons-io/compare/16bcc65a493123dfc1eeba7b3943a69acf03e47c...4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce)

Compare `16bcc65a493123dfc1eeba7b3943a69acf03e47c` with `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`. Use setup request `verification/setups/pr-proof-workflow/request.json`.

| Claim | Public behavior | Domain and independent control |
|---|---|---|
| bytes · Intent | The remaining bytes follow the BOM policy and rewind to the selected mark. | 36 registered histories across payload, BOM presence, include policy and reset mode. Selector range 0 through 35. Array and unwind bounds 96. A separate byte table predicts the suffix after each reset. Both public read paths and the checked adapter must agree. |
| explicit-mark · Control | An explicit mark/read/reset preserves the full payload under the BOM policy. | 36 registered histories across payload, BOM presence, include policy and reset mode. Selector range 0 through 35. Array and unwind bounds 96. An explicit mark after the initial BOM decision must preserve its selected position on both sides. |
| eof · Challenge | Reading after the last byte returns EOF. | 36 registered histories across payload, BOM presence, include policy and reset mode. Selector range 0 through 35. Array and unwind bounds 96. The public stream must keep reporting EOF after exhaustion, independently of its BOM inclusion policy. |

Reuses example 338’s typed claims, independently specified 36-row control table, original build records, public driver and checked projection. Historic verifier receipts are comparison oracles only.
