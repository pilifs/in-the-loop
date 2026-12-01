# Setup record of assembly-spring-boot-51173

## Setup record

Written by `jobs/setup.py record` from `verification/setups/assembly-spring-boot-51173/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/assembly-spring-boot-51173/request.json`, asked by Proof assembly line mixed acceptance; the input lock is `verification/setups/assembly-spring-boot-51173/input-lock.json` (pinned, 3 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-spring-boot-51173-7cb917652171: Carry the original S19 withheld offline smoke-test operation into this mixed run. By Proof assembly line: The pinned pair is unchanged. Receipt be0939a316ce stopped during the external provider discovery in both deployments. A comparable offline provider fixture is missing.

### What a domain agent may and may not rely on

**May rely on:**

Nothing.

**May not rely on:**

- revision `a07c43466b7231a6bd8c84b638ce89fe6b78fcff` of spring-boot is pinned by its id alone: its signature is missing.
- revision `a07c43466b7231a6bd8c84b638ce89fe6b78fcff` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.7.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `d265e67685580d0b417b5bb192af1069eb12c5cf` of spring-boot is pinned by its id alone: its signature is missing.
- revision `d265e67685580d0b417b5bb192af1069eb12c5cf` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.7.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- pr-spring-boot-51173-7cb917652171: Carry the original S19 withheld offline smoke-test operation into this mixed run. (Proof assembly line: The pinned pair is unchanged. Receipt be0939a316ce stopped during the external provider discovery in both deployments. A comparable offline provider fixture is missing.)
