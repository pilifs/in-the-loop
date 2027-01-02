# Recover session occurrences across rewrites and silent ends

This private exercise extends the [commit rehearsal](session-commits.md). The
[reader](../build/publication/sessions/session_occurrences.py) has no caller on the live path. Its documents,
identifiers, mappings, counts and answers stay with the local evidence owner. The
[disposable example](../build/publication/sessions/session_occurrence_fixture.py) uses only invented data. It changes
no event declaration, grant, publication rule or dark-run counter.

## Follow one occurrence

The repository and immutable cut event identify an occurrence. A stream can have many
cuts. Equal digests can name different occurrences. A child may appear under different
parents in different preparations. Keep the parent on the membership edge.

1. Keep a separate `Population`. At each complete observation record the input name,
   role, client, original byte count and digest, native descriptor and exact seal.
   Retain earlier original versions, current input positions, raw-only helpers, separate
   outputs and explicit exclusions. Take the file inventory before reconciliation.
   Keep the complete-record boundary separate from the original byte count. The
   current occurrence reports any unsealed suffix in `pendingBytes`. An incomplete
   append alone can leave the same occurrence current.
2. Before writer settlement record the expected cut and parent pairs for each candidate
   from the intended activity and carry set. Bind them to the protected preparation
   identity and the exact request for each attempt. Reconstructing expectations from
   trailers or from the preparation's retained list would hide an omission.
3. After the producer recovers, `freeze` checks the private rows, original chains and
   rendered segments. It compares the preparation, request, candidate, receipt and Git
   ancestry with the [ITL prefix](session-events.md). A merge can satisfy a side
   revision even when its own writer attempt is later refused. Preserve the receipt's
   chosen writer attempt, its source preparation, the journal attempt, its preparation
   and the accepted join separately. Open and private attempts confer no membership.
   For an interrupted preparation superseded before registration, pass only
   `candidate` and `attempt` to `Population.prepare` in place of the request.
   The comparison requires a superseded row, no recorded or retired writer
   request and no Git outcome. It checks other local outcomes against ITL, including
   the absence of an outcome.
4. Keep the form 1 `Pin` outside the copy. It binds the two Git positions, repository,
   journal head, sequence and ordered prefix digest, custody, scanner and disposition
   state, population, independent decisions and supplement. Keep the supplement and
   original prefix byte-for-byte. A missing supplement is a gap even with a complete v1
   prefix. Older v1 readers can still consume their original inputs.
5. Supply `Reader` with the independent pin, a current authority callback, prefix,
   supplement, population, decisions and approved object reader. The disposable
   owner uses `witness` to check the position, current decisions, original and sealed
   custody and local preparation rows at use. A callback which just returns a saved pin
   cannot establish freshness. After a change, freeze and verify a new selection.

`revision` returns the original accepted association, the writer attempt outcomes and
all members. Its `trace` is the existing v1 answer for primary pins. `mapping` gives
all accepted edges by cut, including repeated links to the same revision through
different parents. `occurrence` distinguishes private custody verification from an
ordinary archive permission and receipt, and from public visibility. `releaseDecision`
keeps the independent decision, including explicit pending. A null records its absence.
When the current scanner refuses an old approval, `visibility` is held and
`releaseReason` reports why. A successor has its own cut. The earlier revision keeps
its exact links.

`coverage` includes a separate provider census as of the freeze. Compare its unseen,
missing, truncated, changed, incomplete and owed counts with the verified custody
inventory. Zero counts are omitted. A later scan requires a fresh selection. Missing
required originals still block verification.

This example pays the full cost of checking the journal, sealed segments and original
chains on every authority check. A coverage call includes three checks with the history
reader. Cost grows with the sum of all saved prefix lengths, potentially quadratically
in the number of equal-size appends. In a review example with 25 cuts of a 470 KiB log,
one coverage lookup verified about 17 MiB of rendered data. This is a correctness
comparison for small histories.

## Compare consumers

