## Preservation review

- Registered checks [4 established](#claim-a8b88ea1f71fbe08974b87fd).
- Control checks [1 established](#claim-0ca6c7841a5f307dc5171b59).
- Allowed differences [q1](#claim-a8b88ea1f71fbe08974b87fd), [q4](#claim-d4d3d32adf09cbe471cda0b0), [q5](#claim-8eeda04bd3f6ea8be42bd416).
  [q1](#claim-a8b88ea1f71fbe08974b87fd) applies {"allowedChanges": [{"expectedNew": {"return": "[97, 46, 99]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "86e78f332dd3a130c03afd475efd76129a32daa4d73da38d2c4441638966b0c3"}.
  [q4](#claim-d4d3d32adf09cbe471cda0b0) applies {"allowedChanges": [{"expectedNew": {"return": "[128512, 46, 46]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a79b7a3b2c6a4cd7b90dde4dcc964852e5f8d567ff1fa22ae99bbb9409211be7"}.
  [q5](#claim-8eeda04bd3f6ea8be42bd416) applies {"allowedChanges": [{"expectedNew": {"return": "[97, 98, 46]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f0b421394b672dce7a224a490d2c1b46f3cdc4ff1309c45634fccd580c5a77ab"}.
- Established [q1](#claim-a8b88ea1f71fbe08974b87fd). Use `a😀bc`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a8b88ea1f71fbe08974b87fd"></a>
**q1** · supplied deployments · established

The observation is Use `a😀bc`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[97, 46, 99]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "86e78f332dd3a130c03afd475efd76129a32daa4d73da38d2c4441638966b0c3"}.
The domain is [{"args": ["1"], "expected": {"return": "[97, 55357, 46, 99]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `a😀bc`."].

[Original evidence](<receipts/5be1f775e23a4632155b04ff1a8c8b6bf13c76acc2673f288f4aeeaed52aef0d.json>).

<a id="claim-51036698b70bbd692c97d8fe"></a>
**q2** · supplied deployments · established

The observation is Reverse only the input’s code-point order to `cb😀a`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "d669e0d4b08134922050f733b19ea177652edb267ab8c5500c8ffb291688ac87"}.
The domain is [{"args": ["2"], "expected": {"return": "[99, 98, 46, 97]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the input’s code-point order to `cb😀a`."].

[Original evidence](<receipts/d6cf927d214deb590fba48f4e3bbeaa100fd8a0624a075973d13c74998572b8f.json>).

<a id="claim-0ca6c7841a5f307dc5171b59"></a>
**q3** · supplied deployments · established

The observation is Pass `abcde` with the same marker and budget..
The recorded intent is preserve, supplied by {"kind": "control", "record": "9bd69ede26374824b58243d924cfeb46d6dc9bfdc88187d674da33dc88e0bab4"}.
The domain is [{"args": ["3"], "expected": {"return": "[97, 98, 46, 101]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass `abcde` with the same marker and budget."].

[Original evidence](<receipts/963a08ab4ee28a29d0ac659c2b9acc9b72c9ce9ea2ab77dd45c930bb0a1385c0.json>).

<a id="claim-d4d3d32adf09cbe471cda0b0"></a>
**q4** · supplied deployments · established

The observation is Keep a whole supplementary prefix but split the suffix: abbreviate `😀abc😀` with marker `..` and length 5. Read the result by `String.codePoints()`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[128512, 46, 46]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a79b7a3b2c6a4cd7b90dde4dcc964852e5f8d567ff1fa22ae99bbb9409211be7"}.
The domain is [{"args": ["4"], "expected": {"return": "[128512, 46, 46, 56832]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep a whole supplementary prefix but split the suffix: abbreviate `😀abc😀` with marker `..` and length 5. Read the result by `String.codePoints()`."].

[Original evidence](<receipts/6d1ed3baf05beadc0626623fea3fc81ae371bf171573f47c02f3e3c090b7e194.json>).

<a id="claim-8eeda04bd3f6ea8be42bd416"></a>
**q5** · supplied deployments · established

The observation is Abbreviate `abc😀` with marker `.` and length 4. Inspect both endpoint code points..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[97, 98, 46]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f0b421394b672dce7a224a490d2c1b46f3cdc4ff1309c45634fccd580c5a77ab"}.
The domain is [{"args": ["5"], "expected": {"return": "[97, 98, 46, 56832]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Abbreviate `abc😀` with marker `.` and length 4. Inspect both endpoint code points."].

[Original evidence](<receipts/f6b7fbbdcd35f70d3c2d43acb01aa9a092e0ee152f265ba5152f32cd3017cc15.json>).


<a id="entries"></a>
### Public entries

<a id="entry-383e965b8f3706862f5fbb57"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

