## Preservation review

- Registered checks [3 established](#claim-9137c43debf13f0517b6d850).
- Control checks [1 established](#claim-b584900249d87237a4aaaf92).
- Allowed differences [q1](#claim-9137c43debf13f0517b6d850).
  [q1](#claim-9137c43debf13f0517b6d850) applies {"allowedChanges": [{"expectedNew": {"return": "root=true@0|lazy=false@1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c162162aca3154d5cf03437bc57d0838462dac5cc62d8b1f294553bc0c6ad62a"}.
- Established [q1](#claim-9137c43debf13f0517b6d850). Call G then L, without prior initialization On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-9137c43debf13f0517b6d850"></a>
**q1** · supplied deployments · established

The observation is Call G then L, without prior initialization On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "root=true@0|lazy=false@1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c162162aca3154d5cf03437bc57d0838462dac5cc62d8b1f294553bc0c6ad62a"}.
The domain is [{"args": ["1"], "expected": {"return": "root=true@1|lazy=false@0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call G then L, without prior initialization On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader."].

[Original evidence](<receipts/49ce9d490dda5c2d9e1970102834b2d4ccddf2cc07797910245e5e61b54b37f8.json>).

<a id="claim-07c457f1410fa284d81fb390"></a>
**q2** · supplied deployments · established

The observation is Reverse only the calls to L then G On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8e28a69d55918889d5f973ab7a0f36d80657d993e547835f4988ea4159a13763"}.
The domain is [{"args": ["2"], "expected": {"return": "lazy=false@1|root=true@0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the calls to L then G On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader."].

[Original evidence](<receipts/ea3fac4bbd5d8aa23ba459998814fd5ffd1631037982178d80abd139e364c015.json>).

<a id="claim-b584900249d87237a4aaaf92"></a>
**q3** · supplied deployments · established

The observation is Call getRootCause on an exception with no cause On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader..
The recorded intent is preserve, supplied by {"kind": "control", "record": "030ad4eb3905928c6aae4ec2ffd44a1489fbed0258c627a174043f3ab7e41bf1"}.
The domain is [{"args": ["3"], "expected": {"return": "same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call getRootCause on an exception with no cause On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader."].

[Original evidence](<receipts/2efccd2979d13c3878b8c43db2d73454a9f979b539a666a28e257893171e237a.json>).

<a id="claim-2db913c3aedc0cda55bbc253"></a>
**q4** · supplied deployments · established

The observation is Set a throwable’s stack trace to two distinct synthetic frames [A,B]. Take lazyStackTrace(t), replace the throwable’s trace with [B,A], then take another list. On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "922e2dd390352c73618b45dae998122a45d7420bd3d6b580c53719bb65b24bb6"}.
The domain is [{"args": ["4"], "expected": {"return": "A,B|B,A|A,B|UnsupportedOperationException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set a throwable’s stack trace to two distinct synthetic frames [A,B]. Take lazyStackTrace(t), replace the throwable’s trace with [B,A], then take another list. On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader."].

[Original evidence](<receipts/7148b68f396862a7b6207dd073c758fab2e37780e6931cb941833cafec91bc5c.json>).


<a id="entries"></a>
### Public entries

<a id="entry-97a0818d68125a4e181e9103"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