| Consumer | Exercise and limit |
|---|---|
| [Inventory](session-parity.md) | `inventory` projects providers and unique commit links for the real inventory comparison. The fixture rereads each pinned occurrence. Use `mapping` as the independent expectation for switchover, retaining the parent on each edge. This is a comparison only. |
| [History](session-readers.md) | The existing reader validates all ITL cuts and primary pins and checks the exact approved public receipt. `approved_history` wraps its portable copy in a form 1 envelope with the supplement digest and retained counts per accepted revision. Keep the envelope. The inner `history` object alone cannot answer complete membership questions. |
| [Archive](session-archive.md) | One separately permitted primary uses the actual request, source, lease, transfer, verification, journal receipt and restore against disposable storage. Repeating a verified request sends nothing. The fixture supplies the decision and destination. |
| [Release](session-release.md) | `release_inputs` separates eligible, private, pending and denied occurrences. `release_census` needs separately supplied aliases, approvals and range evidence. `freeze_release` checks the caller's independent digest and calls the existing selector. A read-only adapter enumerates fixture Git history and trailers. There are no jobs or manifests. A simulated public read receipt allows one selected primary in the earlier range. The mixed range blocks. No delivery, route change or promotion runs. |

The current permission rule requires a cut among the original accepted pins. The exercise
tries both ordinary and public requests for the retained parent and child, silent end
and post-commit tail. All eight are refused. Their verified private originals and
sealed observations remain accounted for. The silent end has an independent private
disposition and the tail is pending. Neither has a Git edge. A public neighbor,
parent, shared digest or old representation grants nothing.

Two policy choices remain open. A retained-only occurrence would need a decision on
whether an independently verified supplement may support a separate grant. For an
unbound observation an authority and evidence for each purpose have yet to be named.
Both stay unresolved for transfer. The release selector cannot express a retained-only
obligation under v1. The adapter refuses such a plan even if primary trailers match.

The history reader also vetoes a public address shared with a nonpublic occurrence
of the same session. The protected comparison withholds that address before asking
for a history. It preserves the independent decisions, records `shared address held`
on the affected approval and leaves unrelated sessions readable. This applies to
earlier public targets as well as the captured digest. A helper whose selected parent
is withheld stays withheld.

For switchover, count an unchanged rendering across policy editions as a potential
address collision. Even a separately approved new occurrence cannot clear an old
hold. A pending or private earlier occurrence also blocks the address. The original
and paged readers retain their existing rules. Treating a pending or private alias
differently, or revalidating an old approval under the new policy, needs an explicit
decision before changing eligibility.

## Reproduce the comparison

Use Bash from the checkout root with the local ITL and jj programs already available.
The scratch cache receives only the test timing file. Check both empty listings and
inspect the quick selection before running it. Stop if it includes slower tests.

```bash
umask 077
D=$(mktemp -d "$HOME/.cache/in-the-loop/tmp/occurrence-check-XXXXXXXX")
mkdir -p "$D"/{home,tmp,state,archive,lists,store,cache/in-the-loop,config,data,transfers,journals,remotes}
cp "$HOME/.cache/in-the-loop/python-case-seconds.json" "$D/cache/in-the-loop/"
occurrence_example() {
    python3 lib/tools/experiment.py -- env -i LANG=C.UTF-8 \
        PATH="/usr/bin:/bin:$(dirname "$(command -v jj)"):$(dirname "$(command -v itl)")" \
        HOME="$D/home" TMPDIR="$D/tmp" XDG_STATE_HOME="$D/state" XDG_CACHE_HOME="$D/cache" \
        XDG_CONFIG_HOME="$D/config" XDG_DATA_HOME="$D/data" ITL_WORK_HOME="$D/journals" \
        ITL_ORIGINALS_HOME="$D/archive" ITL_ORIGINALS_CACHE="$D/lists" ITL_ORIGINALS_STORE="dir:$D/store" \
        ITL_ORIGINALS_UPLOAD=manual ITL_TRANSFERS_HOME="$D/transfers" ITL_HOOKS=off ITL_UNDER_TEST=1 \
        GIT_ALLOW_PROTOCOL=file GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_GLOBAL=/dev/null \
        ITL_EVENT_CLI= ITL_EVENT_ATTEMPTS= PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:llm-dlc/tools:lib/tools \
        python3 -B "$@"
}
occurrence_example -m factory.session_occurrence_fixture
occurrence_example lib/tools/test_costs.py run factory/test_session_occurrences.py --dry-run
occurrence_example lib/tools/test_costs.py run factory/test_session_occurrences.py
```

