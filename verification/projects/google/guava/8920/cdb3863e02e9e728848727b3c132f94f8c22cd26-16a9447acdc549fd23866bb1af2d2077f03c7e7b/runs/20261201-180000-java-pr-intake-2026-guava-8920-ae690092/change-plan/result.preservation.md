## Preservation review

- Registered checks [3 established](#claim-fdeb0bf200ec74d99ac6458b).
- Control checks [1 established](#claim-63a382dd1eccd17821e5866f).
- Allowed differences none recorded explicitly.
- Established [q1](#claim-fdeb0bf200ec74d99ac6458b). Positive hint 1 and the four specified puts
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-fdeb0bf200ec74d99ac6458b"></a>
**q1** · supplied deployments · established

The observation is Positive hint 1 and the four specified puts.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8b420c9050ecee02dbd0ac5b7057807a4e381427df996899d79bf06d09aa35aa"}.
The domain is [{"args": ["1"], "expected": {"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Positive hint 1 and the four specified puts"].

[Original evidence](<receipts/89ce25a974f78ff5e2941ee45b555fae28784bb59e712be2ec0c90d6da9505c6.json>).

<a id="claim-1f85bf5aea8d2fcfe039506c"></a>
**q2** · supplied deployments · established

The observation is Reverse only the put sequence to `C=4,A=3,B=2,A=1`.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "48600a37228a05451c08826407bf64f4c6232078656713955b872605bca6c7d0"}.
The domain is [{"args": ["2"], "expected": {"return": "[C, A, B]|[C=4, A=3, A=1, B=2]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the put sequence to `C=4,A=3,B=2,A=1`"].

[Original evidence](<receipts/887286a6f386f4b80e4559cd7cb839c784cdf8a2f22d9e9c1a6b77ad5a2f7df3.json>).

<a id="claim-63a382dd1eccd17821e5866f"></a>
**q3** · supplied deployments · established

The observation is Change only the hint to 0 on the original fixture.
The recorded intent is preserve, supplied by {"kind": "control", "record": "474b9cc3e99431e030d0e29189eb6142b7048528cbd71d23244d46398c4971de"}.
The domain is [{"args": ["3"], "expected": {"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the hint to 0 on the original fixture"].

[Original evidence](<receipts/1a4340da8e56e0a803c23c8a242a794fa843077c179149d57d65fc8347dd7896.json>).

<a id="claim-791de174870ea4ddb90ba403"></a>
**q4** · supplied deployments · established

The observation is Retain the original built result. On its builder append `B=5` and a duplicate `A=1`, then build again..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "00a369b126e3887f0e827c4ab5650b8597258f1b2c7876e9536672abbc29a690"}.
The domain is [{"args": ["4"], "expected": {"return": "[A=1, A=3, B=2, C=4]|[A=1, A=3, A=1, B=2, B=5, C=4]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Retain the original built result. On its builder append `B=5` and a duplicate `A=1`, then build again."].

[Original evidence](<receipts/57d9566858937030c1a989b269b690ba20d323a12467f93bcb822b635e2ab19d.json>).


<a id="entries"></a>
### Public entries

<a id="entry-cf4f94efac71fd9a9c68ddea"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

