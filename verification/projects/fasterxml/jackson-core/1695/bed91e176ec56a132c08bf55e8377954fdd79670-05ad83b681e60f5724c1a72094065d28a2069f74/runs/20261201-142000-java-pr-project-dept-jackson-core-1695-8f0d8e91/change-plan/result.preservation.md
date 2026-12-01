## Preservation review

- Registered checks [5 established](#claim-c3b4e91957c3df9cd6179617).
- Control checks [1 established](#claim-ef8de2616f8ac2a547532f4d).
- Allowed differences [q1](#claim-c3b4e91957c3df9cd6179617), [q2](#claim-d74e965da8fb585f56bf6290), [q3](#claim-ef8de2616f8ac2a547532f4d), [q4](#claim-2ecf0bbf84dde9efdcc82b0e), [q5](#claim-f1807143af4429a6450e361e), [q6](#claim-07ded564ecd5dd080fe73d24).
  [q1](#claim-c3b4e91957c3df9cd6179617) applies {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[W[], ok]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4bb9574b0d85eec0e17218d17da316bd28499c69f6832bc8ba9c3de3d99aba2f"}.
  [q2](#claim-d74e965da8fb585f56bf6290) applies {"allowedChanges": [{"expectedNew": {"return": "[write6261, close, release]|[W[], ok]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "698a245f338d14cbeb66625b700938cf7281a82963d13621bca5a331347efc7d"}.
  [q3](#claim-ef8de2616f8ac2a547532f4d) applies {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[ok, ok]"}, "input": 0}]}. Source {"kind": "control", "record": "680b5137a63a8cb0d4931780343e84f3c13e6d75160da37821ba7ea2da8b5ad1"}.
  [q4](#claim-2ecf0bbf84dde9efdcc82b0e) applies {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[W[K]]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "66dd26a2150caf59614127793771cb41efab9e17202a7e8b6549e00be2f4881d"}.
  [q5](#claim-f1807143af4429a6450e361e) applies {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[R[]]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "29e2571402bb711d771290dab4609e5584e5f35bf2171c8727fea020fe946e10"}.
  [q6](#claim-07ded564ecd5dd080fe73d24) applies {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[IllegalArgumentException[]]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a5270085b86c9a056cf0380ceb9208580799dedf72b6890c9fa40246bdf579f4"}.
- Established [q1](#claim-c3b4e91957c3df9cd6179617). Buffered a,b, stream refuses writes
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-c3b4e91957c3df9cd6179617"></a>
**q1** · supplied deployments · established

The observation is Buffered a,b, stream refuses writes.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[W[], ok]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4bb9574b0d85eec0e17218d17da316bd28499c69f6832bc8ba9c3de3d99aba2f"}.
The domain is [{"args": ["1"], "expected": {"return": "[write6162, write6162]|[W[], W[]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Buffered a,b, stream refuses writes"].

[Original evidence](<receipts/1af1a5adfa08c6773e94525b45c2f26176303a1c0c4fa320dfaa8e6482021d40.json>).

<a id="claim-d74e965da8fb585f56bf6290"></a>
**q2** · supplied deployments · established

The observation is Reverse only the input characters to b,a.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[write6261, close, release]|[W[], ok]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "698a245f338d14cbeb66625b700938cf7281a82963d13621bca5a331347efc7d"}.
The domain is [{"args": ["2"], "expected": {"return": "[write6261, write6261]|[W[], W[]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the input characters to b,a"].

[Original evidence](<receipts/77179b7dc5dc8da1c0b6c8686ba68dd24b77c6843fe54216aa50d51c75115edb.json>).

<a id="claim-ef8de2616f8ac2a547532f4d"></a>
**q3** · supplied deployments · established

The observation is Allow writes and closes to succeed.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[ok, ok]"}, "input": 0}]}, supplied by {"kind": "control", "record": "680b5137a63a8cb0d4931780343e84f3c13e6d75160da37821ba7ea2da8b5ad1"}.
The domain is [{"args": ["3"], "expected": {"return": "[write6162, release, close]|[ok, ok]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Allow writes and closes to succeed"].

[Original evidence](<receipts/664871ea01a68dd67b15526b37476e362be1183ad4b6ed67375208bd3563b060.json>).

<a id="claim-2ecf0bbf84dde9efdcc82b0e"></a>
**q4** · supplied deployments · established

The observation is Make close of the underlying stream throw a distinct IOException K as well as write throwing W.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[W[K]]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "66dd26a2150caf59614127793771cb41efab9e17202a7e8b6549e00be2f4881d"}.
The domain is [{"args": ["4"], "expected": {"return": "[write6162]|[W[]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Make close of the underlying stream throw a distinct IOException K as well as write throwing W"].

[Original evidence](<receipts/f6a6e177528d2eaf04cd09484c03c77b88ce9189737db03ca219c1753d5cf7e2.json>).

<a id="claim-f1807143af4429a6450e361e"></a>
**q5** · supplied deployments · established

The observation is Retain write failure W and successful stream close. In the recording recycler throw a distinct unchecked R when releasing BYTE_WRITE_ENCODING_BUFFER..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[R[]]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "29e2571402bb711d771290dab4609e5584e5f35bf2171c8727fea020fe946e10"}.
The domain is [{"args": ["5"], "expected": {"return": "[write6162]|[W[]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Retain write failure W and successful stream close. In the recording recycler throw a distinct unchecked R when releasing BYTE_WRITE_ENCODING_BUFFER."].

[Original evidence](<receipts/fb5b8735b439a3b5578809ae0386cc0804e51db724c3f0669e784dbab248c3f3.json>).

<a id="claim-07ded564ecd5dd080fe73d24"></a>
**q6** · supplied deployments · established

The observation is Let both stream.write and stream.close throw the very same IOException W. Keep the recycler successful..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[write6162, close, release]|[IllegalArgumentException[]]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a5270085b86c9a056cf0380ceb9208580799dedf72b6890c9fa40246bdf579f4"}.
The domain is [{"args": ["6"], "expected": {"return": "[write6162]|[W[]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Let both stream.write and stream.close throw the very same IOException W. Keep the recycler successful."].

[Original evidence](<receipts/a31138955d702b2ff171eff9fff302c0e05dd58218ca1b07526dfb82fade18d9.json>).


<a id="entries"></a>
### Public entries

<a id="entry-06944879b8391372ff0fd917"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

