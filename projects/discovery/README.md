# Where did this decision come from?

Try two investigations with Python 3.11 or later. No network, provider, Git history or private files are needed.
From the repository root, choose a new file for the local view.

```sh
python3 projects/discovery/review.py --browse "$HOME/decisions.html"
```

Open the printed link. Under **Commons Pool #452**, compare the two reviewers.
The first looked for observations outside the allowed outcomes. The second looked for a registered
refutation. Choose **Excluded** on the first search and open `diagnostic-26`.
That allowed outcome was missing from the first primary exploration too.
Choose **All records** to follow the proposed handoff, abandonment and replacement session.
Each record names its source and field, position or digest. A citation can connect two documents
without establishing what reached a worker's request.

Switch to **Pelican**. Select `0/2 / prop`, then open the two later inclusions at `1/0` and `1/4`.
The same hat draft preceded an adoption and a revision. The rehearsal describes simulated actions.
It says nothing about readers' tastes. Filtering these records searches the current group as text.
In **Pelican · 2,048,000 turns**, switch between the 37 changed and 11 unchanged pages.
Each ballot gives the tally by prop and an example turn and seat for the winner.
Follow either rule to its run for the inventory digest, seed and measurements.
Use the [inference reader](../../core/engine/python/inference.md) to change the actual query.

## Interface and dependencies

`projects/discovery/` owns the offline investigation [review builder](review.py) and its [tests](test_discovery.py).
Run `python3 projects/discovery/review.py --browse FILE` to render the local HTML view, or `--rebuild` inside a full checkout
to recompute the evidence in memory and compare it with the recorded digests. The reader uses Python 3.11 or later,
the pinned packets under [loops/discovery](../../loops/discovery/README.md) and
[the inference client](../../core/engine/python/inference.md). It writes only the requested HTML file and works offline.

## Recheck and challenge

The local reader verifies both inventory pins, three assessment pins and every answer and cited path
before writing the page. The two independent returns came from a second agent given the public reader,
the histories and the questions. A return records an opinion. It cannot adopt a change or dispatch work.
To repeat the review elsewhere put this folder, the seven packets of [loops/discovery](../../loops/discovery/README.md) and the output of
`itl python --inference .` together in one folder.
The pins in [review.py](review.py) are the trust anchor. Preserve a trusted copy independently.

```sh
python3 projects/discovery/review.py --rebuild
python3 projects/discovery/test_discovery.py
PYTHONPATH=core/engine/python python3 - <<'PY'
from pathlib import Path
from itl_inference import Ledger
with Path("loops/discovery/pool.jsonl").open("rb") as stream:
    h = Ledger.read(stream, expected="40f2d4e91671ea75d2de63310ea5de847eaed25cbc6842af964a7e4a40cc6e3e")
print(h.search("search", "reached", "eq", False).answer())
print(h.compare("job-1", "job-2"))
print(h.trace("session"))
PY
```

`--rebuild` requires the full checkout. It reads the pinned collector outputs again and regenerates
the small simulation. For the large run it verifies all four collected output hashes, totals and winners.
[Replay a whole shard](../../loops/pelican-swarm-benchmark/README.md#follow-a-long-studio-conversation)
to reconstruct its individual turns. [The extraction](../../loops/java-formal-verification/pool_discovery.py) compares report,
registration and collector digests and records a locator and SHA-256 for the source of each row.
It extracts selected public fields. The packet alone cannot authenticate the producer, reconstruct a
provider request, repeat a JVM exploration or check omitted source bytes.

For the controlled comparison, use a built [itl](../../core/engine/cli/README.md). Give it a new output directory.

```sh
python3 loops/java-formal-verification/pool_discovery.py --binary itl --out "$HOME/pool-comparison"
```

`controls.json` records the original and later searches, withheld registration, restoration and the
native refresh stops. `contexts.jsonl` contains the earlier evidence and six **invented** input conditions.
No worker responses are implied. The comparison tests which representations were supplied and what their
refresh requires. It leaves the effect of a fresh start or a domain term on behavior open.
[Experiment, findings and scale measurements](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)
