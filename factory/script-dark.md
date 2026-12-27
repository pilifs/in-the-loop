# Compare both script inventory files in isolation

The [exercise](script_dark_example.py) creates disposable repositories and two
private ITL journals. A synthetic writer produces the old evidence first.
The [comparison](services/script_dark.py) consumes the frozen observations and
immutable objects. It has no live feed, database argument, timer, delivery or
authority to retire the current writer. Nothing starts an observation period.

## Reproduce a comparison

Use an existing checkout with Python, Git, jj and ITL on the local path.
Run one example at a time under the experiment limit. The command accepts no
external repository, archive, journal or event file. It prints counts, elapsed
milliseconds and opaque evidence pins. It never prints raw records.

```bash
set -eu
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
D=$(mktemp -d "$TMPDIR/scripts.XXXXXXXX")
mkdir -p "$D"/{bin,home,tmp,config,cache/in-the-loop,state,store,archive,lists,transfers,data,remotes}
cp "$HOME/.cache/in-the-loop/python-case-seconds.json" "$D/cache/in-the-loop/"
for cmd in itl jj; do ln -s "$(command -v "$cmd")" "$D/bin/$cmd"; done
python3 lib/tools/experiment.py -- env -i PATH="$D/bin:/usr/bin:/bin" \
  HOME="$D/home" TMPDIR="$D/tmp" XDG_CONFIG_HOME="$D/config" XDG_CACHE_HOME="$D/cache" \
  XDG_DATA_HOME="$D/data" XDG_STATE_HOME="$D/state" ITL_DEFAULT_CHECKOUT="$D/remotes" \
  ITL_ORIGINALS_STORE="dir:$D/store" ITL_ORIGINALS_HOME="$D/archive" ITL_ORIGINALS_CACHE="$D/lists" \
  ITL_TRANSFERS_HOME="$D/transfers" ITL_ORIGINALS_UPLOAD=manual ITL_HOOKS=off ITL_LANDING_RELAY=off \
  GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_ALLOW_PROTOCOL=file \
  python3 -B -m factory.script_dark_example
```

The smallest exercise has one script request and a changed publication.
Append `--full-fixture` for the three-interval history. The fixture explicitly
settles a made-up test-cost prerequisite without running a cost job. It also
represents a lost acknowledgment by leaving the delivery open for retry and
then recovering the earlier durable publication. No external consumer runs.
The [tests](test_script_dark.py) cover corruption and missing observations.

## Evidence at three revisions

| Revision | How the comparison uses it |
|---|---|
| A, the request | Read the actual Git delta and repeat the existing landing decision. Check the cause and both script request IDs. Include landings with no request. |
| B, the render input | Read `PagePublished.madeFrom` through the matching request, then check the original writer's `requested`, `input`, submission and receipt. Feed only this commit to the private renderer. |
| C, the result | Read both admitted regular blobs and compare the complete paths, bytes and SHA-256 digests with the private pair and receipt. A changed C needs B as its sole parent. An unchanged result needs an explicit satisfaction with C equal to B. |

The [fixture](services/script_dark_fixture.py) maps disposable writer events with
the [ledger importer](../engine/work/ledger_load.py). The landing-only journal
has different IDs and does not promise publication outcomes. Its existing
[dark rules](services/dark_box.py) decide from Git independently of the recorded
projection requests. The [landing replay](../replays/landings/component.py)
also gets the actual changed paths. Both implementations share the landing rule,
so agreement cannot rule out a mistake in that rule itself.

The legacy publication payload lacks the loaded classifier. The fixture samples
the running writer, decision and classifier code before and after the call.
It binds the edition, actual input tree, full request, publication and Git
receipt in a private companion observation. A future authorized producer would
have to keep that observation independently. A nearby timestamp, message,
shortened ID, maintenance heartbeat or file in B cannot establish it.

The [ITL consumer](services/script_dark_render.py) uses the one Q192 render at B.
It computes both private outputs before opening the old blobs. A caller-only
landing without a request is checked separately against the writer renderer
on the same tree. This control can show that the saved inventory is stale.
It never supplies a publication or a qualifying input.

## Extend and recover

Keep each interval with its independent full pin. Start a fresh `Series` and
use `series.extend(interval, pin)`. For the next segment use
`fixture.freeze(series.end)` and extend with that return pair. Each successor
covers new records and ITL rows, updated delivery evidence and a digest of the
prior observations. The first and last records, origin, line, journal heads,
sequences, repository identities and edition must agree. A delayed relay stays
distinct from a truncated or mixed page. An invalid segment leaves the last
good position intact. A repeated segment counts once. Rebuild cold from the
same ordered pinned segments. The demonstration limits the writer ledger to
512 events, uses ITL pages of five rows and caps an interval at 8 MiB.

A pending request has no completed result. A proven publication awaiting a
delivery acknowledgment has its own count. Only separate attempt observations
establish an attempt count. A terminal state and try counter alone produce
`null`. Keep the earliest gap even if a later request succeeds. Group equivalent
inputs by the Q192 digest of relevant paths, modes and blobs and by the loaded
classifier and renderer. A difference in any repeated observation prevents a
match for that class. Rebuilding the example also checks nonzero sentinel
landing and brief counts in separate disposable state.

## Joined fixture result

The private renderer was Q192 `3c2b114922cc5f12addac4e0c262c4b9ebe0280f`
on the admitted line at `a04b661223c9b19f16688b6a5dfafc552db1f040`.
The extended exercise selected 19 Git records across three windows.

| Measure | Count |
|---|---:|
| Positive and negative decisions | 4 and 3 |
| Distinct requests and observed attempts | 4 and 6 |
| Pending, awaiting acknowledgment | 0 and 0 |
| Inapplicable, duplicate deliveries | 1 and 1 |
| Changed, unchanged publications | 1 and 2 |
| Same-code comparisons, repeated relevant inputs | 3 and 1 |
| Matched distinct inputs, differing, incomparable | 2, 0, 0 |
| Separate caller-only control | 1 |

The cold rebuild agreed. No gap remained. Comparing the private pair and
reading the two admitted blobs took 11.63, 11.81 and 17.63 ms respectively
in this sample. This excludes setup, history capture, the caller-only control
and rebuilding. These are small inputs, not estimates for a whole repository.

## Remaining evidence

The two bounded saved landing replays cover one positive and one negative
decision. Neither includes a complete real publication observation. The first
untested historical step is joining a verified request and complete writer
publication to the producing edition at B. That needs a permitted, bounded
snapshot with the original full cause, submission, descriptor, admitted objects,
both paths and digests, independently attested running code and the corresponding
ITL prefix. Attempt-level observations are additionally needed to report tries.

All rendered observations here are synthetic same-code controls. Zero real,
prospective or qualifying inputs and zero active dates are established. A later
removal decision would need separate approval and the proposed minimum of 100
distinct real inputs across seven active UTC dates, including 30 prospective
inputs after freezing the candidate, changed and unchanged outputs, recovery
and no unaccounted cases or differences. Factory's existing qualification and
ordinary writer remain unchanged.
