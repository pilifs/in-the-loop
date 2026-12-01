## Preservation review

- Registered checks [3 established](#claim-a64ed2f0ae6a9b8400a1f2a1).
- Control checks [1 established](#claim-f5709e70c393f730cd5f9c19).
- Allowed differences [q1](#claim-a64ed2f0ae6a9b8400a1f2a1), [q2](#claim-820ee32bf997787936f0708d).
  [q1](#claim-a64ed2f0ae6a9b8400a1f2a1) applies {"allowedChanges": [{"expectedNew": {"return": "[false, true, true, false, false]|[false, true, true, false, false]|3,3|3,3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "8fb47f85ba93eab7e65f7bc918c0d318180f8e13e99be8ac2333c6ab561bd690"}.
  [q2](#claim-820ee32bf997787936f0708d) applies {"allowedChanges": [{"expectedNew": {"return": "[false, true, false, true, false]|[false, true, false, true, false]|2,2|2,2"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1721ff3a0976ed211ea24b8e97dc764637d8fe95ff7b17accd0e15eb91930541"}.
- Established [q1](#claim-a64ed2f0ae6a9b8400a1f2a1). Pattern `a**`, then reference `a*`
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a64ed2f0ae6a9b8400a1f2a1"></a>
**q1** · supplied deployments · established

The observation is Pattern `a**`, then reference `a*`.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[false, true, true, false, false]|[false, true, true, false, false]|3,3|3,3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8fb47f85ba93eab7e65f7bc918c0d318180f8e13e99be8ac2333c6ab561bd690"}.
The domain is [{"args": ["1"], "expected": {"return": "[false, true, true, false, false]|[false, true, true, false, false]|4,6|3,3"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pattern `a**`, then reference `a*`"].

[Original evidence](<receipts/be3eda742817bc628bbf6602ae90472c0f2145daa52983ac0f311e84dab1601f.json>).

<a id="claim-820ee32bf997787936f0708d"></a>
**q2** · supplied deployments · established

The observation is Reverse the pattern's token order to `**a` only. The one-star reference is its mechanical collapse `*a`. Keep every candidate and its position fixed..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[false, true, false, true, false]|[false, true, false, true, false]|2,2|2,2"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1721ff3a0976ed211ea24b8e97dc764637d8fe95ff7b17accd0e15eb91930541"}.
The domain is [{"args": ["2"], "expected": {"return": "[false, true, false, true, false]|[false, true, false, true, false]|3,5|2,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse the pattern's token order to `**a` only. The one-star reference is its mechanical collapse `*a`. Keep every candidate and its position fixed."].

[Original evidence](<receipts/e4820d586911d9c0a49aa74f39de011185ed350107d0aa46a859bb936ff77138.json>).

<a id="claim-f5709e70c393f730cd5f9c19"></a>
**q3** · supplied deployments · established

The observation is Quote both stars in `a\*\*` (pattern text) and also probe the word `a**`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4d1dce5b54de902ec4ecb4dd752b22ca7f3a3cdb05e1b35350c284e852840061"}.
The domain is [{"args": ["3"], "expected": {"return": "[false, false, false, false, false, true]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Quote both stars in `a\\*\\*` (pattern text) and also probe the word `a**`."].

[Original evidence](<receipts/62a291206b8d31fdaeffbe98cde59f91375414e179a1058fa7b1a1a579b444a6.json>).

<a id="claim-2be4daf16e6a423d83b34f75"></a>
**q4** · supplied deployments · established

The observation is For the original pattern use the independent public `Operations.run` on the determinized automaton for each candidate..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "a0345ff01e1939e9af4d6d6cd133c04655678dc4ab356960bc0391f065f1390c"}.
The domain is [{"args": ["4"], "expected": {"return": "[false, true, true, false, false]|[false, true, true, false, false]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "For the original pattern use the independent public `Operations.run` on the determinized automaton for each candidate."].

[Original evidence](<receipts/8807809951dc7b1df41f6a7abd82b9400ee3eaf8e26187bc40e85536e5692d44.json>).


<a id="entries"></a>
### Public entries

<a id="entry-203583005d41e2423d77bb00"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

