# Rehearse a commit against an exact session cut

The [example](../build/publication/sessions/session_commit_fixture.py) selects the [isolated adapter](../build/publication/sessions/session_commits.py).
There is no command, setting, hook or live journal that selects it. Ordinary `sync.py commit` still
uses manifests. The existing admission, outbound, archive and release checks stay in force.

Run the quick selection with `python3 factory test run factory/test_session_commits.py`. The
[tests](test_session_commits.py) use synthetic sessions, an empty private directory store, a fresh
Git and jj checkout and a disposable [ITL journal](session-events.md). They stop at the local
boundary. No real session, endpoint, store credential or publication is needed.

## Capture boundary

A single owner serializes capture, preparation and recovery. The [provider adapter](../build/publication/sessions/session_sources.py)
takes an explicit fixture workspace, native client directories and the excluded consultations.
It uses the Claude project directory, the Codex rollout header and both Antigravity parent
relations. An input outside the declared workspace or under its scratch directory cannot become
an activity of that workspace. Give each checkout its own owner. The fixture uses `.scratch`
for scratch, with synthetic identities and explicit consultation exclusions.

- `prompt(session)` records local activity. It confers no maker or reading authority.
  `reconcile()` enumerates provider files independently, including non-committers, children and
  silent ends. The application supplies the wakeups. There is no background service here.
  `coverage()` checks the files against the stored originals. A missing indexed child or
  unreadable inventory stops the check. A shortened source stays a gap. Preserve the last good
  input until its continuity can be established.
- `reconcile(producer=...)` takes the identified producer and the other registered sessions
  still within the writer's activity window. It includes their child logs. Codex helpers and
  separate tool outputs go only to private original custody. A child cannot substitute for a
  missing main log. A missing previously observed child blocks preparation.
- `offline(prefix)` uses one validated Pi or OpenCode checkpoint, the native projection and a
  separate segment store. It never discovers siblings, advances an activity or supplies a
  publication grant. A later append beyond that prefix stays outside it.
- The existing [segment store](../llm-dlc/tools/capture_store.py) reads the whole mutable input
  and verifies the old prefix, including an incomplete tail. Identity, length and timestamp alone
  cannot establish continuity. The provider's last complete safe record fixes the cut. Only
  private custody retains pending bytes. A stable prefix can reuse redacted segments. A
  changed provider interpretation can require a new pass. Each new variant uses the
  [record qualifier](../build/publication/sessions/session_records.py). A new policy edition invalidates the durable
  scanner identity, even on rollback. Supply the current effective policy and complete
  dispositions from a trusted authority. A published cut requiring different bytes needs
  [separate correction review](session-redaction.md).
- The activity set, file stamps and authority must still agree at the end of capture. Stage the
  complete set of facts and coverage positions in a single private transaction. A failed batch
  can leave private original bytes or reusable segments. It cannot enqueue a partial set of
  observations. A missed original is recorded for retry and reported separately. An appended
  file can supply the exact missing prefix. An overwritten original may be unrecoverable.

## Prepare and reconcile

1. Freeze a Git snapshot. `prepare(snapshot, producer, ...)` uses the writer's selection,
   partial merge, conflict, change note and candidate pinning code. For an ordinary plain
   commit it reads the frozen message. An edit after the snapshot remains in the checkout.
   The isolated callback supplies small `LLM-Trace` trailers over complete uncompressed redacted
   JSONL. It writes no manifests, logs, summaries, metrics or session indexes to the tree.
   Handwritten notes remain authored files. Existing generated history stays at its old pin.
2. Save the exact revision, ordered parents, change, policy, main and child occurrences,
   submitted paths and private maker evidence outside Git before registering the request.
   The ITL activity aliases make no claim of authorship. Only the private writer evidence
   names the producer. A rewrite retaining earlier trailers supplies `carry` with the exact
   earlier revision. Session v1 allows one primary pin per stream. Additional occurrences and
   their children are in the protected preparation's `retained` set. Consumers must read
   those alongside the primary set. Missing evidence blocks.
3. `private=True` leaves a prepared candidate. A separate `submit_prepared` requests a
   particular revision against the current fixture line. The synthetic writer decides
   `admit(attempt)`. The real scope, policy, conflict, outgoing scan and custody checks run
   against the fixture. The in-memory binding lookup supplies the writer's trailer validator
   with only the pinned occurrences. The fixture has no decision files or delegation and
   refuses an attempt to add them. Run records use the [ordinary warning and retry path](../llm-dlc/loops/zip-9-results.md#run-records-are-archived-right-after-the-commit).
4. After interruption call `recover()`. This can finish registration of an already durable
   preparation. It never asks for admission. A refusal requires a new attempt. Before a
   durable answer an open attempt stays open. A matching Git receipt and its journal ancestry
   establish the outcome. Check every incoming revision across all parents. The receipt of
   the merge can establish that a private member was satisfied. It does not invent a separate
   landing of that member. Unsent rows retain their event IDs. Repeating the join or delivering
   an already satisfied request keeps a single accepted association per revision.
5. The writer's decision grants no access. A separate authorized [archive service](session-archive.md)
   with a current ordinary request can use `archive_source` after checking the pinned prefix.
   Transfer and readback happen outside commit preparation. A verified request needs no
   second send. Readers and publication still require their own evidence.

## Recovery limits

Retain the writer's Git objects, refs and journal, the matching ITL prefix, private
`custody.sqlite`, all segment descriptors, indexes and objects, offline checkpoints, policy and
alias history, and the original archive together. Restore a consistent cut before replay.
The private database includes per-attempt evidence and original byte segments. Treat it as
restricted. Never publish it or rebuild a missing preparation from a newer session head.

The fixture proves restart from saved local records within one disposable environment. It
does not establish live collector coverage, host-loss recovery, distributed locking or
performance on real histories. A separate, equally disposable [owner facility](session-owner.md)
reopens this state in a fresh process, fences a former owner and restores a snapshot. The [bounded journal limits](session-events.md#backup-and-limits)
apply. Verify private storage durability, the reader's handling of retained occurrences, the
real maker mapping, all releases and recovery before considering any activation. The current
writer remains responsible for every live commit.

## Recovery checks

Review caught two failures in the first rehearsal handoff, `a4523b7022c9`, before it reached the
writer line at `036075e72624`. Both failures were reproduced with invented inputs in disposable checkouts.

- Git could accept a merge with an ordinary side request, but recovery required a private
  request for every side parent. A request already rejected by Git could also slip through
  admission before ITL saw its refusal. Both cases stopped replay at the same missing parent.
- An interruption just before or after recording a request left no local acknowledgment.
  A policy change then stopped recovery of a newer landing. Even a previously accepted
  request could no longer be returned by its original ID.

The [recovery tests](test_session_commits.py) varied the status of the same side branch and
moved the policy on both sides of the durable writer step. Run `e4082e3a68e1415d89d32836e4822813`
failed all four checks on the original implementation. All four passed in
`b81e2ff25aec46f6b0897f1aa4d806f0` after the repair.

Admission now checks Git for a refusal before choosing a member and saves the chosen
preparation in its receipt. An ordinary side request can receive a later refusal in its own
right. Its membership through the merge has a separate attempt identity tied to that receipt.
Only one accepted association results. A durable writer request is verified with historical
evidence. A superseded policy stops an unsent intent without creating a writer request or a
refusal. A new delivery can capture the same snapshot under the current policy.
