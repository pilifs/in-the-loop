# Setup record of proof-follow-ups-tip

## Setup record

Written by `jobs/setup.py record` from `verification/setups/proof-follow-ups-tip/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- jackson-2x: jackson-tip at `tests-run` (tip `89da16dd1a3eaab702d911b10a949aecac8d78ed`). Asked by proof-follow-ups-2, for want of: Only the input pin had been collected. Build the locked revision with the original numeric setup and keep it separate from the November tip.
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/proof-follow-ups-tip/request.json`, asked by Domain agent of proof-follow-ups-brief, new upstream tip after the dated setup pin; the input lock is `verification/setups/proof-follow-ups-tip/input-lock.json` (pinned, 4 entries).

### What is ready, at which level, by which receipt

- jackson-2x: jackson-tip at `tests-run`, by receipt `verification/readiness/receipts/ef1c570893b954bc4cd6e387b144a4be9a3b6af44ffe56d7d571e76599d76572.json` (1 fetch run and 1 offline run(s), 30 test(s) executed). Lock entries: `revision:jackson-core@89da16dd1a3eaab702d911b10a949aecac8d78ed`, `tool:jdk-21.0.13-9`, `tool:maven-3.10.0`. Job `20261213-130034-proof-follow-ups-tip-jackson-2x-jackson-t-062fb0c6`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- jackson-2x jackson-tip: ready at `tests-run` by receipt `ef1c570893b9`: the task ran through with no network on the base and the bundle the receipt names, and 30 test(s) executed.

**May not rely on:**

- revision `89da16dd1a3eaab702d911b10a949aecac8d78ed` of jackson-core is pinned by its id alone: unsigned (no signature).
- revision `89da16dd1a3eaab702d911b10a949aecac8d78ed` of jackson-core: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.11/apache-maven-3.9.11-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
