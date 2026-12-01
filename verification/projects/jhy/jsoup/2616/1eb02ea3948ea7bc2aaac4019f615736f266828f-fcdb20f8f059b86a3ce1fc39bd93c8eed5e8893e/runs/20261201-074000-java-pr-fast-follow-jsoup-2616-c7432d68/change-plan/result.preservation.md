## Preservation review

- Registered checks [1 blocked, 3 established](#claim-cbd35dad49216dfcc997d43f).
- Control checks [1 blocked](#claim-1da030a94888f4d6f14dba43).
- Allowed differences [q1](#claim-cbd35dad49216dfcc997d43f), [q4](#claim-91e2be52ebf4893fe7dcc7a8).
  [q1](#claim-cbd35dad49216dfcc997d43f) applies {"allowedChanges": [{"expectedNew": {"return": "[65]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "436c9d9bf7baf9928aaa13eb39758c1dbb40cda4db8b9b27b0c27012056e0aed"}.
  [q4](#claim-91e2be52ebf4893fe7dcc7a8) applies {"allowedChanges": [{"expectedNew": {"return": "1,2,[10, 65]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d42a372c1978b5e427155ae3b5f1080148a731b81d2aa5d69a07229b3a40d936"}.
- Established [q1](#claim-cbd35dad49216dfcc997d43f). Put LF then the letter A immediately inside textarea.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-cbd35dad49216dfcc997d43f"></a>
**q1** · supplied deployments · established

The observation is Put LF then the letter A immediately inside textarea..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[65]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "436c9d9bf7baf9928aaa13eb39758c1dbb40cda4db8b9b27b0c27012056e0aed"}.
The domain is [{"args": ["1"], "expected": {"return": "[10, 65]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Put LF then the letter A immediately inside textarea."].

[Original evidence](<receipts/c884e21d51e1d7c8044fce394253d698d146763a74ad443ab28e11ac949fb4f3.json>).

<a id="claim-0caa2a937602b241099fb8f2"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of those two input characters, giving A then LF..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8be2070f783d4663f9737b890ba1bba33f8238ec464bd11ca4a68773e9e7bf13"}.
The domain is [{"args": ["2"], "expected": {"return": "[65, 10]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of those two input characters, giving A then LF."].

[Original evidence](<receipts/182c9ff4cd5fb5522753bdd29151ba43dae44df4af191300b2f5b71e89ef6f21.json>).

<a id="claim-1da030a94888f4d6f14dba43"></a>
**q3** · supplied deployments · blocked

The observation is Put a NUL between a and b in a body paragraph, and separately between a and b in an SVG g element in HTML. Inspect each wholeText..
The recorded intent is preserve, supplied by {"kind": "control", "record": "ef0993e73103834accc96a74d65c28e119aa9c3b84bb59f483bda563fca61630"}.
The domain is [{"args": ["3"], "expected": {"return": "[97, 98]|[97, 65533, 98]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Put a NUL between a and b in a body paragraph, and separately between a and b in an SVG g element in HTML. Inspect each wholeText."].
First missing evidence: 0.

[Original evidence](<receipts/b34ff37e62161ed569b91a3effc73e194e86680697d45af2d2b9cde956720be0.json>).

<a id="claim-91e2be52ebf4893fe7dcc7a8"></a>
**q4** · supplied deployments · blocked

The observation is Create an HTML pre element with one TextNode containing LF,A. Serialize and reparse; read wholeText..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,2,[10, 65]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d42a372c1978b5e427155ae3b5f1080148a731b81d2aa5d69a07229b3a40d936"}.
The domain is [{"args": ["4"], "expected": {"return": "1,1,[65]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Create an HTML pre element with one TextNode containing LF,A. Serialize and reparse; read wholeText."].
First missing evidence: 0.

[Original evidence](<receipts/47a1a0f9d12421e0822444585768591cba8c976712a60134466c21e718fe7686.json>).

<a id="claim-dcf8eacd689f0acf8c8830d6"></a>
**q5** · supplied deployments · established

The observation is Split the same pre text into two adjacent TextNodes containing the empty string and LF,A. Confirm childNodeSize()==2, then repeat the serialization round trip..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4695152d8c8207c1543f8d4ebd953d3ceea5c917cf8f332e69de456280f91ee3"}.
The domain is [{"args": ["5"], "expected": {"return": "2,1,[65]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Split the same pre text into two adjacent TextNodes containing the empty string and LF,A. Confirm childNodeSize()==2, then repeat the serialization round trip."].

[Original evidence](<receipts/bd8c6885222b5ca8d0be04b3ec46683c154f660f69d3d126ae6a5af9bae231ac.json>).


<a id="entries"></a>
### Public entries

<a id="entry-ec387f61f0119894a46b4838"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

