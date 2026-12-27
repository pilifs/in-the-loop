# Retaining a quick-only refusal

## One draw

Review of aff1e55e0087 found that a refusal on four selected methods gave
one name and a count of three. Neither Factory wrapper could recover the
other three names. Refusal still preceded every launch. A later preview or
invocation could choose different methods.

The [regression test](../../lib/tools/test_quick_only.py) supplied 20
retained edits. Run cf6b758611774a1287a2c27afb84e95d found only the first
name in the JSON refusal. The corrected answer keeps the first three plus
a count of 17 in short text and all 20 identities in the full and JSON
views of the same call. Run 7d0ad690c03042598cf01a1a5b6aac3d passed
both wrappers with the independent checks kept separate.
