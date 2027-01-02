# Private pairs board

The board is a read-only observation of the [pairs desk](../../factory/pairs.md#read-the-advisors-overview).
A match describes what active assignments reported. It establishes no verdict, permission to land,
test result, watcher status or client availability. The normal desk and writer do not consult the board.

## Before any live use

This feature is off by default. Keep using invented data until both owners accept the
[Pairs v2 release](../../factory/contracts/README.md), an independent review is complete
and the operator explicitly authorizes activation. Run the following checks from the
integration checkout. They touch only the contract fixtures. The offline checker needs jsonschema 4.

```sh
sha256sum --check factory/contracts/pairs_board_v2.sha256
(cd factory/contracts/pairs_board_v2 && sha256sum --check SHA256SUMS && python3 -B check.py)
```

The SHA-256 of `SHA256SUMS` must match the viewer's pin,
`a27aba7275fe8183cd031159e1414c2f829cd587b0c9d2fc3df6ad3cd9477690`.
A mismatch stops adoption. The [v1 snapshot](../../factory/contracts/pairs_board_v1/README.md) is frozen.
This provider serves only v2. An old permit or stored board cannot be reused. Keep the listener off
until the viewer supports the v2 route, envelopes, round fields and evidence rules.

The reader accepts a loose writer baseline or one in a Git packed-refs file up to 256 MiB.
For a packed baseline it remembers the byte offset keyed by file identity and reads the actual
record at every check. A repack makes it locate the record again.

* Use an integrated Linux checkout with its own `.git` directory, a checked ITL work journal,
  the writer and the same local account and state home used for the [operational store](README.md).
  Setup and repair are separate operator actions. Check `python3 factory store status` and the existing
  [journal setup](../../factory/pairs.md#enable-the-shared-journal) first. Initialize a missing store only if
  the operator has chosen to do so. Never initialize a second journal to clear an error.
* **Audience.** The Unix socket checks for the same user. The approved viewer runs on loopback
  with **no sign-in**. Other accounts on this computer can open the page. Never tunnel the HTTP
  port or expose the socket to another account.
* **Holds.** This installation uses `--kept independent`. A permanently kept case can coexist
  with this board of typed pair metadata. Pending, malformed or unverifiable decisions still
  refuse the whole board. A change of policy or hold state requires a new observation.
  Omitting the option selects the stricter default and blocks even permanently kept cases.
* **Names.** The [approved list](pairs_board.py) matches the team and participant exactly,
  regardless of which partner builds. Only a listed team's own numbered rounds appear by name,
  for example `ink-6`. Use a positive decimal number of at most six digits without leading zeros.
  Other rounds and seats get neutral labels, as do all phases. Names and revision aliases are
  display hints. Never use one as a Git target. Nothing copies actor IDs, workspaces, reports or
  advice. Changing the list or round rule invalidates the permit. Grant again after approval and
  publish a new observation to start a fresh epoch.

| Team | Participants | Team | Participants |
|---|---|---|---|
| age | AGE, ad-r, ag-r | merge | PRF, pr-r |
| ask | SET, se-r | oco | OCO, oc-r |
| axe | AXE, ax-r | prf | PRF, pr-r |
| door | INK, in-r | set | SET, se-r |
| ink | INK, in-r | sha | SHA, sh-r |
| jet | JET, je-r | spy | SPY, sp-r |
| lab | LAB, la-r | zip | ZIP, zi-r |
| mat | MAT, ma-r | | |

## Rehearse with invented data

The [test controller](../../factory/test_pairs_viewer.py) needs Linux, Git, curl, an existing ITL
reader and the [v2 checker's dependencies](../../factory/contracts/README.md). Supply a private
directory of synthetic JSON successes outside the contract. Each file starts with a
distinct scene ID such as `S3-worker-closed.json`. Use S1 through S4 for a match, a
writer-only acceptance, worker closure and both closures. R1–R5 and G1–G6 are optional
independent cases. Other numbered stories can be supplied for the interactive trial.

```sh
python3 -B -m factory.test_pairs_viewer --scenes "$SCENES"
python3 -B -m factory.test_pairs_viewer --scenes "$SCENES" --group R
python3 -B -m factory.test_pairs_viewer --scenes "$SCENES" --group G
```

Each invocation makes an isolated Git installation, writer, work journal, state home and
socket under a temporary home in `~/.cache/in-the-loop`. Only the fixture grant is used.
The controller checks the real CLI and Unix socket against a stable publication and the
pinned reader. It replaces the fixture scope, epoch, publication number and validity window
at publication time. GET never advances a scene. The default trial checks both refusal
states, a new epoch after regrant and a listener restart without permission. Each independent
case gets a fresh epoch. The output lists socket milliseconds, source age in milliseconds
(zero for refusals) and response bytes by state, plus publication delays and child costs.

For a joint trial, add `--endpoint "$PRIVATE/new.json"` with a dedicated 0700 directory and
an unused filename. The temporary file gives the viewer owner only the socket and synthetic
scope. Keep these values out of reports. Use an isolated viewer on a free test port other
than 4680. Start withheld. Type `allow` for unavailable, then one scene ID per line.
Wait for a poll after each step. Use `fresh S3`, `deny`, `allow`, then `S3` to check clearing
and recovery. Deny first, wait for clearing, stop the viewer and type `stop`. The controller
refuses access before stopping the listener and removes its own trial. A failed comparison
ends the trial. Start over with a new fixture. Never repair it with operational data.

During a trial, `stop-listener` and `start-listener` keep the same socket path and store.
Use `check` to read the current state without publishing. With a valid grant, `rebuild` retires
the old publication. Send a scene ID to publish again. For `NAME.json` the controller writes
one JSON line per step to a new, private `NAME.steps` alongside it. Compare the step, version,
state and first 16 hex digits of SHA-256 over the parsed CLI JSON serialized with sorted keys
and compact separators. Refusals have no version. A stopped listener has no digest. Remove
the step file after both sides have compared it.

Run `python3 -B -m factory.test_pairs_viewer --capture` separately. It uses no scene files.
It compares an empty and a populated work journal through the real capture child. A rebuild
must retire the old observation. The controller checks a fresh epoch on capture and the first
new publication from a foreground follower. The reported headroom subtracts 20 seconds
and the time of the first observed replacement from the previous expiry. This is a lower bound
because publication finished before the read. It measures startup. A steady-state interval requires two scheduled starts.

A second synthetic listener occupies its own eight slots while the first reads and the
ingester publishes. The trial reverses the two guards and checks each result. The same user
can reach both sockets. A separate socket isolates capacity but cannot authenticate an
application. The trial denies access, stops its own children and checks the direct terminal
without a store. A change to the copied provider must require a Pairs follower restart.

## Authorize and start

These are proposed operator steps after approval. Generate a fresh scope once per installation
and view. Retain it out of band for both processes across restarts and rebuilds. A scope is a
32-character lower-case hex ID. It conveys no authority.

```sh
PAIRS_SCOPE=$(python3 -c 'import secrets; print(secrets.token_hex(16))')
PAIRS_SOCKET="$HOME/.cache/in-the-loop/pairs-provider/board.sock"
mkdir -m 700 "$(dirname "$PAIRS_SOCKET")"
python3 factory store pairs-access allow --audience loopback --scope "$PAIRS_SCOPE" --kept independent
python3 factory store ingest --pairs
python3 factory store pairs
```

Use an ordinary operator terminal for the loopback permit. A separate `--audience fixture` permit
is limited to synthetic checkout and state directories under `~/.cache/in-the-loop/`. Do not copy
a permit or publication digest into another installation. Each grant invalidates the old grant.
The command writes a private setting next to the database. It starts no process.

Start the following in **separate terminals**, setting the same socket path. If a follower already
runs, arrange for that owner to add `--pairs` or declare `"pairs"` alongside the existing
`sources` in `.itl/operational-store.toml` and restart it. Keep all its other requested sources.
Only one ingester can run at a time.

```sh
python3 factory store ingest --pairs --follow
python3 factory store serve-pairs --socket "$PAIRS_SOCKET"
```

The directory must be dedicated, outside the store and checkout, with no symlink in the path.
Use an absolute path of at most 107 filesystem bytes. The listener creates a 0600 socket and a
reserved hard link, `.pairs-provider.sock`. Leave both in place after a crash for the next start.
A conflicting listener or unrelated file requires investigation. Never remove it automatically.

Start the separate viewer in its own directory with the identical `PAIRS_SOCKET`, `PAIRS_SCOPE`
and a free loopback port. The viewer owner controls this step. Its live command rebuilds the viewer,
so use a separate copy if another viewer already runs. Never use fixture mode to check a live socket.

## Check, refuse and recover

Use `python3 factory store compare --pairs` to check the permitted observation against
`python3 factory pairs updates`. This command only reads. It compares the two source pins
and checks the publication and permission again after the terminal read. It prints counts,
including a separate count of rounds with no open editor. Support-only rounds and recently
closed rounds are outside the terminal's selection.

* `agrees` means the open editor rounds, labels, editor counts, approved names, review states
  and shared handoff and integration facts match. Neutral labels do not verify identities.
* `different` reports missing, extra or differing rounds at the same positions. Inspect both views.
* `check` means the shared facts match but the terminal has a concern. Use `python3 factory pairs updates`
  to see why. The count of concerns also appears alongside any differences.
* `moved` means the pins or publication changed. Wait for a fresh observation and compare again.
* `reading` means the follower is checking the history. Wait for it to finish.
* `incomplete`, `unavailable` or `withheld` means the evidence does not support a comparison.
  Check the terminal and access decision. Only `agrees` exits zero.

```sh
python3 factory store pairs
curl --max-time 2 --silent --show-error --output /dev/null --dump-header - \
  --unix-socket "$PAIRS_SOCKET" http://pairs/v2/pairs
python3 factory store pairs-access deny
python3 factory store pairs
```

The first command prints the permitted scope, epoch, version, UTC millisecond timestamps, `workPin`
and `writerPin`. Compare both pins against **Source pins** in a round's details on the visible page.
Compare the same epoch and version. If publication intervenes, check again. A writer-only change can
move integration independently of the work journal. A missing writer can leave verified work visible
as partial. `store pairs --json` returns the complete guarded document. Do not log its contents.

Denial takes effect on the next guarded request. An already open page learns of it at the next
poll. A healthy visible page polls about every 15 seconds. Hidden pages clear. A 403 shows Withheld.
A missing, failed or expired observation returns 503 and shows Unavailable. Both responses clear
the former display. A stopped provider has the same visible effect as unavailability. Retry waits
grow to 60 seconds. The page also clears locally at expiry, including while waiting on a request.

To restore permission, repeat the `allow` command with the **saved** scope and approved hold setting.
Wait for the next follower observation or, if it is stopped, run `python3 factory store ingest --pairs`.
Check `python3 factory store pairs` again. A service restart alone cannot restore permission or
publish a new version. Stop the provider with Ctrl-C or SIGTERM and the foreground follower with
Ctrl-C. The viewer is separate. Refuse access first when decommissioning.
On a normal stop the provider prints aggregate counts, response bytes and elapsed microseconds.
It keeps no request details and never logs a board.

## Freshness and limits

The follower targets a new observation every 15 seconds, including between events during
the catch-up of the writer and of the briefing. An individual operation that blocks the writer can still interrupt that schedule.
Its single child has ten seconds to read the desk
inputs without a store writer handle. A completed observation can wait for other work until it is
25 seconds old. If the journal or the line moves meanwhile, the reader retries the observation up to four times
within its ten seconds. A failed capture gets one early retry after about two seconds. The owner publishes
a complete version in one SQLite transaction,
with an independent digest to reject a database-only rollback. The sole store writer reserves
`pairs-published.next` beside `pairs-published` in the private state directory. A sudden stop
can leave one unfinished file there. The next witness update discards whatever lies at that
name, unread. Readers ignore it. Other temporary files may belong to concurrent writers
and are left alone. Never restore a prior permit or
digest together with old data. After restoring a backup keep the viewer disconnected, issue a new
grant and [rebuild](README.md#recover-and-verify) before serving. Do not resurrect a retired epoch.

Validity starts before source verification and lasts at most 60 seconds, bounded by the configured
age. A future observation or one with fewer than 20 seconds remaining is unavailable. Use the
default 60 seconds for service. A setting below 35 seconds leaves a gap between normal refreshes.
A stale or unreadable
work journal cannot establish an empty board. The provider includes all open rounds then up to
eight recent closures. It refuses overflow above 64 open rounds, 12 seats or 48 actions per round,
999999 per count or 262144 bytes in total. Reusing seat names cannot bypass the seat limit.
Running the desk by hand and repairing a source remain separate operations.

## While reading a long history

The reader checks its time between batches. About halfway to the ten-second deadline it can
stop paging and use the remaining time to validate and save the covered events. Separate
event types can be on different pages. Only the range covered by all of them is retained.
The follower continues automatically. If a one-shot `store ingest --pairs` says `pairs-reading`,
start the usual follower or repeat the one-shot with the follower stopped.

During recovery `python3 factory store pairs` reports `still reading` and exits 3.
The v2 JSON remains `unavailable`. A guarded HTTP 503 with `Pairs-Progress: reading` means
the page should clear all board data and show “Still reading”. Consumers that ignore this header
show the usual unavailable state. Refusal wins over progress. A progress indication expires
after 30 seconds without another attempt or checkpoint.

An unfinished read has no board fragments and consumes no publication version.
Reports can arrive during a read or between attempts. The reader continues from the
last covered pair event and includes later reports in the next observation. A change
of owner without a new event also preserves progress.

A restored journal, a missing or changed last event, a new pair event inside the
covered range, changed reader code, a different installed `itl` or damaged saved data
force a new start. The final attempt rechecks
the source and all mutable evidence before publishing. The reader tries to finish a
suffix of at most one page without pausing.

## Restart with the same store

Keep the existing commands, grant and viewer scope. The first successful observation with pair
events adds a private `pair_checkpoint` table in the same SQLite database. It reads the whole
history once. Subsequent starts, including one-shot ingestion, can resume from the last checked
pair event. A code update can still require restarting the follower in its terminal.

The [checkpoint](pairs_checkpoint.py) contains the journal position and the immutable fields
[selected from pair events](../orchestration/pairs/pair_evidence.py). These include internal names,
revisions and opaque owner and topic keys. They exclude raw events, advice text, reports,
current bindings and writer receipts. Keep the database and sidecars private. The reader
passes back just the new facts. The ingester commits them with the board and binds their
digest to the independent publication witness. The socket never reads the checkpoint.

The journal appends in place. Restore replaces the directory and its files. The reader pins
the directory, checks the identity of the journal files and rechecks the last pair event.
It checks that no pair event appeared among previously observed unrelated events. A new grant or
a changed hold starts a new epoch and keeps the checkpoint, because neither changes a recorded
event. These need a full read of the history

* a missing or damaged checkpoint, or one whose last event is no longer in the journal,
* a rebuild of the store, or a restored journal, which still needs a fresh grant too,
* a replaced `itl`, or a landing that changes how a fact is selected from an event. The reader
  notices the second by [the code itself](pairs_capture.py), so nobody has to raise a version.

Never delete the history to shorten a reading.

Every observation reads current owners, queues, pause state, open bases and writer evidence,
including receipts for rounds that can appear. It reevaluates the desk at the new time even
without a new event. A failed publication stays unavailable. A valid prefix from the last
success can still help the next attempt. Restoring the prefix, checking current evidence and
constructing the final board still have to fit within an attempt. Investigate repeated 503
responses without progress.

## Replace the installed launcher

Both services start from a copy of [the launcher](../orchestration/pairs/pairs_unit.py) outside the checkout. A landing never changes that copy.
The current launcher also reads the planned places of the [restructure](../../restructure.md#folder-map) and works before any
move as well. So one replacement serves [C1.4 and H1.4](../../restructure.md#migration-status). Only the operator does this, from a
terminal of their own. The [test](../../factory/test_service_places.py) runs exactly these commands in a made-up home folder with a stand-in
for `systemctl`. They have not been run on the real services.

**1. Compare.** The first `diff` shows what is new. The second has to end with `same unit`. The last command loads the code as the
services would, without starting one, and has to print `ready at` and a revision. If it exits with 75, stop here. The checkout may
just be behind the line for a moment, so try again after a minute.

```sh
cd ~/code/in-the-loop
NEW=$(mktemp -d -p "$XDG_RUNTIME_DIR")
git --no-replace-objects show refs/itl/writer/v1/line:build/orchestration/pairs/pairs_unit.py > "$NEW/pairs_unit.py"
diff ~/.local/lib/itl/pairs_unit.py "$NEW/pairs_unit.py"
git --no-replace-objects show refs/itl/writer/v1/line:build/orchestration/pairs/itl-pairs@.service | diff ~/.config/systemd/user/itl-pairs@.service - && echo "same unit"
RUNTIME_DIRECTORY="$NEW" python3 -IB "$NEW/pairs_unit.py" check
```

**2. Keep the old copy, install and restart.** Use the same terminal. It is one command, and each part runs only if the one before
worked. It ends with `restarted`. Without that word a part failed and the message above says which. The launcher is whole all the
same, and the services were not restarted, unless the restart itself failed. Then go back with step 4. An older
`pairs_unit.py.before` is never overwritten. Move it away first if it is not the copy you want to go back to. The board is
unavailable for a few seconds.

```sh
AT=~/.local/lib/itl/pairs_unit.py
RUNTIME_DIRECTORY="$NEW" python3 -IB "$NEW/pairs_unit.py" check &&
  { [ -e "$AT.before" ] || { cp -p "$AT" "$AT.part" && cmp "$AT" "$AT.part" && mv "$AT.part" "$AT.before"; }; } &&
  install -m 600 "$NEW/pairs_unit.py" "$AT.new" && cmp "$NEW/pairs_unit.py" "$AT.new" && mv "$AT.new" "$AT" &&
  systemctl --user restart itl-pairs@follower.service itl-pairs@listener.service && echo restarted
```

**3. Check both services.** Both have to be `active` and `running`, and `NRestarts` must be the same both times. A service that can't
start tries again every five seconds and looks active in between. Then check that the board is served.

```sh
systemctl --user show itl-pairs@follower.service itl-pairs@listener.service -p Id,ActiveState,SubState,NRestarts
sleep 20
systemctl --user show itl-pairs@follower.service itl-pairs@listener.service -p Id,ActiveState,SubState,NRestarts
python3 factory store status
python3 factory store pairs
```

**4. Go back** if a check fails, and repeat step 3. This works while the line still has the old folders. After a move the old copy
can't start, so the moving commit has to be taken back on the line first. This ends with `restarted` too.

```sh
AT=~/.local/lib/itl/pairs_unit.py
cp -p "$AT.before" "$AT.new" && cmp "$AT.before" "$AT.new" && mv "$AT.new" "$AT" &&
  systemctl --user restart itl-pairs@follower.service itl-pairs@listener.service && echo restarted
```
