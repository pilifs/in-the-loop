## Preservation review

- Registered checks [1 refuted](#claim-5b23633edb5fbb023babe6ad).
- Additional checks [1 refuted](#claim-4ff2b9255aef26856d50db36).
- Allowed differences none recorded explicitly.
- Refuted [terminal contents](#claim-5b23633edb5fbb023babe6ad). Input [1, 0, 0] gave [[1, 0]] on the parent and [[0, 0]] on the landing runtime. Classification: observed difference pending review.
- Refuted [step acknowledgements](#claim-4ff2b9255aef26856d50db36). Input [0, 0, 0] gave [[1, 1, 0]] on the parent and [[1, 1, 1]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [0 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-5b23633edb5fbb023babe6ad"></a>
**terminal contents** · supplied deployments · refuted

The observation is terminal state.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"at": "at", "commands": [0, 1, 2], "depth": 3, "shape": "bounded receiver history", "size": 40, "sizeGetter": "size"}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": [1, 0, 0], "classification": "observed difference pending review", "new": [[0, 0]], "old": [[1, 0]], "status": "refuted"}.

[Original evidence](<receipts/269b5cc9365941e2abcc497b96163aff76f00e21439279c36058c85a93715f54.json>).

<a id="claim-4ff2b9255aef26856d50db36"></a>
**step acknowledgements** · supplied deployments · refuted

The observation is acknowledgements.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"at": "at", "commands": [0, 1, 2], "depth": 3, "shape": "bounded receiver history", "size": 40, "sizeGetter": "size"}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": [0, 0, 0], "classification": "observed difference pending review", "new": [[1, 1, 1]], "old": [[1, 1, 0]], "status": "refuted"}.

[Original evidence](<receipts/269b5cc9365941e2abcc497b96163aff76f00e21439279c36058c85a93715f54.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b539674acf72194eecbe2d69"></a>
- `queuegrid.BoundedQueue#apply(I)I` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-b539674acf72194eecbe2d69"></a>
- `queuegrid.BoundedQueue#apply(I)I` (changed). old application in slot 0 `bcb34dddda63`, new application in slot 0 `e61ca108e317`. 2 static links. Body hits on neither side. Checked observations: [\["terminal state"\] (refuted)](#claim-5b23633edb5fbb023babe6ad), [\["acknowledgements"\] (refuted)](#claim-4ff2b9255aef26856d50db36). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="20a97d0ab93d7d8393997ba935d265a6436ea0eb8b6b1963cc52f3307430167e"></a>
- `queuegrid.BoundedQueue#apply(I)I` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="0573b573e4e7975e8b350beb2517170af7756e9e37e51296b781ef12aaf4bd7e"></a>
- `queuegrid.BoundedQueue#apply(I)I` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="7e31c010b3f76855b85ee27fa9c240e9ec099368574acebfa1e350efe1c57bc2"></a>
- `queuegrid.BoundedQueue#apply(I)I` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `queuegrid/BoundedQueue`

<a id="uncertainClasses"></a>
<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero class-level uncertainties, changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