The rewrite retains five members, three of them primary. An earlier accepted revision
contributes one more link. Expect eight cuts, ten original versions, one excluded
consultation, one verified archive receipt and seven without permission. The fixture
removes or replaces an old cut, its membership and its parent in separate disposable
transactions. Reopening the SQLite connection and rebuilding the readers must preserve
the exact revision, grants, mapping and restored bytes. Withdrawal invalidates cached
answers and preserves the separate denial. A new scanner edition yields five successor
cuts and moves no binding. A separate merge checks two accepted attempts, a refused
side request and a superseded preparation.

The [quick tests](test_session_occurrences.py) use hand-counted evidence, an in-memory
journal and writer, and the real capture and recovery code in disposable storage.
The local test doubles omit disk synchronization, Git operations and post-commit work.
The example checks a local restart under the same disposable owner. Process takeover,
a restored host, the large journal format, live source completeness, a whole switchover
and a positive release of retained or unbound occurrences remain outside this check.

## Review checks

Independent review of the first handoff, `4fc84a5214b9`, found these failures before
landing. The disposable comparison exercises each case with invented inputs.
For each row, the linked quick test also ran with the original reader module from
that handoff in a separate interpreter. Each caught its original failure. The same
checks pass with the revised module.

| First observation | Control in the revised comparison |
|---|---|
| A policy change after interruption left a preparation without a request. It blocked every later selection. | Keep the superseded preparation alongside a later accepted merge. |
| A scanner change while one primary was public blocked the selection. | Keep the earlier approval and withhold its objects. Preserve the neighboring denial, ordinary receipt and original membership. Then withdraw the old public grant. |
| A partial last line made the complete observation unreadable. | Verify the complete part and keep four pending bytes in the original. |
| A newly arrived file was absent from the coverage report. | Count four unseen inputs before reconciliation and seven covered afterwards. |
| A portable copy silently omitted the retained links. | Check the supplement digest, zero and two retained edges respectively, and the sole approved object. |
| A replaced local outcome survived a new freeze. | Clearing an accepted outcome stops fresh and cached reads. |
| Undecided and explicitly pending occurrences looked identical. | Inspect both decisions even though both release groups say pending. |

Review of the next handoff, `452b433a9d3c`, identified two more cases in
`6600d03d9d56`. The handoff had added only the links to that fix. Both checks
failed with its original module and passed with the revised projection.

| First observation | Control in the revised comparison |
|---|---|
| A separately approved new edition with unchanged bytes collided with an older hold and prevented all history reads. | Withhold both at the common address and retain the separate decisions and revision links. Removing the older approval or making it private cannot lift the veto. |
| An independently pinned supplement without a holds section or provider census looked complete. | Omit each section in turn. Require a gap even though explicitly empty sections are valid. |

## Protected archive handoff

The [integration failure](../llm-dlc/loops/age-q106-results.md#existing-reader-example)
came from passing a protected source to the plain byte-stream writer. The example
now gives the handle to the [protected writer](../build/publication/sessions/session_archive_source.py).
It checks the exact grant before opening a cursor and checks the owner again at
the conditional write. The handle closes before the journal records the receipt.

On 27 December 2026 the [quick guard](test_session_occurrences.py)
`Local.test_example_transfers_only_the_accepted_occurrence_under_the_write_fence`
ran against the unchanged example at `36a0c52bb1d7`. It alone failed among
20 selected cases when the planner called `seek` on the handle. The same 20
passed after the example changed. The guard appends a later boundary after
acceptance, observes the owner check inside the pointer write and requires one
receipt under the earlier binding. The later boundary stays unauthorized.

The [disposable example](../build/publication/sessions/session_occurrence_fixture.py) also passed with local
Git and ITL. One of eight occurrences had a verified archive receipt and seven
lacked permission. A fresh reader restored the exact accepted occurrence after
reopening custody. The repeated request added no second receipt. The correction
left 13 occurrences and the withdrawal invalidated the cached answer.
