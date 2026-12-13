# Setup record of lean-live-hardening-inputs

## Setup record

Written by `jobs/setup.py record` from `verification/setups/lean-live-hardening-inputs/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- lucene-wire-inputs: wire-jars-and-lean at `builds` (baseline `c7f85a2b867b8c0d642c5dd4c99cff53c546e90c`)
- codec-seed-inputs: seed-jars-and-lean at `builds` (1.13 `beafa49f88be397f89b78d125d2c7c52b0114006`, 1.14 `af7b94750e2178b8437d9812b28e36ac87a455f2`, 1.15 `c89d2af770f05457fbefa5fb4713c888bf177fb2`)
- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/lean-live-hardening-inputs/request.json`, asked by Brief 11 (in-the-loop-lean-live-hardening-5) mid-run /run-setup for H3 Lucene 8.11/9.0 and H4 Codec 1.13/1.14/1.15 Lean-equipped readiness; the input lock is `verification/setups/lean-live-hardening-inputs/input-lock.json` (pinned, 8 entries).

### What is ready, at which level, by which receipt

- lucene-wire-inputs: wire-jars-and-lean at `builds`, by receipt `verification/readiness/receipts/6ccc761fc2f1db639e1bebccd4a76aae0230719b4789723cbf354fdc4dad1e64.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:in-the-loop@c7f85a2b867b8c0d642c5dd4c99cff53c546e90c`, `tool:jdk-21.0.13-9`, `tool:lean-4.36.0`. Job `20261213-053800-lean-live-hardening-lucene-wire-inputs-w-f3207e3e`: recorded-elsewhere.
- codec-seed-inputs: seed-jars-and-lean at `builds`, by receipt `verification/readiness/receipts/8bef26652f00e78c5e17676fd09a25b7e5b0c6116080828ca7f19ecf83ac9754.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:commons-codec@af7b94750e2178b8437d9812b28e36ac87a455f2`, `revision:commons-codec@beafa49f88be397f89b78d125d2c7c52b0114006`, `revision:commons-codec@c89d2af770f05457fbefa5fb4713c888bf177fb2`, `tool:jdk-21.0.13-9`, `tool:lean-4.36.0`. Job `20261213-053800-lean-live-hardening-codec-seed-inputs-se-67bf3789`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. lucene-wire-inputs: Pin Lucene 8.11.0 and 9.0.0 release JARs as digest-verified read-only inputs beside historical control baseline c7f85a2b867b8c0d642c5dd4c99cff53c546e90c rather than fetching Lucene source commits from GitHub By Brief 11 parent (agy gemini-4-neon): Local mirror lucene.git lacks the historical 8.11.0 and 9.0.0 release commits while both original release JARs already exist locally at their exact wire-sequence and physical wire receipt SHA-256 digests; zero external network fetches are needed.

### What a domain agent may and may not rely on

**May rely on:**

- lucene-wire-inputs wire-jars-and-lean: ready at `builds` by receipt `6ccc761fc2f1`: the task ran through with no network on the base and the bundle the receipt names.
- codec-seed-inputs seed-jars-and-lean: ready at `builds` by receipt `8bef26652f00`: the task ran through with no network on the base and the bundle the receipt names.
- lucene-wire-inputs: Pin Lucene 8.11.0 and 9.0.0 release JARs as digest-verified read-only inputs beside historical control baseline c7f85a2b867b8c0d642c5dd4c99cff53c546e90c rather than fetching Lucene source commits from GitHub (Brief 11 parent (agy gemini-4-neon): Local mirror lucene.git lacks the historical 8.11.0 and 9.0.0 release commits while both original release JARs already exist locally at their exact wire-sequence and physical wire receipt SHA-256 digests; zero external network fetches are needed.)

**May not rely on:**

- revision `c7f85a2b867b8c0d642c5dd4c99cff53c546e90c` of in-the-loop is pinned by its id alone: unsigned (no signature).
- revision `beafa49f88be397f89b78d125d2c7c52b0114006` of commons-codec is pinned by its id alone: unsigned (no signature).
- revision `af7b94750e2178b8437d9812b28e36ac87a455f2` of commons-codec is pinned by its id alone: unsigned (no signature).
- revision `c89d2af770f05457fbefa5fb4713c888bf177fb2` of commons-codec is pinned by its id alone: unsigned (no signature).
