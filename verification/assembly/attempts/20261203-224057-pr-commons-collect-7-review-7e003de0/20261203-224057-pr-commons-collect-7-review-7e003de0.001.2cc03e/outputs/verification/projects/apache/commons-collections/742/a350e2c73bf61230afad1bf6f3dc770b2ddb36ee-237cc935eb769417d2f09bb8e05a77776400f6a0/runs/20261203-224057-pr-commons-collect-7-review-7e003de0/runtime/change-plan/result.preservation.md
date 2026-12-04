## Preservation review

- Registered checks [1 established](#claim-75f455913c05e74365e0fc15).
- Control checks [1 established](#claim-0983d182caf981dfde97007f).
- Allowed differences none recorded explicitly.
- Established [CC742.2](#claim-75f455913c05e74365e0fc15). Repeat CC742.1, changing only the includeScope argument from test to runtime. Keep the same lookup and loader construction.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-75f455913c05e74365e0fc15"></a>
**CC742.2** · supplied deployments · established

The observation is Repeat CC742.1, changing only the includeScope argument from test to runtime. Keep the same lookup and loader construction..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "357d29e57632e58441da116fb5984505f5d3c1fae8ed7e93de911b8d0874c707"}.
The domain is [{"args": ["scope", "org.apache.commons.lang3.tuple.Pair", "69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4=org.apache.commons:commons-lang3:3.20.0", "78a5d732fbd715e2d10bd7150d2f8030bae57267f8aacc5c88f642cb6c2e5d3f=commons-codec:commons-codec:1.22.1", "8ac802a228f30fcd50a15cac3cfb4e41d6d413b571ef19f76159db89fb1c96f1=org.apache.commons:commons-collections4:4.6.1-SNAPSHOT", "a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe=org.apache.commons:commons-lang3:3.21.0", "fc9de9ef45211a8319c4d9c77b1d2df70b510755a08f5c51d571d838afd3722b=org.apache.commons:commons-collections4:4.6.1-SNAPSHOT"], "expected": {"return": "providers=[],load=java.lang.ClassNotFoundException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat CC742.1, changing only the includeScope argument from test to runtime. Keep the same lookup and loader construction."].

[Original evidence](<receipts/0a31faec0ee33921a6bb78b74d8617e5ea26bf5068244b71cfe58faf76df9b83.json>).

<a id="claim-0983d182caf981dfde97007f"></a>
**CC742.3** · supplied deployments · established

The observation is Use the same root runtime query. Look up org.apache.commons.codec.binary.Hex..
The recorded intent is preserve, supplied by {"kind": "control", "record": "2f9736cb93e025a003938410d035ef60ee4554e35c01d72910052f9f220c2ee7"}.
The domain is [{"args": ["scope", "org.apache.commons.codec.binary.Hex", "69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4=org.apache.commons:commons-lang3:3.20.0", "78a5d732fbd715e2d10bd7150d2f8030bae57267f8aacc5c88f642cb6c2e5d3f=commons-codec:commons-codec:1.22.1", "8ac802a228f30fcd50a15cac3cfb4e41d6d413b571ef19f76159db89fb1c96f1=org.apache.commons:commons-collections4:4.6.1-SNAPSHOT", "a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe=org.apache.commons:commons-lang3:3.21.0", "fc9de9ef45211a8319c4d9c77b1d2df70b510755a08f5c51d571d838afd3722b=org.apache.commons:commons-collections4:4.6.1-SNAPSHOT"], "expected": {"return": "providers=[commons-codec:commons-codec:1.22.1],loaded=commons-codec:commons-codec:1.22.1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the same root runtime query. Look up org.apache.commons.codec.binary.Hex."].

[Original evidence](<receipts/10c1cb37f47a8b6f8e674e1cfb80d673d2bfd8dca3242e55dade0fb76544bb80.json>).


<a id="entries"></a>
### Public entries

<a id="entry-2d19aa251daace5d4a882487"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

