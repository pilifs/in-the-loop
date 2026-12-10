# Setup record of lean-threeten-inputs

## Setup record

Written by `jobs/setup.py record` from `verification/setups/lean-threeten-inputs/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- threeten-floor-mod: original-helpers at `builds` (parent `cc6cbd71d14e44633d3afdcd89afa096a8f1d145`, fix `f0865ac1e3f5d06822560f09bc9c59f5138fa16f`)
- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/lean-threeten-inputs/request.json`, asked by Lean kernel first use; the input lock is `verification/setups/lean-threeten-inputs/input-lock.json` (pinned, 4 entries).

### What is ready, at which level, by which receipt

- threeten-floor-mod: original-helpers at `builds`, by receipt `verification/readiness/receipts/c558abe5f88f816240fa9f6c3fd3b9f22842f0b2203952fb083b7d0e54448dbf.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:threetenbp@cc6cbd71d14e44633d3afdcd89afa096a8f1d145`, `revision:threetenbp@f0865ac1e3f5d06822560f09bc9c59f5138fa16f`, `tool:lean-4.36.0`. Job `20261210-155509-lean-threeten-inputs-threeten-floor-mod-o-37391357`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- threeten-floor-mod original-helpers: ready at `builds` by receipt `c558abe5f88f`: the task ran through with no network on the base and the bundle the receipt names.

**May not rely on:**

- revision `cc6cbd71d14e44633d3afdcd89afa096a8f1d145` of threetenbp is pinned by its id alone: unsigned (no signature).
- revision `f0865ac1e3f5d06822560f09bc9c59f5138fa16f` of threetenbp is pinned by its id alone: signed, key not held: not checked (key `4AEE18F83AFDEB23`).
