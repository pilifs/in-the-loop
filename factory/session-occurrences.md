# Recover session occurrences across rewrites and silent ends

This private exercise extends the [commit rehearsal](session-commits.md). The
[reader](services/session_occurrences.py) has no caller on the live path. Its documents,
identifiers, mappings, counts and answers stay with the local evidence owner. The
[disposable example](session_occurrence_fixture.py) uses only invented data. It changes
no event declaration, grant, publication rule or dark-run counter.

## Follow one occurrence

The repository and immutable cut event identify an occurrence. A stream can have many
cuts. Equal digests can name different occurrences. A child may appear under different
parents in different preparations. Keep the parent on the membership edge.

1. Keep a separate `Population`. At each complete observation record the input name,
   role, client, original byte count and digest, native descriptor and exact seal.
   Retain earlier original versions, current input positions, raw-only helpers, separate
   outputs and explicit exclusions. Take the file inventory before reconciliation.
   Partial records are outside this complete-input example.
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
ordinary archive permission and receipt, and from public visibility. A successor has
its own cut. The earlier revision keeps its exact links.

## Compare consumers

| Consumer | Exercise and limit |
|---|---|
| [Inventory](session-parity.md) | `inventory` projects providers and unique commit links for the real inventory comparison. The fixture rereads each pinned occurrence. Use `mapping` as the independent expectation for switchover, retaining the parent on each edge. This is a comparison only. |
| [History](session-readers.md) | The existing reader validates all ITL cuts and primary pins and checks the exact approved public receipt. `approved_history` reads the approved objects through that reader. Only the protected supplement supplies retained links. |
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
cuts and moves no binding. A separate merge checks two accepted attempts and one
refused side request.

The [quick tests](test_session_occurrences.py) use hand-counted in-memory evidence.
The example checks a local restart under the same disposable owner. Process takeover,
a restored host, the large journal format, live source completeness, a whole switchover
and a positive release of retained or unbound occurrences remain outside this check.
