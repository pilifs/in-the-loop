## Preservation review

- Registered checks [2 blocked, 3 established](#claim-05edcfcbf3268a58275c82d5).
- Control checks [2 established](#claim-2fbdc195c1611b1a40c8985b).
- Allowed differences [q1](#claim-05edcfcbf3268a58275c82d5), [q5](#claim-e0b046a1a266231727bde04b), [q6](#claim-6ad9e9065b2c99bfc1b7e750).
  [q1](#claim-05edcfcbf3268a58275c82d5) applies {"allowedChanges": [{"expectedNew": {"return": "link=r|L:A(r,true)|drain=B(r,false)|end=false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d7efbfc04aed2f1447799b57a9ac57b0e8c2423df0f358f88d9c1dcff728b63c"}.
  [q5](#claim-e0b046a1a266231727bde04b) applies {"allowedChanges": [{"expectedNew": {"return": "link=r|L:A(r,true)|drain=A(r,false)|end=false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f4644b0a87ba64f27407396a4af10765b1f5d2db17a7c90b01653c8113f39ba5"}.
  [q6](#claim-6ad9e9065b2c99bfc1b7e750) applies {"allowedChanges": [{"expectedNew": {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b84d7c8d1b281f785b135bb9ca86ce8902ae1ff7ba9a6da9c6cff2d7538ccb2c"}.
- Established [q2](#claim-25cc24fc1a9cc74d47adfaa7). Reverse only the order of the same two actions: L finishes its release before R tries r.withPool(B). Keep the initial link, actors, arguments, callbacks, samples and final drain.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-05edcfcbf3268a58275c82d5"></a>
**q1** · supplied deployments · blocked

The observation is After L has saved A in its release, let R finish r.withPool(B), then let L finish its release. R drains r once after both finish..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "link=r|L:A(r,true)|drain=B(r,false)|end=false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d7efbfc04aed2f1447799b57a9ac57b0e8c2423df0f358f88d9c1dcff728b63c"}.
The domain is [{"args": ["q1"], "expected": {"return": "link=ISE|L:A(r,false)|drain=[]|end=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After L has saved A in its release, let R finish r.withPool(B), then let L finish its release. R drains r once after both finish."].
First missing evidence: 0.

[Original evidence](<receipts/50944c3fdefd5188c510856a2c1f5860df49b07e06157a2927842b62fd4c143f.json>).

<a id="claim-25cc24fc1a9cc74d47adfaa7"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the same two actions: L finishes its release before R tries r.withPool(B). Keep the initial link, actors, arguments, callbacks, samples and final drain..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9fd71ae26442b9f3ba45c5bd37b071de111862e470f812c8d5053ce7d1b605ce"}.
The domain is [{"args": ["q2"], "expected": {"return": "L:A(r,false)|link=r|drain=B(r,false)|end=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the same two actions: L finishes its release before R tries r.withPool(B). Keep the initial link, actors, arguments, callbacks, samples and final drain."].

[Original evidence](<receipts/3b00afb305f8ccd822593fcb9f57bb4db3505d448bac302a4265d53e5c374050.json>).

<a id="claim-2fbdc195c1611b1a40c8985b"></a>
**q3** · supplied deployments · established

The observation is On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7c1c63e442b8be044fefa76a3742f81786f3a8ad0ebaddd4f44c05222b2e6c20"}.
The domain is [{"args": ["q3"], "expected": {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more."].

[Original evidence](<receipts/c2a817c93840ab985f221fe5cc267c8733c0aedc01a597606604761b4d0fc15c.json>).

<a id="claim-4c7f5993053fd0629b4c0e11"></a>
**q4** · supplied deployments · established

The observation is Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4898ea7432cf502b0687bd091036943ef602944911b0a70c141e9be223f93fa5"}.
The domain is [{"args": ["q4"], "expected": {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s."].

[Original evidence](<receipts/acf8e5d32a99bb8161891d3ffd04a77cf3af61542825c097479b7f16f96c5c52.json>).

<a id="claim-e0b046a1a266231727bde04b"></a>
**q5** · supplied deployments · blocked

The observation is Use Q1's schedule and change the second link argument from B to the identical A. Mark the first successful installation. Keep both named pool objects, actor identities and drain..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "link=r|L:A(r,true)|drain=A(r,false)|end=false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f4644b0a87ba64f27407396a4af10765b1f5d2db17a7c90b01653c8113f39ba5"}.
The domain is [{"args": ["q5"], "expected": {"return": "link=ISE|L:A(r,false)|drain=[]|end=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Q1's schedule and change the second link argument from B to the identical A. Mark the first successful installation. Keep both named pool objects, actor identities and drain."].
First missing evidence: 0.

[Original evidence](<receipts/e0d5387ed6676df0a9593b9633d5e80ce37e5cd8ff9d7568a3e5d8a8e1d30fff.json>).

<a id="claim-6ad9e9065b2c99bfc1b7e750"></a>
**q6** · supplied deployments · established

The observation is On r already linked to A, invoke withPool(null) inside a duplicate-binding handler catching IllegalStateException. Record handler and exact class, link and entry count at catch, then release..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b84d7c8d1b281f785b135bb9ca86ce8902ae1ff7ba9a6da9c6cff2d7538ccb2c"}.
The domain is [{"args": ["q6"], "expected": {"return": "IllegalStateException|duplicate-handler|true:0,false:1|A(r,false)|normal-release"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On r already linked to A, invoke withPool(null) inside a duplicate-binding handler catching IllegalStateException. Record handler and exact class, link and entry count at catch, then release."].

[Original evidence](<receipts/74dca53ce05ed3623ede5730de7061c47d3fd64bcf0bcb366af5129e42d73447.json>).

<a id="claim-591be8bbfe3e5c09bbbc8073"></a>
**q7** · supplied deployments · established

The observation is Have A record entry then throw the same marker E on its first call only. Link A to r, release and catch E, release again, relink A, then release..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8d0fb38786464b89b181adc4305bbfe24bacb477e20c5dad0de33008545fb133"}.
The domain is [{"args": ["q7"], "expected": {"return": "link=r|A(r,false)|throw=same-E|catch=false:1|retry=silent|relink=r|A(r,false)|end=false:2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Have A record entry then throw the same marker E on its first call only. Link A to r, release and catch E, release again, relink A, then release."].

[Original evidence](<receipts/90162176d107669df23b87312dfcbb9d50b549d0490f49a32588b939be35d997.json>).


<a id="entries"></a>
### Public entries

<a id="entry-df841dd588ee28a8dac7c091"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

