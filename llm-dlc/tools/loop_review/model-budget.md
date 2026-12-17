# Would the next model request fit?

A planner spent 66,253 tokens against a 250,000-token budget.
Its next request needed a reservation of 185,984.
What does another 2,237 buy?

```sh
python3 llm-dlc/tools/loop.py model-budget --tokens 252237 --verify-source \
  --html budget.html --expect d27a470d0ad34af1e61fc3c1bb6d59a71044d56c9a495b3f04f23ddb992457ec
```

Open **Request 15** in the revised meter.
The displayed minimum adds earlier charges to the next reservation.
At 252,237 tokens it fits exactly. Select **252,236** to see the refusal.
There was no payable call at this position. The report includes the measurement that preceded it.
The original prompt digest, reply, actual charge and eventual outcome are unavailable.

Select **225,703**. Now the first change moves to request 14.
The historical charge for 14 drops out of the branch and the next measurement depends on a request that would never have run.
At **225,704** the last payable request fits again.

## Compare every ceiling

**From 225,704 through 252,236 tokens, all 17 recorded gate decisions stay the same.**
The two intake reports have no measured gate. They remain unmetered for every proposal.

```sh
python3 llm-dlc/tools/loop.py model-budget --ranges --verify-source --expect 12d5991fe5b64c27d3074c599734324196e2547fa682234036af9127b28e456a
```

The report covers every integer from zero through 9,007,199,254,740,991 in 17 intervals.
Each row identifies the first changed request per account and how many charged tokens remain supported.
A lower ceiling can stop an earlier request. A higher ceiling can require a fresh call.
The reader never counts the charge for an unsupported request or any later one in that history.
Retained charges are historical evidence. Future costs are unknown.

Use `--json` for the inclusive endpoints and a commitment to the full original report.
Use `--tokens N` separately to inspect a particular boundary or edit a prompt.
A standalone reader can reproduce the entire range comparison with the same pin. Omit `--verify-source` there.

## Fork a prompt instead

Choose **250,000 · example edit**.
The reader reconstructs the resumed planner instruction using the [public role template](../../../lib/benchmark/external-upgrades/operator/claude-native-resume/run_case.py).
Its UTF-8 bytes match 13 consecutive prompt hashes in the same session.
The number of earlier assistant messages rose from one to thirteen.
The last measured request with this prompt took over eleven times as many bytes as the first.
An unchanged prompt alone cannot identify a reusable response.

The example appends a sentence asking for the first missing input.
Changing the second prompt invalidates its context measurement before the budget decision.
A fresh measurement is the first necessary step. It might lead to another refusal.
Check this exact fork or supply a private replacement file.

```sh
python3 llm-dlc/tools/loop.py model-budget --example-edit \
  --expect 24af195d542293823f13e2f4fc4661d55aa9bf6ae221ddfb093d05b69c1f0b1b
python3 llm-dlc/tools/loop.py model-budget --case verified --at 2 --prompt proposed.txt --json
```

The custom proposal compares exact UTF-8 bytes, including trailing newlines.
Keep the report private. It includes the SHA-256 of the proposed text, which can reveal short or predictable instructions by guessing.
The reader refuses to edit a request behind an earlier divergence or without a recorded prompt hash.
Use `--case original` to change a request on the earlier operator.
Use `--check` to require all **available budget decisions** to stay unchanged.
The check makes no claim about earlier intake stops, missing measurements, model quality or task success.

## Reproduce the evidence offline

Use Python 3.11 or later. The [standalone reader](README.md#share-and-verify) includes only the public reports and profiles needed for this calculation.
Take the reader from a trusted source and verify its digest independently before running it.

```sh
python3 llm-dlc/tools/loop.py reader reader.pyz
python3 -IS reader.pyz model-budget --check \
  --expect 29c931ce1c9eaa7a7a7c725873efe562cab50d12013809beb850a848e81ec986
```

The [reader](meter.py) checks the original bytes against pinned hashes, binds each report to its profile and checks the amendment’s base profile.
The checkout option `--verify-source` also checks both operator source inventories, report digests, seals, attached evidence, launch locks and the final restoration check.
Those files stay in the checkout. No operator source is loaded for execution.
The report digest covers the comparison. Local source verification is a separate check.

* Each case has its own budget. The [reservation](../../../lib/benchmark/external-upgrades/operator/claude-native-resume/resume_meter.py) counts the measured request bytes plus 8,192 framing tokens and 2,048 tokens for generation. Equality fits.
* [Settlement](../../../lib/benchmark/external-upgrades/operator/claude-native-resume/runner_core.py) charges input, cache creation and output. Cache reads stay separate. A reservation is released at settlement. The reader checks the original charges, recorded reservations and ledger totals before comparing proposals.
* The [one-request transport](../../../lib/benchmark/external-upgrades/operator/claude-native-resume/native_transport.py) accepts the recorded maximum-turn stop at this boundary. Each paid request had one assistant message. This establishes neither a finished plan nor a successful case.
* The [revised report](../../../lib/benchmark/external-upgrades/operator/claude-native-resume-results/opening-reports/V0/u-d8e01af4/operator.json) covers fourteen charges and a final refusal. The [earlier report](../../../lib/benchmark/external-upgrades/operator/claude-native-resume/opening-reports/V0/u-d8e01af4/operator.json) contains two charges before a failed context check. Each profile also records a separate intake stop. No missing measurement is borrowed from the other profile.

These are historical operator reports. There is no authenticated provider transcript.
The proposed limit changes only the reservation decision, conditional on the original measurements, request order and other limits.
The reader cannot authorize a call, change a live limit or restart a stopped task.
[Compare actual client reply commitments on new turns](turns.md)
