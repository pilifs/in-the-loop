# Project review

[Review a run](../loops/README.md#review-a-run), [follow two investigations](discovery/README.md) or [add a review adapter](../loops/README.md#add-a-review-adapter).

## Interface and dependencies

[The host](plugin_review.py) uses the [plugin catalog](../.itl/plugins.toml) to choose a
[review adapter](loop-review.toml). Its [shared reader](run_review.py) defines the
[review types](review-types.toml) and reads the evidence supplied by that adapter.
The Java launcher supplies [queue history](queue-history.toml) when available.
The [HTML renderer](run_html.py) is optional.

For a portable adapter check, copy [the cases](review_cases.py) with the reader.
Both use the Python standard library. Inside this checkout the original imports and
`python3 loops/plugin_review.py` still reach the same implementations.
