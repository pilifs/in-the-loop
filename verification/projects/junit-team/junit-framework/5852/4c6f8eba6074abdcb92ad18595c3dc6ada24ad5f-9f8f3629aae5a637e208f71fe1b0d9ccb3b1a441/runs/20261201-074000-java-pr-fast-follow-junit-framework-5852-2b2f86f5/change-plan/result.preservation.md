## Preservation review

- Registered checks [3 established](#claim-3484e6c0154cbf55996c9387).
- Control checks [1 established](#claim-998e80ae282bc3ff7eb8f3dd).
- Allowed differences [q1](#claim-3484e6c0154cbf55996c9387).
  [q1](#claim-3484e6c0154cbf55996c9387) applies {"allowedChanges": [{"expectedNew": {"return": "2/0|[[a, b], [c', d]]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6ced28934ba4e45afe6780fc6d9b58e0706ae4fc35ecd72f6f368c7876deebde"}.
- Established [q1](#claim-3484e6c0154cbf55996c9387). Supply `@CsvSource({"a, 'b", "c', d"})`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-3484e6c0154cbf55996c9387"></a>
**q1** · supplied deployments · established

The observation is Supply `@CsvSource({"a, 'b", "c', d"})`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2/0|[[a, b], [c', d]]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6ced28934ba4e45afe6780fc6d9b58e0706ae4fc35ecd72f6f368c7876deebde"}.
The domain is [{"args": ["1"], "expected": {"return": "1/0|[[a, b\nc, d]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply `@CsvSource({\"a, 'b\", \"c', d\"})`."].

[Original evidence](<receipts/a11446f5672fa3870dc4f9ae788835292b2644b0ce495d3086dc88db7ad60951.json>).

<a id="claim-d73acf95d77fd95d0799b695"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two `value[]` elements..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "568c58695f391a7dd4805a192adecac0b7d8dc33a33977419230cde356d71d91"}.
The domain is [{"args": ["2"], "expected": {"return": "2/0|[[c', d], [a, b]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two `value[]` elements."].

[Original evidence](<receipts/6a0c44f4dc270939f4d05467b4d034d8352cf1a61ea53d4c5016cd750128d3da.json>).

<a id="claim-998e80ae282bc3ff7eb8f3dd"></a>
**q3** · supplied deployments · established

The observation is Use two balanced values `"a, 'b'"` and `"c, d"`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "fd7545613fbd5a52a186bf60d09f061d9db25c6d234602aa4d7f60b69d67b85f"}.
The domain is [{"args": ["3"], "expected": {"return": "2/0|[[a, b], [c, d]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use two balanced values `\"a, 'b'\"` and `\"c, d\"`."].

[Original evidence](<receipts/65bf5d0ca8dd07909250d814b7c6663aea3f39c80aff7f794e5cef65a42431b8.json>).

<a id="claim-db4a26243cb8ae2a99c94023"></a>
**q4** · supplied deployments · established

The observation is Place the original character sequence in a single `value[]` element `"a, 'b\nc', d"`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "6b748a8830b062c295560792bf657bf30a5674e83ff9c288c69544dead268b94"}.
The domain is [{"args": ["4"], "expected": {"return": "1/0|[[a, b\nc, d]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Place the original character sequence in a single `value[]` element `\"a, 'b\\nc', d\"`."].

[Original evidence](<receipts/146e7f47beab0dd938c414ea9de2e5e20702b62ee3ace84eaba15468bfe08c72.json>).


<a id="entries"></a>
### Public entries

<a id="entry-25eaebaf6cb3c7fb1a9642d4"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

