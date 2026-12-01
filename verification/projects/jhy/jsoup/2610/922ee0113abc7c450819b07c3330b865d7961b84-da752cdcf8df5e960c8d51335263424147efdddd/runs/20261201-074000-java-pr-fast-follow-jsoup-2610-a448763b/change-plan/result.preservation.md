## Preservation review

- Registered checks [3 blocked](#claim-681d358d2a01054c9bd09391).
- Control checks [1 blocked](#claim-a8ac4d94306328ebcc9773f1).
- Allowed differences [q1](#claim-681d358d2a01054c9bd09391), [q4](#claim-1e7787b84bee819cb1ed04f4).
  [q1](#claim-681d358d2a01054c9bd09391) applies {"allowedChanges": [{"expectedNew": {"return": "[a]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9d250693385ce563bd00a2a6900dc985756daf85b01b9997a66a9acdd4ab9462"}.
  [q4](#claim-1e7787b84bee819cb1ed04f4) applies {"allowedChanges": [{"expectedNew": {"return": "[a, b]|[a, b]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "98b825e368b10088b251c551da8f0fa172942b00ea237796148f1892b35d6bd3"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-681d358d2a01054c9bd09391"></a>
**q1** · supplied deployments · blocked

The observation is Use the fixture in the stated sibling order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[a]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9d250693385ce563bd00a2a6900dc985756daf85b01b9997a66a9acdd4ab9462"}.
The domain is [{"args": ["1"], "expected": {"return": "[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the fixture in the stated sibling order."].
First missing evidence: 0.

[Original evidence](<receipts/0987eb363b7c2a66b466218774cde5f2a65fb1bfad6fc2ece41e8e7a9117f56e.json>).

<a id="claim-0c46a1433f713beb9fa3cb62"></a>
**q2** · supplied deployments · blocked

The observation is Reverse only the two top-level elements..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "2726ceb3ccf658e7ea8808eff2ed5a1e1a0b28a5c4ec8a48823b3226e20d2f42"}.
The domain is [{"args": ["2"], "expected": {"return": "[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two top-level elements."].
First missing evidence: 0.

[Original evidence](<receipts/ca0ac261f483b72bce7aadfb1127e2e1de3b93ddb1c325f00129abf7bf0523d6.json>).

<a id="claim-a8ac4d94306328ebcc9773f1"></a>
**q3** · supplied deployments · blocked

The observation is On the original DOM remove only the descendant term from the query and select `article:has(+ div)`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "b12adf26cb348f79eeb586cf5f35638d90fbc99d6ad1c5e03baa0b09dcdc7394"}.
The domain is [{"args": ["3"], "expected": {"return": "[a]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the original DOM remove only the descendant term from the query and select `article:has(+ div)`."].
First missing evidence: 0.

[Original evidence](<receipts/c15c7863a0f65636d97353880801bacd68603257184bdd218b8d3c65fa3b7e53.json>).

<a id="claim-1e7787b84bee819cb1ed04f4"></a>
**q4** · supplied deployments · blocked

The observation is Append another identical pair with anchor ID `b`. Select using `article:has(> missing, + div span)`, then reuse the query with its two alternatives exchanged..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[a, b]|[a, b]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "98b825e368b10088b251c551da8f0fa172942b00ea237796148f1892b35d6bd3"}.
The domain is [{"args": ["4"], "expected": {"return": "[]|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Append another identical pair with anchor ID `b`. Select using `article:has(> missing, + div span)`, then reuse the query with its two alternatives exchanged."].
First missing evidence: 0.

[Original evidence](<receipts/759175617967a3d2c0d45be1ba5968ab9acd47b7eaa993abe75c1c2f27e46a06.json>).


<a id="entries"></a>
### Public entries

<a id="entry-50eba70394a52d3fa6473558"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

