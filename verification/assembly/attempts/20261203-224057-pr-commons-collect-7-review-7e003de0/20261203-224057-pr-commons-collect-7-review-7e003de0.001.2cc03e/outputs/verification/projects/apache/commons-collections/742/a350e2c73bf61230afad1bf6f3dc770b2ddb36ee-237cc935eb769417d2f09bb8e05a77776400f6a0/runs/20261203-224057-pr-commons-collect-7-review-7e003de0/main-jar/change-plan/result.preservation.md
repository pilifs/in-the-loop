## Preservation review

- Registered checks [1 established](#claim-6a73afcd67483a1bf23982f1).
- Allowed differences none recorded explicitly.
- Established [CC742.4](#claim-6a73afcd67483a1bf23982f1). Use the original commons-collections4-4.6.1-SNAPSHOT.jar from this side alone in an otherwise empty directory and a fresh loader with the platform parent. Call org.apache.commons.collections4.CollectionUtils.size(Collections.singletonList("x")), then look up Pair.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-6a73afcd67483a1bf23982f1"></a>
**CC742.4** · supplied deployments · established

The observation is Use the original commons-collections4-4.6.1-SNAPSHOT.jar from this side alone in an otherwise empty directory and a fresh loader with the platform parent. Call org.apache.commons.collections4.CollectionUtils.size(Collections.singletonList("x")), then look up Pair..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8cb774182f6b7653951642f251b8da905b4df4f27a948177a5a135de1a78b701"}.
The domain is [{"args": ["main-jar", "org.apache.commons.lang3.tuple.Pair", "69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4=org.apache.commons:commons-lang3:3.20.0", "78a5d732fbd715e2d10bd7150d2f8030bae57267f8aacc5c88f642cb6c2e5d3f=commons-codec:commons-codec:1.22.1", "8ac802a228f30fcd50a15cac3cfb4e41d6d413b571ef19f76159db89fb1c96f1=org.apache.commons:commons-collections4:4.6.1-SNAPSHOT", "a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe=org.apache.commons:commons-lang3:3.21.0", "fc9de9ef45211a8319c4d9c77b1d2df70b510755a08f5c51d571d838afd3722b=org.apache.commons:commons-collections4:4.6.1-SNAPSHOT"], "expected": {"return": "origin=main-jar,size=1,providers=[],load=java.lang.ClassNotFoundException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the original commons-collections4-4.6.1-SNAPSHOT.jar from this side alone in an otherwise empty directory and a fresh loader with the platform parent. Call org.apache.commons.collections4.CollectionUtils.size(Collections.singletonList(\"x\")), then look up Pair."].

[Original evidence](<receipts/b7f01ee6a4cf918be86f7f62841b01ce226ea3ad943ec3c23a2fb45acffe4a65.json>).


<a id="entries"></a>
### Public entries

<a id="entry-6cf375f5330aaa1e967fef1f"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

