# From a first question to a study a project can keep

**Design review · 18 December 2026 · inspected at `7693039b915e`**

This is a proposal for discussion. It changes no product contract and commissions no run.
The proposed commands, paths and acceptance criteria below are for the next build.

**Let the user change one field in a useful default, then show exactly which cases changed.**
Keep one production owner for each calculation.
Keep Python a supported place to invent, compose, patch **and ship** calculations.
Move a well-understood operation into Rust when it protects a shared invariant or materially improves a measured workload.
A useful outcome for most studies is a maintained project script.

[Try the idea today](#try-the-idea-today) · [Evidence](#what-is-actually-duplicated) · [Installation](#four-places-for-code) · [First use](#what-a-first-session-should-feel-like) · [Contracts](#what-the-kit-should-own) · [Run lessons](#three-rules-from-the-run) · [Beyond studies](#where-this-fits-elsewhere-in-itl) · [Build sequence](#the-foundation-build) · [Decisions](#decisions-for-review)

## Try the idea today

A reviewer opened a record, read it again, then read a version with status supplied if needed.
Did the **recommendation** change? Did the reviewer **report seeing a violation**?
Those questions sound close enough to share a dashboard tile. They give quite different answers.

Run this from the checkout with Python 3.11+ and the public [Commons Pool receipts](../../loops/java-formal-verification/pool-status.jsonl).
It works offline with the current code and writes no study.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=engine/python:loops/java-formal-verification python3 - <<'PY'
import pool_status as pool

history = pool.inventory(pool.RECEIPTS.read_bytes(), pool.PIN)
design = dict(kind="reading", by=["lookup"], arm="arm",
              arms=["selected", "repeat", "status"])
for measure in ("parent", "seen"):
    watch = history.watch_patterns(**design, measure=measure)
    print(measure, watch.pairwise([["selected", "status"]])["pairs"][0])
    slots = watch.case({"lookup": "1-3-ask"})["slots"]
    print([slots[arm][0]["value"] for arm in design["arms"]])
PY
```

| On the same 36 planned lookups | Changed | Same | Unresolved | One lookup in design order |
|---|---:|---:|---:|---|
| Parent recommendation | 6 | 16 | 14 | open, open, open |
| Reported violation | 1 | 21 | 14 | yes, yes, no |

**The two measures flagged entirely different lookups.** The one change in reported violation fell outside all six changes in recommendation.
An agent can check that on the same history with a few lines of exploratory Python.
Add these lines before the closing `PY` above.

```python
def changes(field):
    pairs = history.pairs(kind="reading", by=["lookup"], arm="arm",
                          left="selected", right="status", measure=field)
    return {row["case"]["lookup"] for row in pairs["changed"]}

print(changes("parent") & changes("seen"))  # set()
```

Of the six changed recommendations, **one had already changed on the unchanged repeat** (`2-4-ask`).
That is a reason to keep the repeat visible even in a two-column comparison.
The 14 unresolved lookups include invalid choices and timeouts.
The application's [schedule and projection](../../loops/java-formal-verification/pool_status.py) retain slots even when no reading ran.
These are reviewer responses. They establish neither the truth of the Java claim nor the effect of supplying status.

The same operation works for an editor.
In [Pelican Reserve](../../loops/pelican-swarm-benchmark/reserve-study/reading.md), compare Plain and Repeat across 54 crews.
Changing the measure from **winning writer's slot** to **winning manuscript ID** changes the count from **23 to 27**.
For the 46 crews with the same pair, both counts are 21.
Among the eight crews that replaced a nominee, the counts are **two and six**.
In 0423 the defender won twice with different drafts.
No general engine can decide which distinction matters to this editor.

I reproduced both comparisons using public data.
For Reserve I read the pinned CSV and selection with [quick.load and timeline](../../loops/pelican-swarm-benchmark/reserve-study/quick.py), made a temporary ledger of the three openings per crew and compared positions two and three within [joint agreement groups](../../loops/pelican-swarm-benchmark/reserve-study/challenge.py).
That 162-row projection has its own identity. It does not verify the original full history or private inputs.
For Pool I also checked the exported 345-row inventory with the matching reader outside the checkout.

**Design implication.** Give the novice a result, a counterexample and one named field to change.
Teach the domain owner how to supply the competing measures, the case population and evidence for the repeat.
Leave the engine unchanged for both examples.

## What is actually duplicated

The [discovery brief](../../briefs/accepted/getintheloop-discovery-north-star.md) separates observation, calculation, domain check and interpretation.
The [graph brief](../../briefs/accepted/getintheloop-causal-graph-north-star.md) calls for expressive Python alongside Rust.
Those distinctions are already visible in the implementation.

| Area | Evidence at the inspected revision | Consequence |
|---|---|---|
| Native lineage | The 14 public query methods on [Python Native](../../engine/python/itl_inference.py) invoke [the CLI worker](../../engine/cli/src/inference.rs). It has two ingestion variants and 15 query variants, including separate detail and count requests for input differences. [Rust Lineage](../../engine/src/inference.rs) computes graph answers. | Keep one index. Python maps IDs and labels, batches requests, combines results and recovers witnesses. That work needs conformance tests. |
| Observation and assessment | `Ledger._answer` dispatches search, requirements, repeats, overlap, pairs and patterns in Python. Watches add coverage, agreement, transitions and bounds. The native synchronization sends modes and ordered parent and label handles. It never sends arbitrary observation fields. | A Rust rewrite would introduce new field semantics and transfer costs. A study can compose the existing watches immediately. |
| Real overlap | The CLI and `Ledger.local` both project a journal. CLI roles can combine conversation and explicit use. Python can keep two links. CLI display positions start at one, Python occurrence indices at zero. | Write down the mapping. Test dual roles, duplicate files, gaps, picks and pending attempts. Compare the shared facts, allowing documented differences. |
| Independent controls | [Impact.verify and _exposure](../../engine/python/itl.py), the [factory reference](../../engine/README.md#use-the-engine-from-python) and study-specific reconstructions check results by another route. Many other receipts simply replay the production path. | Label production, adapter, independent check and compatibility code before deleting anything. A replay checks reproducibility. An independent calculation can also find a shared mistake in the production code. |

I counted non-merge changes from `6380a3b83609` through `7693039b915e` touching those three inference files.
Of 39 changes, 20 touched only the Python file among the three, 15 touched all three and four had other combinations.
This measures co-change. It cannot tell us where an idea was prototyped.
There is no support here for treating every Python query as a second Rust implementation.

### Where a kit would save work

In [Pelican](../../loops/pelican-swarm-benchmark/) the 163 top-level Python files include 44 tests.
Another 154 Python files sit directly inside 28 `*-study/` directories.
Of those directories, 26 have `challenge.py`, 25 have `review.py`, 19 have `check.py`, 16 have `quick.py` and 12 have `question.json`.
Of 25 review scripts, 24 define `load` and 22 define `discussion`.
An exact structural comparison using Python's `ast.dump` on top-level functions and classes found 15 repeated groups among 544 definitions in the study directories, including 15 copies of a read helper.
This misses partial duplication and includes identical code using different globals. File count is a poor savings estimate.

* Compare [Reserve](../../loops/pelican-swarm-benchmark/reserve-study/review.py) and [Recess](../../loops/pelican-swarm-benchmark/recess-study/review.py). Share input verification, question handling, review pins, case navigation and output writing. Preserve the different measurements, policy simulation and source checks.
* [Charter](../../loops/pelican-swarm-benchmark/charter_question.py) is already a short declaration using [Workshop](../../loops/pelican-swarm-benchmark/paired_question.py). [Quorum](../../loops/pelican-swarm-benchmark/quorum_question.py) adds a computation over the same filtered population. These are good models for two levels of extension.
* [Reserve's policy](../../loops/pelican-swarm-benchmark/reserve_question.py) handles three observed openings but only one continued debate. An alternative can require a fresh challenge. The adapter must stop there. Porting that logic into a generic choice template would make it easy to imply a reply that never happened.

The bounded part of the advisor's opportunity is extracting repeated **work around a question**.
Unifying every study, rewriting query execution and replacing historical evidence formats together would be a high-risk migration.

## Four places for code

Use **ownership and stability** to place code. Use **authority** separately to decide what it may do.
A trusted Rust runtime can host a project-specific rule.
A supported Python calculation can have a long-lived public contract.
A local Python patch can be useful today without becoming a dependency of tomorrow's replay.

| Place | In this repository | Example in a new installation | Promise |
|---|---|---|---|
| Rust engine | `engine/src` and the standard, local, adapter and CLI crates under `engine/` | Installed `itl` on PATH. Optional downstream Rust crate. | Durable identities, ordered journal and replay, dependency and evidence operations, checked boundaries and bounded hot loops. Stable meanings across callers. |
| Python engine | `engine/python/itl.py`, `itl_inference.py`, proposed `itl_study.py` | `first/kit/` containing matching readable modules and version metadata | Public, tested calculations, composition, study runner, query validation, independent verification, reports and actively evolving helpers. Standalone where possible. |
| Domain integration | `loops/<application>/` | Project-owned `analysis/orders/` with `project.py`, `questions/`, `checks.py`, tests and approved small fixtures | Own sources, consent for use, population, units, terms, policy, interpretation and release decisions. Version it with the project. |
| Domain scratchpad | Private space beside the project | User-chosen private `work/orders/` with `try.py`, copied questions, optional patched kit and local results | Anything from one query to an alternative implementation. Explicit execution, easy comparison, no automatic import, publication or promotion. |

Paths are examples. An adopter can start with only the binary, use Python over an exported inventory, or build a [Rust Rule directly](../../engine/guide.md#start-small).
No required project layout or discovery service.
Keep original inputs and sensitive exports outside version control.
Install matching code into a fresh directory. Upgrades can stand next to earlier copies and run the same fixtures without overwriting user edits.
Do not turn the copied modules into a second maintained project fork by default.

### How an idea moves

| Move | Evidence to ask for | What stays behind |
|---|---|---|
| Experiment → domain | A maintainer wants to rely on it. Name the question, owner, source and population. Save a counterexample, a gap case and a replay test. Review the diff and the data it exposes. | Private material, one-off exploration and unused patches. Capture the exact version if it guided a decision. |
| Domain → shared Python | Two meaningfully different consumers exercise the same operation with different vocabulary and inputs. Write the neutral contract and both mappings. Show a new domain can extend it without modifying ITL. | The choice of denominator, measures, eligibility, operating policy and independent source checks. |
| Shared Python → Rust | The operation is stable and domain-independent. A durable invariant, need for binary-only use or measured end-to-end cost justifies the extra boundary. Specify equality, order, errors, limits, late data and compatibility. Differentially replay small cases and profile realistic ones. | The public Python call, readable recipes and a small independent control. Retire redundant production code only after parity and rollback are demonstrated. |

Use these criteria when deciding where a change belongs. Skip steps that add no value.
A correct generic Python implementation can stay there indefinitely.
For instance, an agent could notice that winning IDs change while the same person wins.
Pelican might adopt that comparison. Pool could use the same operation for reported violations versus recommendations.
The shared Python engine already has `joint_agreements`. Prefer exposing it well over writing it again.
Even a proven need to speed up grouping would move only the grouping operation, leaving the meaning of “winner” in Pelican.

A user can keep, discard, share for review or adopt an experiment.
For example, keep a clean export in `first/kit/` and let an agent edit a copy in `work/orders/kit/`.
The experiment should show the module paths it actually loaded, changes against the clean export and differences in answers at the same input pin.
Offer a patch and a small reproducer for the user to review. A maintainer can take just the useful calculation.
Record the source version or content digest of a patch and its declared dependencies beside any result worth keeping.
A digest identifies bytes. It cannot show that a session executed only those bytes.
A clean reader can re-evaluate a supported question from a patch and report whether the answer agrees.
For custom calculations, retain input and output identities and label the calculation as locally supplied until a separately trusted implementation can check it.
Never elevate an experiment by changing its label. Re-run the adopted version on the same inputs and keep both results.

## What a first session should feel like

**Today, with just the binary.** Run `itl demo first-review` then `itl inference --offline first-review/history`.
The last two attempts succeeded. The declared file producers changed, and so did the output bytes.
The wrapper cannot explain the model's reasoning.
I checked this path with an offline build from the inspected checkout, then exported the matching Python module and ran a native input comparison outside the repository.
Keep this [first experience](../../engine/cli/README.md#why-did-todays-run-differ) available with no Python installation.

**Proposed next step, with Python 3.11+ and no packages.** Offer this directly after the first answer.
The export follows the [existing embedded-client approach](../../engine/cli/src/main.rs) and creates a new private directory.
It can print the next command even on a machine without Python.

```sh
itl python --study first
python3 first/kit/itl_study.py demo
```

Use a tiny invented example about reviewing two drafts, with recorded choices, a repeat, a changed artifact under the same label and an unresolved reply.
Ship plain text and JSON from the same result. An illustrative first screen might read

```text
Did the same author win again?                       Sample data
4 cases planned     3 comparable     1 missing a reply
1 changed author    2 kept the same author
Open case B. The author stayed the same. The draft changed.
Try measuring draft_id instead of author_id.
```

Print a copyable command for that edit, the path to the editable question and a way back to the original.
The changed measure should show two changes, the same missing case and the IDs behind the difference.
Show a repeat disagreement if present. Never call a repeat “identical input” on the strength of a slot name.
Keep the original question, new question and common inventory available for comparison.
A novice can now ask **what counts as the same result in my project?**

**Use my history.** Give a short route from [two recorded commands](../../engine/cli/README.md#why-did-todays-run-differ) to a private pinned `Ledger.local` export.
An empty history should show the capture command and the separate demo option.
One attempt can answer “what was recorded?” and identify the missing second attempt.
Two attempts can compare declared inputs, outputs and capture gaps.
Do not invent case IDs, a control group or provider delivery.
Offer an editable mapping from a domain's actual fields once they exist.

| Starting question | Reuse | If the evidence falls short |
|---|---|---|
| What changed in my last two attempts? | Existing CLI comparison, `input_diffs`, `origins` | Show the missing invocation, gap or unobserved request. |
| Where did this input travel? | `occurrences`, `trace`, `bypass` | Distinguish a direct use, a possible route, a reference and an unknown. |
| Which cases can I compare? | `requirements`, pattern `coverage` and `case` | Show the roster source, absent slots, duplicates, gaps and exclusions. |
| Did the change outlast a repeat? | `watch_patterns`, `pairwise`, `joint_agreements` | Separate disagreement on a repeat from a later difference. Offer a second measure. |
| What would an edit disturb? | `plan`, `explain`, `routes`, existing `itl impact` | Show first unsupported steps and any held assumptions. No fresh work starts. |

The foundation should help a reader move from the attempt comparison through coverage to the repeat comparison.
Link to the other existing tools. Add guided versions as subsequent studies justify them.
Give each default a short explanation, required facts, an example outside its matches, one change to try and the Python equivalent.
Make suggestions deterministic from available evidence so a person or modest agent can follow them.

## What the kit should own

Start with a named **comparison over ordered conditions**, backed by `Ledger.watch_patterns`.
The following proposed data is enough for a study on an already verified Pool inventory.

```json
{
  "schema": "itl-inference-study/v1",
  "operation": "patterns",
  "question": {
    "kind": "reading", "by": ["lookup"], "arm": "arm",
    "arms": ["selected", "repeat", "status"], "measure": "parent"
  },
  "compare": [["selected", "repeat"], ["selected", "status"]],
  "also_measure": "seen"
}
```

The question is the existing public API's data.
The wrapper names the operation explicitly and chooses reports.
The distinct name matters. [History.compare](../../engine/python/README.md#compare-experiments-across-proposals) already uses `itl-study/v1` for forecast and budget comparisons.
Keep that receipt and its updates intact. A future common review screen can open both through their respective readers.
It must bind `compare` and the extra measure even though an existing v1 assessment only binds the underlying question and answer.
Keep location, executable choices and credentials out of the question.
A local caller supplies permitted inputs, expected pins and output location separately.
A short declaration is sufficient **after** someone has established what the rows mean.

| Stage | Shared Python responsibility | Project or user responsibility |
|---|---|---|
| Read | Validate a canonical inventory against an expected digest. Support `Ledger.read` and `Ledger.spool`. | A trusted projector verifies source receipts, identifies exclusions and maps facts, gaps and ordered links. Give each derived history its own pin and source lineage. |
| Specify | Validate the operation, exact keys, types, ordered slots and pair references. Reject duplicate keys, unknown options and excessive input. | Choose the case key, filters, eligible population, measures, labels and meaningful controls. Explain what a change would mean. |
| Compute | Call the existing watch once per measure. Emit pair and full-pattern denominators, coverage and retrievable examples. | Add an explicit Python function for a new calculation. Domain checks say which assumptions and sources were actually checked. |
| Review | Render the same structured result in text or JSON. Recompute it at the named cutoff. Open an example, gap or excluded record. | Offer an interpretation, objection and next experiment. Keep competing returns separate and retain outside checks. |
| Use | Carry a named version into later work only as an explicit input. | Only the existing authorized application can start work, spend quota or publish. |

**Keep the programming interface small.** A trusted script should be able to pass a ledger and the above data to a proposed `study.run(history, spec)`, inspect ordinary values, then use the same ledger directly.
If the agent needs an unexpected join, let it write Python, emit a fresh projection or compare a separate result.
Start with ordinary functions and imports. Add an extension interface only after two implementations need it.
The [shared run reader](../../loops/run_review.py) already takes an explicit catalog and comparison from each application.
Follow that direction of dependency. The product must build and run with no `loops/` directory.
A received question, archive, filename or history can never select code, a binary, a plugin or a network destination.
Run trusted code from an explicitly selected installation with imports isolated from incoming data.
For example, [Pool's projector](../../loops/java-formal-verification/pool_trial.py) currently imports Pelican providers even offline.
Its exported ledger can travel without either application's code.

**Define the denominator.** With only observed rows, an entirely absent case is invisible.
Display “observed cases” unless a separately identified roster covers the planned population.
In the first build have adapters represent missing planned slots as explicit gaps, as Pool does.
Check those rows against the roster and retain reasons.
Keep unknown join keys and exclusions as observation counts outside case counts.
Keep an observed answer of “unknown” distinct from a missing measurement, and false distinct from zero.
A pair can be comparable while its third slot is missing.
Changing a measure or filter must expose any change in population, including cases dropped from both measures.
For the same case key, show which cases changed under both measures, only one or neither, and which could not be compared.
When the unit changes, require an explicit mapping before comparing memberships.

**Make a saved answer checkable.** Bind canonical question and report options, inventory digest and count, roster basis, any original journal head, calculation version, adapter and checker identities, and the structured answer with its cited IDs and fields.
Give the result its own digest. Keep timing, machine paths, optional display text and local patch provenance separate from deterministic answer equality.
A recipient supplies the expected pin independently and recomputes using trusted code.
Report separately whether the inventory matched, calculation replayed, source was checked and interpretation was accepted by a named actor.
A withheld source leaves its check open.
For the first build share a question plus a small permitted history or a reference to one the recipient already holds.
[Excerpts](../../engine/python/inference.md#send-a-smaller-history) can still disclose every selected field.
Retain the existing assessment and draft comparison APIs for reviewer returns without silently extending their guarantees.

## Three rules from the run

### P877 · Make meaningful order explicit

[Pact](../../loops/pelican-swarm-benchmark/test_pact.py) fixed the order of eight returned observations in `bf37454d1a57`.
There is a broader risk in the [crossed comparison example](../../engine/python/inference.md#did-the-question-matter-more-than-the-presentation-order).
I ran it with the same eight arms and replaced `w.crossed(factors)` with `w.crossed(decode(encode(factors)))`.
The four changed edges moved from **question** to **order**.
Both maps have the same canonical bytes because the encoder sorts keys.
The existing guide warns about this. A portable study should make it impossible to miss.

* Keep design order in arrays, including factor names and ordered levels, slot IDs and requested pairs. Check that every arm maps to the stated combination exactly once. Use objects for lookup only. Do not guess the original order of a legacy map.
* Distinguish design order, recorded occurrence order and example selection. Preserve repeated links and declared roles. Sorting a JSON object must preserve results. Changing a semantic array must change the question identity or fail validation.
* [Reserve's first example](getintheloop-discovery-north-star-results.md) was 0021 in story order and 0084 in dispatch order. Compare complete case sets and counts across those orders. Require the same example at the same ordered input, or name a different tie-break rule.
* Put the rule in the Python study contract first. Pass ordered vectors to Rust wherever it computes over them. Keep existing in-process calls compatible. Require the ordered representation before exposing crossed factors in saved studies. A compatibility adapter can build an insertion-ordered map from validated pairs immediately before calling the existing watch.

### P878 · Tell readers what a preview represents

In [Rivals](../../loops/pelican-swarm-benchmark/rivals.md#a-preview-can-look-like-a-complete-book), an 800-character display of 0841 appeared to have 12 spreads. The stored answer had 23.
Treating that result as unknown reduced a lower bound from four to three.
[Production](../../loops/pelican-swarm-benchmark/production.py) and [verification](../../loops/pelican-swarm-benchmark/press_history.py) added `choice_view` in `3d8e2ebbfbe6`.
Reasons and alternatives still have 700-character slices, and [the provisional reader](../../loops/pelican-swarm-benchmark/room_watch.py) still uses a length heuristic.

* A producer identifies the represented field, whole value or projection, completeness and units, plus original length and source reference when known and permitted. Preserve the existing full, prefix, title, title-prefix and unavailable distinctions. Absence of a historical marker is unknown unless a trusted source resolves it.
* A title may be complete as a title. It cannot support a claim about the whole manuscript. Track request capture separately. Show the limitation beside the value in every view, including JSON. A result list clipped for display also needs a visible “shown of total” or unknown remainder.
* The application checks the representation against originals where authorized. The kit enforces the declared input requirement and returns an explicit gap when it fails. Test exact-limit and over-limit strings with the same prefix, Unicode units, a false marker, missing source and old events. Never rewrite old inventories.

### P873 · Share evidence while preserving the original citations

The [Duet comparison](getintheloop-discovery-north-star-results.md#repeating-the-investigation-on-a-small-machine) already reduced peak RSS from 210,444 to 22,168 KiB on one overlap control by streaming v1 assessment bytes.
[Ledger._write_assessment](../../engine/python/itl_inference.py) caches up to 8 MiB of encoded rows plus parent positions but walks each distinct cited root.
On a local synthetic chain of 400 rows with 20 different decisions all using its tail, I counted **8,020 path entries for 420 distinct observations**.
The streamed pin matched the complete export. Streaming saves memory while the old hash still requires the repeated bytes.

1. Keep v1 exports, hashes, historical readers and draft verification byte-compatible. Prefer a small draft and independently obtained pins when the recipient has the ledger.
2. For a compact export, use a separately versioned format. At one inventory and cutoff, keep the ordered citations including repeated fields, distinct roots with their metadata and one row per reachable observation ID in inventory order. Retain all labeled link occurrences and spans. Recover each root's ancestry on demand. Equal text under different IDs stays separate. Never merge across disclosure boundaries.
3. The strongest candidate for a new Rust operation is a **multi-root dependency traversal** over the existing index. Return unique handles in inventory order. Python retains the fields, citations, inclusion status, later references and serialization. Compare against the union of `Ledger.trace` results. A shortest route or a refresh stop has different semantics. In particular, the current trace follows recorded dependency links even through an opaque observation and lists later references of other kinds separately.
4. Measure the existing stream first. Check shared, disjoint and nested roots, repeated citations, omitted inputs, changed labels, earlier cuts, memory and spooled readers. Verify that expanding each root reproduces its original view, that tampering fails, and that every shared row is emitted once. Measure full export, verification, bytes, peak memory and cold versus warm indexing. A new encoding has its own pin. Do not claim a speedup from smaller output alone.

**Build boundary.** Lock down the v1 controls and specify the compact example in the foundation.
Implement compact transport separately if repeated traversal or recipient size is material.
Otherwise keep the streaming route and spend that effort on the next domain.

## Where this fits elsewhere in ITL

Apply the same placement questions to each feature as it changes.
The cells below illustrate responsibility, including possible extensions.

| Feature | Rust engine | Python engine | Domain integration | Scratchpad |
|---|---|---|---|---|
| [Capture and local history](../../engine/standard/README.md) | Ordered records, identities, journal checks, local command boundary | Import and project permitted records, inspect coverage | Verify provider metadata and allowed fields | Try a parser on a permitted sample |
| [Replay and delivery](../../engine/guide.md#start-small) | Owner, transitions, forks, recovery, effect identity | Construct scenarios and compare replay receipts | Rule, reconciliation, dispatch authority | Model an alternate stopping rule offline |
| [Dependency and impact](../../engine/python/README.md) | Reachability, first blockers, incremental graph operations | Compose edits, compare plans, explain evidence | Define equivalence and protected outcomes | Try replacing a file while holding a handoff fixed |
| [Selection and budgets](../../engine/cli/README.md#what-should-we-run-next) | Deterministic choice and cost operations where shared | Explore constraints and alternative allocations | Set prices, caps and authorization | Sweep a hypothetical budget |
| [Studies and reviews](../../loops/discovery/README.md) | Lineage and stable evidence primitives | Watches, recipes, draft replay and reports | Source checks, cohort, domain check, interpretation | New measure or objection |
| [Factory jobs](../../jobs/README.md) and publication | Reuse journal or digest primitives when useful | Reusable planning and receipt analysis where useful | Existing queue, runner, verifier and publisher retain their roles | Read-only cost or coverage study |

An adapter can ship with the product, a project can use Rust and some features need only one layer.
Keep the [factory bridge](../../engine/bridge/Cargo.toml) separate from the installed CLI.
There is no case here for replicating storage, running scratch hooks during replay, moving publication authority or requiring every user to install a factory.

## The foundation build

**Proposed outcome for the next coding agent.** A person with a clean installation can answer a question offline, open the evidence, change what counts as a difference and replay both answers.
A project owner can supply a new comparison in Python without touching the product.
Two applications demonstrate the same operation and different judgments.
Stop there for review before migrating further studies.

| Order | Deliverable and likely owner | Evidence required before moving on |
|---|---|---|
| 1. Fix the comparison target | Record the Pool and Reserve cases above beside their existing tests. In [inference tests](../../engine/python/test_inference.py) add small controls for order, preview status and overlapping citations. Document which implementation owns each answer. | Independently tally from permitted source data. The existing pins pass. A reordered factor map, a clipped answer used as complete and an omitted planned case must each be detected. |
| 2. Make one study reusable | Add `engine/python/itl_study.py` and focused tests. Implement the sample, patterns recipe, coverage, pairwise comparison, alternate measure, case inspection and saved answer replay over a supplied ledger. Use the existing Rust worker for graph questions. | A hand-counted fixture matches. Reject malformed and executable input. Withhold a row, restore it, append a duplicate and compare incremental with fresh answers at the same revision. Reopen the previous answer unchanged. |
| 3. Package the experience | Extend [CLI export](../../engine/cli/src/main.rs) and [out-of-tree tests](../../engine/cli/tests/queries.rs). Ship matching modules, example data, a short editable question and a Python example. Add one discoverable suggestion to the existing demo and update the guide and architecture with the public change. | In an empty directory without repository imports, packages, providers or network, a reader can complete the example and replay the edit. Existing exports and the binary-only experience still work. Refuse overwrite, mismatched required versions and incomplete bundles. |
| 4. Test transfer | Add small adapters and recipes beside Reserve and Pool. Once the spec is stable these two efforts can proceed separately. Keep the existing scripts and [independent Reserve checks](../../loops/pelican-swarm-benchmark/reserve-study/check.py). | Reproduce the table, all case memberships and omissions, 0423, 1-3-ask and 2-4-ask. No project terms or imports in the kit. If the second integration requires a project-specific switch, revise the boundary. |
| 5. Try to disprove the design | Give a fresh reader only the install, permitted inventory, task and expected pins. Ask for a different measure and a reason to doubt the default. Have a stronger agent try an unanticipated Python calculation, then replay the stock version. | Record steps, time to first useful result, errors, whether the reader found the gap and repeat, and whether the patch survives an upgrade beside a clean copy. Report what a human has actually tried separately from scripted checks. |

**Score the build on behavior.** Report cold start, time to first cited case, full verification, warm query and append latency, peak memory and bytes on the same pinned inputs.
Compare with the old routes on the same machine, distinguishing the small projection from full reconstruction.
Track how many lines the domain author had to write outside the projector and checker, along with operations still requiring custom code.
A shorter recipe that drops a case, weakens an independent check or changes an old pin fails.
Do not claim novice usability from a passing CLI test alone.

Use focused unit and installed-client tests as changes land.
Queue large history rebuilds and resource measurements under the [job procedure](../../jobs/README.md).
No new model calls, live trial, publication, historical regrading or bulk directory move is necessary.
Leave a runnable example, exact revisions, checked fixture digests, a table of current owners, unresolved issues and commands to reproduce the results.

### Work for longer runs after the foundation

* **Adoption.** Try [Recess thresholds](../../loops/pelican-swarm-benchmark/recess_question.py) and interrupted [Caucus readiness](../../loops/pelican-swarm-benchmark/caucus-study/requirements.py) against the existing independent calculations. Add a new shared primitive only for a demonstrated gap. Keep any old script as a compatibility entry point until its callers and pinned results have been checked.
* **Native work.** Profile the citation case and journal projection differences independently. Pursue the compact graph only if the evidence supports it. For any proposed migration, name one owner, the independent oracle, the expected improvement and the rollback path. Stop if the boundary costs more than the operation saves.
* **Domain authoring.** Try a third application supplied only with the public kit. Collect examples of missing terms, ambiguous populations and custom checks. Let that evidence drive additional Python APIs, presentation formats and default questions.
* **Other features.** Apply the placement test to the next requested feature. Reuse the decision procedure without manufacturing matching layers or a global plugin system.

### Decisions for review

1. **Keep a permanent Python engine.** Treat a stable Python API as a product promise. Require a reason for each native move. This keeps two supported languages and requires compatibility tests.
2. **Use the existing binary for the first answer and an optional Python export for studies.** This costs one extra installation step for customization. It preserves a zero-Python first use and avoids a second study interpreter.
3. **Start with two public projections and one neutral demo.** This validates a real, teachable difference. Generality beyond comparison studies remains an open question.
4. **Allow freely patched local code with explicit provenance.** A clean replay can check portable results. Custom logic may remain inspectable only until someone adopts and independently checks it.

These decisions would establish a direction for the next build. Completion of the broader core, adapters and extension goal still needs evidence from independent adopters.
