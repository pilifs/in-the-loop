# What the application should be able to build

The useful boundary is who can make a statement true. Git can say which tree landed. The checker can say what it executed. The Java reviewer can say whether that execution settles a particular claim. ITL can carry each fact, join it to the work that preceded it and deliver it to interested code. These responsibilities can live in one process.

## Let applications choose how much to adopt

| Mode | An application might… | A useful ITL capability |
|---|---|---|
| Observe existing work | Keep a build service and import its completed jobs | A checked adapter, original source identity, a resumable import and a history view |
| Record work as it happens | Have its normal CLI or library call emit a domain event when a claim is registered | A small append interface with stable identity, versioned data and references to earlier work |
| React to events | Refresh a view after collection or redact a completed log segment | Optional subscriptions, a recorded request and a visible outcome from an authorized handler |
| Run part of its workflow on ITL | Use a rule to choose which ready job to request next | Explicit inputs, a reproducible decision and a separate executor that reports what happened |

These are composable choices. A project can use the first two indefinitely. A factory can use all four. Keep participation cheap for applications with a working queue, policy engine or data store.

```mermaid
flowchart TD
    A["Agent or human command"] --> B["Application action"]
    B --> C["Fact recorded at source"]
    D["Existing records"] --> E["Import adapter"]
    E --> F["ITL history"]
    C --> F
    F --> G["Session and commit views"]
    F --> H["Application projection"]
    F --> I["Enabled reaction"]
    I --> J["Work requested"]
    J --> K["Authorized handler"]
    K --> L["Outcome recorded"]
    L --> F
```

Reading the history or importing an old archive cannot authorize a handler. A registered reaction needs an explicit execution context and a bounded starting point. Rebuilding the projection runs only the projector. Make that distinction easy for application authors.

## What an ordinary event needs to carry

A developer should be able to tell what happened, who observed it, which instance of the work it concerns, what caused it and where to find permitted details. Keep a stable identity for each occurrence and a version for its meaning. Reuse existing record fields and references wherever they suffice. Large artifacts and private logs can remain in their own stores.

## Three implementation examples

**Estimate test costs.** An agent should still be able to invoke the familiar application interface. [The cost tool](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/lib/tools/test_costs.py) can estimate from past runs without executing a test. Preserve that difference in the event history. A request to refresh costs, an estimate based on earlier measurements and a new measurement mean different things. Give a consumer enough information to display which occurred.

**Queue a brief or request a job.** Record the request and the application's disposition. An accepted request, a cache hit, a reused job, a retry and a new execution are ordinary outcomes. Keep request identity separate from the identity of the work. Preserve the actual job, brief and run IDs. Let a CLI and programmatic caller reach the same recording path. A shell wrapper that misses internal calls leaves a hole.

**Redact a log.** Give the application an ordinary event for an available, bounded input. Let configured code produce a redacted rendition and record the source, selected policy and resulting artifact privately. Keep raw data inside the trusted boundary throughout. A later decision controls release. If the existing [capture path](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/capture_store.py) already redacts before storage, retain that protection and put the observation at the safe boundary. Never delay required redaction to make a cleaner diagram. A reaction can operate on synthetic input or a permitted reference. Rebuilding history must never republish the result.

## Let the first implementation settle these decisions

- **Common vocabulary.** Use existing session, invocation, dependency and commit semantics. Promote a new concept when more than one real use benefits from the same meaning. A Java guard, proof phase or disclosure verdict can remain application-owned.
- **Extension representation.** The [standard v1 extension](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/engine/standard/README.md#stable-inputs) names a topic, a cause and a commitment. It does not supply a readable payload. Specify where permitted application data can be retrieved and decoded, how it is versioned, how a reader follows multiple inputs and what remains visible without its adapter. Avoid a generic engine change for each new event name.
- **Recording boundary.** Prefer the existing authoritative write or a recoverable read from it. Use a durable handoff where needed. Make retries of one source observation converge and let genuinely different attempts remain distinct. Distinguish source position, occurred time, import time and declared causal relationships.
- **Execution boundary.** Preserve the current owner of each side effect unless deliberately moving that behavior inside the disposable integration. Record why a handler ran, which input it used and the outcome. An operator or application installs the handler. Event payloads cannot introduce executable code or grant permission to act.
- **Author experience.** Show an agent where to add one application event, supply a payload, connect it to earlier records, subscribe a local handler and render its outcome. Use supported language interfaces and ordinary files. Favor a small working example over a new workflow language.

A useful test of flexibility is a local documentation build. Let a document-specific event trigger a word-count refresh. Reuse ITL history, skip Java phases entirely and keep the build under the application's control. This can be a tiny example in the same checkout.
