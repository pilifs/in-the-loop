## Preservation review

- Registered checks [1 established](#claim-f4541827f34e5157c36aa3e2).
- Additional checks [2 refuted](#claim-b88cbc010535f1ac18400f0e).
- Allowed differences none recorded explicitly.
- Established [escaping category](#claim-f4541827f34e5157c36aa3e2). exception class
- Refuted [close events](#claim-b88cbc010535f1ac18400f0e). Input 0 gave [["R", "L"]] on the parent and [["L", "R"]] on the landing runtime. Classification: observed difference pending review.
- Refuted [suppressed sequence](#claim-088824b89f46abcc790e3554). Input 3 gave [["L"]] on the parent and [["R"]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 1 class-level uncertainties, 0 changed resources, 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-f4541827f34e5157c36aa3e2"></a>
**escaping category** · supplied deployments · established

Observation: exception class.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"events": "trace", "exception": "primary", "masks": 8, "shape": "resource masks", "size": 8}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/4969fe02681076c5b6a12671d44bb4ed83927874d8951ac95ff4ea9d5e397d72.json>).

<a id="claim-b88cbc010535f1ac18400f0e"></a>
**close events** · supplied deployments · refuted

Observation: close order.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"events": "trace", "exception": "primary", "masks": 8, "shape": "resource masks", "size": 8}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 0, "classification": "observed difference pending review", "new": [["L", "R"]], "old": [["R", "L"]], "status": "refuted"}.

[Original evidence](<receipts/4969fe02681076c5b6a12671d44bb4ed83927874d8951ac95ff4ea9d5e397d72.json>).

<a id="claim-088824b89f46abcc790e3554"></a>
**suppressed sequence** · supplied deployments · refuted

Observation: suppressed order.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"events": "trace", "exception": "primary", "masks": 8, "shape": "resource masks", "size": 8}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 3, "classification": "observed difference pending review", "new": [["R"]], "old": [["L"]], "status": "refuted"}.

[Original evidence](<receipts/4969fe02681076c5b6a12671d44bb4ed83927874d8951ac95ff4ea9d5e397d72.json>).


<a id="entries"></a>
### Public entries

<a id="entry-14adce29756a298612079b2e"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-14adce29756a298612079b2e"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` (changed). old application `a0ac17ff9132`, new application `272ae2e850de`. 3 static links. Body hits on neither side. Checked observations: ["exception class"] (established), ["close order"] (refuted), ["suppressed order"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="23b6e0b31118d0cc53450177312078a0488e00b0076933ab10411f6b97d3d0fb"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` · exceptional post-state. changed operation on a public path. catch the escaping exception and inspect the same destination or receiver.

<a id="803c4100fd1f411ebde6c350a712876da1fc92500b5c4e38d13c83c67324eb9d"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` · ordered effects. changed operation on a public path. record the operation order and payload when each call occurs.

<a id="2e8a057a0dd09cfa5d8ac84b752f97c476c64c328930b8c61a30f4f1e9b2b5ee"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

