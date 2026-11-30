# Setup record of pr-commons-cli-443-4dde07de0306

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-commons-cli-443-4dde07de0306/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-443: original-jars at `builds` (parent `340b50c30ef3774403518e4210c17bbf61572635`, fix `b263d66d990f30200ed9e647f7f227d9db784330`), https://github.com/apache/commons-cli/pull/443. Asked by Proof Workflow domain worker, for want of: The compilation ran, but the resolver on the operating line raised TypeError on a string output declaration. Use its equivalent object form and preserve both prior attempts.
- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/pr-commons-cli-443-4dde07de0306/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-commons-cli-443-4dde07de0306/input-lock.json` (pinned, 4 entries).

### What is ready, at which level, by which receipt

- pr-443: original-jars at `builds`, by receipt `verification/readiness/receipts/ac3ecfb517294e59396f279a488cc0119c525fef4d975c311615b68f332edc6d.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:commons-cli@340b50c30ef3774403518e4210c17bbf61572635`, `revision:commons-cli@b263d66d990f30200ed9e647f7f227d9db784330`, `tool:jdk-21`. Job `20261130-001320-pr-commons-cli-443-4-pr-443-original-jars-652b3c34`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-443: Compile the complete original production source and resources on both pins using the locked JDK 21 and --release 8. Use deterministic archive entries, without a Maven release manifest. By Proof Workflow worker: The changed formatter and its caller need only the JDK. Both offline builds compiled all production classes. The jar and the formatter class are individually hashed, while a published Maven binary would require a separate build correspondence.
- J2. pr-443: Retain the resolver runs that selected an older checkout and then failed on a string output declaration. The passing replacement embeds the readable build script and uses an object output declaration. By Proof Workflow worker: The original source revisions, compiler, task and byte observations remained the same. The third resolution ran offline and fetched zero files.

### What a domain agent may and may not rely on

**May rely on:**

- pr-443 original-jars: ready at `builds` by receipt `ac3ecfb51729`: the task ran through with no network on the base and the bundle the receipt names.
- pr-443: Compile the complete original production source and resources on both pins using the locked JDK 21 and --release 8. Use deterministic archive entries, without a Maven release manifest. (Proof Workflow worker: The changed formatter and its caller need only the JDK. Both offline builds compiled all production classes. The jar and the formatter class are individually hashed, while a published Maven binary would require a separate build correspondence.)

**May not rely on:**

- revision `340b50c30ef3774403518e4210c17bbf61572635` of commons-cli is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `b263d66d990f30200ed9e647f7f227d9db784330` of commons-cli is pinned by its id alone: its signature is missing.
