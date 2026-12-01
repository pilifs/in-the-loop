## Preservation review

- Registered checks [7 established](#claim-a3f6d548252bb78d0189d370).
- Control checks [1 established](#claim-b4533932ddd84e363ba3f58a).
- Allowed differences [q1](#claim-a3f6d548252bb78d0189d370), [q2](#claim-d4c84309af3204b895c66652), [q4](#claim-8ab6f3959457677e5a5d4b56).
  [q1](#claim-a3f6d548252bb78d0189d370) applies {"allowedChanges": [{"expectedNew": {"return": "null,null,1,[b],[b, a]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1c93953f237ac1aa43d8d4f37fe206d50147d8727e974461b987fd3dfb1e68be"}.
  [q2](#claim-d4c84309af3204b895c66652) applies {"allowedChanges": [{"expectedNew": {"return": "null,null,1,[b],[b, a]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "601f83e9cce6333a1810e2583003a1e43eba341ccf02bffdfd8a2054adb24c9e"}.
  [q4](#claim-8ab6f3959457677e5a5d4b56) applies {"allowedChanges": [{"expectedNew": {"return": "null,null,1,[b],{b=B}"}, "input": 0}]}. Source {"kind": "selected claim", "record": "378009ddc61b51f4026532ae0d617a9de67ab29bad555cf0aa76e47487d3a2b9"}.
- Established [q1](#claim-a3f6d548252bb78d0189d370). Start with [a,b]. Remove a by null computation, then put("a","new").
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a3f6d548252bb78d0189d370"></a>
**q1** · supplied deployments · established

The observation is Start with [a,b]. Remove a by null computation, then put("a","new")..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "null,null,1,[b],[b, a]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1c93953f237ac1aa43d8d4f37fe206d50147d8727e974461b987fd3dfb1e68be"}.
The domain is [{"args": ["1"], "expected": {"return": "null,null,1,[a, b],[a, b]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start with [a,b]. Remove a by null computation, then put(\"a\",\"new\")."].

[Original evidence](<receipts/a2c78937451af7ef73bf38bb759501cfa5ae6ccc0f42087df507618cd427df7d.json>).

<a id="claim-d4c84309af3204b895c66652"></a>
**q2** · supplied deployments · established

The observation is Reverse only the original insertion order to [b,a]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "null,null,1,[b],[b, a]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "601f83e9cce6333a1810e2583003a1e43eba341ccf02bffdfd8a2054adb24c9e"}.
The domain is [{"args": ["2"], "expected": {"return": "null,null,1,[b, a],[b, a]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the original insertion order to [b,a]."].

[Original evidence](<receipts/4cdb84793e4a11035fc0cbc06a7c3ac33aeea50fdd84b3e5eb676b5857da1019.json>).

<a id="claim-b4533932ddd84e363ba3f58a"></a>
**q3** · supplied deployments · established

The observation is Start with [a,b] and compute a non-null replacement on a..
The recorded intent is preserve, supplied by {"kind": "control", "record": "b84b0912cfa41adeefead2538a71605cc66eaf2bf95f0f891ae872c3827de7f2"}.
The domain is [{"args": ["3"], "expected": {"return": "new,new,[a, b]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start with [a,b] and compute a non-null replacement on a."].

[Original evidence](<receipts/5aa987c1000c58df840816ef2cd5fa03343563fafdbbc6a1188fbc8dadfdbea0.json>).

<a id="claim-8ab6f3959457677e5a5d4b56"></a>
**q4** · supplied deployments · established

The observation is Start with [a,b], remove a using merge("a","x",(old,x) -> null) and call toString() and list(keys())..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "null,null,1,[b],{b=B}"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "378009ddc61b51f4026532ae0d617a9de67ab29bad555cf0aa76e47487d3a2b9"}.
The domain is [{"args": ["4"], "expected": {"return": "null,null,1,[a, b],NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start with [a,b], remove a using merge(\"a\",\"x\",(old,x) -> null) and call toString() and list(keys())."].

[Original evidence](<receipts/f7345442d997817db5cef652999fa53c072dfd3510769a50dbc93790a57701ea.json>).

<a id="claim-e76adf893ec907e7a615bc6f"></a>
**q5** · supplied deployments · established

The observation is From [a,b], instead remove a with computeIfPresent("a",(k,v) -> null). Read get, size and enumeration immediately..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4af1057d60aa99880ab2b9563c3132eb3ad039c8b1e41fa24503939300a9210d"}.
The domain is [{"args": ["5"], "expected": {"return": "null,null,1,[a, b]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "From [a,b], instead remove a with computeIfPresent(\"a\",(k,v) -> null). Read get, size and enumeration immediately."].

[Original evidence](<receipts/76e2c29b89dbf61b3cac2b32950319242bdbd9b5e0374cb61d9e6fbd3664e47b.json>).

<a id="claim-385e005d2714c9d9e5eb763d"></a>
**q6** · supplied deployments · established

The observation is Start from [a,b] and call keySet().remove("a"). Read get("a"), size() and enumeration..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "229ff032c1636534531b529f607e3d93483c7ffd888668f76094f74fa727d2e5"}.
The domain is [{"args": ["6"], "expected": {"return": "true,A,2,[b]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start from [a,b] and call keySet().remove(\"a\"). Read get(\"a\"), size() and enumeration."].

[Original evidence](<receipts/cbdb659a2eaaaa0b1928ef5abc1412e0f5b9d8e79edd9f8524fd67898ded8251.json>).

<a id="claim-55ae35e4606076629eba105d"></a>
**q7** · supplied deployments · established

The observation is From [a,b], take entrySet(), remove its entry for a via the iterator, then obtain a fresh entrySet()..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "430e5c5836e902af0a105fdf41583079948dcd6e98d003ea7d1f54ad28d11296"}.
The domain is [{"args": ["7"], "expected": {"return": "A,[a=A, b=B]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "From [a,b], take entrySet(), remove its entry for a via the iterator, then obtain a fresh entrySet()."].

[Original evidence](<receipts/282e7ca0b2a79787875a5d8b431f01eef0746ea9babca4850eb42222b676f98e.json>).

<a id="claim-40c8c73b1fa80a4560a7be63"></a>
**q8** · supplied deployments · established

The observation is From [a,b], call putAll with a LinkedHashMap whose only entry is c mapped to null. Catch the null-value rejection and read keys() and get("c")..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "2ce0bdf41d733088af9c3f0d4648b6b563d5b1c3cafc88133bb552e7c14dc763"}.
The domain is [{"args": ["8"], "expected": {"return": "NullPointerException,null,[a, b, c]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "From [a,b], call putAll with a LinkedHashMap whose only entry is c mapped to null. Catch the null-value rejection and read keys() and get(\"c\")."].

[Original evidence](<receipts/c7f54772c1bb0e47b795d1a37b5753b8864ba2fa7c577030c3d9d1575ba66471.json>).


<a id="entries"></a>
### Public entries

<a id="entry-3a44b890c362cd5c802277c6"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

