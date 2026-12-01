## Preservation review

- Registered checks [3 blocked](#claim-88f95375a050805fc10dd13d).
- Control checks [1 blocked](#claim-7ce3d26e1a06e21a50970d97).
- Allowed differences [q1](#claim-88f95375a050805fc10dd13d), [q2](#claim-9c8748bc27159def75fc2446), [q4](#claim-963fee650aa91eafcbe10ecf).
  [q1](#claim-88f95375a050805fc10dd13d) applies {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b2dfb3e456eded482c4308273732178d4a7f72c26ea07053a8da09fee6d079a0"}.
  [q2](#claim-9c8748bc27159def75fc2446) applies {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}. Source {"kind": "selected claim", "record": "dbd683c6e27dbbaafb0aac6c93195362cc7072a70df5e9eff67cdf44635a135d"}.
  [q4](#claim-963fee650aa91eafcbe10ecf) applies {"allowedChanges": [{"expectedNew": {"return": "Infinity,-Infinity"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2ba3b3c3f108bd0b62d1870c4cfa34378444803496a32bd5cd2cc07d2820cb21"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-88f95375a050805fc10dd13d"></a>
**q1** · supplied deployments · blocked

The observation is Use the ordered pair [−0,+0] for both calls..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b2dfb3e456eded482c4308273732178d4a7f72c26ea07053a8da09fee6d079a0"}.
The domain is [{"args": ["1"], "expected": {"return": "8000000000000000,8000000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the ordered pair [−0,+0] for both calls."].
First missing evidence: 0.

[Original evidence](<receipts/5e131e15c091cd9363aeddba956acec7775477173d2d1ad2c37bc0361fa64579.json>).

<a id="claim-9c8748bc27159def75fc2446"></a>
**q2** · supplied deployments · blocked

The observation is Reverse only the array order to [+0,−0]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "dbd683c6e27dbbaafb0aac6c93195362cc7072a70df5e9eff67cdf44635a135d"}.
The domain is [{"args": ["2"], "expected": {"return": "0,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the array order to [+0,−0]."].
First missing evidence: 0.

[Original evidence](<receipts/a4d0d06e6b617ec0a7cc18fb8f45598f711d8c377cf7ea03a6c827f29e2c2926.json>).

<a id="claim-7ce3d26e1a06e21a50970d97"></a>
**q3** · supplied deployments · blocked

The observation is Supply the two finite values [−1,+1]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4ab34c0884fedb8bb8a9acd5e94f286be8b33020a121bf8ee435e6b86f7ee8f1"}.
The domain is [{"args": ["3"], "expected": {"return": "3ff0000000000000,bff0000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply the two finite values [−1,+1]."].
First missing evidence: 0.

[Original evidence](<receipts/948e8907a352dca67d736a185698aecbcbe092a4933e90afa3e9dda5642b66b3.json>).

<a id="claim-963fee650aa91eafcbe10ecf"></a>
**q4** · supplied deployments · blocked

The observation is Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "Infinity,-Infinity"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2ba3b3c3f108bd0b62d1870c4cfa34378444803496a32bd5cd2cc07d2820cb21"}.
The domain is [{"args": ["4"], "expected": {"return": "-Infinity,-Infinity"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity."].
First missing evidence: 0.

[Original evidence](<receipts/3e9435b7fa95738adefbb66b5be7bccfee67212d30388a3fd0f69c5d6a8ed3a5.json>).


<a id="entries"></a>
### Public entries

<a id="entry-5c6063af9811683caa818700"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

