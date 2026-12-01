## Preservation review

- Registered checks [5 established](#claim-df11e59a50a824da0cb26f32).
- Control checks [1 established](#claim-52cb8e5b5df358b800bc19c3).
- Allowed differences [q1](#claim-df11e59a50a824da0cb26f32), [q2](#claim-35555db7bf9df037c8c52db0), [q5](#claim-2081996d125d4216a1cf8031), [q6](#claim-daa231152bde6a8190b298d7).
  [q1](#claim-df11e59a50a824da0cb26f32) applies {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, a, 1, v, START_ARRAY, END_ARRAY, END_OBJECT]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f5ebcf35d6ad1c66da3ad6d9655d43b8f085cbbb9ab76b23e8e370d3a57cb4c8"}.
  [q2](#claim-35555db7bf9df037c8c52db0) applies {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, v, START_ARRAY, END_ARRAY, a, 1, END_OBJECT]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "560d5e2231eefa3aea8d39813cf50564a495aee46c4e21e8f9f83c88722219b8"}.
  [q5](#claim-2081996d125d4216a1cf8031) applies {"allowedChanges": [{"expectedNew": {"return": "path=true,false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "57a51b28c6c5ebc1c2fd382db27baa2cc385803208034a03a44d137aa0d3cbe2"}.
  [q6](#claim-daa231152bde6a8190b298d7) applies {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, a, 1, v, START_ARRAY, END_ARRAY, END_OBJECT]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "292b63322a9e0508515287e1c3e0e1da40ee765c1c93b70f846b1dafb74d19e4"}.
- Established [q1](#claim-df11e59a50a824da0cb26f32). Request property order [a,v].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-df11e59a50a824da0cb26f32"></a>
**q1** · supplied deployments · established

The observation is Request property order [a,v]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, a, 1, v, START_ARRAY, END_ARRAY, END_OBJECT]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f5ebcf35d6ad1c66da3ad6d9655d43b8f085cbbb9ab76b23e8e370d3a57cb4c8"}.
The domain is [{"args": ["1"], "expected": {"return": "read error"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Request property order [a,v]."].

[Original evidence](<receipts/85a742a452b3242e3c698b1540e7ff135dee32d06f8c71d223e3b1e3a8d31940.json>).

<a id="claim-35555db7bf9df037c8c52db0"></a>
**q2** · supplied deployments · established

The observation is Reverse only the requested property order to [v,a]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, v, START_ARRAY, END_ARRAY, a, 1, END_OBJECT]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "560d5e2231eefa3aea8d39813cf50564a495aee46c4e21e8f9f83c88722219b8"}.
The domain is [{"args": ["2"], "expected": {"return": "write error"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the requested property order to [v,a]."].

[Original evidence](<receipts/b856e24e5566fcebd44fee875f5c7f4ff622cadf8701ef594f8e4553f31b49b7.json>).

<a id="claim-52cb8e5b5df358b800bc19c3"></a>
**q3** · supplied deployments · established

The observation is Keep the first property order and set v to a singleton containing "x"..
The recorded intent is preserve, supplied by {"kind": "control", "record": "0fd9052822a6c41e477d7ff646db78c5f710d32d378767580990d0756dce8a58"}.
The domain is [{"args": ["3"], "expected": {"return": "[START_OBJECT, a, 1, v, x, END_OBJECT]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the first property order and set v to a singleton containing \"x\"."].

[Original evidence](<receipts/5e710348bf61abf383a6c089dd6bd3a62c2ff4ac164d1e187493d6fb86d8299a.json>).

<a id="claim-e69a4ef105f6966af7a03bce"></a>
**q4** · supplied deployments · established

The observation is Use v=["x",""] with the first property order, then parse the output independently..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "ee44b6e0a90435658fe9ad769b109ca03555084337222a09c26bdf1f5b4883c0"}.
The domain is [{"args": ["4"], "expected": {"return": "[START_OBJECT, a, 1, v, START_ARRAY, x, END_ARRAY, END_OBJECT]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use v=[\"x\",\"\"] with the first property order, then parse the output independently."].

[Original evidence](<receipts/2e3208275f9775de073246af256c654ed08d6e4c1fb0dd0313ab8429adfd706e.json>).

<a id="claim-2081996d125d4216a1cf8031"></a>
**q5** · supplied deployments · established

The observation is Replace the inclusion filter with a contentFilter whose equals("x") throws an identifiable exception. Give v one x, specify value inclusion ALWAYS and inspect the public mapping exception path..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "path=true,false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "57a51b28c6c5ebc1c2fd382db27baa2cc385803208034a03a44d137aa0d3cbe2"}.
The domain is [{"args": ["5"], "expected": {"return": "path=true,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Replace the inclusion filter with a contentFilter whose equals(\"x\") throws an identifiable exception. Give v one x, specify value inclusion ALWAYS and inspect the public mapping exception path."].

[Original evidence](<receipts/10d31834cb9334842995e9836abc43a00e3d290b60e29ba9f8c242a4e0c5c14d.json>).

<a id="claim-daa231152bde6a8190b298d7"></a>
**q6** · supplied deployments · established

The observation is Keep both flags and content NON_EMPTY. Serialize v declared Iterable<String>, backed by an Iterable whose iterator() always returns the same iterator initially holding just x. Make v the last property and keep property inclusion ALWAYS..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, a, 1, v, START_ARRAY, END_ARRAY, END_OBJECT]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "292b63322a9e0508515287e1c3e0e1da40ee765c1c93b70f846b1dafb74d19e4"}.
The domain is [{"args": ["6"], "expected": {"return": "read error"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep both flags and content NON_EMPTY. Serialize v declared Iterable<String>, backed by an Iterable whose iterator() always returns the same iterator initially holding just x. Make v the last property and keep property inclusion ALWAYS."].

[Original evidence](<receipts/0b1720e160425252f2da33c68d1022cbc52a775e44cdab23fbd781f7667429ab.json>).


<a id="entries"></a>
### Public entries

<a id="entry-34c6b6d8209faaddad8df891"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

