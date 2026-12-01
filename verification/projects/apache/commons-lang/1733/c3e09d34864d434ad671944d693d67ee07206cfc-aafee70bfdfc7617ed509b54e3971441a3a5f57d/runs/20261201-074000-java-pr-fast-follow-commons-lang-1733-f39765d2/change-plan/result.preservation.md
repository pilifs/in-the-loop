## Preservation review

- Registered checks [3 established](#claim-6bd34cfbb51af0e31646f8af).
- Control checks [1 established](#claim-a1422a7dda6d170373ec8d55).
- Allowed differences [q1](#claim-6bd34cfbb51af0e31646f8af), [q2](#claim-8e691e11eac1fa8f4ef360d3), [q4](#claim-8a6e19f5c7a44d45107288d7).
  [q1](#claim-6bd34cfbb51af0e31646f8af) applies {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b2dfb3e456eded482c4308273732178d4a7f72c26ea07053a8da09fee6d079a0"}.
  [q2](#claim-8e691e11eac1fa8f4ef360d3) applies {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}. Source {"kind": "selected claim", "record": "dbd683c6e27dbbaafb0aac6c93195362cc7072a70df5e9eff67cdf44635a135d"}.
  [q4](#claim-8a6e19f5c7a44d45107288d7) applies {"allowedChanges": [{"expectedNew": {"return": "Infinity,-Infinity"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2ba3b3c3f108bd0b62d1870c4cfa34378444803496a32bd5cd2cc07d2820cb21"}.
- Established [q1](#claim-6bd34cfbb51af0e31646f8af). Use the ordered pair [−0,+0] for both calls.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-6bd34cfbb51af0e31646f8af"></a>
**q1** · supplied deployments · established

The observation is Use the ordered pair [−0,+0] for both calls..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b2dfb3e456eded482c4308273732178d4a7f72c26ea07053a8da09fee6d079a0"}.
The domain is [{"args": ["1"], "expected": {"return": "8000000000000000,8000000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the ordered pair [−0,+0] for both calls."].

[Original evidence](<receipts/06177ffb17ef5198a699de89a734a4b9a2d23643b71731da4cc918ea46715d4b.json>).

<a id="claim-8e691e11eac1fa8f4ef360d3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the array order to [+0,−0]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,8000000000000000"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "dbd683c6e27dbbaafb0aac6c93195362cc7072a70df5e9eff67cdf44635a135d"}.
The domain is [{"args": ["2"], "expected": {"return": "0,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the array order to [+0,−0]."].

[Original evidence](<receipts/60db71c9de6aeb1b37c6830b149db0829a4fbb96758874e9c8e572b2d20f116d.json>).

<a id="claim-a1422a7dda6d170373ec8d55"></a>
**q3** · supplied deployments · established

The observation is Supply the two finite values [−1,+1]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4ab34c0884fedb8bb8a9acd5e94f286be8b33020a121bf8ee435e6b86f7ee8f1"}.
The domain is [{"args": ["3"], "expected": {"return": "3ff0000000000000,bff0000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply the two finite values [−1,+1]."].

[Original evidence](<receipts/814265c250e1998a84b1fd03d2d90fe603bebb01f0549f58ebcc81fe12225139.json>).

<a id="claim-8a6e19f5c7a44d45107288d7"></a>
**q4** · supplied deployments · established

The observation is Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "Infinity,-Infinity"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2ba3b3c3f108bd0b62d1870c4cfa34378444803496a32bd5cd2cc07d2820cb21"}.
The domain is [{"args": ["4"], "expected": {"return": "-Infinity,-Infinity"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity."].

[Original evidence](<receipts/39483613dd6895dd2d07560b3b5e3c96ea6008fe3fc1c8f77bae9f8028bcf828.json>).


<a id="entries"></a>
### Public entries

<a id="entry-74b8d793e81b11304d1cd339"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

