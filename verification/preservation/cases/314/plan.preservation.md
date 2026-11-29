## Preservation review

- Registered checks [1 established](#claim-d990ada0b2c566e03dec4435).
- Additional checks [1 refuted](#claim-a9d43eb410b9bd379fda3219).
- Allowed differences none recorded explicitly.
- Established [exit class](#claim-d990ada0b2c566e03dec4435). exit
- Refuted [original destination after either exit](#claim-a9d43eb410b9bd379fda3219). Input [null, 1] gave [[null, "x"]] on the parent and [["x", "x"]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 0 class-level uncertainties, 0 changed resources, 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-d990ada0b2c566e03dec4435"></a>
**exit class** · supplied deployments · established

Observation: exit.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"cells": [null, "A", 1], "maxLength": 3, "shape": "reference array copy", "size": 40}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/9099501753a73296988c80a46b7bb99fcd7e0cbfae9dd662c290d472f1ca89f6.json>).

<a id="claim-a9d43eb410b9bd379fda3219"></a>
**original destination after either exit** · supplied deployments · refuted

Observation: destination.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"cells": [null, "A", 1], "maxLength": 3, "shape": "reference array copy", "size": 40}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": [null, 1], "classification": "observed difference pending review", "new": [["x", "x"]], "old": [[null, "x"]], "status": "refuted"}.

[Original evidence](<receipts/9099501753a73296988c80a46b7bb99fcd7e0cbfae9dd662c290d472f1ca89f6.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8096a80286a35f271a48299b"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-8096a80286a35f271a48299b"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` (changed). old application `64e90efeef7e`, new application `07697af7d959`. 2 static links. Body hits on neither side. Checked observations: ["exit"] (established), ["destination"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="c18acafea5b73197d63b4a86fb61b387e3f41afed845e6b81b54d446ea318d8b"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · exceptional post-state. changed operation on a public path. catch the escaping exception and inspect the same destination or receiver.

<a id="6a6f2096fc764ea34451b0bdbee9d8f62e9c8b8a0bbe54a5027c5e2089ed5f7b"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="64f55c289d81a7f63a302749ba96a04f25b5e3813b5b4fe96d487ed24321f681"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · public linkage. changed operation on a public path. invoke the original public operation on both provider graphs.

