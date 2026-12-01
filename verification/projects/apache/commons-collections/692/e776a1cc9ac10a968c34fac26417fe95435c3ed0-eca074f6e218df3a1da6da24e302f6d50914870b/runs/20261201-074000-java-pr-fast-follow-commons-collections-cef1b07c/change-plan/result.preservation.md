## Preservation review

- Registered checks [3 established](#claim-143c16ddccd132eb6037122e).
- Control checks [1 established](#claim-5a9fea8ac2d828c52bbccd21).
- Allowed differences [q1](#claim-143c16ddccd132eb6037122e), [q4](#claim-97e47606d2d82519cb04fb05).
  [q1](#claim-143c16ddccd132eb6037122e) applies {"allowedChanges": [{"expectedNew": {"return": "false,2,2,5"}, "input": 0}]}. Source {"kind": "selected claim", "record": "60175114be0180be1db98892b2a19faf6afed630c5d7293cc31d9aea2ec44324"}.
  [q4](#claim-97e47606d2d82519cb04fb05) applies {"allowedChanges": [{"expectedNew": {"return": "false,2,2,5"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c052df2febf01e41ef1518fe8758ca2c659661f6d5bd613795600d528f3a4bce"}.
- Established [q1](#claim-143c16ddccd132eb6037122e). Apply A.retainAll(B).
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-143c16ddccd132eb6037122e"></a>
**q1** · supplied deployments · established

The observation is Apply A.retainAll(B)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false,2,2,5"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "60175114be0180be1db98892b2a19faf6afed630c5d7293cc31d9aea2ec44324"}.
The domain is [{"args": ["1"], "expected": {"return": "true,0,0,5"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Apply A.retainAll(B)."].

[Original evidence](<receipts/af99736748072a95b77737406d380d29e945a94c5440f484a68227846430370a.json>).

<a id="claim-d45c0846f57f4b603f18eaf5"></a>
**q2** · supplied deployments · established

The observation is Reverse only the direction, calling B.retainAll(A) with the same initial bags..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "203edf8573f2b7dd8de84190c80e806cd4b36457db11dec179c7927b446faa59"}.
The domain is [{"args": ["2"], "expected": {"return": "true,2,2,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the direction, calling B.retainAll(A) with the same initial bags."].

[Original evidence](<receipts/510f238bd0ecb58bd8f19bc5eb50d84c9493e7df4f0a98bea28fdc9b52a91346.json>).

<a id="claim-5a9fea8ac2d828c52bbccd21"></a>
**q3** · supplied deployments · established

The observation is Start A with two copies and retain against an empty bag..
The recorded intent is preserve, supplied by {"kind": "control", "record": "e47f08367c2c008a07bffdec5c21593bb892fcedc5be5c4c256fcca828d054c3"}.
The domain is [{"args": ["3"], "expected": {"return": "true,0,0,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start A with two copies and retain against an empty bag."].

[Original evidence](<receipts/b5b5d53d8e1efad75f178e84c902b5ccb7380aa34dd50b85a0dacab67d8024f6.json>).

<a id="claim-97e47606d2d82519cb04fb05"></a>
**q4** · supplied deployments · established

The observation is Use an ordinary List containing five "p" values as the retainAll argument. Read A’s count and size after the call and the original list length..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false,2,2,5"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c052df2febf01e41ef1518fe8758ca2c659661f6d5bd613795600d528f3a4bce"}.
The domain is [{"args": ["4"], "expected": {"return": "true,0,0,5"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use an ordinary List containing five \"p\" values as the retainAll argument. Read A’s count and size after the call and the original list length."].

[Original evidence](<receipts/ff9aa239b8b1e72f6a21dfa7f9b0d11acd8145b5537e3d36dac4849100f01ea8.json>).


<a id="entries"></a>
### Public entries

<a id="entry-e7fe95cd33a3c9a29d1babd5"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

