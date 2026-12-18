# Pelican Swarm Benchmark

[Review two recorded rehearsals without installing itl](runs/README.md)

Can a thousand agents make a better bedtime book than one?
The bicycle pilot asks for an original pelican picture book for ages 4–7.
Credit goes to [Simon Willison's bicycle prompt](https://simonwillison.net/2024/Oct/25/pelicans-on-a-bicycle/) and the [independent gallery](https://pelicanbenchmark.com/).

## Try the runner-up cover

From the repository root with [itl](../../engine/cli/README.md) on PATH and Python 3.11 or later, run

```sh
export PYTHONPATH="$PWD/engine/python"
python3 loops/pelican-swarm-benchmark/studio.py
python3 loops/pelican-swarm-benchmark/studio.py --retitle
```

To work elsewhere copy [studio.py](studio.py) into an empty folder and run `itl python .` there.
Two scripted artists offer a bell and a moon. The editor originally chose the bell.
The alternate decision changes the cover and reopens assembly.
Equal title bytes keep the opening and closing spreads usable.
With a new title those two spreads need another pass. The other ten rely only on the assignment.
The native selection and independent client check run before printing the history and receipt pins.
This is an editorial dependency exercise. It generates no finished book, model calls, sales or preference evidence.

## Issue a practice assignment

The optional Pilot 0.1 kit stays with the organizer. Supply the original ZIP and a **new directory outside the checkout**.
Replace these practice terms with the same frozen terms for every entrant.

```sh
python3 loops/pelican-swarm-benchmark/issue.py "$KIT" "$ENTRANT" \
  --vehicle bicycle --cost-cap '100 credits' --rate-card 'practice v1' \
  --deadline '30 minutes' --tool-manifest 'practice tools v1' --submission-contract 'practice v1'
```

[issue.py](issue.py) pins the archive, copies eight named packet files, verifies their checksums and fills only the common part of the round card.
Keep the three printed SHA-256 values with the run. Mount only `packet/` and `assignment.md` read-only in an isolated workspace.
A host can share one verified copy of the database. Give each entrant separate scratch space and disable external access.
Issuance supplies files only. The organizer must enforce isolation, budgets and deadlines.
Treat catalog text as data. Keep plans, examples, retail material, evaluations and the rest of this repository outside.
Never put the ZIP or organizer records in a public run log.

## First benchmark contract

- Hold prices, models, tools, renderer, packet, clock and illustration track fixed. Compare a revising solo author, isolated candidates with a blind editor selecting one unchanged book, and a communicating team. Charge selection, retries and cached work. Count failures.
- Lock one anonymous cover and twelve illustrated spreads, matching screen transcript, sources, credits and expense manifest before evaluation. For each decision retain its parents, input and output hashes, queries and row references, alternatives, choice, short reason, agent and model versions, cost and elapsed time. Pin returned bytes. A fresh generation gets a new branch and ledger.
- Pair by vehicle and independent start. Show both complete books in balanced order to consenting adult caregivers before revealing teams. Count fulfilled keeps for each book, neither and unfinished. Report 100 times the difference in keeps divided by **all assignments** alongside raw counts. Keep covers, visitor votes, repeat reading and sales separate. No personal records belong here.
- Use the three workflows across three vehicles and three starts for the proposed 27-book pilot. Treat a thousand-agent run as an exhibition until repeated under matched conditions. Replay explains provenance. Preference needs independent observations.
