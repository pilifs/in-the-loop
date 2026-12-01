## Preservation review

- Registered checks [3 established](#claim-12f037f538960ca492408b47).
- Control checks [1 established](#claim-3379ac519964025506361a56).
- Allowed differences [q1](#claim-12f037f538960ca492408b47), [q2](#claim-b9de753a90ac34f44e76523d), [q4](#claim-05226ad0519a39ffe4b471a8).
  [q1](#claim-12f037f538960ca492408b47) applies {"allowedChanges": [{"expectedNew": {"return": "[ok, ok]|[A, B]|[A, B]|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "bf63fdfb90d7559a831e0263e46bb91aae532db77b7d5e8b388f5c6bbf23771b"}.
  [q2](#claim-b9de753a90ac34f44e76523d) applies {"allowedChanges": [{"expectedNew": {"return": "[ok, ok]|[B, A]|[B, A]|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ba8caaa5a6f78df87ebbda209f2ef7755aaa836579e2175894d6b6ac191ac443"}.
  [q4](#claim-05226ad0519a39ffe4b471a8) applies {"allowedChanges": [{"expectedNew": {"return": "[DatabindException:true]|[A, S]|[A]|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "183f28347391108b64548126b520f2a9ec78dfdb3ddaa939c084789319bb339b"}.
- Established [q1](#claim-12f037f538960ca492408b47). Write beans A then B.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-12f037f538960ca492408b47"></a>
**q1** · supplied deployments · established

The observation is Write beans A then B..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[ok, ok]|[A, B]|[A, B]|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "bf63fdfb90d7559a831e0263e46bb91aae532db77b7d5e8b388f5c6bbf23771b"}.
The domain is [{"args": ["1"], "expected": {"return": "[ClassCastException, ClassCastException]|[]|[]|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Write beans A then B."].

[Original evidence](<receipts/6c149098635ea2392f11cb26f40b418f0e9ed4a1d97437a1aa1e3815c3ec2a18.json>).

<a id="claim-b9de753a90ac34f44e76523d"></a>
**q2** · supplied deployments · established

The observation is Reverse only the bean order to B then A..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[ok, ok]|[B, A]|[B, A]|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ba8caaa5a6f78df87ebbda209f2ef7755aaa836579e2175894d6b6ac191ac443"}.
The domain is [{"args": ["2"], "expected": {"return": "[ClassCastException, ClassCastException]|[]|[]|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the bean order to B then A."].

[Original evidence](<receipts/3df505eba010946a12349e81df4ce117630dbf8cc9cde15bbdeed357210abd5f.json>).

<a id="claim-3379ac519964025506361a56"></a>
**q3** · supplied deployments · established

The observation is Use mapper.writer().writeValue(g,bean) with A..
The recorded intent is preserve, supplied by {"kind": "control", "record": "742495be1129864f611a6dfc0479648e8aa955a4d02407baea946c86738a7283"}.
The domain is [{"args": ["3"], "expected": {"return": "[ok]|[A]|[A]|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use mapper.writer().writeValue(g,bean) with A."].

[Original evidence](<receipts/1dc08c76a82971e93a89e54a764ec84f0ce6b15bf1f4ff095264378223449065.json>).

<a id="claim-05226ad0519a39ffe4b471a8"></a>
**q4** · supplied deployments · established

The observation is Use a bean with id A whose close throws a checked Exception. After catching the mapper failure, write the string sentinel S to the same g..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[DatabindException:true]|[A, S]|[A]|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "183f28347391108b64548126b520f2a9ec78dfdb3ddaa939c084789319bb339b"}.
The domain is [{"args": ["4"], "expected": {"return": "[ClassCastException]|[S]|[]|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a bean with id A whose close throws a checked Exception. After catching the mapper failure, write the string sentinel S to the same g."].

[Original evidence](<receipts/3542b5896fc18f4e617f39e712bf37e3235974681c53d456af5af6fc6ea8ba16.json>).


<a id="entries"></a>
### Public entries

<a id="entry-98405558c68800349d847aec"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

