## Preservation review

- Registered checks [4 established](#claim-6105fbfef9780a71e2834ac0).
- Control checks [1 established](#claim-a893616ee4e46a71ce0da448).
- Allowed differences [q1](#claim-6105fbfef9780a71e2834ac0), [q2](#claim-b8e83c5dfa0c34b0321f0444), [q4](#claim-ed5346fba93f97d2d2dd5115).
  [q1](#claim-6105fbfef9780a71e2834ac0) applies {"allowedChanges": [{"expectedNew": {"return": "[bean/a],bean,bean,false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4f237624c98debb96ea1a3236cbeca852f57de473f6d10d5238e8cd2523146c9"}.
  [q2](#claim-b8e83c5dfa0c34b0321f0444) applies {"allowedChanges": [{"expectedNew": {"return": "[bean/a],bean,bean,false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "813c45aead2e7fa8058c90f487ef81dcabb003af34d3fdd79c63168f59d3fefc"}.
  [q4](#claim-ed5346fba93f97d2d2dd5115) applies {"allowedChanges": [{"expectedNew": {"return": "[bean/a],slot,slot,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "70016bfa091a79cfd562fc2f7c38fc23a29106eb0e3458e2085522538c3373d4"}.
- Established [q1](#claim-6105fbfef9780a71e2834ac0). Register the two bindings in that order and rewrite the target.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-6105fbfef9780a71e2834ac0"></a>
**q1** · supplied deployments · established

The observation is Register the two bindings in that order and rewrite the target..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[bean/a],bean,bean,false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4f237624c98debb96ea1a3236cbeca852f57de473f6d10d5238e8cd2523146c9"}.
The domain is [{"args": ["1"], "expected": {"return": "[],bean,bean,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Register the two bindings in that order and rewrite the target."].

[Original evidence](<receipts/ca91702ac13d5f5dce9d482858930e160282b766b6f2f7b39600594210388b66.json>).

<a id="claim-b8e83c5dfa0c34b0321f0444"></a>
**q2** · supplied deployments · established

The observation is Reverse only the registration calls, clear the log at the same point and repeat..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[bean/a],bean,bean,false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "813c45aead2e7fa8058c90f487ef81dcabb003af34d3fdd79c63168f59d3fefc"}.
The domain is [{"args": ["2"], "expected": {"return": "[],bean,bean,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the registration calls, clear the log at the same point and repeat."].

[Original evidence](<receipts/fdebd54facd4453354699cb755ce3122c27635cd3fa892afb6ea0ea36ab3392e.json>).

<a id="claim-a893616ee4e46a71ce0da448"></a>
**q3** · supplied deployments · established

The observation is On a fresh instance register (bean,a) directly and read canonicalName(a)..
The recorded intent is preserve, supplied by {"kind": "control", "record": "968361a28a588b277da4ca8f6f1b2368f142f8e96920f30f8ac8aa0283b91954"}.
The domain is [{"args": ["3"], "expected": {"return": "[bean/a],bean"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a fresh instance register (bean,a) directly and read canonicalName(a)."].

[Original evidence](<receipts/80286df9eec57303503f4837b81029bacb93a80d8d1ee06130a3093b42c7f998.json>).

<a id="claim-ed5346fba93f97d2d2dd5115"></a>
**q4** · supplied deployments · established

The observation is Use the same acyclic original bindings with a subclass that throws a fixture-specific veto only on (bean,a). Catch that exception from resolveAliases, then read canonicalName(a) and canonicalName(b)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[bean/a],slot,slot,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "70016bfa091a79cfd562fc2f7c38fc23a29106eb0e3458e2085522538c3373d4"}.
The domain is [{"args": ["4"], "expected": {"return": "[],bean,bean,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the same acyclic original bindings with a subclass that throws a fixture-specific veto only on (bean,a). Catch that exception from resolveAliases, then read canonicalName(a) and canonicalName(b)."].

[Original evidence](<receipts/756c7ddec3e7617b177dfb22e346614dfeb73609f973aa2e8ecd0dd06d2e1470.json>).

<a id="claim-4179ec4a9fb9db2cd0eafe34"></a>
**q5** · supplied deployments · established

The observation is Compare two one-alias registries. In X resolve (slot,a) to (bean,a). In Y register (bean,a) directly. On each make one resolveAliases call with the same deterministic resolver mapping bean→middle, middle→final and all other strings to themselves; then call canonicalName(a)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "c7c12cb0a49e0c68801a1fc17d027a3d4d586343fba331a73ade87f618cacc3e"}.
The domain is [{"args": ["5"], "expected": {"return": "final,middle"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Compare two one-alias registries. In X resolve (slot,a) to (bean,a). In Y register (bean,a) directly. On each make one resolveAliases call with the same deterministic resolver mapping bean→middle, middle→final and all other strings to themselves; then call canonicalName(a)."].

[Original evidence](<receipts/bf4d77272fb1e92c1c6b3e91ee05fe72e366cfa1a2ab5937a25810ffef37e1a2.json>).


<a id="entries"></a>
### Public entries

<a id="entry-650abde0a962eab582186e32"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

