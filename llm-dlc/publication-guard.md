# Disclosure before publication

**Local rehearsal only.** The production Factory and Viewer have not switched. Ordinary deployments retain their existing publication behavior.
Until then an agent [stops a case that might be a security problem](finding-confirmation.md#first-ask-whether-it-could-be-a-security-problem), and the user decides. Do not send sensitive details to a public issue, pull request, queue entry or discussion. No new private contact address has been verified. Arrange a confidential channel with the maintainer before sharing nonpublic details.

## Activation and rollback

Keep all protected output local during the rehearsal.

1. Ship compatible readers, validate both v2 digest inventories and the interop vector, and upgrade every workspace that can send live activity. Keep both sides disabled until independently authorized. The only constructor offered here is the isolated Python rehearsal. A server must supply durable separate custody and an authenticated private rendering process before production can use this protocol.
2. Verify the last public checkpoint against the remote and reconcile the writer journal. Preserve the private line. Do not tag or push its ancestry. Protect all new work from intake onward. Inventory unassigned inputs privately. No historical reclassification or second review session is part of activation.
3. Use a new protected epoch with an empty outbox. Run signing only in the trusted producer. Isolate the ready directory from evidence, staging, raw data, old epochs and credentials. The Viewer collector gets only authorized ready batches. Configure the Viewer's two Workers and private bucket as specified in its operations guide. Provide approved site copy and an eligible featured change. Validate a clean seed and a matching incremental read before selecting the epoch.
4. Rehearse a missing key, stale answer, changed dependency, withdrawal and lost acknowledgement. Check an open page as well as raw data and old direct routes. Require the ordinary checkpoint scan, custody, promotion gate and human selection of a promotion. Keep all enabled paths on the same policy.
5. To roll back, pause detail delivery while preserving the protected marker, public ref, journal, receipt history, sealed files and independent key backup. Leave neutral heartbeats on. Back up with the paused writer's normal procedure and restore paused. Recover keys separately and revalidate the live generation, withdrawals and current remote receipts. If a component has lost its authority, keep details paused. Never point an old exporter or unrestricted writer at the protected scope.

## Boundaries

```mermaid
flowchart LR
    Intake[Brief and case inputs] --> Private[Writer line and private receipts]
    Private --> Jobs[Jobs, continuation, completion]
    Jobs --> Private
    Private --> Reviews[Prepared review and existing confirmation turn]
    Reviews --> Ledger[Disclosure obligations and decisions]
    Ledger -->|Doubt| Inbox[Person-only worklist]
    Inbox -->|Exact decision| Ledger
    Ledger --> Renderer[Private renderer and sealed copies]
    Renderer --> Public[Authorized tree on public parents]
    Public --> Scan[Checkpoint scan and promotion tests]
    Scan --> Verify[Signed output and current decision check]
    Public --> Records[Scoped records and clean seed]
    Records --> Verify
    Renderer --> Trace[Separate trace controls]
    Trace --> Verify
    Verify --> Git[Local remote and CDN stand-ins]
    Verify --> Ready[Ready outbox]
    Private -->|Pooled phase only| Live[Neutral heartbeat]
    Live --> Ready
    Ready --> Viewer[Collector and current Viewer generation]
```

The private writer's acceptance is final for work dependencies. Its job receipts and `--use-result` remain usable immediately. The first plan, notes, generated code, job files, raw results, transcripts, queues, commit messages and metrics have no implicit public path. The private coverage report keeps unassigned paths. A known producer must bind a package to admitted bytes and material dependencies. For ordinary source and documentation, the private renderer's `Guard.independent_source` accepts an exact submission and producer, admitted revision, reviewed path-to-digest map, reason and explicit safety answer. It checks the canonical receipt and every selected blob. Queue phases and case outputs are ineligible for this route. There is no automatic inference of independent authorship. Files shared by packages require all owners. Copies and derivatives must carry the originating unit IDs as dependencies. There is no permission inferred from a path or a clean redaction scan.

[The review producer](tools/finding_disclosure.py) evaluates each claim before collapsing history. It matches the compared-side outcome of the Viewer, including a predicted remaining defect. It checks both sides, the plan, the expected receipt set, controls and the registered output bytes. References use the producer's paths. If Markdown points outside the authorized set it stays private. A current qualification plus a supported safety answer permits routine output. An unresolved question, a repaired parent failure or an unobserved claim alone requires no extra investigation. A Refuted claim also needs the existing bounded confirmation. A failed control needs its fixture checked. A defect classification, disclosure decision and filing choice are independent.

[How to answer in the existing producing turn](#answer-a-disclosure-question). An unsupported, absent or stale answer waits privately for a matching continuation. A new result, assessment or explicit answer wakes maintenance. No background classifier, extra proof run, automatic filing, watcher review or additional agent turn is scheduled. The next eligible session can see outstanding machine work. A changed member never inherits an old authorization.

[Writer maintenance](../factory/landing/writer_effects.py) consumes `disclosure` then `public-projection` separately from admission. Git keeps a private line, a local public representation and its last verified remote boundary. The ledger records their mapping and delivery generations. The public representation may reuse an exact commit whose tree, metadata and sole public parent match. For a mixed or divergent history it makes a fresh commit from authorized blobs and a public parent only. It omits private headers and trailers. An uncheckpointed ancestor that lost permission is discarded before another update. After a public checkpoint, withdrawal can remove content from the current tree but cannot erase earlier copies.

[Sealed packages](tools/publication_guard/vault.py) use Python `cryptography` (rehearsed with 46.0.5), a fresh AES-256-GCM data key, independent wrapping and content nonces, and authenticated unit identity. The restricted copy is separate from the private source of record. A changed or missing package invalidates verification. Only ephemeral private rendering custody is provided here. Ed25519 authorizations bind the exact output hashes, destination, policy, selected dependencies, writer generation, disclosure generation and projected commit. A separate release lock orders final visibility and decisions. Admission and queue locks never surround signing or transfer. Public writers receive no decryption key. A signature alone cannot authorize an outdated or withdrawn selection.

The [Viewer](viewer-export.md#disclosure-rehearsal) can show a cleared change before its Git checkpoint. Links become eligible when their destination is public. Rebuilds start from current visibility, including at a stationary Git pin. The live lane accepts only a reproducible neutral roster and optional minute-level phase and tool type. Private leg identifiers, agent text and expired events do not become public history. The public denominator is published work.

## Answer a disclosure question

This step applies only when the protected writer adds a disclosure question to the prepared case worklist. It is off by default. The writer accepts completed proof work privately while publication waits.

In the existing producing turn, inspect the output list and evidence, including the parent, controls and each compared claim. Could these materials, alone or with what's already public, materially expose users to harm? Use the worklist's `disclosure.answer` object as the template. Keep its schema and inputs digest. Supply a brief private reason and set `decision` to `clear`, `doubt` or `pending`. Use `doubt` for a credible disclosure concern on any outcome. Use `pending` for missing information. An ordinary confirmed bug or disputed interpretation can be safe to disclose.

For each Refuted claim in `checks`, use the same vocabulary. For a failed control, check the fixture first and use `fixture-checked` if that check is complete and safe. Carry the overall doubt separately. Reuse the existing bounded investigation and its reviewed preview, or a current recorded assessment. No new investigation is needed for the other claims. Store the answer outside the checkout in a private folder. Never put its reason in a public proposal, brief or commit.

```sh
python3 llm-dlc/tools/review_candidates.py disclose --case "$case" "$answer"
python3 llm-dlc/tools/review_candidates.py disclose --case "$case" "$answer" --confirmation "$new_local_folder/request.json"
```

Use the second form for a fresh confirmation from this turn. The private writer records this answer independently of recording a finding, deciding to file or granting publication rights. The accepted review wakes the disclosure check even if the agent has finished. When receipts arrive late or the rendering changes, reopen the scoped worklist at the next eligible continuation. Do not start a new session or wait for publication. A person at their own terminal can use `review_candidates.py worklist --disclosure` for human holds and machine waits, with `--all` for settled items. Use `disclosure.py` for exact previews and private actions.

## Private decisions

A person uses the existing worklist in an authorized local context. Keep the response and all previews outside published sessions and checkouts.

```sh
python3 llm-dlc/tools/review_candidates.py worklist --disclosure --all
python3 llm-dlc/tools/disclosure.py preview "$unit" --to "$new_private_folder"
python3 llm-dlc/tools/disclosure.py history "$unit"
python3 llm-dlc/tools/disclosure.py keep "$unit" --generation "$generation" --reason "$reason" --follow-up 2027-01-15
```

The worklist groups decisions by scope and exact unit. Check the contributor list, inputs, paths and hashes, dependencies in both directions, prior exposure, generation, private reason and next action. For example, a missing job receipt waits under machine work. A disputed release with a credible harm concern appears under human decisions. Its mixed trace is a separate dependent package. Releasing the case does not clear that trace.

Use `hold` to raise a concern, `keep` to retain the hold, `coordinate` to record a private follow-up, `release` for this complete unit only or `withdraw` to prohibit it. Substitute the verb in the last command above. A follow-up date only marks the item due in the inbox. No action contacts anyone. New evidence, a later clear answer and the passage of time cannot remove a latched concern. Missing inputs and prohibitions cannot be waived by a release. A withdrawn package stays withdrawn.

If exposure is suspected, freeze the affected output immediately. Preserve the receipts, identify the first exposed representation, pause affected destinations and record the scope privately. Use the existing person-only withdrawal process for a served trace. Check the public tree, archive readback, Viewer epoch, direct URLs, aliases, cache behavior and old links. Privately coordinate next steps with affected maintainers through a verified channel. Never promise retraction from an existing clone or offline client.

## Rehearsal and selection

The watcher's `sync.py writer status` includes a `public` section only on a protected authority. Its `commit` names the local projection, and `boundary` the checkpoint acknowledged by the remote. The top-level commit still names private completed work. In this isolated mode an authorized checkpoint selects `--rev public` and a person's promotion selects `--rev public-develop`. Promotion tests cover the selected public commit. Legacy push and arbitrary private selection are refused. Use the existing scan, test, withdrawal and remote acknowledgement procedures. Never use these selectors to bypass a missing authorization.

Run from the repository root with the normal disk-backed temporary directory. These tests construct synthetic jobs, private manifests and local destinations.

```sh
(cd llm-dlc/tools && python3 -m unittest test_finding_disclosure test_publication_guard test_viewer_disclosure)
python3 lib/tools/test_costs.py run --changed
python3 lib/tools/test_costs.py lint
```

The regression in [test_publication_guard.py](tools/test_publication_guard.py) first demonstrates a replaced draft remaining in ordinary Git ancestry. The protected replay covers a fresh clone, disclosure-only changes at the same pin, missing and conflicting inputs, acknowledgement and hold ordering, a sealed object changed in place, independent trace permission, restoration with separate custody and a promotion to a local bare repository. The promotion fixture stands in for the default test run and external services. The [Viewer transport test](tools/test_viewer_disclosure.py) checks interrupted delivery, old seed rejection, withdrawal and live pooling in both text modes.

To exercise the whole local producer with synthetic markers and retain only its ready batches for an isolated Viewer collector, run the following from the repository root.

```sh
python3 llm-dlc/tools/test_publication_guard.py --rehearse
```

The output names a new private cache folder. It holds a fresh epoch with both lanes, including automatic publication, a simulated exact human release, a local checkpoint link update and a final withdrawal. Read the manifests in lane sequence order. The seed and publisher satisfy the local fixture contract. No real copy, keys, endpoint or human authorization is inherited. The sparse example intentionally omits the production site's editorial inventory. Keep it local.
