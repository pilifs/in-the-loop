## Preservation review

- Control checks [2 established](#claim-9cf697a15c799e1a06d8cfcf).
- Allowed differences none recorded explicitly.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-9cf697a15c799e1a06d8cfcf"></a>
**q3** · supplied deployments · established

The observation is On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7c1c63e442b8be044fefa76a3742f81786f3a8ad0ebaddd4f44c05222b2e6c20"}.
The domain is [{"args": ["q3"], "expected": {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more."].

[Original evidence](<receipts/6f5647a976d425e5df557f6a01898cf670f5b634c811d0c153fd980472fc80d4.json>).

<a id="claim-7e0883d3fbbf1116c0563de0"></a>
**q4** · supplied deployments · established

The observation is Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4898ea7432cf502b0687bd091036943ef602944911b0a70c141e9be223f93fa5"}.
The domain is [{"args": ["q4"], "expected": {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s."].

[Original evidence](<receipts/8ac692aeeb01b19dd6b2e25394d2b5daa92dfbe0540be67af4acf0a8bb605013.json>).


<a id="entries"></a>
### Public entries

<a id="entry-04edc0daa1f00a8aa88328f1"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

