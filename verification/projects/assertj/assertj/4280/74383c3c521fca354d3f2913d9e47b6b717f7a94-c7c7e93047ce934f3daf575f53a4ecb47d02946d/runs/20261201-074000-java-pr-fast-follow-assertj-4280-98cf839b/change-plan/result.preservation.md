## Preservation review

- Registered checks [4 established](#claim-bd1efc555675352c17e065fa).
- Control checks [1 established](#claim-542dd65701badbe0bde205db).
- Allowed differences [q1](#claim-bd1efc555675352c17e065fa), [q2](#claim-d7fa36b0e0d0e283267c1746), [q4](#claim-856e8d2fe0206fd28f00ab1c), [q5](#claim-980ece0f46a270694e40d5f9).
  [q1](#claim-bd1efc555675352c17e065fa) applies {"allowedChanges": [{"expectedNew": {"return": "items.[1],[good, bad]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2e05ac51a09348915bcde287f3c9fea1c9a1cd31afaadf3568079a6cc05af824"}.
  [q2](#claim-d7fa36b0e0d0e283267c1746) applies {"allowedChanges": [{"expectedNew": {"return": "items.[0],[bad, good]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "57a48c5592aff94f155278e28339dcbad28fe1555388b82d06e99936dca54d35"}.
  [q4](#claim-856e8d2fe0206fd28f00ab1c) applies {"allowedChanges": [{"expectedNew": {"return": "passed,[good, bad]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "275d59b7ea4aa5f85bab67ba79a4cfb6e513a3a35569d31c9244e3202819681a"}.
  [q5](#claim-980ece0f46a270694e40d5f9) applies {"allowedChanges": [{"expectedNew": {"return": "ClassNotFoundException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c7f75d439115a440dff6731e07fa3620f79b8b44b693f4c14f0399d8396aade1"}.
- Established [q1](#claim-bd1efc555675352c17e065fa). Traverse `good`, then `bad`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-bd1efc555675352c17e065fa"></a>
**q1** · supplied deployments · established

The observation is Traverse `good`, then `bad`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "items.[1],[good, bad]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2e05ac51a09348915bcde287f3c9fea1c9a1cd31afaadf3568079a6cc05af824"}.
The domain is [{"args": ["1"], "expected": {"return": "passed,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Traverse `good`, then `bad`."].

[Original evidence](<receipts/ad9ccecd357ef3a09198d15666b9ad21420034ab72d70f7352aaf41319f7c392.json>).

<a id="claim-d7fa36b0e0d0e283267c1746"></a>
**q2** · supplied deployments · established

The observation is Reverse only the iterator encounter order to `bad`, then `good`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "items.[0],[bad, good]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "57a48c5592aff94f155278e28339dcbad28fe1555388b82d06e99936dca54d35"}.
The domain is [{"args": ["2"], "expected": {"return": "passed,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the iterator encounter order to `bad`, then `good`."].

[Original evidence](<receipts/463f067de26bd963557cb26c6bc1bff02e6ae632c55866e2d6cabcd5903ac5b3.json>).

<a id="claim-542dd65701badbe0bde205db"></a>
**q3** · supplied deployments · established

The observation is Use an otherwise identical holder with a List<String> field containing List.of("good","bad")..
The recorded intent is preserve, supplied by {"kind": "control", "record": "1192e2c6515cfc44c588a6dc26d5e80e364dedf11dc8fed1df88065c59aae216"}.
The domain is [{"args": ["3"], "expected": {"return": "items.[1],[good, bad]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use an otherwise identical holder with a List<String> field containing List.of(\"good\",\"bad\")."].

[Original evidence](<receipts/0e489a49191c7320dcc94eaa7fb9d85f349b895fe647ce405cc9e8f396636c12.json>).

<a id="claim-856e8d2fe0206fd28f00ab1c"></a>
**q4** · supplied deployments · established

The observation is Keep the non-Collection iterator and reject the container by identity instead of rejecting either element..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "passed,[good, bad]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "275d59b7ea4aa5f85bab67ba79a4cfb6e513a3a35569d31c9244e3202819681a"}.
The domain is [{"args": ["4"], "expected": {"return": "items,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the non-Collection iterator and reject the container by identity instead of rejecting either element."].

[Original evidence](<receipts/67044e10350c0f2837676bf1f6cde4a8a0631c57d0598662d250d40dfff7d4f5.json>).

<a id="claim-980ece0f46a270694e40d5f9"></a>
**q5** · supplied deployments · established

The observation is Use public reflection to load `RecursiveAssertionConfiguration$CollectionAssertionPolicy` in the recursive assertion package and look up `withCollectionAssertionPolicy` on `RecursiveAssertionAssert` and `RecursiveAssertionConfiguration.Builder` with that enum parameter..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "ClassNotFoundException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c7f75d439115a440dff6731e07fa3620f79b8b44b693f4c14f0399d8396aade1"}.
The domain is [{"args": ["5"], "expected": {"return": "both methods"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use public reflection to load `RecursiveAssertionConfiguration$CollectionAssertionPolicy` in the recursive assertion package and look up `withCollectionAssertionPolicy` on `RecursiveAssertionAssert` and `RecursiveAssertionConfiguration.Builder` with that enum parameter."].

[Original evidence](<receipts/da7686aadd9979ef5c9bb36e10d73e6b4568456e902b1fda630050868b884b87.json>).


<a id="entries"></a>
### Public entries

<a id="entry-1b9722dd46571632ae8d4553"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

