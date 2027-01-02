# Independent campaign evidence

Use the read-only `factory.campaign_evidence` module on a disposable capture.
Nothing calls it from dispatch, the campaign judge, the writer or activation.
It starts no campaign or service and executes no code or check from an input.
Its answer is evidence for review. It grants no permission.

## Repeat the three retained checks

`--kept` selects **earlier recordings** from `0c015c56515e`. The verifier
keeps its own copies in `build/orchestration/campaigns/campaign_evidence/records/`. Each original
JSON file has a separate `.facts.json` with the output of that revision's
`reader.read(sources)`. [audit.py](../build/orchestration/campaigns/campaign_evidence/audit.py) pins the
two separately. The claims are the subject of the comparison. Only the
source records can support them. [LAB](../build/orchestration/campaigns/campaign_rehearsal/README.md) now
uses the same names for newer recordings in a different format.

From the checkout root, use the isolated home, state, archive and caches
of the rehearsal and select one earlier recording by name.

```sh
python3 -B -m factory.campaign_evidence --kept two-pauses
python3 -B -m factory.campaign_evidence --kept side-by-side
python3 -B -m factory.campaign_evidence --kept the-return --full
```

Each returns JSON and exit 3 on the preserved inputs. `--full` adds
`byFact` in the exact order of LAB's claims. The result contains no
participant names, messages, paths, original identifiers or exception text.
The judge's verdict and any reported demonstration flag remain separate
from the independent answer.

| Preserved sequence | Last journal event | Facts supported by records | Missing further evidence | Contradictory |
| --- | ---: | ---: | ---: | ---: |
| two-pauses | 101 | 31 | 15 | 0 |
| side-by-side | 161 | 57 | 12 | 0 |
| the-return | 156 | 57 | 27 | 0 |

These are sequences of recorded steps without a scenario. All three declare
substitutions. A supported effect means the named recipient's recorded read
agrees with the assigned work and receipt chain. It says nothing about the
real transport. A supported review describes a recorded decision. Neither
confirms that an external check ran or that the writer admitted anything.
A recorded trial outcome must agree with its named results even when their
independent check output is unavailable.

## Review another result

```sh
python3 -B -m factory.campaign_evidence --claim REPORT.json --archive CAPTURE.json --pin DIGEST --full
```

Accept the capture digest from the independent keeper before looking at the
claim. It is `factory.base.refs.key(capture)`, the SHA-256 of the canonical
JSON bytes. A digest supplied by the claimant or computed from the report
itself cannot establish independence. Keep the capture, pin and private
result in separate custody. Use only invented data and disposable stores.

- `--claim` takes LAB's retained trace or the dated result of
  `scenarios.report`. With no separate claim, `--kept` uses the companion
  facts. An external trace without facts uses the installed reader.
  A claim alone can show what the
  judge says, with missing evidence. The verifier never uses the reader as
  its own evidence oracle. It uses the original scenario judge and vocabulary.
- `--archive` takes an unchanged LAB record or the optional sidecar below.
  The two retained forms use `standIns` or `stand_ins`, and the tree at the
  top level or in `versions`. A scenario, step sequence, date, part revision,
  substitution or source order cannot be changed in the claim. A later
  capture needs its own independent pin and fresh review.
- A later joint report carries a `run` object with the played roles,
  changed files, duration and any stop. This differs from the independent
  capture's `run` digest. Given a pin, this version checks the separate
  journal and writer orders, rehearsal observation positions, unique
  references and agreement with the selected report. It leaves the facts
  missing with `joint-comparison`. Its comparison of the earlier sequences
  cannot establish the newer writer events or effects. When the installed
  judge lacks the later vocabulary, `judge.reported` keeps the original
  verdict and `matching-judge` marks the missing evaluation.
- `--code DIR` and `--repository DIR` select disposable, self-contained Git
  copies under the process's resolved temporary directory. Set `TMPDIR`
  to the scratch root before starting. No path is taken from the report. The code copy
  must contain the pinned tree and the last revision of every mapped part.
  The run copy supplies the repository identity, objects, writer and receipt
  references. No checkout, fetching, signing, merge or change to a ref takes
  place. The verifier never discovers a running journal.

