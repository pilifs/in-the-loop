## Preservation review

- Registered checks [2 blocked, 1 established](#claim-294164a4d3a0f5ca1bdb9aae).
- Control checks [1 blocked](#claim-780dcabd29140acb339eeaf5).
- Allowed differences [q1](#claim-294164a4d3a0f5ca1bdb9aae), [q2](#claim-b822b2e52be34040ab9336ac), [q4](#claim-7c4af8b155e25eb528adc439).
  [q1](#claim-294164a4d3a0f5ca1bdb9aae) applies {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b2dfb3e456eded482c4308273732178d4a7f72c26ea07053a8da09fee6d079a0"}.
  [q2](#claim-b822b2e52be34040ab9336ac) applies {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}. Source {"kind": "selected claim", "record": "dbd683c6e27dbbaafb0aac6c93195362cc7072a70df5e9eff67cdf44635a135d"}.
  [q4](#claim-7c4af8b155e25eb528adc439) applies {"allowedChanges": [{"expectedNew": {"return": "Infinity,-Infinity"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2ba3b3c3f108bd0b62d1870c4cfa34378444803496a32bd5cd2cc07d2820cb21"}.
- Established [q1](#claim-294164a4d3a0f5ca1bdb9aae). Use the ordered pair [−0,+0] for both calls.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-294164a4d3a0f5ca1bdb9aae"></a>
**q1** · supplied deployments · established

The observation is Use the ordered pair [−0,+0] for both calls..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b2dfb3e456eded482c4308273732178d4a7f72c26ea07053a8da09fee6d079a0"}.
The domain is [{"args": ["1"], "expected": {"return": "8000000000000000,8000000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the ordered pair [−0,+0] for both calls."].

[Original evidence](<receipts/2e2f57c47854c09c78e4efb1febbc319460ce6b746058b72b23fac2475fe28ff.json>).

<a id="claim-b822b2e52be34040ab9336ac"></a>
**q2** · supplied deployments · blocked

The observation is Reverse only the array order to [+0,−0]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "dbd683c6e27dbbaafb0aac6c93195362cc7072a70df5e9eff67cdf44635a135d"}.
The domain is [{"args": ["2"], "expected": {"return": "0,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the array order to [+0,−0]."].
First missing evidence: 0.

[Original evidence](<receipts/6d267807d9bbf40f2c3e36ae5bd777b7f0b7541e242988d56235e8c34b797209.json>).

<a id="claim-780dcabd29140acb339eeaf5"></a>
**q3** · supplied deployments · blocked

The observation is Supply the two finite values [−1,+1]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4ab34c0884fedb8bb8a9acd5e94f286be8b33020a121bf8ee435e6b86f7ee8f1"}.
The domain is [{"args": ["3"], "expected": {"return": "3ff0000000000000,bff0000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply the two finite values [−1,+1]."].
First missing evidence: 0.

[Original evidence](<receipts/6b968ff5a7f032de572433234599f35fcec1fc5fdd30b11e395f02ab26aa65d4.json>).

<a id="claim-7c4af8b155e25eb528adc439"></a>
**q4** · supplied deployments · blocked

The observation is Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "Infinity,-Infinity"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2ba3b3c3f108bd0b62d1870c4cfa34378444803496a32bd5cd2cc07d2820cb21"}.
The domain is [{"args": ["4"], "expected": {"return": "-Infinity,-Infinity"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity."].
First missing evidence: 0.

[Original evidence](<receipts/5c6623e70f988547ef516c86bc890b7c73cc2673652a103f47d0bbc6b8040f0a.json>).


<a id="entries"></a>
### Public entries

<a id="entry-7ae373621f2ddb2bfce173e9"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

