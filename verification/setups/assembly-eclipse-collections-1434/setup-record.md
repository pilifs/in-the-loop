# Setup record of assembly-eclipse-collections-1434

## Setup record

Written by `jobs/setup.py record` from `verification/setups/assembly-eclipse-collections-1434/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-eclipse-collect-1434-d3be70b705ed: original-callers at `builds` (parent `8a34cc65bd5449e4f45c9c39e75d7d92ec2717e6`, fix `88982ba82c3195039ace015ef8ba88ddc979cfe4`), https://github.com/eclipse-collections/eclipse-collections/pull/1434
- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/assembly-eclipse-collections-1434/request.json`, asked by Proof assembly line mixed acceptance; the input lock is `verification/setups/assembly-eclipse-collections-1434/input-lock.json` (pinned, 4 entries).

### What is ready, at which level, by which receipt

- pr-eclipse-collect-1434-d3be70b705ed: original-callers at `builds`, by receipt `verification/readiness/receipts/edbabc899e1f14ac40453fc822d34abcb064ed6095c6a569e1aaf3ee6c3a1f9d.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:eclipse-collections@88982ba82c3195039ace015ef8ba88ddc979cfe4`, `revision:eclipse-collections@8a34cc65bd5449e4f45c9c39e75d7d92ec2717e6`, `tool:jdk-21`. Job `20261201-015531-assembly-eclipse-col-pr-eclipse-collect-1-08b3a988`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-eclipse-collect-1434-d3be70b705ed: Compile a public caller against the complete digest-bound original implementation and API JARs on each revision. By Proof assembly line: The first local-only pin lacked both commits. The public pin recovered them and the offline caller build checked every captured dependency.

### What a domain agent may and may not rely on

**May rely on:**

- pr-eclipse-collect-1434-d3be70b705ed original-callers: ready at `builds` by receipt `edbabc899e1f`: the task ran through with no network on the base and the bundle the receipt names.
- pr-eclipse-collect-1434-d3be70b705ed: Compile a public caller against the complete digest-bound original implementation and API JARs on each revision. (Proof assembly line: The first local-only pin lacked both commits. The public pin recovered them and the offline caller build checked every captured dependency.)

**May not rely on:**

- revision `8a34cc65bd5449e4f45c9c39e75d7d92ec2717e6` of eclipse-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `4AEE18F83AFDEB23`).
- revision `88982ba82c3195039ace015ef8ba88ddc979cfe4` of eclipse-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `4AEE18F83AFDEB23`).
