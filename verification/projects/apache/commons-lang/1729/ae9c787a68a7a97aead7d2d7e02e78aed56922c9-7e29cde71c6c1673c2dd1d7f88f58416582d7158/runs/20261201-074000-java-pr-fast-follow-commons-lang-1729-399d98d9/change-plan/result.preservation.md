## Preservation review

- Registered checks [3 blocked](#claim-42bbb40d963bbe243363aa5d).
- Control checks [1 blocked](#claim-39e7d7693bcedff327c3f215).
- Allowed differences [q1](#claim-42bbb40d963bbe243363aa5d), [q2](#claim-10460c0dee07393bc3bc5889), [q4](#claim-bf46ddae743088f3b72028ff).
  [q1](#claim-42bbb40d963bbe243363aa5d) applies {"allowedChanges": [{"expectedNew": {"return": "[120783, 57],3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9d53ea0cb8f9763f090751f94721fe66256c07044274641ea23e095d4a571eea"}.
  [q2](#claim-10460c0dee07393bc3bc5889) applies {"allowedChanges": [{"expectedNew": {"return": "[57, 120783],3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d9a5795591a5bc4ad73ab813cb99d61de0a417aae1a01156a1ff7211d5a62535"}.
  [q4](#claim-bf46ddae743088f3b72028ff) applies {"allowedChanges": [{"expectedNew": {"return": "[120783, 57],3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f045bd67101e1e17e787b49517db3044a086b37f66dd11da5ae4fcc42a65545f"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-42bbb40d963bbe243363aa5d"></a>
**q1** · supplied deployments · blocked

The observation is Use the input "a" + D + "9"..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[120783, 57],3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9d53ea0cb8f9763f090751f94721fe66256c07044274641ea23e095d4a571eea"}.
The domain is [{"args": ["1"], "expected": {"return": "[57],1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the input \"a\" + D + \"9\"."].
First missing evidence: 0.

[Original evidence](<receipts/09a3aba91d3691737811df3c7362dd172c5b694ed23bd02e1d6fa020ce16a337.json>).

<a id="claim-10460c0dee07393bc3bc5889"></a>
**q2** · supplied deployments · blocked

The observation is Reverse only the order of the two digit tokens, using "a9" + D..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[57, 120783],3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d9a5795591a5bc4ad73ab813cb99d61de0a417aae1a01156a1ff7211d5a62535"}.
The domain is [{"args": ["2"], "expected": {"return": "[57],1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the two digit tokens, using \"a9\" + D."].
First missing evidence: 0.

[Original evidence](<receipts/ea7e2ee56a2ad4e46be84dddad782bafdcccb05fdc48300bf7cd192d0050919a.json>).

<a id="claim-39e7d7693bcedff327c3f215"></a>
**q3** · supplied deployments · blocked

The observation is Pass "a" followed by Devanagari digit U+0967 and ASCII 9..
The recorded intent is preserve, supplied by {"kind": "control", "record": "6ef1e6306a09aaa79b0bc81a4528319419abb4ce60dc446167fee7ce3d4b8401"}.
The domain is [{"args": ["3"], "expected": {"return": "[2407, 57],2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass \"a\" followed by Devanagari digit U+0967 and ASCII 9."].
First missing evidence: 0.

[Original evidence](<receipts/e76b937783f89d8badd4c06ba134fdca29a899edadfff436fab3227a066dfcce.json>).

<a id="claim-bf46ddae743088f3b72028ff"></a>
**q4** · supplied deployments · blocked

The observation is Insert a stray high surrogate separated from D by x immediately before D in the main input..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[120783, 57],3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f045bd67101e1e17e787b49517db3044a086b37f66dd11da5ae4fcc42a65545f"}.
The domain is [{"args": ["4"], "expected": {"return": "[57],1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Insert a stray high surrogate separated from D by x immediately before D in the main input."].
First missing evidence: 0.

[Original evidence](<receipts/3a5a46ff3ca95082b4e81a026799e1bd7ee3ec53bccc5ec272726f26fa557e94.json>).


<a id="entries"></a>
### Public entries

<a id="entry-2ab6a82e20d23e0a7207d2e9"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

