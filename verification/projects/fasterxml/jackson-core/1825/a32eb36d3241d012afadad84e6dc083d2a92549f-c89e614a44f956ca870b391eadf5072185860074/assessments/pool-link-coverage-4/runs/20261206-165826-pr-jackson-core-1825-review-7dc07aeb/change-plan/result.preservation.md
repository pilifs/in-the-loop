## Preservation review

- Registered checks [5 established](#claim-cd16e244d7151115a740ed18).
- Control checks [2 established](#claim-da12078f76bfcdd4e6fe54ac).
- Allowed differences [q1](#claim-cd16e244d7151115a740ed18), [q5](#claim-e6fe81449255fd2f67a6d838), [q6](#claim-57a5a9e7da0f450a16cd9c97).
  [q1](#claim-cd16e244d7151115a740ed18) applies {"allowedChanges": [{"expectedNew": {"return": "link=r|L:A(r,true)|drain=B(r,false)|end=false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d7efbfc04aed2f1447799b57a9ac57b0e8c2423df0f358f88d9c1dcff728b63c"}.
  [q5](#claim-e6fe81449255fd2f67a6d838) applies {"allowedChanges": [{"expectedNew": {"return": "link=r|L:A(r,true)|drain=A(r,false)|end=false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f4644b0a87ba64f27407396a4af10765b1f5d2db17a7c90b01653c8113f39ba5"}.
  [q6](#claim-57a5a9e7da0f450a16cd9c97) applies {"allowedChanges": [{"expectedNew": {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b84d7c8d1b281f785b135bb9ca86ce8902ae1ff7ba9a6da9c6cff2d7538ccb2c"}.
- Established [q1](#claim-cd16e244d7151115a740ed18). After L has saved A in its release, let R finish r.withPool(B), then let L finish its release. R drains r once after both finish.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-cd16e244d7151115a740ed18"></a>
**q1** · supplied deployments · established

The observation is After L has saved A in its release, let R finish r.withPool(B), then let L finish its release. R drains r once after both finish..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "link=r|L:A(r,true)|drain=B(r,false)|end=false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d7efbfc04aed2f1447799b57a9ac57b0e8c2423df0f358f88d9c1dcff728b63c"}.
The domain is [{"args": ["q1"], "expected": {"return": "link=ISE|L:A(r,false)|drain=[]|end=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After L has saved A in its release, let R finish r.withPool(B), then let L finish its release. R drains r once after both finish."].

[Original evidence](<receipts/5e365e3620ec6abf3b7a1b480c74184e0a201e87da2a6271a39a5b153ba0de57.json>).

<a id="claim-deee0d314d727aa8ec706650"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the same two actions: L finishes its release before R tries r.withPool(B). Keep the initial link, actors, arguments, callbacks, samples and final drain..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9fd71ae26442b9f3ba45c5bd37b071de111862e470f812c8d5053ce7d1b605ce"}.
The domain is [{"args": ["q2"], "expected": {"return": "L:A(r,false)|link=r|drain=B(r,false)|end=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the same two actions: L finishes its release before R tries r.withPool(B). Keep the initial link, actors, arguments, callbacks, samples and final drain."].

[Original evidence](<receipts/fc6d17334dd17a94a4c2d07a112faac09f39cb078fb9b2b2bcea9597e8c8b205.json>).

<a id="claim-da12078f76bfcdd4e6fe54ac"></a>
**q3** · supplied deployments · established

The observation is On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7c1c63e442b8be044fefa76a3742f81786f3a8ad0ebaddd4f44c05222b2e6c20"}.
The domain is [{"args": ["q3"], "expected": {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more."].

[Original evidence](<receipts/54a39a8813697c67b2a717d050c5156c3d0017003be3e894f59979200689bb79.json>).

<a id="claim-6554026767a9b03a31e31409"></a>
**q4** · supplied deployments · established

The observation is Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4898ea7432cf502b0687bd091036943ef602944911b0a70c141e9be223f93fa5"}.
The domain is [{"args": ["q4"], "expected": {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s."].

[Original evidence](<receipts/431ce53454f35167589e38c990cb4a6cdd08eef93919729563c2f70cc768735e.json>).

<a id="claim-e6fe81449255fd2f67a6d838"></a>
**q5** · supplied deployments · established

The observation is Use Q1's schedule and change the second link argument from B to the identical A. Mark the first successful installation. Keep both named pool objects, actor identities and drain..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "link=r|L:A(r,true)|drain=A(r,false)|end=false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f4644b0a87ba64f27407396a4af10765b1f5d2db17a7c90b01653c8113f39ba5"}.
The domain is [{"args": ["q5"], "expected": {"return": "link=ISE|L:A(r,false)|drain=[]|end=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Q1's schedule and change the second link argument from B to the identical A. Mark the first successful installation. Keep both named pool objects, actor identities and drain."].

[Original evidence](<receipts/05f82ab31e168084af0f484b9a81b7d0c82dbbf2616548e46704aa8b0aad0c68.json>).

<a id="claim-57a5a9e7da0f450a16cd9c97"></a>
**q6** · supplied deployments · established

The observation is On r already linked to A, invoke withPool(null) inside a duplicate-binding handler catching IllegalStateException. Record handler and exact class, link and entry count at catch, then release..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b84d7c8d1b281f785b135bb9ca86ce8902ae1ff7ba9a6da9c6cff2d7538ccb2c"}.
The domain is [{"args": ["q6"], "expected": {"return": "IllegalStateException|duplicate-handler|true:0,false:1|A(r,false)|normal-release"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On r already linked to A, invoke withPool(null) inside a duplicate-binding handler catching IllegalStateException. Record handler and exact class, link and entry count at catch, then release."].

[Original evidence](<receipts/c9e492f8364bec5b262700c7b37d04306bd4ef46419fbbacecff2d802898dd9d.json>).

<a id="claim-820ea615897aa90b2d6940a7"></a>
**q7** · supplied deployments · established

The observation is Have A record entry then throw the same marker E on its first call only. Link A to r, release and catch E, release again, relink A, then release..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8d0fb38786464b89b181adc4305bbfe24bacb477e20c5dad0de33008545fb133"}.
The domain is [{"args": ["q7"], "expected": {"return": "link=r|A(r,false)|throw=same-E|catch=false:1|retry=silent|relink=r|A(r,false)|end=false:2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Have A record entry then throw the same marker E on its first call only. Link A to r, release and catch E, release again, relink A, then release."].

[Original evidence](<receipts/58f1efc07ce30b5e71d14135da73fba9acb1f308a81ec7af34db5c1cdc7f2c62.json>).


<a id="entries"></a>
### Public entries

<a id="entry-582b5c067ed5d324133c06d8"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

