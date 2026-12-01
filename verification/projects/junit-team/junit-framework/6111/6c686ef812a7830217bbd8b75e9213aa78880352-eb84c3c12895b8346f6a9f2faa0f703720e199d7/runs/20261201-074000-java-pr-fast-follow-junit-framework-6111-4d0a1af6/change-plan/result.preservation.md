## Preservation review

- Registered checks [4 established](#claim-dd912183e6a6c327df7f54f6).
- Control checks [1 established](#claim-51b6c8d69418e184e1c5897b).
- Allowed differences [q1](#claim-dd912183e6a6c327df7f54f6), [q2](#claim-666495a51a4b02b731aa628e), [q4](#claim-173a3d84bb5a22bea8047521).
  [q1](#claim-dd912183e6a6c327df7f54f6) applies {"allowedChanges": [{"expectedNew": {"return": "0.5,key,bound"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4cb9db9825ebf823e364f5e4afc045e2602264954fa3b697d7bfe95308d902e6"}.
  [q2](#claim-666495a51a4b02b731aa628e) applies {"allowedChanges": [{"expectedNew": {"return": "0.25,key,bound"}, "input": 0}]}. Source {"kind": "selected claim", "record": "68e65cf4b83fd120480e3b53607183cb7d6da9c4b0d465c59393c97b965c6cb5"}.
  [q4](#claim-173a3d84bb5a22bea8047521) applies {"allowedChanges": [{"expectedNew": {"return": "0.5,key,bound|0.5,key,bound"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a3b9e3e9e539b3eb49fd02fb88e07a33b8d53d65aad005c3030c010f428b253f"}.
- Established [q1](#claim-dd912183e6a6c327df7f54f6). Supply 0.5 for the maximum factor.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-dd912183e6a6c327df7f54f6"></a>
**q1** · supplied deployments · established

The observation is Supply 0.5 for the maximum factor..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0.5,key,bound"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4cb9db9825ebf823e364f5e4afc045e2602264954fa3b697d7bfe95308d902e6"}.
The domain is [{"args": ["1"], "expected": {"return": "2,key,bound"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply 0.5 for the maximum factor."].

[Original evidence](<receipts/32434856acad2df92157dd2535f85a36db60a938c9dbe6082d9e37a703ccf672.json>).

<a id="claim-666495a51a4b02b731aa628e"></a>
**q2** · supplied deployments · established

The observation is Change only the maximum factor to 0.25..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0.25,key,bound"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "68e65cf4b83fd120480e3b53607183cb7d6da9c4b0d465c59393c97b965c6cb5"}.
The domain is [{"args": ["2"], "expected": {"return": "2,key,bound"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the maximum factor to 0.25."].

[Original evidence](<receipts/0a450d686b504bd8c64e4b9c6d015c7fbff88617becfa43899c0a446c15878b6.json>).

<a id="claim-51b6c8d69418e184e1c5897b"></a>
**q3** · supplied deployments · established

The observation is Change the maximum factor to exactly 1..
The recorded intent is preserve, supplied by {"kind": "control", "record": "13ccaf5f6edc13c60f67bffda55a343677e9bdae9ffeee5dd9ab39f1d41a74b8"}.
The domain is [{"args": ["3"], "expected": {"return": "equal,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change the maximum factor to exactly 1."].

[Original evidence](<receipts/0ae08fc1ed896a8ce45156591b654db26c03ff910a578d1c34fccd628a09ca02.json>).

<a id="claim-173a3d84bb5a22bea8047521"></a>
**q4** · supplied deployments · established

The observation is Hold the rejected 0.5 maximum fixed while changing the valid dynamic.factor from 2 to 3..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0.5,key,bound|0.5,key,bound"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a3b9e3e9e539b3eb49fd02fb88e07a33b8d53d65aad005c3030c010f428b253f"}.
The domain is [{"args": ["4"], "expected": {"return": "2,key,bound|3,key,bound"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Hold the rejected 0.5 maximum fixed while changing the valid dynamic.factor from 2 to 3."].

[Original evidence](<receipts/534550ed660e751fefc32af8de5e11f2ae3726fb0a790f105faf7be36be5a4d5.json>).

<a id="claim-ca944cc306f630b4da2bf345"></a>
**q5** · supplied deployments · established

The observation is Set dynamic.factor to 2 and supply 4294967296 for the maximum factor. Call the same configuration factory and compare getMaxPoolSize() with getParallelism()..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "db016485327906dd76ae8c58698a607b1365cc8e6e99f0c314f0dae69ae28d95"}.
The domain is [{"args": ["5"], "expected": {"return": "0,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set dynamic.factor to 2 and supply 4294967296 for the maximum factor. Call the same configuration factory and compare getMaxPoolSize() with getParallelism()."].

[Original evidence](<receipts/6d434ee1a05af26862c22bca2010dcd979c6cc3e89373ca5e8e88576ff351d79.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c931bab35099843a4ea2b2ef"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

