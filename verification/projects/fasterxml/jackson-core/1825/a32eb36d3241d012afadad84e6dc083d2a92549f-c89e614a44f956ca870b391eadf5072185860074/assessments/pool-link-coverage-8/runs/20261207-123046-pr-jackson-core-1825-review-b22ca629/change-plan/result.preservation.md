## Preservation review

- Control checks [4 established](#claim-8d9119ae789b444e0e9cef27).
- Allowed differences none recorded explicitly.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-8d9119ae789b444e0e9cef27"></a>
**q3** · supplied deployments · established

The observation is On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7c1c63e442b8be044fefa76a3742f81786f3a8ad0ebaddd4f44c05222b2e6c20"}.
The domain is [{"args": ["q3"], "expected": {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more."].

[Original evidence](<receipts/85a78ed159d46b177613a26372e839a51edd89f01347ad4b7ef93b19a3ff4529.json>).

<a id="claim-e80e47acc2396b3dec2e555a"></a>
**q4** · supplied deployments · established

The observation is Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4898ea7432cf502b0687bd091036943ef602944911b0a70c141e9be223f93fa5"}.
The domain is [{"args": ["q4"], "expected": {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s."].

[Original evidence](<receipts/b194527b5704b2475eb90e278152f3a4689aa5fb705836e9025b06a5530f9ffd.json>).

<a id="claim-231c675145e3409f3bb3b492"></a>
**q19** · supplied deployments · established

The observation is Start fresh empty r with distinct exact leaf instances A and B. Release empty r. Link r to A and attempt B while occupied. At catch record exception and retained link. Release r, link the same r to the very same A again, then release again. Count typed entries cumulatively at the empty release and both successful drains..
The recorded intent is preserve, supplied by {"kind": "control", "record": "f37c8215050794b8bf57dca07f560df8425b039d4877b8f18b08ac8097ca7879"}.
The domain is [{"args": ["q19"], "expected": {"return": "entries=empty:0,first:1,second:2|typed=A(r),A(r)|links=r,r|duplicate=IllegalStateException|end=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start fresh empty r with distinct exact leaf instances A and B. Release empty r. Link r to A and attempt B while occupied. At catch record exception and retained link. Release r, link the same r to the very same A again, then release again. Count typed entries cumulatively at the empty release and both successful drains."].

[Original evidence](<receipts/da0034fd0a6a262a011f0663d552f339e55b64e366158d3351a2e17983487c69.json>).

<a id="claim-168a50fccd9846190c5b84bc"></a>
**q20** · supplied deployments · established

The observation is On two fresh exact recyclers r and s, link r to A and retain that binding. Release still-empty s, link s to distinct B, release s, release s a second time, then release r. Read both linked flags at each cut and the exact typed events in order..
The recorded intent is preserve, supplied by {"kind": "control", "record": "8648c83617bfcc3ca98339effbd04921a7ddbca6b358c2dac6a8570d266e684d"}.
The domain is [{"args": ["q20"], "expected": {"return": "links=r,s|emptyEntries=0|typed=B(s),A(r)|secondReleaseSilent=true|rLinkedUntilLast=true|end=false,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On two fresh exact recyclers r and s, link r to A and retain that binding. Release still-empty s, link s to distinct B, release s, release s a second time, then release r. Read both linked flags at each cut and the exact typed events in order."].

[Original evidence](<receipts/562294781b74ba9a2432114cc71f729ae3c51300cf2063126d35aacddac19fe7.json>).


<a id="entries"></a>
### Public entries

<a id="entry-91d97cf77a8b22b249afba54"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

