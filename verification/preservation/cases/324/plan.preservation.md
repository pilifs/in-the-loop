## Preservation review

- Registered checks [1 established](#claim-8b45c4ec1d4f941f18bbadd3).
- Additional checks [1 refuted](#claim-b805a2243b0e762a623a1bd9).
- Allowed differences none recorded explicitly.
- Established [returned value](#claim-8b45c4ec1d4f941f18bbadd3). return
- Strict bounded proofs [3 established](#claim-8b45c4ec1d4f941f18bbadd3) on their recorded deployments.
- Refuted [supplier invocations](#claim-b805a2243b0e762a623a1bd9). Input 0 gave [0] on the parent and [1] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 0 class-level uncertainties, 0 changed resources, 1 ranked entries.
- Additional observations [2 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-8b45c4ec1d4f941f18bbadd3"></a>
**returned value** · supplied deployments · established

Observation: return.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "optional supplier", "size": 4, "values": [null, 0, 1, 2]}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[value-lazy](<receipts/d2236cb50ff68fe3e95ccd41c3361992429001efa47264d6e35f8e546a9bc461.json>), bounded proof on its recorded original deployment.
[value-eager](<receipts/54d4a064a58ea91f54ec58489536e185f671208db144f3634303e8425785985e.json>), bounded proof on its recorded original deployment.
[value-branch](<receipts/22fdb00da29a3a2a248696d107be75a9a26f9ea8300b28ff025339e9203325b4.json>), bounded proof on its recorded original deployment.
[Original evidence](<receipts/e7dbde0033aadad69f7eeedc421e3e5eac30efa6d54e2a11db2ff19eab780f5f.json>).

<a id="claim-b805a2243b0e762a623a1bd9"></a>
**supplier invocations** · supplied deployments · refuted

Observation: callback count.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "optional supplier", "size": 4, "values": [null, 0, 1, 2]}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 0, "classification": "observed difference pending review", "new": [1], "old": [0], "status": "refuted"}.

[Original evidence](<receipts/e7dbde0033aadad69f7eeedc421e3e5eac30efa6d54e2a11db2ff19eab780f5f.json>).


<a id="entries"></a>
### Public entries

<a id="entry-bf11b7b746d544ee314a15ec"></a>
- `optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-bf11b7b746d544ee314a15ec"></a>
- `optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I` (changed). old application `fcb5da6392f3`, new application `6a9945a9841b`. 2 static links. Body hits on neither side. Checked observations: ["return"] (established), ["callback count"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="1a398196fd6d121bf524c438a8ebb31a4c37e3caa92a0cf1239bcd0fd9ddefe1"></a>
- `optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I` · callback count and order. changed operation on a public path. record callback invocations on the supplied object, including arguments.

<a id="bbb552a31847764235f695592edd2f95e54f299e0f2ebe1e307d9aeffc03fa63"></a>
- `optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I` · public linkage. changed operation on a public path. invoke the original public operation on both provider graphs.

