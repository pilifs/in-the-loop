## Preservation review

- Registered checks [3 established](#claim-44694d6f3fbb2397b8441037).
- Control checks [1 established](#claim-6c982ddaa28b2b8dd844e453).
- Allowed differences [q1](#claim-44694d6f3fbb2397b8441037), [q2](#claim-f74bf6891cbaab622f1003ba).
  [q1](#claim-44694d6f3fbb2397b8441037) applies {"allowedChanges": [{"expectedNew": {"return": "false,[A, A, B]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5dbb68ea0a648960297cf2133feb9451eb0a989dcb265a5ed9be97cb070edcd8"}.
  [q2](#claim-f74bf6891cbaab622f1003ba) applies {"allowedChanges": [{"expectedNew": {"return": "false,[B, B, A]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4ead5b970e492f311f8a6cd113461dac8397a5d74df1cc01a1bfe04b269a2116"}.
- Established [q1](#claim-44694d6f3fbb2397b8441037). Compose A then B.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-44694d6f3fbb2397b8441037"></a>
**q1** · supplied deployments · established

The observation is Compose A then B..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false,[A, A, B]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5dbb68ea0a648960297cf2133feb9451eb0a989dcb265a5ed9be97cb070edcd8"}.
The domain is [{"args": ["1"], "expected": {"return": "false,per-method"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Compose A then B."].

[Original evidence](<receipts/f36b3e307074d40ff82e68127ed0523ec40011069a7f0a4a89dc7ae446e7705c.json>).

<a id="claim-f74bf6891cbaab622f1003ba"></a>
**q2** · supplied deployments · established

The observation is Reverse only the operands to `Pointcuts.union(B,A)`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false,[B, B, A]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4ead5b970e492f311f8a6cd113461dac8397a5d74df1cc01a1bfe04b269a2116"}.
The domain is [{"args": ["2"], "expected": {"return": "false,per-method"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the operands to `Pointcuts.union(B,A)`."].

[Original evidence](<receipts/336699f69e88c2bd408f049bfffd56b8be3abbd8ae569f2105fc5d032a9fb1cb.json>).

<a id="claim-6c982ddaa28b2b8dd844e453"></a>
**q3** · supplied deployments · established

The observation is Use A alone with its original class and method predicates..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7dfed1860aaa0c08f0ed00545140ba6a40c5ab1cb41150fd8f1cabeef2b18341"}.
The domain is [{"args": ["3"], "expected": {"return": "false,[A]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use A alone with its original class and method predicates."].

[Original evidence](<receipts/fb50a00a7406419e3f6398ad3be94869771e5d38284b77dd3bf3daf7f057d7c1.json>).

<a id="claim-50650bcaf1b53ab9809a95fb"></a>
**q4** · supplied deployments · established

The observation is Keep both method predicates rejecting except A matches method `hit`; compare a call with A’s class filter false to a second call with it true, on the same target declaring `hit`. B stays eligible and never matches..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4324e10f05427755f353c39b2b642c46a47aebec69708c464ec85cc94dacffb9"}.
The domain is [{"args": ["4"], "expected": {"return": "false,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep both method predicates rejecting except A matches method `hit`; compare a call with A’s class filter false to a second call with it true, on the same target declaring `hit`. B stays eligible and never matches."].

[Original evidence](<receipts/bd50d7d7a95897a05bb18fd7d3db7cd2d8d1a0823b741ecd35449853c602977f.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c349390dfcb7f450d8eb16ed"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

