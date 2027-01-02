# Rehearse moving session custody out of Git

**Production stays on the existing owners.** This tool takes only a case name. It creates
invented inputs and local destinations. It cannot activate a service, point at an installation,
bind a Worker, set a threshold or retire a file. See the [results and gaps](../llm-dlc/loops/age-q106-results.md).
A decision to rehearse never authorizes a switch.

## Repeat the rehearsal

Use the existing checkout and tools. The limiter runs outside the clean environment to
obtain its systemd scope. Every client in the exercise runs inside it. Check both empty
lists before beginning. Do not supply a host archive, endpoint, credential, existing
session or replacement evidence.

```bash
(
    set -eu
    umask 077
    mkdir -p "$HOME/.cache/in-the-loop/tmp"
    d=$(mktemp -d "$HOME/.cache/in-the-loop/tmp/session-cutover.XXXXXXXX")
    mkdir -p "$d/tmp"
    tools="/usr/bin:/bin:$(dirname "$(command -v jj)"):$(dirname "$(command -v itl)"):$(dirname "$(command -v node)")"
    cutover_trial() {
        python3 lib/tools/experiment.py -- env -i LANG=C.UTF-8 PATH="$tools" \
            HOME="$d/home" TMPDIR="$d/tmp" XDG_CACHE_HOME="$d/cache" XDG_STATE_HOME="$d/state" \
            XDG_CONFIG_HOME="$d/config" XDG_DATA_HOME="$d/data" GIT_CONFIG_GLOBAL=/dev/null \
            GIT_CONFIG_NOSYSTEM=1 GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0 \
            ITL_WORK_HOME="$d/journals" ITL_TRANSFERS_HOME="$d/transfers" ITL_HOOKS=off \
            ITL_ORIGINALS_HOME="$d/archive" ITL_ORIGINALS_CACHE="$d/lists" \
            ITL_ORIGINALS_STORE="dir:$d/store" ITL_ORIGINALS_OFF=1 python3 -B "$@"
    }
    cutover_trial -c 'import factory, artifacts
for role in ("ordinary", "restricted"):
    rows = list(artifacts.store_for(role).list(""))
    assert not rows
    print(role, rows)'
    cutover_trial -m factory.session_cutover_trial full
)
```

The [entry point](../build/publication/sessions/session_cutover_trial.py) returns aggregate JSON. The `full` case also
checks the mixed Q105 release. For a narrower observation use `providers`, `import`,
`before`, `after`, `readers` or `retirement`. The `release` case runs all prerequisites
and prints just the serving result. Every run starts over. Exit zero describes a
successful exercise including the intended refusals. A failed or incomplete exercise
leaves the corresponding step paused. No result is an authorization.

## Decide separately at each boundary

Use the following checklist for an operator review. It describes the evidence a future
implementation must provide. Only Filip chooses thresholds and authorizes each
ownership change. Publication and physical retirement require their own decisions.

1. **Freeze the evidence.** Have the current owners attest the exact Git range, tested
   tip, writer journal, request backlog, provider and workspace positions, original
   receipts, applicable policies, denials, release obligations and all five store identities
   and generations. Keep the authenticated export digest and the journal position outside
   the receiver. Record missing, truncated, reference-only and unadmitted inputs explicitly.
   An old URL or listing cannot supply a missing backup. Keep raw helpers and private
   aliases under restricted custody.
2. **Import behind a closed reader.** Use the [independent inventory](session-parity.md),
   with all corrections, withdrawals, restrictions and workspaces first. Keep original
   locator and receipt scope. Preserve child relationships and every historical binding.
   Check each batch against the trusted prefix on resume. Use the
   [continuation position](session-continuation.md) to verify new appends and stop on
   replacement, missing history, a failed copy or exhausted scratch. Under the owner
   fence take the final cutoff, reconcile every source and catch up to zero lag.
   Recheck the same cutoff after building the view. Keep any unsupported format closed.
3. **Compare without effects.** Independently inventory actual inputs, destinations and
   accepted and refused attempts. Replay the session facts separately. Compare exact
   occurrences, parent edges, pins, effect scope, decision and outstanding state in
   both directions. Record missing inputs, lag, duplicate or extra evidence, and each
   correction separately. A mismatch requires classification and a new clean observation.
   A replayed sample receives no extra credit. Do not change the landing comparison.
4. **Move private capture, then transfer.** First prove an empty-authority restore.
   Pause the outgoing writer before draining. Reconcile each uncertain outcome against
   its exact destination, reusing its request ID. Verify current permissions at actual
   use, the [source fence](session-archive.md) and the independent
   [store comparison](session-store-parity.md). Fence the old stream lease.
   Verify restricted originals, ordinary originals and dedicated private sessions
   independently. Old receipts stay scoped to their original store. Keep the old
   serving origin active while release writes that cannot read new cuts stay paused.
   The [transport checks](session-r2.md) remain prerequisites for hosted use.
