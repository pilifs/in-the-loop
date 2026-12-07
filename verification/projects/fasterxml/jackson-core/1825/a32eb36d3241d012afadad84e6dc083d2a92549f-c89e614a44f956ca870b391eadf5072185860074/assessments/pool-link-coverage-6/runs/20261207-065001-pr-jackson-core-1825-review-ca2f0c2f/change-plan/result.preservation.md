## Preservation review

- Registered checks [2 established](#claim-4d22018b28cf1794eb48019a).
- Control checks [3 established](#claim-f4061538d632a972e93262e1).
- Allowed differences none recorded explicitly.
- Established [q10-entry](#claim-4d22018b28cf1794eb48019a). A single public link of r to a recording pool. After L enters its typed recording callback on A, R calls release and returns. Then L returns.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-f4061538d632a972e93262e1"></a>
**q3** · supplied deployments · established

The observation is On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7c1c63e442b8be044fefa76a3742f81786f3a8ad0ebaddd4f44c05222b2e6c20"}.
The domain is [{"args": ["q3"], "expected": {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more."].

[Original evidence](<receipts/2877a854a7a102d7784b1a4669c0415e2bf53027947c4e50d01f4eb4f264a876.json>).

<a id="claim-72eba2d8c9a425af600f774a"></a>
**q4** · supplied deployments · established

The observation is Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4898ea7432cf502b0687bd091036943ef602944911b0a70c141e9be223f93fa5"}.
The domain is [{"args": ["q4"], "expected": {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s."].

[Original evidence](<receipts/a3e9ca6d7b9c54891fc6e416ea94ce4e3a3b9fa1a4dc9f5fab46c023fe473ba9.json>).

<a id="claim-4d22018b28cf1794eb48019a"></a>
**q10-entry** · supplied deployments · established

The observation is A single public link of r to a recording pool. After L enters its typed recording callback on A, R calls release and returns. Then L returns..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "c1058bc8bc28aee52742b42889b6369410373eb97ed0ba235e075993090298de"}.
The domain is [{"args": ["q10-entry"], "expected": {"return": "entries=L:A(r,false)|returns=R,L|linked=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "A single public link of r to a recording pool. After L enters its typed recording callback on A, R calls release and returns. Then L returns."].

[Original evidence](<receipts/55f1d226dc89d1701bad5bf42b3899d1ceede8a4474e1b691b7f2cfd7af20d65.json>).

<a id="claim-d0535de5f1bb9daeaafad7d2"></a>
**q11-entry** · supplied deployments · established

The observation is A single public link of r to a recording pool. After R enters its typed recording callback on A, L calls release and returns. Then R returns..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "0c1e8d1b587cc29a29eaa0c56171ebd9fb28e0694a526cb1e68bc6e4fe7ca31f"}.
The domain is [{"args": ["q11-entry"], "expected": {"return": "entries=R:A(r,false)|returns=L,R|linked=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "A single public link of r to a recording pool. After R enters its typed recording callback on A, L calls release and returns. Then R returns."].

[Original evidence](<receipts/bdfef38966c48a922b63d276a4b8c42dd11f7191d63219e52f6078325f7f9ceb.json>).

<a id="claim-128517089561e2184cb07200"></a>
**q12-serial** · supplied deployments · established

The observation is Acquire and link from a new private concurrent deque. Complete one release, then acquire twice while retaining the first borrower..
The recorded intent is preserve, supplied by {"kind": "control", "record": "30b9bfe88413adf9c74611d6187c17b4b87e084f7bb2c4b95b52f759a5667cf0"}.
The domain is [{"args": ["q12-serial"], "expected": {"return": "first=r|second=fresh|rLinked=true|secondLinked=true|pooledCount=0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Acquire and link from a new private concurrent deque. Complete one release, then acquire twice while retaining the first borrower."].

[Original evidence](<receipts/74dda2936b30963f380093ea1a6dc043cd9ec18461163ae6f80963a71ce86056.json>).


<a id="entries"></a>
### Public entries

<a id="entry-02d763fc1f5005c048c8855b"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

