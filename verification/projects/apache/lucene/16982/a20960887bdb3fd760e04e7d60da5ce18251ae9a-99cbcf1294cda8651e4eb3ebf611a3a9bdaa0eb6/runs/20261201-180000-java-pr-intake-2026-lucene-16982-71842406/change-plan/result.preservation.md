## Preservation review

- Registered checks [3 established](#claim-a4fcb14822d19703cc09c08a).
- Control checks [1 established](#claim-7357702fc040be0ebc48545e).
- Allowed differences none recorded explicitly.
- Established [q1](#claim-a4fcb14822d19703cc09c08a). Starting at 0, score consecutive windows of widths `[1,3]`
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a4fcb14822d19703cc09c08a"></a>
**q1** · supplied deployments · established

The observation is Starting at 0, score consecutive windows of widths `[1,3]`.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "14b4f233608d4e4cd71a7e47672d93cf2d523a5acc573460c4e15a75afca8eb5"}.
The domain is [{"args": ["1"], "expected": {"return": "[0]->1|[1, 2, 3]->END"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Starting at 0, score consecutive windows of widths `[1,3]`"].

[Original evidence](<receipts/bdcaeefa187561367dd9d896c64a3933fe9abb97f6944518bbd9e8b1d6ca2205.json>).

<a id="claim-ab0376dcce862673778d59c8"></a>
**q2** · supplied deployments · established

The observation is Reverse only the width sequence to `[3,1]`. Windows still advance from 0..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "35b622c6f133883ad3a853e1420b2ef355858d38238253d123e5d8bc27197e54"}.
The domain is [{"args": ["2"], "expected": {"return": "[0, 1, 2]->3|[3]->END"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the width sequence to `[3,1]`. Windows still advance from 0."].

[Original evidence](<receipts/ee21739e7d6179d26ac9b7806280f76e9bd58cc240c5428bd8f913f27d8b7252.json>).

<a id="claim-7357702fc040be0ebc48545e"></a>
**q3** · supplied deployments · established

The observation is Score the single window `[0,4)` on a fresh receiver..
The recorded intent is preserve, supplied by {"kind": "control", "record": "b099686f3904fc5f0afb2b57f7e9fc4e8b9b6275ebbcec1ca6a50b87054b41e0"}.
The domain is [{"args": ["3"], "expected": {"return": "[0, 1, 2, 3]->END"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Score the single window `[0,4)` on a fresh receiver."].

[Original evidence](<receipts/299db79150d178d379ac6e03453a771fc68d700a41cf5ad3c309ba8cf3cd8fff.json>).

<a id="claim-851a404f2d0438c3d764303a"></a>
**q4** · supplied deployments · established

The observation is Keep the first window `[0,1)`. Advance the second minimum past the saved continuation and score `[2,4)`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "54f98759098d3b53a6eb9eb566cd6eb99759b62a18d1d6f3d2c79d2f15b8502b"}.
The domain is [{"args": ["4"], "expected": {"return": "[0]->1|[2, 3]->END"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the first window `[0,1)`. Advance the second minimum past the saved continuation and score `[2,4)`."].

[Original evidence](<receipts/2917a42cdc622fc7f30805e9e0e239276fb93c9ffcc4653c5aaa89229a4617bf.json>).


<a id="entries"></a>
### Public entries

<a id="entry-ed97c13a79ebfe1c65e8db07"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

