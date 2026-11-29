## Preservation review

- Registered checks [1 established](#claim-5088b069a884b0e28da60c2d).
- Additional checks [2 refuted](#claim-1ed25adf2805348941e513fb).
- Allowed differences none recorded explicitly.
- Established [returned value](#claim-5088b069a884b0e28da60c2d). return
- Refuted [right root](#claim-1ed25adf2805348941e513fb). Input [[0],[0],true] gave [[1]] on the parent and [[0]] on the landing runtime. Classification: observed difference pending review.
- Refuted [both roots](#claim-9c555a86f93f4ccacba06a17). Input [[0],[0],false] gave [[1], [0]] on the parent and [[0], [0]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [0 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 1 ranked entries.
- Additional observations [2 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-5088b069a884b0e28da60c2d"></a>
**returned value** · supplied deployments · established

The observation is return.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"allowAlias": true, "cells": [0, 1], "maxLength": 2, "shape": "two integer array roots", "size": 71}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/d0b724b785bc27cba1c06f4e9807bc548bf7764ccbb49b80ee47f1b100ee13c0.json>).

<a id="claim-1ed25adf2805348941e513fb"></a>
**right root** · supplied deployments · refuted

The observation is right root.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"allowAlias": true, "cells": [0, 1], "maxLength": 2, "shape": "two integer array roots", "size": 71}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": "[[0],[0],true]", "classification": "observed difference pending review", "new": [[0]], "old": [[1]], "status": "refuted"}.

[Original evidence](<receipts/d0b724b785bc27cba1c06f4e9807bc548bf7764ccbb49b80ee47f1b100ee13c0.json>).

<a id="claim-9c555a86f93f4ccacba06a17"></a>
**both roots** · supplied deployments · refuted

The observation is left root, right root.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"allowAlias": true, "cells": [0, 1], "maxLength": 2, "shape": "two integer array roots", "size": 71}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": "[[0],[0],false]", "classification": "observed difference pending review", "new": [[0], [0]], "old": [[1], [0]], "status": "refuted"}.

[Original evidence](<receipts/d0b724b785bc27cba1c06f4e9807bc548bf7764ccbb49b80ee47f1b100ee13c0.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8668476b7ee70c00aed024f8"></a>
- `arrays.Update#apply([I[I)I` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-8668476b7ee70c00aed024f8"></a>
- `arrays.Update#apply([I[I)I` (changed). old application in slot 0 `54bd955f2707`, new application in slot 0 `30002afbf965`. 3 static links. Body hits on neither side. Checked observations: [\["return"\] (established)](#claim-5088b069a884b0e28da60c2d), [\["right root"\] (refuted)](#claim-1ed25adf2805348941e513fb), [\["left root", "right root"\] (refuted)](#claim-9c555a86f93f4ccacba06a17). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="78032d9c7e19f101e0f685e2323aa34491bb961b718e74e5d0c98d5270cc9be4"></a>
- `arrays.Update#apply([I[I)I` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="72274c4856f08c1873f2ec70ccb84dd605e0f7b7953c25542e858a0c75075e19"></a>
- `arrays.Update#apply([I[I)I` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `arrays/Update`

<a id="uncertainClasses"></a>
<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero class-level uncertainties, changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
