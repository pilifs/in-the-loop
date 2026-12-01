## Preservation review

- Registered checks [3 established](#claim-385c3bba78e5cf991e2c2d17).
- Control checks [1 established](#claim-03f30a9d0a445e1f796d21a8).
- Allowed differences [q1](#claim-385c3bba78e5cf991e2c2d17), [q2](#claim-6ca71813dcae24e2f71ae36e), [q4](#claim-9d33e23d01216b5e7228bc76).
  [q1](#claim-385c3bba78e5cf991e2c2d17) applies {"allowedChanges": [{"expectedNew": {"return": "[\"va\",\"vb\"]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "08cc997982b24d3c2481a11eb3978d24a1680eaf78551ad73d3041395432d362"}.
  [q2](#claim-6ca71813dcae24e2f71ae36e) applies {"allowedChanges": [{"expectedNew": {"return": "[\"vb\",\"va\"]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "0f9e3d4f0f4ef075f0b155ad82ff4feaa3a6b537309acd72ce380b2948f50db9"}.
  [q4](#claim-9d33e23d01216b5e7228bc76) applies {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, FIELD_NAME=ka, VALUE_STRING=vb, FIELD_NAME=kb, VALUE_STRING=va, END_OBJECT]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "07c754c5891b389d31412f83cd31e0940aecf1ceb3a16442551665a0b3cfc30a"}.
- Established [q1](#claim-385c3bba78e5cf991e2c2d17). List [A,B] as ordinary values
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-385c3bba78e5cf991e2c2d17"></a>
**q1** · supplied deployments · established

The observation is List [A,B] as ordinary values.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[\"va\",\"vb\"]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "08cc997982b24d3c2481a11eb3978d24a1680eaf78551ad73d3041395432d362"}.
The domain is [{"args": ["1"], "expected": {"return": "InvalidDefinitionException|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "List [A,B] as ordinary values"].

[Original evidence](<receipts/b089d5613aff0a7829731a3a914184e808cc7cb92d39cfd0d419ca2226550c11.json>).

<a id="claim-6ca71813dcae24e2f71ae36e"></a>
**q2** · supplied deployments · established

The observation is Reverse only the list order to [B,A].
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[\"vb\",\"va\"]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "0f9e3d4f0f4ef075f0b155ad82ff4feaa3a6b537309acd72ce380b2948f50db9"}.
The domain is [{"args": ["2"], "expected": {"return": "InvalidDefinitionException|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the list order to [B,A]"].

[Original evidence](<receipts/60041149d78056ed03c48fea9027b666876ed6f530e5b3eb0ef4cbd48d78b22d.json>).

<a id="claim-03f30a9d0a445e1f796d21a8"></a>
**q3** · supplied deployments · established

The observation is Serialize a singleton map mapping A to the literal string ok.
The recorded intent is preserve, supplied by {"kind": "control", "record": "010bae33f7a39bc9d0f7902ead8e700cea2f8bb45eba59d959a2417c5cbe26ef"}.
The domain is [{"args": ["3"], "expected": {"return": "{\"ka\":\"ok\"}"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Serialize a singleton map mapping A to the literal string ok"].

[Original evidence](<receipts/537e7cea12c033db339996573ad60c8593f36d8165a89e695f7b0a1471d20d04.json>).

<a id="claim-9d33e23d01216b5e7228bc76"></a>
**q4** · supplied deployments · established

The observation is Serialize a LinkedHashMap mapping A→B then B→A. Read its output with an independent streaming parser and record field names and text values in sequence.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, FIELD_NAME=ka, VALUE_STRING=vb, FIELD_NAME=kb, VALUE_STRING=va, END_OBJECT]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "07c754c5891b389d31412f83cd31e0940aecf1ceb3a16442551665a0b3cfc30a"}.
The domain is [{"args": ["4"], "expected": {"return": "InvalidDefinitionException|-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Serialize a LinkedHashMap mapping A→B then B→A. Read its output with an independent streaming parser and record field names and text values in sequence"].

[Original evidence](<receipts/23b7dd8d2c0f6c3ba6a0da5defc29b484e0a75cb4309cf563563223985996013.json>).


<a id="entries"></a>
### Public entries

<a id="entry-31447cbcbe523907cc4751e5"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

