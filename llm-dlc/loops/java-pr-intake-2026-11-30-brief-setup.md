# Setup of the Java PR intake brief of 30 November 2026

The setup phase of [`java-pr-intake-2026-11-30-brief.md`](java-pr-intake-2026-11-30-brief.md), done through the
`/run-setup` skill (`jobs/setup.py`). One request for the whole batch:
[`verification/setups/java-pr-intake-2026-11-30/request.json`](../../verification/setups/java-pr-intake-2026-11-30/request.json),
written by `make_request.py` beside it, which copies every revision from the brief.

## What was asked

- **Cases.** The brief's ten pull requests, each a case labelled REPO-N (a label of this setup, not an example id):
  kafka-24444, kafka-24425, kafka-24438, kafka-24440, lucene-16982, guava-8922, guava-8882, guava-8921,
  guava-8919, guava-8920. Both sides of each landed pair are pinned (`parent`, `fix`). The submitted head and
  target tip are not: no claim compares them.
- **Sources.** The bare mirrors of apache/kafka, apache/lucene and google/guava under
  `~/.cache/in-the-loop/git-mirrors/`. The brief names no existing setup request, so none is reused. The earlier
  project-depth setup made Lucene tasks ready, but at other pins, so none of its receipts match.
- **Stage 1: pins alone.** Thirteen of the fourteen distinct revisions were not in this machine's mirrors. The
  pin job fetches them from each project's own GitHub repository, whose organisations the machine allows. The
  tasks are added once the trees can be read here.
- **Resolve from.** This machine's S-batch mirror first, then Maven Central and the Gradle plugin portal.
