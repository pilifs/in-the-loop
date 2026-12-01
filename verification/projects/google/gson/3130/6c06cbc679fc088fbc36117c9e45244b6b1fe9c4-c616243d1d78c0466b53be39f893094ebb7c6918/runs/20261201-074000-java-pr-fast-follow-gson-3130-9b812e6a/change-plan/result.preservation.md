## Preservation review

- Registered checks [3 blocked](#claim-a0542bad665b8d00ce26b661).
- Control checks [1 blocked](#claim-c0548b3c3a9d57e299f09e90).
- Allowed differences [q1](#claim-a0542bad665b8d00ce26b661), [q2](#claim-70264dde0a9cd4a3f91ab21f).
  [q1](#claim-a0542bad665b8d00ce26b661) applies {"allowedChanges": [{"expectedNew": {"return": "sentinel,0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "8c685cb2ce53874f4e883824545efcc731b7b3f858ab689b55b1311d2cddb480"}.
  [q2](#claim-70264dde0a9cd4a3f91ab21f) applies {"allowedChanges": [{"expectedNew": {"return": "sentinel,0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ea97172d5fc53bb34875bac4908784a48df70c69ed11740c20bdeb766c4a05ce"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a0542bad665b8d00ce26b661"></a>
**q1** · supplied deployments · blocked

The observation is Use the incomplete prefix `{"value":` and then the sentinel..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "sentinel,0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8c685cb2ce53874f4e883824545efcc731b7b3f858ab689b55b1311d2cddb480"}.
The domain is [{"args": ["1"], "expected": {"return": "JsonIOException/sentinel,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the incomplete prefix `{\"value\":` and then the sentinel."].
First missing evidence: 0.

[Original evidence](<receipts/8c42cea86ba6ea5053b157c6a42fe8f9c921e1427c925b7e095c3886799b2a55.json>).

<a id="claim-70264dde0a9cd4a3f91ab21f"></a>
**q2** · supplied deployments · blocked

The observation is Change only the prefix to the empty string, keeping the throwing Reader..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "sentinel,0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ea97172d5fc53bb34875bac4908784a48df70c69ed11740c20bdeb766c4a05ce"}.
The domain is [{"args": ["2"], "expected": {"return": "JsonIOException/sentinel,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the prefix to the empty string, keeping the throwing Reader."].
First missing evidence: 0.

[Original evidence](<receipts/f6b59f9de212e97d95d8581143d11ebfc791a87f4a6758ca36478b0b12f12041.json>).

<a id="claim-c0548b3c3a9d57e299f09e90"></a>
**q3** · supplied deployments · blocked

The observation is Use an ordinary StringReader containing only `[`, ending normally..
The recorded intent is preserve, supplied by {"kind": "control", "record": "3b8e84e0977b7368316aa5f1662a2a788bea688271b16445e134a99e9f9872f9"}.
The domain is [{"args": ["3"], "expected": {"return": "JsonSyntaxException/EOFException,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use an ordinary StringReader containing only `[`, ending normally."].
First missing evidence: 0.

[Original evidence](<receipts/d9afff279ccc2f80c1c807380ca1f9b57e5accd5e311f5f7c6d883b1256b4887.json>).

<a id="claim-1289f3b32fd296d70673eacc"></a>
**q4** · supplied deployments · blocked

The observation is Supply valid input `1`; let the registered deserializer throw its own JsonIOException wrapping an IOException..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "fc0a6490d5d1231f953021c8a77e8ddc416ac21f132c3a8f356f0d6b60555953"}.
The domain is [{"args": ["4"], "expected": {"return": "callback,1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply valid input `1`; let the registered deserializer throw its own JsonIOException wrapping an IOException."].
First missing evidence: 0.

[Original evidence](<receipts/c6f650d54f0aa99135287e3aa66a9ae1e234489940aea8b363c6f14e83d3ceed.json>).


<a id="entries"></a>
### Public entries

<a id="entry-04c034cbd4413dbb5207a33b"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

