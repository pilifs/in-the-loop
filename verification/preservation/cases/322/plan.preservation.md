## Preservation review

- Registered checks [1 established](#claim-abac568d0541ddaa0b53ca7e).
- Additional checks [2 refuted](#claim-41ced5d362ee0f95e0fef4c7).
- Allowed differences none recorded explicitly.
- Established [escaping category](#claim-abac568d0541ddaa0b53ca7e). exception class
- Refuted [close events](#claim-41ced5d362ee0f95e0fef4c7). Input 0 gave [["R", "L"]] on the parent and [["L", "R"]] on the landing runtime. Classification: observed difference pending review.
- Refuted [suppressed sequence](#claim-53e249dd5918a98280b3330a). Input 3 gave [["L"]] on the parent and [["R"]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [1 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-abac568d0541ddaa0b53ca7e"></a>
**escaping category** · supplied deployments · established

The observation is exception class.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"events": "trace", "exception": "primary", "masks": 8, "shape": "resource masks", "size": 8}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/37c877fc764b6e360f35e90d088aaea49d77a091171ae4ae4aed5ebfef9c938d.json>).

<a id="claim-41ced5d362ee0f95e0fef4c7"></a>
**close events** · supplied deployments · refuted

The observation is close order.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"events": "trace", "exception": "primary", "masks": 8, "shape": "resource masks", "size": 8}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 0, "classification": "observed difference pending review", "new": [["L", "R"]], "old": [["R", "L"]], "status": "refuted"}.

[Original evidence](<receipts/37c877fc764b6e360f35e90d088aaea49d77a091171ae4ae4aed5ebfef9c938d.json>).

<a id="claim-53e249dd5918a98280b3330a"></a>
**suppressed sequence** · supplied deployments · refuted

The observation is suppressed order.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"events": "trace", "exception": "primary", "masks": 8, "shape": "resource masks", "size": 8}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 3, "classification": "observed difference pending review", "new": [["R"]], "old": [["L"]], "status": "refuted"}.

[Original evidence](<receipts/37c877fc764b6e360f35e90d088aaea49d77a091171ae4ae4aed5ebfef9c938d.json>).


<a id="entries"></a>
### Public entries

<a id="entry-14adce29756a298612079b2e"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-14adce29756a298612079b2e"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` (changed). old application in slot 0 `a0ac17ff9132`, new application in slot 0 `272ae2e850de`. 3 static links. Body hits on neither side. Checked observations: [\["exception class"\] (established)](#claim-abac568d0541ddaa0b53ca7e), [\["close order"\] (refuted)](#claim-41ced5d362ee0f95e0fef4c7), [\["suppressed order"\] (refuted)](#claim-53e249dd5918a98280b3330a). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="46b6266c8c3c2a1272f17c9cab5c9838df6ddd127b851e57ea3cb6bb5f98b1a8"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` · exceptional post-state. changed operation on a public path. catch the escaping exception and inspect the same destination or receiver.

<a id="dba5c83d45f13ebb73d8564bdb2b284ffd2f555d9ada58dcf235f6fba3e470a7"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` · ordered effects. changed operation on a public path. record the operation order and payload when each call occurs.

<a id="363c12b24c8f38106c47e0c6d25c6ea62de405ce26e4797527ab295a3da79020"></a>
- `paint.Paint#run(I)Lpaint/Outcome;` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `paint/Paint`

<a id="uncertainClasses"></a>
**Class-level uncertainties**

- `paint/Paint`

<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
