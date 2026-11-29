## Preservation review

- Registered checks [1 refuted](#claim-78c62ec7675f659b3ee9e66d).
- Additional checks [1 refuted](#claim-2e6aff0e2aca369be5dda0e2).
- Allowed differences none recorded explicitly.
- Refuted [terminal contents](#claim-78c62ec7675f659b3ee9e66d). Input [1, 0, 0] gave [[1, 0]] on the parent and [[0, 0]] on the landing runtime. Classification: observed difference pending review.
- Refuted [step acknowledgements](#claim-2e6aff0e2aca369be5dda0e2). Input [0, 0, 0] gave [[1, 1, 0]] on the parent and [[1, 1, 1]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 0 class-level uncertainties, 0 changed resources, 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-78c62ec7675f659b3ee9e66d"></a>
**terminal contents** · supplied deployments · refuted

Observation: terminal state.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"at": "at", "commands": [0, 1, 2], "depth": 3, "shape": "bounded receiver history", "size": 40, "sizeGetter": "size"}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": [1, 0, 0], "classification": "observed difference pending review", "new": [[0, 0]], "old": [[1, 0]], "status": "refuted"}.

[Original evidence](<receipts/6a9fd818354033466c894cc612f1899d094b460d81e7c49d24856aca364985ed.json>).

<a id="claim-2e6aff0e2aca369be5dda0e2"></a>
**step acknowledgements** · supplied deployments · refuted

Observation: acknowledgements.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"at": "at", "commands": [0, 1, 2], "depth": 3, "shape": "bounded receiver history", "size": 40, "sizeGetter": "size"}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": [0, 0, 0], "classification": "observed difference pending review", "new": [[1, 1, 1]], "old": [[1, 1, 0]], "status": "refuted"}.

[Original evidence](<receipts/6a9fd818354033466c894cc612f1899d094b460d81e7c49d24856aca364985ed.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b539674acf72194eecbe2d69"></a>
- `queuegrid.BoundedQueue#apply(I)I` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-b539674acf72194eecbe2d69"></a>
- `queuegrid.BoundedQueue#apply(I)I` (changed). old application `bcb34dddda63`, new application `e61ca108e317`. 2 static links. Body hits on neither side. Checked observations: ["terminal state"] (refuted), ["acknowledgements"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="b304f15f772325213a254c83596c9c9b0bbf7387c25ecc9e5c6dc1cb7d4566f8"></a>
- `queuegrid.BoundedQueue#apply(I)I` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="495ff73faf4a7de93d73989b85d887420f43f4fe46c83d0602a48d07bd0c3ea2"></a>
- `queuegrid.BoundedQueue#apply(I)I` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="779641dbf663d330c0b77b2d1a046aee3dc2fb9a48a5af30e58ccb723df060eb"></a>
- `queuegrid.BoundedQueue#apply(I)I` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.

