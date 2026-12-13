# Setup record of jvmcontract-18-threeten

## Setup record

Written by `jobs/setup.py record` from `verification/setups/jvmcontract-18-threeten/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- threeten-310: source at `readable` (parent `fea38bd81e10d35ef8d991a4463733587e3ee7bc`, fix `f0b2eaf1856b7fb5fdf78de3cedc9781b6619b88`)
- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/jvmcontract-18-threeten/request.json`, asked by Brief 18; the input lock is `verification/setups/jvmcontract-18-threeten/input-lock.json` (pinned, 4 entries).

### What is ready, at which level, by which receipt

- threeten-310: source at `readable`, by receipt `verification/readiness/receipts/2bf8e5b101a78f06a64724738ae9f1928b58a8201b1408bf433ea5c81b884585.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:threetenbp@f0b2eaf1856b7fb5fdf78de3cedc9781b6619b88`, `revision:threetenbp@fea38bd81e10d35ef8d991a4463733587e3ee7bc`, `tool:temurin-21`. Job `20261213-075226-jvmcontract-18-three-threeten-310-source-566878ef`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- threeten-310 source: ready at `readable` by receipt `2bf8e5b101a7`: the task ran through with no network on the base and the bundle the receipt names.

**May not rely on:**

- revision `fea38bd81e10d35ef8d991a4463733587e3ee7bc` of threetenbp is pinned by its id alone: unsigned (no signature).
- revision `f0b2eaf1856b7fb5fdf78de3cedc9781b6619b88` of threetenbp is pinned by its id alone: unsigned (no signature).
