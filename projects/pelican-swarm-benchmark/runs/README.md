# Pelican review

## Interface and dependencies

Pelican owns the offline [reader](pelican_runs.py). Try the [contract test](../../../loops/test_review_contract.py) or
`python3 loops/plugin_review.py --project pelican compare cover-only cover-and-title --json`.
Two scripted run IDs give a [comparison](../../../loops/loop-review.toml) with evidence and a completeness flag.
The [manifest](component.toml) declares Python and shared review types. Review reads local records without a model call.
See [the original launcher and records](../../../loops/pelican-swarm-benchmark/runs/README.md).
