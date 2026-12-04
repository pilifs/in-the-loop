## Preservation review

- Registered checks [1 established](#claim-38c5e55bf518f5100b1ed4b2).
- Allowed differences none recorded explicitly.
- Established [558.2](#claim-38c5e55bf518f5100b1ed4b2). Change only the activation of the consumer profile manage-lang to on. It sets commons-lang3 to 3.20.0 in dependencyManagement. Repeat the same graph, ordered StringUtils resource and defining-class checks.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-38c5e55bf518f5100b1ed4b2"></a>
**558.2** · supplied deployments · established

The observation is Change only the activation of the consumer profile manage-lang to on. It sets commons-lang3 to 3.20.0 in dependencyManagement. Repeat the same graph, ordered StringUtils resource and defining-class checks..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "27f895d4fe1621bc0c1bfb3d4be5b2ca8c2506264feb4d5523b3b16bb7292702"}.
The domain is [{"args": ["lookup", "org.apache.commons.lang3.StringUtils", "jar:0a48ed91b651ea4880f34cc04b4a0a84bdfe6fa040b92e7b62f1a1691b4321ad=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:1e33ef7b8a0fa5d0be8f0d239f2416a829cfb4a3a39a2fe6851b71f87c8b7c0e=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:2b9a7b1f726fb86216dbd2c8321eabe0221dbd5b1be81c18e1cb53811b104758=commons-io:commons-io:2.22.0", "jar:69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4=org.apache.commons:commons-lang3:3.20.0", "jar:a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe=org.apache.commons:commons-lang3:3.21.0", "graph:24162661f4a151182d5979e535eea5fff936b32bccc83dd2aca847526dec3c36=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:dbe0c68fd6623b8c6f043010c703aeec985a3d9707c6a77b5e768f37f9290c28=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:f8cd4177d9e534cfb782af08f36b2e3c79c006763ae6561245f8841f70af1f4f=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.21.0"], "expected": {"return": "resolved=org.apache.commons:commons-lang3:3.20.0,providers=[org.apache.commons:commons-lang3:3.20.0],loaded=org.apache.commons:commons-lang3:3.20.0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the activation of the consumer profile manage-lang to on. It sets commons-lang3 to 3.20.0 in dependencyManagement. Repeat the same graph, ordered StringUtils resource and defining-class checks."].

[Original evidence](<receipts/b127dfe2d574f64a2a08906d7779b3b4f8f2f0c028a607bd52cb856cc44f66bf.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c86cc0c1d335f300a0530452"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

