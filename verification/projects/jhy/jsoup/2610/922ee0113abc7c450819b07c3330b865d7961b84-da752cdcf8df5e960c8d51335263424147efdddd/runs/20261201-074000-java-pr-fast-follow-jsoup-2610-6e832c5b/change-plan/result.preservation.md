## Preservation review

- Registered checks [3 established](#claim-05b93a0e3777848d7d2c630e).
- Control checks [1 established](#claim-2fcddb200a3dd70aecac880a).
- Allowed differences [q1](#claim-05b93a0e3777848d7d2c630e), [q4](#claim-d0f93d0f249b43566b4ed4dc).
  [q1](#claim-05b93a0e3777848d7d2c630e) applies {"allowedChanges": [{"expectedNew": {"return": "[a]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9d250693385ce563bd00a2a6900dc985756daf85b01b9997a66a9acdd4ab9462"}.
  [q4](#claim-d0f93d0f249b43566b4ed4dc) applies {"allowedChanges": [{"expectedNew": {"return": "[a, b]|[a, b]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "98b825e368b10088b251c551da8f0fa172942b00ea237796148f1892b35d6bd3"}.
- Established [q1](#claim-05b93a0e3777848d7d2c630e). Use the fixture in the stated sibling order.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-05b93a0e3777848d7d2c630e"></a>
**q1** · supplied deployments · established

The observation is Use the fixture in the stated sibling order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[a]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9d250693385ce563bd00a2a6900dc985756daf85b01b9997a66a9acdd4ab9462"}.
The domain is [{"args": ["1"], "expected": {"return": "[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the fixture in the stated sibling order."].

[Original evidence](<receipts/b7fb6c2e95ef9b018db62bd6dc588dbef4aae9c062837c1291c6887f39d9a31d.json>).

<a id="claim-d7f8e1503553a2b377b19a7e"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two top-level elements..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "2726ceb3ccf658e7ea8808eff2ed5a1e1a0b28a5c4ec8a48823b3226e20d2f42"}.
The domain is [{"args": ["2"], "expected": {"return": "[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two top-level elements."].

[Original evidence](<receipts/e20db361009ff8692c34c3ad0f0d0b2469992c1b425a6678b4b29fa56590c125.json>).

<a id="claim-2fcddb200a3dd70aecac880a"></a>
**q3** · supplied deployments · established

The observation is On the original DOM remove only the descendant term from the query and select `article:has(+ div)`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "b12adf26cb348f79eeb586cf5f35638d90fbc99d6ad1c5e03baa0b09dcdc7394"}.
The domain is [{"args": ["3"], "expected": {"return": "[a]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the original DOM remove only the descendant term from the query and select `article:has(+ div)`."].

[Original evidence](<receipts/607d377c44cbe0f32bffcd79fd21f7a69d38e168d84e23fdd69fbd439e99bbe1.json>).

<a id="claim-d0f93d0f249b43566b4ed4dc"></a>
**q4** · supplied deployments · established

The observation is Append another identical pair with anchor ID `b`. Select using `article:has(> missing, + div span)`, then reuse the query with its two alternatives exchanged..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[a, b]|[a, b]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "98b825e368b10088b251c551da8f0fa172942b00ea237796148f1892b35d6bd3"}.
The domain is [{"args": ["4"], "expected": {"return": "[]|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Append another identical pair with anchor ID `b`. Select using `article:has(> missing, + div span)`, then reuse the query with its two alternatives exchanged."].

[Original evidence](<receipts/562cfd858b74b0b6744b803044c4e09a7ac92612ae442f8b053975428a806716.json>).


<a id="entries"></a>
### Public entries

<a id="entry-0b765f6a42e5699e3651d303"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

