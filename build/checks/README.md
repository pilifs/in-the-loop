# Build checks

## Interface and dependencies

Preview a named check from the repository root. Remove `--dry-run` to run the same selection
within the [test procedure](../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays).

```sh
python3 factory test strategy slow-test-restructure --full
python3 factory test run --case slow-test-restructure/submission-dates --mode both --dry-run
```

[Fixture selection](fixture_selection.py) reads the [claim catalog](claim_strategy.py) and
[registered tests](../../lib/tests/costs.json). It uses the Python standard library and local
build modules. It does not import test subjects or start workers. Use `plan` to resolve a
request, `restrict` to keep the requested methods and `limits` to check the caller's scope.
`timings` annotates the catalog. `describe` prints a plan or its recorded outcomes.

[The runner](test_costs.py) owns timing, isolation, retries and evidence. The
[focused checks](../../lib/README.md#run-a-fixture-or-its-real-check) guide explains setup
charges, failure reports and coverage. See [the worker tests](test_fixture_selection.py)
for executable examples. Shared test helpers belong under `build/checks/fixtures/`.
