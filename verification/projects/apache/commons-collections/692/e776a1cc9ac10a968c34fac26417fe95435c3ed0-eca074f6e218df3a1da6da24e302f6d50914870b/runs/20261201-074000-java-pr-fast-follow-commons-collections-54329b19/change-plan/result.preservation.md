## Preservation review

- Registered checks [3 blocked](#claim-f20dfeb15c01bea59c4007d6).
- Control checks [1 blocked](#claim-245b747401575815cbc0aee1).
- Allowed differences [q1](#claim-f20dfeb15c01bea59c4007d6), [q4](#claim-80df36a04296c0b60cdde17b).
  [q1](#claim-f20dfeb15c01bea59c4007d6) applies {"allowedChanges": [{"expectedNew": {"return": "false,2,2,5"}, "input": 0}]}. Source {"kind": "selected claim", "record": "60175114be0180be1db98892b2a19faf6afed630c5d7293cc31d9aea2ec44324"}.
  [q4](#claim-80df36a04296c0b60cdde17b) applies {"allowedChanges": [{"expectedNew": {"return": "false,2,2,5"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c052df2febf01e41ef1518fe8758ca2c659661f6d5bd613795600d528f3a4bce"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-f20dfeb15c01bea59c4007d6"></a>
**q1** · supplied deployments · blocked

The observation is Apply A.retainAll(B)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false,2,2,5"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "60175114be0180be1db98892b2a19faf6afed630c5d7293cc31d9aea2ec44324"}.
The domain is [{"args": ["1"], "expected": {"return": "true,0,0,5"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Apply A.retainAll(B)."].
First missing evidence: 0.

[Original evidence](<receipts/d42fda2d9bdbeb315f75441620e0704d3732b82b614c9f901af00aea38d6bdd7.json>).

<a id="claim-53d24a21db84f260d8d41d37"></a>
**q2** · supplied deployments · blocked

The observation is Reverse only the direction, calling B.retainAll(A) with the same initial bags..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "203edf8573f2b7dd8de84190c80e806cd4b36457db11dec179c7927b446faa59"}.
The domain is [{"args": ["2"], "expected": {"return": "true,2,2,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the direction, calling B.retainAll(A) with the same initial bags."].
First missing evidence: 0.

[Original evidence](<receipts/d5c6c82457e7dc1cb6bf7b9c4b6e9d3b45e85b40661ce2dc8639013d31aefbdc.json>).

<a id="claim-245b747401575815cbc0aee1"></a>
**q3** · supplied deployments · blocked

The observation is Start A with two copies and retain against an empty bag..
The recorded intent is preserve, supplied by {"kind": "control", "record": "e47f08367c2c008a07bffdec5c21593bb892fcedc5be5c4c256fcca828d054c3"}.
The domain is [{"args": ["3"], "expected": {"return": "true,0,0,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start A with two copies and retain against an empty bag."].
First missing evidence: 0.

[Original evidence](<receipts/e173b732eae2921c1b85eb8ec9ad2942b88fd28dab07dd2606eaf8869bd329b7.json>).

<a id="claim-80df36a04296c0b60cdde17b"></a>
**q4** · supplied deployments · blocked

The observation is Use an ordinary List containing five "p" values as the retainAll argument. Read A’s count and size after the call and the original list length..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false,2,2,5"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c052df2febf01e41ef1518fe8758ca2c659661f6d5bd613795600d528f3a4bce"}.
The domain is [{"args": ["4"], "expected": {"return": "true,0,0,5"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use an ordinary List containing five \"p\" values as the retainAll argument. Read A’s count and size after the call and the original list length."].
First missing evidence: 0.

[Original evidence](<receipts/4bac4ce8bfbaa1c779049ef70b56ac0fe1286e9135feb9ec4d2904bf4d15d091.json>).


<a id="entries"></a>
### Public entries

<a id="entry-f88155ec7f4235b1943c8587"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

