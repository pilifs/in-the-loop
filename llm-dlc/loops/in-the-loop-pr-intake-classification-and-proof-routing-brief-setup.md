# Setup of the PR intake classification and proof routing brief

The setup phase of [`in-the-loop-pr-intake-classification-and-proof-routing-brief.md`](in-the-loop-pr-intake-classification-and-proof-routing-brief.md),
done through the `/run-setup` skill (`jobs/setup.py`). One request for the whole replay:
[`verification/setups/java-pr-intake-2026-11-30/request.json`](../../verification/setups/java-pr-intake-2026-11-30/request.json),
the request of the 30 November intake this brief replays, with Tika #3543 added to it (J20).

## What was asked

- **The ten replayed pairs.** The brief replays exactly the before/landed pairs of the 30 November intake, which are
  this request's ten cases. Their 18 tasks (nine `landed-tests` at `tests-run`, the caller and retained runtimes,
  guava-8921's exact observation JDK, kafka-24438's workflow documents and YAML reader) still plan to operations
  whose receipts exist, so nothing of them is asked again. A new batch would have changed every operation's
  identity and rebuilt all ten cases.
- **Tika #3543 (held-out mixed PR).** A new case, `tika-3543`, at the landed pair the brief names (parent
  `339693b6cf22ddcc868294d0f597b946c967b67c`, fix `5992a150a7fe4f7ee7c04420c70fa4d379095799`), with its
  `pullRequest`, so that the per-PR `prove` intake finds it at the exact pair. Stage 1 pins it alone: the pin job
  clones `github.com/apache/tika` into a new bare mirror (`~/.cache/in-the-loop/git-mirrors/tika.git`). Stage 2
  asks for its build and test task once the diff can be read from that mirror (J21).
- **Not asked.** Example 343 is in the repository (J25). The Kafka #24425 escalation, Guava #8921's exact
  environment, kafka-24438's source-only disposition and the expected qualification failures use inputs already
  prepared and receipted (J22, J23, J24, J26).

`make_request.py` in that folder wrote the request's first version from the earlier brief; the tasks added since
and the Tika case are in `request.json` only, so don't run it again.

## Progress

- 2026-12-02, stage 1: the pin job `20261201-170000-java-pr-intake-2026-pin-c331d241` (batch
  `java-pr-intake-2026-11-30-pin`) submitted.
