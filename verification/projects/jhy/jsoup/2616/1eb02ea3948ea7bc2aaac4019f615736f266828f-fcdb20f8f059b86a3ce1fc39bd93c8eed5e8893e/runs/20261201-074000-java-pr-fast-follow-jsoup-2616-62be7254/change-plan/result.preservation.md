## Preservation review

- Registered checks [4 established](#claim-9f83f22efabcbff6c04bde29).
- Control checks [1 established](#claim-2a98ad46920135af11deff40).
- Allowed differences [q1](#claim-9f83f22efabcbff6c04bde29), [q4](#claim-a770eb43bd46b4c9c6782863).
  [q1](#claim-9f83f22efabcbff6c04bde29) applies {"allowedChanges": [{"expectedNew": {"return": "[65]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "436c9d9bf7baf9928aaa13eb39758c1dbb40cda4db8b9b27b0c27012056e0aed"}.
  [q4](#claim-a770eb43bd46b4c9c6782863) applies {"allowedChanges": [{"expectedNew": {"return": "1,2,[10, 65]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d42a372c1978b5e427155ae3b5f1080148a731b81d2aa5d69a07229b3a40d936"}.
- Established [q1](#claim-9f83f22efabcbff6c04bde29). Put LF then the letter A immediately inside textarea.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-9f83f22efabcbff6c04bde29"></a>
**q1** · supplied deployments · established

The observation is Put LF then the letter A immediately inside textarea..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[65]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "436c9d9bf7baf9928aaa13eb39758c1dbb40cda4db8b9b27b0c27012056e0aed"}.
The domain is [{"args": ["1"], "expected": {"return": "[10, 65]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Put LF then the letter A immediately inside textarea."].

[Original evidence](<receipts/caaf10469059490e474515802c2b137818c63100c6bf3fc0c5bef2524345d4b1.json>).

<a id="claim-4ca9c25c26dd146dd5b44e4d"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of those two input characters, giving A then LF..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8be2070f783d4663f9737b890ba1bba33f8238ec464bd11ca4a68773e9e7bf13"}.
The domain is [{"args": ["2"], "expected": {"return": "[65, 10]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of those two input characters, giving A then LF."].

[Original evidence](<receipts/7731247f7c763745b248d8e9836070539578c7e7de42f71fa9d822fe31563a73.json>).

<a id="claim-2a98ad46920135af11deff40"></a>
**q3** · supplied deployments · established

The observation is Put a NUL between a and b in a body paragraph, and separately between a and b in an SVG g element in HTML. Inspect each wholeText..
The recorded intent is preserve, supplied by {"kind": "control", "record": "ef0993e73103834accc96a74d65c28e119aa9c3b84bb59f483bda563fca61630"}.
The domain is [{"args": ["3"], "expected": {"return": "[97, 98]|[97, 65533, 98]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Put a NUL between a and b in a body paragraph, and separately between a and b in an SVG g element in HTML. Inspect each wholeText."].

[Original evidence](<receipts/73e2fc19e075da059e87319ca04729a0666ad7b9e8465acb0d96dd8aff337fb4.json>).

<a id="claim-a770eb43bd46b4c9c6782863"></a>
**q4** · supplied deployments · established

The observation is Create an HTML pre element with one TextNode containing LF,A. Serialize and reparse; read wholeText..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,2,[10, 65]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d42a372c1978b5e427155ae3b5f1080148a731b81d2aa5d69a07229b3a40d936"}.
The domain is [{"args": ["4"], "expected": {"return": "1,1,[65]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Create an HTML pre element with one TextNode containing LF,A. Serialize and reparse; read wholeText."].

[Original evidence](<receipts/31d3a2ff0cdc6a71e21761a6511741e56c544d7109b95a3a0b00330b4e433b87.json>).

<a id="claim-b5367e07ff4fad0024e5a6eb"></a>
**q5** · supplied deployments · established

The observation is Split the same pre text into two adjacent TextNodes containing the empty string and LF,A. Confirm childNodeSize()==2, then repeat the serialization round trip..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4695152d8c8207c1543f8d4ebd953d3ceea5c917cf8f332e69de456280f91ee3"}.
The domain is [{"args": ["5"], "expected": {"return": "2,1,[65]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Split the same pre text into two adjacent TextNodes containing the empty string and LF,A. Confirm childNodeSize()==2, then repeat the serialization round trip."].

[Original evidence](<receipts/151d797b41aba642a235df126eba11811d0488ba6f6f5ee0060b17bc287ca4dd.json>).


<a id="entries"></a>
### Public entries

<a id="entry-14faa334004723d8bf884441"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