## Optional independent capture

This is an input to the verifier only. LAB's extractor and kept format do
not change. In a `campaign-evidence/1` capture, provide the following fields.

| Field | Contents |
| --- | --- |
| `format`, `record` | The literal `campaign-evidence/1` and the unchanged LAB trace or report |
| `repository`, `journal` | The disposable repository's 32-character ITL identity and a single independent observation containing `head`, `through` and `rows`. Keep all raw Work event rows from 1 through the final sequence, including current command outcomes |
| `run` | `key([repository, journal.head, journal.through, metadata(record), key(record.sources)])` using [the canonical fields](../build/orchestration/campaigns/campaign_evidence/audit.py). Any separately reported repository and run must agree |
| `reviewed` | Exact part-to-revision map from the independent review. This is a trusted input to compare with Git. The checker cannot establish the human origin of that review |
| `documents` | Decoded permitted disposable documents by digest, including the grant and attempt actually sent. An event referring to an unavailable document cannot establish the document's contents |
| `checks` | By source event ID and suite (`checks`, `individual` or `repeat`), the observed `run`, `campaign`, `source`, `revision` and `results` with each distinct `name`, `revision`, `ran` and integer `exit` |
| `observations` | For a historical branch observation, a separately kept record keyed by observation ID, with the same `run`, journal sequence `through`, `kind` and `data` |
| `writer`, `receipts` | Pinned writer `line` and `journal` object IDs, plus actual canonical receipts by writer-observation event ID. The descriptor, both receipt names, attempt, accepted tree and parents, ancestry, current independent verdict and submitted freeze must agree |

The independent pin is the trust boundary for the original collection and
its completeness through that moment. This cannot prove that a keeper saw
a later event outside that boundary, identify a human behind a test actor,
authenticate an unavailable signature or reproduce a missing refusal record.
Reconcile later holds, supersession, withdrawals, extra effects and unresolved
attempts against a fresh final cut. Counts or a list of plausible IDs do not
supply any missing record.

A withdrawal can end an unread attempt. A replacement must point back to
that exact withdrawal for the same recipient. A coordination message to
or from an advisor supplies no pair assignment. A pause still permits an
observation about a prior frozen submission. It cannot start a fresh one.
These checks operate on the source records and the claims that LAB can
extract. If extraction fails, the result cannot establish the claims.

For a one-parent commit the file list must match Git's diff. For a merge,
the verifier rejects paths absent from the commit and all parents, but
leaves the automatic merge comparison missing. Constructing a trial tree
would require a write. Other limits include the state of a retired
workspace and any synthetic dispatch clock that differs from the journal
clock. Supply a contemporaneous capture for time comparisons.

## Interpret the answer

- **Contradictory**, exit 1. An assertion conflicts with the pinned evidence.
  Check the affected positions and the independent capture before retrying.
- **Missing**, exit 3. There is no supported whole demonstration. This includes
  illustrative runs, unmapped parts, incomplete evidence and stand-ins.
- **Supported**, exit 0. Reserved for a shown scenario with all parts, records,
  external checks and outcomes established and no open gaps. This outcome
  cannot be reached with the three earlier sequences. Their Q112 revision
  is empty and they predate Q146. Both gaps remain visible even though
  LAB now maps those parts. The writer descriptor test is
  an isolated stand-in. A full joint run must be reviewed separately.

[Tests](test_campaign_evidence.py) cover the existing illustrative closure,
individual supported facts, corrupted sources and a disposable Git descriptor.
The [review controls](../llm-dlc/loops/campaign-evidence-results.md)
exercise withdrawals, retries, paused decisions and source boundaries.
The [strategy](../llm-dlc/regressions/strategies/campaign-evidence.json)
distinguishes the saved comparison from the separate boundary checks.
