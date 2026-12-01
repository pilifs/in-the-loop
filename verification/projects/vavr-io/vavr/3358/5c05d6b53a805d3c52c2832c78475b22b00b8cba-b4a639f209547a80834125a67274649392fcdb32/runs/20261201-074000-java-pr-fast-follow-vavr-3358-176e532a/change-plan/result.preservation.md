## Preservation review

- Registered checks [3 established](#claim-fe55effd8407b641b0a0b12b).
- Control checks [1 established](#claim-b051f7cb360899e5cb75ffdc).
- Allowed differences [q1](#claim-fe55effd8407b641b0a0b12b), [q4](#claim-f379060555c9d73c75c9f8af).
  [q1](#claim-fe55effd8407b641b0a0b12b) applies {"allowedChanges": [{"expectedNew": {"return": "[1, 2]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "0c34058eb563f70c8a6b16304bae8afbc234571d71f59051919eb66ade947bb9"}.
  [q4](#claim-f379060555c9d73c75c9f8af) applies {"allowedChanges": [{"expectedNew": {"return": "[1, 2]|[1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a6afb6aaab227facf655bb9ad05a1947dba050aa24bbc964355eb9a27ce4f98a"}.
- Established [q1](#claim-fe55effd8407b641b0a0b12b). Deduplicate the natural-order queue by parity.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-fe55effd8407b641b0a0b12b"></a>
**q1** · supplied deployments · established

The observation is Deduplicate the natural-order queue by parity..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1, 2]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "0c34058eb563f70c8a6b16304bae8afbc234571d71f59051919eb66ade947bb9"}.
The domain is [{"args": ["1"], "expected": {"return": "[2, 1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Deduplicate the natural-order queue by parity."].

[Original evidence](<receipts/0c4a2a35e0993e2b4ee9a16eece4e27940f34e7c5a0c1c01b88714830755de6d.json>).

<a id="claim-22e66437298c4d94921248f0"></a>
**q2** · supplied deployments · established

The observation is Reverse only the original queue’s priority comparator. Insert the same four values in the same order and use the same parity comparator..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "e4576d43502f609ce57767aa75d6102a935fcbb6f580a99492f6337e3aef3019"}.
The domain is [{"args": ["2"], "expected": {"return": "[4, 3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the original queue’s priority comparator. Insert the same four values in the same order and use the same parity comparator."].

[Original evidence](<receipts/8a29a54f35853a435ca84558798a57f22393d0b3346fd1715d6961b70259956e.json>).

<a id="claim-b051f7cb360899e5cb75ffdc"></a>
**q3** · supplied deployments · established

The observation is Use natural order for both queue priority and the deduplication comparator..
The recorded intent is preserve, supplied by {"kind": "control", "record": "eab16df57338d785d550d04c6feed09a6547224c264236ca4f384a46097cb0db"}.
The domain is [{"args": ["3"], "expected": {"return": "[1, 2, 3, 4]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use natural order for both queue priority and the deduplication comparator."].

[Original evidence](<receipts/ae306868d2660079f3990c21673ca16fa84972d75b73268a054db7f62f59b854.json>).

<a id="claim-f379060555c9d73c75c9f8af"></a>
**q4** · supplied deployments · established

The observation is Use a natural queue holding just `1`, apply `distinctBy(Comparator.reverseOrder())`, then `enqueue(2)` on the resulting queue..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1, 2]|[1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a6afb6aaab227facf655bb9ad05a1947dba050aa24bbc964355eb9a27ce4f98a"}.
The domain is [{"args": ["4"], "expected": {"return": "[2, 1]|[1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a natural queue holding just `1`, apply `distinctBy(Comparator.reverseOrder())`, then `enqueue(2)` on the resulting queue."].

[Original evidence](<receipts/d11998a9f5843d17f9ce988d5b67030396af672733c0219e473e580c53eaa3bb.json>).


<a id="entries"></a>
### Public entries

<a id="entry-41a5c6bb5f1cdab8e682dd98"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

