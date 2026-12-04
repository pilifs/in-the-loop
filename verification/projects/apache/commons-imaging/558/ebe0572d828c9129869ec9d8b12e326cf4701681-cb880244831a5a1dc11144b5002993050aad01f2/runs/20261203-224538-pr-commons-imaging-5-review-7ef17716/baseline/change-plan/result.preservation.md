## Preservation review

- Registered checks [3 established](#claim-b6c6969dd03149d2a8b18043).
- Control checks [1 established](#claim-e07e8b6de88e6b5c47833162).
- Allowed differences [558.1](#claim-b6c6969dd03149d2a8b18043).
  [558.1](#claim-b6c6969dd03149d2a8b18043) applies {"allowedChanges": [{"expectedNew": {"return": "resolved=org.apache.commons:commons-lang3:3.21.0,providers=[org.apache.commons:commons-lang3:3.21.0],loaded=org.apache.commons:commons-lang3:3.21.0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b9ecc413a312a0ab9843ea947d71a5fd10212b8bce78d67e23f538db4f5ab6ec"}.
- Established [558.1](#claim-b6c6969dd03149d2a8b18043). Resolve the runtime of a minimal consumer of the original Imaging artifact with the manage-lang profile off. Look up org.apache.commons.lang3.StringUtils.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-b6c6969dd03149d2a8b18043"></a>
**558.1** · supplied deployments · established

The observation is Resolve the runtime of a minimal consumer of the original Imaging artifact with the manage-lang profile off. Look up org.apache.commons.lang3.StringUtils..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "resolved=org.apache.commons:commons-lang3:3.21.0,providers=[org.apache.commons:commons-lang3:3.21.0],loaded=org.apache.commons:commons-lang3:3.21.0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b9ecc413a312a0ab9843ea947d71a5fd10212b8bce78d67e23f538db4f5ab6ec"}.
The domain is [{"args": ["lookup", "org.apache.commons.lang3.StringUtils", "jar:0a48ed91b651ea4880f34cc04b4a0a84bdfe6fa040b92e7b62f1a1691b4321ad=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:1e33ef7b8a0fa5d0be8f0d239f2416a829cfb4a3a39a2fe6851b71f87c8b7c0e=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:2b9a7b1f726fb86216dbd2c8321eabe0221dbd5b1be81c18e1cb53811b104758=commons-io:commons-io:2.22.0", "jar:69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4=org.apache.commons:commons-lang3:3.20.0", "jar:a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe=org.apache.commons:commons-lang3:3.21.0", "graph:24162661f4a151182d5979e535eea5fff936b32bccc83dd2aca847526dec3c36=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:dbe0c68fd6623b8c6f043010c703aeec985a3d9707c6a77b5e768f37f9290c28=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:f8cd4177d9e534cfb782af08f36b2e3c79c006763ae6561245f8841f70af1f4f=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.21.0"], "expected": {"return": "resolved=org.apache.commons:commons-lang3:3.20.0,providers=[org.apache.commons:commons-lang3:3.20.0],loaded=org.apache.commons:commons-lang3:3.20.0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Resolve the runtime of a minimal consumer of the original Imaging artifact with the manage-lang profile off. Look up org.apache.commons.lang3.StringUtils."].

[Original evidence](<receipts/60ac9d691603c6c79ec1f06553066508a1af7fd3188c73b7e3d94ad76796f247.json>).

<a id="claim-e07e8b6de88e6b5c47833162"></a>
**558.3** · supplied deployments · established

The observation is Resolve the same baseline consumer runtime and look up org.apache.commons.io.IOUtils..
The recorded intent is preserve, supplied by {"kind": "control", "record": "be607e87ad63bffbe6c0e3d920974f80992b6fb3f6313383dfae3818394381fa"}.
The domain is [{"args": ["lookup", "org.apache.commons.io.IOUtils", "jar:0a48ed91b651ea4880f34cc04b4a0a84bdfe6fa040b92e7b62f1a1691b4321ad=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:1e33ef7b8a0fa5d0be8f0d239f2416a829cfb4a3a39a2fe6851b71f87c8b7c0e=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:2b9a7b1f726fb86216dbd2c8321eabe0221dbd5b1be81c18e1cb53811b104758=commons-io:commons-io:2.22.0", "jar:69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4=org.apache.commons:commons-lang3:3.20.0", "jar:a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe=org.apache.commons:commons-lang3:3.21.0", "graph:24162661f4a151182d5979e535eea5fff936b32bccc83dd2aca847526dec3c36=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:dbe0c68fd6623b8c6f043010c703aeec985a3d9707c6a77b5e768f37f9290c28=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:f8cd4177d9e534cfb782af08f36b2e3c79c006763ae6561245f8841f70af1f4f=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.21.0"], "expected": {"return": "resolved=commons-io:commons-io:2.22.0,providers=[commons-io:commons-io:2.22.0],loaded=commons-io:commons-io:2.22.0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Resolve the same baseline consumer runtime and look up org.apache.commons.io.IOUtils."].

[Original evidence](<receipts/aaaec8cc6ef0178f83c728443bdab52410a9065ba3d09a94abfa4c90e89be9b0.json>).

<a id="claim-f3aed27f6eb182e45371c5d7"></a>
**558.4** · supplied deployments · established

The observation is Use the baseline consumer loader to invoke the public static Imaging.hasImageFileExtension(String) on sample.PnG. Bind Imaging and StringUtils to the recorded JARs..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4c7347eaa8e49b7c1824e8fd697072dddf9e1388ef51c157cc7bdc86a311ca7d"}.
The domain is [{"args": ["filename", "sample.PnG", "jar:0a48ed91b651ea4880f34cc04b4a0a84bdfe6fa040b92e7b62f1a1691b4321ad=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:1e33ef7b8a0fa5d0be8f0d239f2416a829cfb4a3a39a2fe6851b71f87c8b7c0e=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:2b9a7b1f726fb86216dbd2c8321eabe0221dbd5b1be81c18e1cb53811b104758=commons-io:commons-io:2.22.0", "jar:69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4=org.apache.commons:commons-lang3:3.20.0", "jar:a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe=org.apache.commons:commons-lang3:3.21.0", "graph:24162661f4a151182d5979e535eea5fff936b32bccc83dd2aca847526dec3c36=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:dbe0c68fd6623b8c6f043010c703aeec985a3d9707c6a77b5e768f37f9290c28=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:f8cd4177d9e534cfb782af08f36b2e3c79c006763ae6561245f8841f70af1f4f=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.21.0"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the baseline consumer loader to invoke the public static Imaging.hasImageFileExtension(String) on sample.PnG. Bind Imaging and StringUtils to the recorded JARs."].

[Original evidence](<receipts/e3450a5dd514db3e23420b3e1d09824feb16e2f52ecafe1bde5d394c0439ac07.json>).

<a id="claim-40bb940b22fe9390fe762459"></a>
**558.5** · supplied deployments · established

The observation is Repeat the String overload on sample.notpng in each identified baseline runtime..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "b85baa7b87e1b24346298283273bc1ba0511dad6e58ab4b53ac6c26ab134c4fc"}.
The domain is [{"args": ["filename", "sample.notpng", "jar:0a48ed91b651ea4880f34cc04b4a0a84bdfe6fa040b92e7b62f1a1691b4321ad=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:1e33ef7b8a0fa5d0be8f0d239f2416a829cfb4a3a39a2fe6851b71f87c8b7c0e=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT", "jar:2b9a7b1f726fb86216dbd2c8321eabe0221dbd5b1be81c18e1cb53811b104758=commons-io:commons-io:2.22.0", "jar:69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4=org.apache.commons:commons-lang3:3.20.0", "jar:a2af247ec4db6eb8947e18e23e0433e4871a7c5d0a40e1f92e46ede54ae1defe=org.apache.commons:commons-lang3:3.21.0", "graph:24162661f4a151182d5979e535eea5fff936b32bccc83dd2aca847526dec3c36=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:dbe0c68fd6623b8c6f043010c703aeec985a3d9707c6a77b5e768f37f9290c28=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.20.0", "graph:f8cd4177d9e534cfb782af08f36b2e3c79c006763ae6561245f8841f70af1f4f=org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT,commons-io:commons-io:2.22.0,org.apache.commons:commons-lang3:3.21.0"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat the String overload on sample.notpng in each identified baseline runtime."].

[Original evidence](<receipts/0b91748df0a5d266701e67776771cce23a18f9ef561ea5522b5080d26cbad365.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8583044b61b608777ece497c"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

