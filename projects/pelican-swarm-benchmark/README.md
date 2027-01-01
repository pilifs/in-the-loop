# Pelican workflow

[Produce a book](../../loops/pelican-swarm-benchmark/README.md#produce-a-book) or
[rehearse a studio without a model](../../loops/pelican-swarm-benchmark/README.md#follow-a-long-studio-conversation).

```sh
python3 projects/pelican-swarm-benchmark/press.py plan --profile mixed --size 1000
python3 projects/pelican-swarm-benchmark/test_dialogue.py
```

## Interface and dependencies

Each command explains itself with `--help`. `press.py run`, `pilot.py run`, `panel.py`, `revisit.py run` and `serial_review.py run` call models
through signed-in clients and need the operator's authorization. Everything else is offline.
The modules import each other by their bare names and read the [inference client](../../core/engine/python/inference.md).
The [run review](runs/README.md) is an adapter of its own.

The studies, their pages and all run records stay in [loops/](../../loops/pelican-swarm-benchmark/README.md). Studies import these modules
by their old names there. A receipt pins the bytes of the modules, so a change here gives new runs a new source pin.