5. **Prove mixed reads before moving commits.** Compare the [supplement](session-occurrences.md)
   and [history](session-readers.md) with the independent range. Include rewrites,
   parent and child links, shared addresses, silent ends and pending tails. Resolve
   an old obligation only through its original receipt. Require a verified request and
   exact destination for an event cut. Test denial even when identical bytes exist
   elsewhere. Pause unsupported actions. Verify the authored tree and retain the
   exact first event-only tip outside the receiver.
6. **Transfer ownership once.** For each stage persist a unique intent with expected
   epoch, target, tip, obligations and evidence digest. Confirm that upstream roles
   are compatible. Under the pause, recheck the destination and approval after every
   wait and at the final write. Read back the resulting epoch and receipt before
   enabling the owner. On a lost reply, inspect the same intent. A failed or stale
   attempt stays paused. Replacing it needs fresh authorization and a new ID naming
   the pending operation. Never briefly unpause the outgoing owner.
7. **Stage serving separately.** Start with no route, preview, public bucket access
   or production binding. Freeze the approved historical set from release evidence and
   current restrictions, independent of the old listing. Incremental staging may use
   only exact cleared representations. Fence both stores on a new denial immediately.
   Track removal, purge and readback to completion. A hold, unknown or missing
   approval blocks advancement. Verify logical names and physical inventories both
   ways, decoded bytes and exact approved encodings. The [release exercise](session-release.md)
   separates direct readback from Worker receipts.
8. **Change serving only with separate approval.** Pause new publish writes, reconcile
   in-flight work, keep accepting denials, then reseal the selection. Bind upload,
   readback, takedown, retry and Worker to the same new epoch. Retest all approved
   and denied addresses with clean and warm caches, including aliases and delayed
   fills. Keep URLs stable. Reject redirects, fallback, disagreement or stale serving
   receipts. Require independent Security review of scope, denial propagation, cache
   races and the approval evidence.
9. **Recover or roll back.** Restore to an empty, paused authority using the keeper's
   pins. Check the [Git, ITL and custody boundary](session-owner.md), both segment
   indexes including their blobs, original chains, policy history, private references,
   fences, pending intents, decision and withdrawal history and destination-specific
   receipts. Rebuild disposable views. Fence a surviving former owner. If copying off
   the machine is forbidden, keep recovery local and record the unverified disaster
   recovery gap. After the first event-only commit, use only a compatible implementation
   at that same accepted tip. Reconcile later writes and all denials at the rollback
   target, purge and verify it before moving back. A stale copy stays disconnected.
10. **Inventory retirement separately.** Compare all issued references, retained
    manifests and pages, old gzip paths, spool, checkout links, backups and immutable
    versions. Account by device and inode as well as apparent length. Prove restore
    independently after cache eviction, then demonstrate reactivation. Preserve
    unrelated objects, unique blocks and unresolved obligations. A future physical
    retirement requires complete coverage, independent restore, zero pending work and
    Filip's separate approval for the identified objects. Keep the
    [recording hooks](../verification/findings.md#vf-145-the-old-recording-hooks-stay-until-this-repository-has-fully-moved-to-itl-agents) through recorder coverage
    and confirmation. Keep the [helper fallback](../verification/findings.md#vf-147-the-logs-of-codex-helper-agents-are-not-published)
    through its own coverage check and disclosure decision.

## Proposed live minimum for Filip to review

Start a separate session period whenever the relevant form, code, policy or decision rules
change. Record provider, role, effect type, scope and final status. Count each lifecycle
and successive append once. A missing interval, unknown effect or unclassified difference
cannot count. Require zero unresolved differences and zero lag at the frozen cutoff.

- For each active capture provider, require **three complete lifecycles**, each with an
  initial cut and at least **two successive appends**. Include normal completion,
  resumption and an independently found silent end. Exercise a co-active pair and
  every supported child, helper and private-only role. For each offline-only provider
  use three independently validated checkpoint sequences and verify no enrollment.
- For each applicable provider and effect, require **two independent complete outcomes**
  covering private restore, accepted binding, rejected or superseded intent, mixed
  read and same-request retry. Include one recovery after owner loss and one
  correction under a changed decision. An inapplicable action needs an explicit
  coverage decision. Do not turn a private-only role into a publication requirement.
- Publication additionally requires **every eligible historical identity** and **every
  denied alias** at each proposed destination, with direct and cold/warm serving
  proof, late withdrawal, failed purge and rollback after drift. Require a separate
  approval of the serving change. No sampling threshold replaces that inventory.

These are proposed scenario minimums to expose different failure boundaries. The current
200-landing and two-brief gate retains its own rules and contributes no session evidence.
Live session counts remain pending.
