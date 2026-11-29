## Preservation review

- Registered checks [1 refuted](#claim-06284a250b7f0aa6dc2f6e28).
- Additional checks [1 refuted](#claim-b5f0eb790b8de591cde5726a).
- Allowed differences none recorded explicitly.
- Refuted [returned delay](#claim-06284a250b7f0aa6dc2f6e28). Input 62 gave [9223372036854775807] on the parent and [4611686018427387904] on the landing runtime. Classification: observed difference pending review.
- Refuted [stated delay interval](#claim-b5f0eb790b8de591cde5726a). Input 63 gave [true] on the parent and [false] on the landing runtime. Classification: regression.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 0 class-level uncertainties, 0 changed resources, 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-06284a250b7f0aa6dc2f6e28"></a>
**returned delay** · supplied deployments · refuted

Observation: return.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "bounded delay", "size": 8}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 62, "classification": "observed difference pending review", "new": [4611686018427387904], "old": [9223372036854775807], "status": "refuted"}.

[Original evidence](<receipts/477c147d7176c17a977d2251d36d0ff63a1922a11fab4c8f121f476de2cc97e4.json>).

<a id="claim-b5f0eb790b8de591cde5726a"></a>
**stated delay interval** · supplied deployments · refuted

Observation: within declared bounds.
Intent and source: true-on-each, {"kind": "independent invariant", "record": "quorum Backoff delayMillis contract: attempt >= 0 and cap >= base > 0 imply base <= delay <= cap"}.
Domain: {"shape": "bounded delay", "size": 8}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 63, "classification": "regression", "new": [false], "old": [true], "status": "refuted"}.

[Original evidence](<receipts/477c147d7176c17a977d2251d36d0ff63a1922a11fab4c8f121f476de2cc97e4.json>).


<a id="entries"></a>
### Public entries

<a id="entry-a84965772d2f680d8cbe0ef4"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-a84965772d2f680d8cbe0ef4"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` (changed). old application `a38aac8a37df`, new application `b512e2ca31a0`. 2 static links. Body hits on neither side. Checked observations: ["return"] (refuted), ["within declared bounds"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="cd44d0ce2474a9d1cada654335c29ca5fa8b623b8cb002c77e3d0952d789fb3c"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` · exceptional post-state. changed operation on a public path. catch the escaping exception and inspect the same destination or receiver.

<a id="7db4b81542731f8aea2c82d536ac4f7b889605f57c82d4e8720abefab752314f"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.

<a id="a781507855a18be637b76244ac6749751e2630c3a8a247ec89c68795a13e56eb"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` · public linkage. changed operation on a public path. invoke the original public operation on both provider graphs.

