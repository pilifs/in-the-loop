## Preservation review

- Registered checks [3 established](#claim-659762129886a792c00b6ca9).
- Control checks [1 established](#claim-78cd17c131efdb8789615765).
- Allowed differences [q1](#claim-659762129886a792c00b6ca9), [q2](#claim-d918b7ccfef57c3d3d33f6dd), [q4](#claim-564ac42b65040bcab4a38c22).
  [q1](#claim-659762129886a792c00b6ca9) applies {"allowedChanges": [{"expectedNew": {"return": "[ACTIVE, INACTIVE]|ACTIVE|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d957fa14d0f010af8feb7da0dc2b5bc0ba5adac0773686b6413f37494c939893"}.
  [q2](#claim-d918b7ccfef57c3d3d33f6dd) applies {"allowedChanges": [{"expectedNew": {"return": "[INACTIVE, ACTIVE]|ACTIVE|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5765152a60b913ebf842d093e10bf47e4c4b6935af663348b99864a1a0babed9"}.
  [q4](#claim-564ac42b65040bcab4a38c22) applies {"allowedChanges": [{"expectedNew": {"return": "[ACTIVE, INACTIVE]|ACTIVE|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "475d4af3000cc686486d215e25ab923bdaaa4f97844f30f598b5657891cf06e4"}.
- Established [q1](#claim-659762129886a792c00b6ca9). Use symbols [ACTIVE,INACTIVE].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-659762129886a792c00b6ca9"></a>
**q1** · supplied deployments · established

The observation is Use symbols [ACTIVE,INACTIVE]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[ACTIVE, INACTIVE]|ACTIVE|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d957fa14d0f010af8feb7da0dc2b5bc0ba5adac0773686b6413f37494c939893"}.
The domain is [{"args": ["1"], "expected": {"return": "[ACTIVE, INACTIVE]|null|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use symbols [ACTIVE,INACTIVE]."].

[Original evidence](<receipts/50f88dd7b06a4b1ba0f096a087b43fe91a8747b95f628a225826da8de0804c28.json>).

<a id="claim-d918b7ccfef57c3d3d33f6dd"></a>
**q2** · supplied deployments · established

The observation is Reverse only the symbol list to [INACTIVE,ACTIVE]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[INACTIVE, ACTIVE]|ACTIVE|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5765152a60b913ebf842d093e10bf47e4c4b6935af663348b99864a1a0babed9"}.
The domain is [{"args": ["2"], "expected": {"return": "[INACTIVE, ACTIVE]|null|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the symbol list to [INACTIVE,ACTIVE]."].

[Original evidence](<receipts/7774e6fa780fd5384aa66a23bf435cf08a085db9443f7e6c8b555d364ef8d4b0.json>).

<a id="claim-78cd17c131efdb8789615765"></a>
**q3** · supplied deployments · established

The observation is Use the no-default createEnum overload with the original symbols..
The recorded intent is preserve, supplied by {"kind": "control", "record": "8923bb00a36113dde9a3983fb97f009491240cceccad5e3e39cc76f9f0634e9d"}.
The domain is [{"args": ["3"], "expected": {"return": "[ACTIVE, INACTIVE]|null|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the no-default createEnum overload with the original symbols."].

[Original evidence](<receipts/7483976158b23791304c79129bd568a80ec99ce72e1c00052e13b5fda6419b6e.json>).

<a id="claim-564ac42b65040bcab4a38c22"></a>
**q4** · supplied deployments · established

The observation is On the original input use IdlUtils.writeIdlSchema, parse the result, then inspect getMainSchema()..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[ACTIVE, INACTIVE]|ACTIVE|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "475d4af3000cc686486d215e25ab923bdaaa4f97844f30f598b5657891cf06e4"}.
The domain is [{"args": ["4"], "expected": {"return": "[ACTIVE, INACTIVE]|null|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the original input use IdlUtils.writeIdlSchema, parse the result, then inspect getMainSchema()."].

[Original evidence](<receipts/a82ba05501652d5f4a443d6f3c3218ac2b1c6a879d44cd3f59655bb29ea834c4.json>).


<a id="entries"></a>
### Public entries

<a id="entry-9adb26abe90f1655b0b3394e"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

