# Follow a Java question through the writer

[Next implementation steps](../../docs/planning-triage.md#moving-one-writer-decision-to-itl) · [Java questions](README.md#which-refutations-does-a-review-protect) · [Writer contract](../../llm-dlc/specification.md#local-commit-writer)

**Which turn submitted the work behind Commons Codec #455?**
Start with the base review’s `uniform` question.
There is also a `uniform` in a named assessment of the same pair.
Use the whole identity.

```sh
case_id='apache/commons-codec/pull/455@7ab7a26bde60a0de8ab8b67a51844247ad321fed..1b087286f8b755a8c9776670d424f693b2e21e4e#uniform'
setup='20261203-093000-verification-intake-commons-codec-455-la-71fbd946'
reader=loops/java-formal-verification/writer_evidence.py
python3 -ISB "$reader" --case "$case_id"
python3 -ISB "$reader" --case "$case_id" --without "$setup"
```

Run from a trusted, full checkout with Python 3.11 or later.
Omit `--case` for all 13 questions. Repeat `--without` for a combined hypothetical loss.
The [reader](writer_evidence.py) first verifies the intact [Java projection](../../.itl/projects/java/python/project_receipts.py).
A physically missing or changed source can fail that check. The simulation keeps the original roster and applies withdrawals in [Study](../../engine/python/itl_support.py).

The budget question needs two receipts. The setup job is in batch `verification-intake-fast-follow-10`, row `commons-codec-455-landed-tests`.
Withhold it and budget support becomes incomplete. This question stays outside the attempt policy. Its historical verdict stays refuted.
The submitting turn is **unknown** in both readings. No submission attempt is in this inventory.

## Read the evidence in order

1. Match the review pin, full case identity, policy and visible job IDs. A shared job appears once in `jobs`.
2. Check the exact receipt digest, the separate specification file and the canonical job digest embedded in the receipt.
   The [submission check](job_packet.py) is specific to successful, fulfilled jobs in this cohort.
3. Recompute the batch work and locate a unique job and work match in the row history.
   `history_index` is zero-based. `current` and `map_sha256` describe the map visible **now**.
   The map content pin uses the same encoding as [save_view](../../jobs/batch.py).
   A later supersession can change both fields. They cannot tell us which map a submitter saw.
4. A missing job file or row ends that link without changing the independent support answer.
   Conflicting bytes or an ambiguous row fail the check. A turn claim, if present, still needs independent corroboration.
   This is a checkout comparison. It establishes neither Git admission of the job nor custody of a session log.

At `c35673ddba7171b07ab15552044026c3f02862d7`, all 17 receipts matched jobs and rows.
Four were already historical entries behind another current job.
None had a turn claim.
Withhold the [five indirect receipts](test_writer_receipts.py) together and the number of supported questions changes as follows.

| Visible receipts | Budget | Attempt | Either |
| --- | ---: | ---: | ---: |
| All 17 | 6 | 6 | 10 |
| 12 with direct review signals | 0 | 6 | 6 |

Review scheduling signals cannot define a retention policy.
Keep supporting and unregistered jobs at factory scope, even when the review that uses them arrives later.

## Run the controls

```sh
python3 llm-dlc/tools/test_writer_attention.py
python3 jobs/test_batch_observation.py
python3 loops/java-formal-verification/test_writer_receipts.py
python3 loops/java-formal-verification/test_writer_evidence.py
python3 -ISB .itl/tests/verify_receipts.py
```

The [batch tests](../../jobs/test_batch_observation.py) distinguish intent, outcome and map publication.
An interrupted call can leave 20 local jobs, no map and no acknowledgement.
Its retry can reuse those 20 and write the other 29.
The optional observer's specification digest is a separate file readback.
It can differ from the bytes used in a writer decision if the file was replaced.
An absent prior pin can mean the call never reached the map.
These observations alone cannot establish creation or survive process death.

The [receipt tests](../../llm-dlc/tools/test_writer_attention.py) retain the original Python handler’s control flow.
They compare reads, exceptions, response, ordered SQLite event IDs and payload bytes, committed prefixes and delivery counts.
The two handlers share the existing layout and reason policy. Frozen digest checks guard those shared inputs.
The [Java test](test_writer_receipts.py) uses an in-memory ledger and an independent historical reader for membership.
Do not update the expected digests to accommodate a new policy. Give it separate comparisons.

### Repeat the full receipt comparison

This optional check needs the original Git objects locally.
It uses today's code on the review's fixed inputs, with one synthetic landing in Git tree order.
It neither opens the installed ledger nor executes a job. It measures behavior only.

```sh
GIT_ALLOW_PROTOCOL= GIT_NO_LAZY_FETCH=1 python3 -ISB - <<'PY'
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import sys
sys.path.insert(0, "llm-dlc/tools")
from commit_writer import Authority
from test_writer_attention import original
from writer_attention import landing
from writer_ledger import Ledger, encoded

rev = "c35673ddba7171b07ab15552044026c3f02862d7"
git = Authority(Path.cwd())
tree = git.call("ls-tree", "-rz", "--name-only", rev, "--", "verification/results")
paths = [p.decode() for p in tree.split(b"\0") if p.endswith(b"/result.json")]
event = dict(repository="receipt-probe", after=rev, evidence=dict(changedPaths=paths))

def replay(handler):
    with Ledger(":memory:") as db:
        host = SimpleNamespace(command=git.command, ledger=lambda: nullcontext(db))
        response = encoded(handler(host, event))
        facts = encoded(db.lookup()).encode()
        assert encoded(handler(host, event)) == response
        assert encoded(db.lookup()).encode() == facts and not db.status()
        assert len(paths) == 4902 and len(db.lookup()) == 3895
        return response, facts

baseline = replay(original)
assert sha256(baseline[1]).hexdigest() == "83851fecfee9bd3d27a3772085060743c4e101c9dfd6b900f359683068120b4a"
assert replay(landing) == baseline
print("3,895 ordered facts and the return envelope match through retry")
PY
```

The review counted 925 jobs with an action-level observation. This is an operational classification.
It gives no count of open incidents, no delivery latency and no Java verdict.
