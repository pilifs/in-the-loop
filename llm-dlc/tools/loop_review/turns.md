# Which reply belongs to this prompt?

A prompt change in the second turn of a session makes its old reply unusable.
Even if the third turn gets exactly the same instruction, its context may have changed.
[Review the signed observations](turns.py) in order and trace each lost reply back to the first unsupported turn.
A separate session on another run can still carry its observations.

## Try it without a model

From the repository root, these commands run the real adapter with the [test client](../codex_standin.py) in a new private directory.
Use Python 3.11 or later with cryptography 40 or later.
The stand-in makes no model calls. It answers twice and breaks its third stream.

```sh
tools="$PWD/llm-dlc/tools"
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/turns.XXXXXXXX")
python3 "$tools/loop.py" reader "$work/reader.pyz"
cd "$work"
printf '%s' 'Compare the two rules.' > original.txt
printf '%s' 'Compare the two rules and identify every missing receipt.' > edit.txt
session=$(python3 -c 'import uuid; print(uuid.uuid4())')
for turn in 1 2 3
do
    env -i PATH=/usr/bin HOME="$work" TMPDIR="$work" AGENT_CLIENT_HOOKS=off \
      CODEX_HOME="$work/home" AGENT_CLIENT_STATE="$work/state" CODEX_STANDIN_STATE="$work/fake" \
      AGENT_CLIENT_CODEX="$tools/codex_standin.py" CODEX_STANDIN_MODES=ok,ok,truncated \
      FEATURE_LOOP_TURN_RECEIPTS=1 python3 "$tools/agent_client.py" run --client codex \
      --session "$session" --model gpt-6.3-astra --effort high --sandbox read-only - \
      < original.txt > "$turn.out" || break
done
cp state/attempts/"$session"/*.turn.loop state/attempts/"$session"/*.prompt.open .
python3 -I reader.pyz turns *.turn.loop
python3 -I reader.pyz turns *.turn.loop --open 1 prompt original.txt 001-*.prompt.open \
  --at 1 --prompt edit.txt 001-*.prompt.open --html review.html
```

The baseline retains two replies and leaves the third unknown.
Open **Blocked** in the edited comparison and follow the second turn back to the first.
Try `original.txt` in place of `edit.txt` to recover the baseline decisions.
The browser contains only projections. It never asks a client to try the new prompt.

## Verify a selection

Pass one or more receipt files in review order, starting with the first turn of each session.
Interleave independent sessions as desired. This order makes no claim about simultaneity.
A missing earlier turn, including an unobserved fork, leaves the context unknown.
An adjacent attempt must name the exact previous receipt, and a completed turn must agree with the next resume.
A change, interruption or missing context blocks later turns in that session and, where reported, that run.
The reader cannot discover other dependencies such as files shared by independent runs.

* `--pin SHA256` checks the ordered history. `--expect SHA256` checks a report including the comparison and which blocks were checked. Exchange pins through a trusted channel. Without a trusted pin an entire selection could be replaced. The report identifies each signer by the SHA-256 of its raw public key.
* `--open N prompt FILE PROOF` or `--open N reply FILE PROOF` checks an exact original block. Use UTF-8, including all whitespace in the prompt. The reply is the adapter's final result text after stripping outer whitespace. An interrupted stream offers no reply to open.
* `--at N --prompt FILE PROOF` uses the original prompt's opening with a candidate file. The signed nonce digest lets the reader reject a wrong opening even when the proposed text differs. Identical bytes preserve the request. Changing one byte requires new evidence. An earlier gap prevents editing a downstream prompt.
* `--json` includes the original commitments even where the proposal has no supported response. Only `historicalReply` can carry a reply into the comparison. `--check` requires a retained observation at every supplied turn. Exit 1 leaves the report available for inspection.

## Capture and disclosure

Observation is off by default.
With the operator's consent, set `FEATURE_LOOP_TURN_RECEIPTS=1` in the environment that starts a Codex run.
[The loop](../feature-loop.sh) gives the adapter a run reference, leg, cycle and kind for work and summary turns.
The adapter strips the settings from the client's environment.
[The observer](turn_capture.py) signs a request before dispatch and signs the outcome after emitting the wrapper result.
A missing observer or write failure produces a diagnostic and leaves normal client handling in charge.
A signed start alone is unconfirmed. Other attempts might be missing entirely.

The observer writes private files beside the existing attempt under `agent-sessions/attempts`.
The normal restricted archive rules for run records still apply.
A `.turn.loop` file carries commitments, event kinds, timestamps, model, effort, adapter and executable information, launch and session links.
No prompt, reply, tool body, configuration text or original session ID goes into the projection.
Treat the metadata as private. Repeated identities are linkable.
The separate `.prompt.open` and `.reply.open` files hold independent random openings.
Even without the text an opening permits guessing it. Keep each private until that block is approved for disclosure.
There is no automatic export or publication.

## Scope of the signature

Each turn gets a fresh local Ed25519 key.
The [journal](exchange.py) signs canonical JSON frames with sequence, previous frame digest and time.
The [verifier](witness.py) checks the signature chain. The [same decision rule](turn_protocol.py) checks stream order, thread, outstanding tool calls, terminal event, process exit, adapter success and agreement between the last streamed message and the returned text.
Malformed, unsupported and overlong streams cannot earn completion.
Each text commitment hashes the canonical array of format, signer fingerprint, role, private random nonce and SHA-256 of the bytes.
The invocation digest covers the adapter's working directory and command arguments before the final prompt argument.
The executable digest, if present, covers the launcher file found at observation time. It may itself be a wrapper.
The stream digest includes a discarded random prefix and gives no way to reconstruct or open the raw stream.

This is a local claim about one client process.
The provider, effective settings, prior conversation, actual compacted context, project instructions, tools and workspace state remain unverified.
The manual compaction marker is a digest of the last one recorded in the binding.
A previous receipt identifies an adapter attempt. Other activity can intervene.
The signer could manufacture the entire exchange.
The reader never treats an identical prompt or a shared session as permission to reuse a different turn's reply.
