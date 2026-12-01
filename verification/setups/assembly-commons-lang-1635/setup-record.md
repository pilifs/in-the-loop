# Setup record of assembly-commons-lang-1635

## Setup record

Written by `jobs/setup.py record` from `verification/setups/assembly-commons-lang-1635/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-commons-lang-1635-6840590087fe: original-callers at `builds` (parent `1dd7cb14c233140a8e76ba5441b6360a239a98dc`, fix `5904c573ffacaa5d8836ffc2b346f400c8901ed1`), https://github.com/apache/commons-lang/pull/1635
- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/assembly-commons-lang-1635/request.json`, asked by Proof assembly line mixed acceptance; the input lock is `verification/setups/assembly-commons-lang-1635/input-lock.json` (pinned, 4 entries).

### What is ready, at which level, by which receipt

- pr-commons-lang-1635-6840590087fe: original-callers at `builds`, by receipt `verification/readiness/receipts/4323475354e29bc1f813431af9474bf38c2f0f8b1b9d567a8bc7a2ec5b55676b.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:commons-lang@1dd7cb14c233140a8e76ba5441b6360a239a98dc`, `revision:commons-lang@5904c573ffacaa5d8836ffc2b346f400c8901ed1`, `tool:jdk-21`. Job `20261201-015531-assembly-commons-lan-pr-commons-lang-1635-61803e10`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-commons-lang-1635-6840590087fe: Use the two digest-verified captured original builds and compile the public Java caller offline on each. By Proof assembly line: This matched-cache experiment times the named artifacts shared by both policies. It does not measure a Maven source rebuild.

### What a domain agent may and may not rely on

**May rely on:**

- pr-commons-lang-1635-6840590087fe original-callers: ready at `builds` by receipt `4323475354e2`: the task ran through with no network on the base and the bundle the receipt names.
- pr-commons-lang-1635-6840590087fe: Use the two digest-verified captured original builds and compile the public Java caller offline on each. (Proof assembly line: This matched-cache experiment times the named artifacts shared by both policies. It does not measure a Maven source rebuild.)

**May not rely on:**

- revision `1dd7cb14c233140a8e76ba5441b6360a239a98dc` of commons-lang is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `5904c573ffacaa5d8836ffc2b346f400c8901ed1` of commons-lang is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
