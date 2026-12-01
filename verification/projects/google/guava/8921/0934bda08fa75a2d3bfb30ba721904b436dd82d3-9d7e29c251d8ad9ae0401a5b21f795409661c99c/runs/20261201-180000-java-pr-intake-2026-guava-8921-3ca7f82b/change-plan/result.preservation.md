## Preservation review

- Registered checks [4 established](#claim-d56f8a5edf5fda43f1b1bd0f).
- Control checks [1 established](#claim-c41ce9869815f1b6e0c5f9b9).
- Allowed differences [q1](#claim-d56f8a5edf5fda43f1b1bd0f).
  [q1](#claim-d56f8a5edf5fda43f1b1bd0f) applies {"allowedChanges": [{"expectedNew": {"return": "root=true@0|lazy=false@1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c162162aca3154d5cf03437bc57d0838462dac5cc62d8b1f294553bc0c6ad62a"}.
- Established [q1](#claim-d56f8a5edf5fda43f1b1bd0f). Call G then L, without prior initialization On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-d56f8a5edf5fda43f1b1bd0f"></a>
**q1** · supplied deployments · established

The observation is Call G then L, without prior initialization On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "root=true@0|lazy=false@1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c162162aca3154d5cf03437bc57d0838462dac5cc62d8b1f294553bc0c6ad62a"}.
The domain is [{"args": ["1"], "expected": {"return": "root=true@1|lazy=false@0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call G then L, without prior initialization On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader."].

[Original evidence](<receipts/efddfbbdb89779e59e3eae5efe0b658c802313c38ddf621a77f6ff7de7c10661.json>).

<a id="claim-beda7c7877b4f30ecfb65306"></a>
**q2** · supplied deployments · established

The observation is Reverse only the calls to L then G On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8e28a69d55918889d5f973ab7a0f36d80657d993e547835f4988ea4159a13763"}.
The domain is [{"args": ["2"], "expected": {"return": "lazy=false@1|root=true@0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the calls to L then G On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader."].

[Original evidence](<receipts/9bcd23bb472e4f8780b4fa7372254531b65b02fa691f2ba946c70f2e293edd0c.json>).

<a id="claim-c41ce9869815f1b6e0c5f9b9"></a>
**q3** · supplied deployments · established

The observation is Call getRootCause on an exception with no cause On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader..
The recorded intent is preserve, supplied by {"kind": "control", "record": "030ad4eb3905928c6aae4ec2ffd44a1489fbed0258c627a174043f3ab7e41bf1"}.
The domain is [{"args": ["3"], "expected": {"return": "same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call getRootCause on an exception with no cause On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader."].

[Original evidence](<receipts/1a29c3b1ec899019189540025856d2bba5e65ff0f2ffcc6bb0ace978cecb4c04.json>).

<a id="claim-3220976d11b57c7bdac72755"></a>
**q4** · supplied deployments · established

The observation is Set a throwable’s stack trace to two distinct synthetic frames [A,B]. Take lazyStackTrace(t), replace the throwable’s trace with [B,A], then take another list. On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "922e2dd390352c73618b45dae998122a45d7420bd3d6b580c53719bb65b24bb6"}.
The domain is [{"args": ["4"], "expected": {"return": "A,B|B,A|A,B|UnsupportedOperationException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set a throwable’s stack trace to two distinct synthetic frames [A,B]. Take lazyStackTrace(t), replace the throwable’s trace with [B,A], then take another list. On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader."].

[Original evidence](<receipts/8b43e5b42f448f8403aa6a907a7f1cba34945c8026b356672a8af34fde36de0f.json>).

<a id="claim-ab2a48f0071a72bca2ec5505"></a>
**q5** · supplied deployments · established

The observation is One fresh OpenJDK 17.0.10+7 JVM. In order, construct fresh acyclic Exception chains with 0 through 8 links and compare the root by object identity..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "198b16c41513763af4d0678d65ed1b20154533f6b3ee1636a7c2514a523345ad"}.
The domain is [{"args": ["5"], "expected": {"return": "0=true,1=true,2=true,3=true,4=true,5=true,6=true,7=true,8=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "One fresh OpenJDK 17.0.10+7 JVM. In order, construct fresh acyclic Exception chains with 0 through 8 links and compare the root by object identity."].

[Original evidence](<receipts/6b5e403d6c6fff9ca0fe425c5d4adb85a4025f7618f6b15229c8db654722b3b3.json>).


<a id="entries"></a>
### Public entries

<a id="entry-e53e2bcc340cafa4dd7ff780"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

