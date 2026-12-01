# Setup record of java-pr-intake-2026-11-30-observation-jdk

## Setup record

Written by `jobs/setup.py record` from `verification/setups/java-pr-intake-2026-11-30-observation-jdk/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- guava-8921: observation-runtime at `builds` (fix `9d7e29c251d8ad9ae0401a5b21f795409661c99c`, parent `0934bda08fa75a2d3bfb30ba721904b436dd82d3`), https://github.com/google/guava/pull/8921
- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/java-pr-intake-2026-11-30-observation-jdk/request.json`, asked by Java intake Proof Workflow; the input lock is `verification/setups/java-pr-intake-2026-11-30-observation-jdk/input-lock.json` (pinned, 4 entries).

### What is ready, at which level, by which receipt

- guava-8921: observation-runtime at `builds`, by receipt `verification/readiness/receipts/e6c51401d3c0914f5b546299e7c1594d687f7de3d9496d0046eae29b02588513.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:guava@0934bda08fa75a2d3bfb30ba721904b436dd82d3`, `revision:guava@9d7e29c251d8ad9ae0401a5b21f795409661c99c`, `tool:jdk-17.0.10-7`. Job `20261201-181000-java-pr-intake-2026-guava-8921-observati-ba093fcd`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. guava-8921: Execute the original JRE-flavor Guava JARs on the separately pinned Eclipse Temurin OpenJDK 17.0.10+7 tree. By Java intake Proof Workflow: The task takes the exact two archived JARs from the upstream build receipt. The additional lock identifies the runtime made by the checksum-verified distribution job; its release and both executable versions were checked.

### What a domain agent may and may not rely on

**May rely on:**

- guava-8921 observation-runtime: ready at `builds` by receipt `e6c51401d3c0`: the task ran through with no network on the base and the bundle the receipt names.

**May not rely on:**

- revision `9d7e29c251d8ad9ae0401a5b21f795409661c99c` of guava is pinned by its id alone: its signature is missing.
- revision `0934bda08fa75a2d3bfb30ba721904b436dd82d3` of guava is pinned by its id alone: its signature is missing.
