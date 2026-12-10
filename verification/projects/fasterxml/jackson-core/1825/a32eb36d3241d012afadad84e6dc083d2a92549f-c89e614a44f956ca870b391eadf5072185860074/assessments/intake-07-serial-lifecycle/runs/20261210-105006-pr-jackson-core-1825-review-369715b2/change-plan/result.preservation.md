## Preservation review

- Registered checks [4 established](#claim-cc8d50611a503f298fe63f4f).
- Control checks [3 established](#claim-63e0ffc769d199e0c2035773).
- Allowed differences [q6](#claim-12a6fb41200f776ac7ebed26).
  [q6](#claim-12a6fb41200f776ac7ebed26) applies {"allowedChanges": [{"expectedNew": {"return": "handler=outer/NullPointerException|counts=00,00,00,10,00|links=true,true,false,true|same=true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "67e8083e4697fb0ec438b871504ad9dcb2b2831b8ab203fa368616c198d26add"}.
- Established [s1](#claim-cc8d50611a503f298fe63f4f). Borrow r from A. Release r once, then borrow t from A.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-cc8d50611a503f298fe63f4f"></a>
**s1** · supplied deployments · established

The observation is Borrow r from A. Release r once, then borrow t from A..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "f6e72d5f035c0acf9b0154e34a154d586123f2a385d282ccafac409e3d64a1bb"}.
The domain is [{"args": ["s1"], "expected": {"return": "counts=0,0,1,0|links=true,false,true|same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Borrow r from A. Release r once, then borrow t from A."].

[Original evidence](<receipts/553291b529d4c42593e8a2849be63fa7d6a37532c4862ac1dec0832ac5de49d4.json>).

<a id="claim-24cf53c29f08c97c78012adb"></a>
**s2** · supplied deployments · established

The observation is Repeat S1, reversing only the order of release(r) and borrow(t)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "918f245c14643bf7791e7a2b9d8f3840ef263f2b7df8eac45c5bcc05bb7cdd8a"}.
The domain is [{"args": ["s2"], "expected": {"return": "counts=0,0,0,1|distinct=true|beforeRelease=true,true|afterRelease=false,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat S1, reversing only the order of release(r) and borrow(t)."].

[Original evidence](<receipts/6a5d965c9f67b356085487c1a25cea516ee11f2e275519fb8939f289d7c45477.json>).

<a id="claim-63e0ffc769d199e0c2035773"></a>
**s3** · supplied deployments · established

The observation is Borrow r from A and s from fresh B. Release r. Borrow t from B while s stays held. Borrow u from A..
The recorded intent is preserve, supplied by {"kind": "control", "record": "8c75e41b58a8f69a50a6e909018266b095339f371475ee12c4b512f9644070b5"}.
The domain is [{"args": ["s3"], "expected": {"return": "counts=00,00,00,10,10,00|release=false,true|freshB=true|sameA=true|held=true,true,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Borrow r from A and s from fresh B. Release r. Borrow t from B while s stays held. Borrow u from A."].

[Original evidence](<receipts/5047d187513986c90dd8c7cf23fa6c7f29dd3dbc29c70fa860793fa1d1dbb52c.json>).

<a id="claim-04d36e7137174cbc22f83253"></a>
**s4** · supplied deployments · established

The observation is From fresh A call acquirePooled() directly. Read its link, invoke releaseToPool() on this unlinked r, then use A.releasePooled(r) and A.acquirePooled()..
The recorded intent is preserve, supplied by {"kind": "control", "record": "79eefb3d44fe64fadebdeeda7c181d7dc3d83557a8cb051799278745a988e7ac"}.
The domain is [{"args": ["s4"], "expected": {"return": "counts=0,0,0,1,0|alwaysUnlinked=true|same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "From fresh A call acquirePooled() directly. Read its link, invoke releaseToPool() on this unlinked r, then use A.releasePooled(r) and A.acquirePooled()."].

[Original evidence](<receipts/17e64cf6d0cc34e1bb3a0d7ba3886f7b98ae6a213f9b189efe06307f88734210.json>).

<a id="claim-39c4621cc12401a57eeed734"></a>
**s5** · supplied deployments · established

The observation is Complete S1, keep t held, then borrow u from A again..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "32fe9657164ab4159f5b5457649d9c668f31411e6f9cdfe1b8f96c4599ca2a8a"}.
The domain is [{"args": ["s5"], "expected": {"return": "counts=0,0,1,0,0|links=true,false,true|same=true|extraDistinct=true|held=true,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Complete S1, keep t held, then borrow u from A again."].

[Original evidence](<receipts/1189d426ffae0dc7703095914595f7fac37473b710dde953f444205a541254b0.json>).

<a id="claim-c37124fb7070b5aea8d471ce"></a>
**occupied-non-null** · supplied deployments · established

The observation is Create independent deques A and B. Borrow r from A, then call r.withPool(B) inside a duplicate-binding handler with an outer RuntimeException handler. Read both counts and the link at the handler, release r, and borrow t from A. Stop with t held..
The recorded intent is preserve, supplied by {"kind": "control", "record": "205a3e5d6afc4fecf4b5b6c9ca5ed457ea983c4658a3b88d1741b8690713256d"}.
The domain is [{"args": ["occupied-non-null"], "expected": {"return": "handler=duplicate/IllegalStateException|counts=00,00,00,10,00|links=true,true,false,true|same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Create independent deques A and B. Borrow r from A, then call r.withPool(B) inside a duplicate-binding handler with an outer RuntimeException handler. Read both counts and the link at the handler, release r, and borrow t from A. Stop with t held."].

[Original evidence](<receipts/5cf9f925622245571bff9b8ba5cdde7eb869934d6f66784cd2fa18280197ea89.json>).

<a id="claim-12a6fb41200f776ac7ebed26"></a>
**q6** · supplied deployments · established

The observation is Create independent deques A and B. Borrow r from A, then call r.withPool(null) inside a duplicate-binding handler with an outer RuntimeException handler. Read both counts and the link at the handler, release r, and borrow t from A. Stop with t held..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "handler=outer/NullPointerException|counts=00,00,00,10,00|links=true,true,false,true|same=true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "67e8083e4697fb0ec438b871504ad9dcb2b2831b8ab203fa368616c198d26add"}.
The domain is [{"args": ["q6"], "expected": {"return": "handler=duplicate/IllegalStateException|counts=00,00,00,10,00|links=true,true,false,true|same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Create independent deques A and B. Borrow r from A, then call r.withPool(null) inside a duplicate-binding handler with an outer RuntimeException handler. Read both counts and the link at the handler, release r, and borrow t from A. Stop with t held."].

[Original evidence](<receipts/093f52eaca458e03d9df0c8269c50b8e958072df98e89306cf18f0bc4e7ce507.json>).


<a id="entries"></a>
### Public entries

<a id="entry-e63caa13ddb649b0f7b47a47"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

