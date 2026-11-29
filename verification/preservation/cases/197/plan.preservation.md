## Preservation review

- Registered checks [1 established](#claim-c41211404b9d56202a656a9e).
- Additional checks [2 refuted](#claim-8c7fe21a7a0af63a88d63993).
- Allowed differences none recorded explicitly.
- Established [returned value](#claim-c41211404b9d56202a656a9e). return
- Refuted [right root](#claim-8c7fe21a7a0af63a88d63993). Input [[0],[0],true] gave [[1]] on the parent and [[0]] on the landing runtime. Classification: observed difference pending review.
- Refuted [both roots](#claim-774eaafa79d70016f3bc7113). Input [[0],[0],false] gave [[1], [0]] on the parent and [[0], [0]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 0 class-level uncertainties, 0 changed resources, 1 ranked entries.
- Additional observations [2 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-c41211404b9d56202a656a9e"></a>
**returned value** · supplied deployments · established

Observation: return.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"allowAlias": true, "cells": [0, 1], "maxLength": 2, "shape": "two integer array roots", "size": 71}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/50cb3424668cd31a088aef400e2d965ac9f26e3e8a107e072ceea0dfa696fc14.json>).

<a id="claim-8c7fe21a7a0af63a88d63993"></a>
**right root** · supplied deployments · refuted

Observation: right root.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"allowAlias": true, "cells": [0, 1], "maxLength": 2, "shape": "two integer array roots", "size": 71}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": "[[0],[0],true]", "classification": "observed difference pending review", "new": [[0]], "old": [[1]], "status": "refuted"}.

[Original evidence](<receipts/50cb3424668cd31a088aef400e2d965ac9f26e3e8a107e072ceea0dfa696fc14.json>).

<a id="claim-774eaafa79d70016f3bc7113"></a>
**both roots** · supplied deployments · refuted

Observation: left root, right root.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"allowAlias": true, "cells": [0, 1], "maxLength": 2, "shape": "two integer array roots", "size": 71}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": "[[0],[0],false]", "classification": "observed difference pending review", "new": [[0], [0]], "old": [[1], [0]], "status": "refuted"}.

[Original evidence](<receipts/50cb3424668cd31a088aef400e2d965ac9f26e3e8a107e072ceea0dfa696fc14.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8668476b7ee70c00aed024f8"></a>
- `arrays.Update#apply([I[I)I` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-8668476b7ee70c00aed024f8"></a>
- `arrays.Update#apply([I[I)I` (changed). old application `54bd955f2707`, new application `30002afbf965`. 3 static links. Body hits on neither side. Checked observations: ["return"] (established), ["right root"] (refuted), ["left root", "right root"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="5d906ab045ad2e275afbd633d2e7700e05d8028e7bd59933423d1bb6564893d0"></a>
- `arrays.Update#apply([I[I)I` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="5dc2906603d3341af5804ba3c9be0fc05b5c23851572409d449e95d10794b797"></a>
- `arrays.Update#apply([I[I)I` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

