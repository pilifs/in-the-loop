# Evidence format for the [decision sheet](README.md)

Edition 1 compares named observations already checked by their owners. It does not inspect an installed client, verify a signature, query a journal or decide whether to grant permission. A digest checks consistency. The operator still needs the original owner records and an independent verification of their provenance. No report, including a complete one, can enable a campaign.

## One packet

[The manifest](pilot-evidence-v1.json) is the trusted inventory for this edition. `pin` is the full test revision. Each component's `build` is the [Factory key](../base/refs.py) of the map from its listed repository paths to the SHA-256 of each file. The assessment compares the files here with these digests. A changed component or revised contract needs another reviewed inventory and fresh evidence. The pinned earlier reports and partial sequence are context only.

Supply one JSON document with the following fields. [The incomplete packet](incomplete.json) deliberately leaves the objective, subject and owner results open. [The test fixture](../test_campaign_pilot.py) constructs a complete invented example, including the exact field names for every projection.

| Field | Binding |
| --- | --- |
| `format`, `kind`, `pin` | `campaign-packet/1`, either `assessment` or `synthetic`, and the manifest revision. The synthetic comparison uses the inventory without inspecting deployment or later checkout builds. |
| `objective` | Factory key of the ordered triple of manifest objective, task map and parallel delivery. Filip must separately select the actual parent. |
| `subject` | One immutable scope described below. Its `run` identifies the integrated rehearsal. Changing any value invalidates earlier projections. |
| `results` | One entry for each name in `checks`. Each has `file` (a sibling JSON file) and `sha256` of the exact bytes. No directory search, latest alias, symbolic link or missing-file fallback. |

For each source, supply an owner-verified projection in `campaign-result/1` format. Match `kind`, `pin`, `component`, `build` and `check`. Its `subject` is the Factory key of the two-element array containing the manifest's Factory key and the packet's complete subject. Require `status` equal to `passed`, a distinct full `receipt` digest, integer `observed` and `validUntil` times, and the owner's `facts` as compared in [the checker](../campaign_pilot.py). Keep signatures, message bodies and private records with their original owners. A file containing an unverified claim cannot establish operational readiness.

## Cross-checks

- The [Q119 verifier](../../build/orchestration/pairs/planning_selection.py) must have resolved `selection` for `allocate`. Retain all nine reference fields from [planning_selection.reference](../../build/orchestration/pairs/rules/planning_selection.py). One campaign member maps wholly to the parent Q. Bind `contact` and `readiness` to the selection claim over ID, edition, page digest, manager contact and readiness digest. Supply Q120's reading of the same reference, claim, manager session and charter. Both the edition digest and CAM-04's distinct commitment over `required` must be covered. An internal task creates no new parent.
- `proposal` is the CAM-01 commission. Keep four distinct editor identities, assignments and workspace bindings, two original `assignments` by task, a separate `ordinaryPair`, and exact `membership`, `tenure`, `journal` and `stopGeneration`. The named outcomes use the queue's task IDs and Factory keys of `["check", name]`. The `whole` check is additional. Keep `changedBase`, `privateHead` and `backup` distinct from claims about a landing.
- `software` identifies each runtime build by digest for the operator, sender, ITL, manager, both campaign pairs and the ordinary pair. `bundle` is the common reviewed dispatcher build. Check all route-specific clients and original sessions. An accepted Codex queue notice, a Claude relay outcome or an Antigravity wait result cannot replace a recipient read.
- `permission` identifies a separate operator grant by receipt, sequence, start, end (`until`) and limits. `stopAt` bounds the exercise independently. The time of evaluation must be at least the start and strictly before both ends. Each result has its own observation interval, also excluding the end. Recheck by the earliest deadline and immediately on any changed binding or stop.
- Q112 must return the same accepted receipt by submission and parent with the writer's exact attempt and observed ancestry. The included private receipts, correction review, original pair, named checks and returned revision must agree. The independent Q149 reader must be distinct from `producer` and the participants and refer to the precise Q113 result digest.
- The integrated suite record must name all three passing checks on the returned revision and account for omissions. No slower suite was authorized or run here. This edition cannot clear an unresolved omission or supply a decision for Filip.

## Repeat the controls

In a disposable environment with the assigned quick-test timings, preview `python3 lib/tools/test_costs.py run factory/test_campaign_pilot.py --dry-run` before `python3 factory test run factory/test_campaign_pilot.py`. The tests create only temporary evidence files. They keep the rest of the packet fixed and recompute each changed file's digest, so a stale build, missing named check, wrong edition, placeholder receipt, expired grant and missing preserved head each fail their own check. A separate case changes the bytes behind an unchanged reference.

The writer controls use the existing [CAM-06 decisions](../../build/orchestration/campaigns/rules/campaign_admission.py) on stand-ins. They compare a stop before sending, a confirmed withdrawal, an uncertain response, mismatched receipts and the same acceptance found after a lost reply. The explicit release check remains separate from every writer outcome.
