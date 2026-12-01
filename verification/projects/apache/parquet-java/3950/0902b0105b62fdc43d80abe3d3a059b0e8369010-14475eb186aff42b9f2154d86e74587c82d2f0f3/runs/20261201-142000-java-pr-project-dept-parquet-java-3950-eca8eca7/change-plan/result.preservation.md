## Preservation review

- Registered checks [4 established](#claim-723e05fd9e46fb4367549f68).
- Control checks [1 established](#claim-07c19bbb61b6ec23f6a05490).
- Allowed differences [q101](#claim-723e05fd9e46fb4367549f68), [q102](#claim-4edbe26dc4fc941de25b1bc4), [q104](#claim-02bf1d4116f0a1238c0ea912), [q105](#claim-d6fc5661637155c0110ec2cb).
  [q101](#claim-723e05fd9e46fb4367549f68) applies {"allowedChanges": [{"expectedNew": {"return": "total|OPTIONAL|FIXED_LEN_BYTE_ARRAY|4|8,2|true|17|amount"}, "input": 0}]}. Source {"kind": "selected claim", "record": "77e77971891e0e341df824a990e3e88d2bda11306ab713ea92c1ad0349982741"}.
  [q102](#claim-4edbe26dc4fc941de25b1bc4) applies {"allowedChanges": [{"expectedNew": {"return": "gross|OPTIONAL|FIXED_LEN_BYTE_ARRAY|4|8,2|true|17|amount"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3442f9fb074685fad348668ac15b8b321d5717ca16c1635360cf1b7750635588"}.
  [q104](#claim-02bf1d4116f0a1238c0ea912) applies {"allowedChanges": [{"expectedNew": {"return": "[t, n]|STRING|hi|7|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ad89ba1450a7b6f515c3425bf816f4a3fa9a19c384d65c6a022ed3c391dd7f82"}.
  [q105](#claim-d6fc5661637155c0110ec2cb) applies {"allowedChanges": [{"expectedNew": {"return": "2|[a, b]|false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e4bec8e7c15d575d9d9c704986671e8aaa4d4c64acbb6e53dc864d8aeb626acd"}.
- Established [q101](#claim-723e05fd9e46fb4367549f68). Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Request the name total.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-723e05fd9e46fb4367549f68"></a>
**q101** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Request the name total..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "total|OPTIONAL|FIXED_LEN_BYTE_ARRAY|4|8,2|true|17|amount"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "77e77971891e0e341df824a990e3e88d2bda11306ab713ea92c1ad0349982741"}.
The domain is [{"args": ["1"], "expected": {"return": "absent|amount|OPTIONAL|FIXED_LEN_BYTE_ARRAY|4|8,2|true|17"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Request the name total."].

[Original evidence](<receipts/d52cb453b01b94b0cfcb4a14384e772cb3fd1ed17578fb253173d896e1e43337.json>).

<a id="claim-4edbe26dc4fc941de25b1bc4"></a>
**q102** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Change only the new-name argument to gross..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "gross|OPTIONAL|FIXED_LEN_BYTE_ARRAY|4|8,2|true|17|amount"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3442f9fb074685fad348668ac15b8b321d5717ca16c1635360cf1b7750635588"}.
The domain is [{"args": ["2"], "expected": {"return": "absent|amount|OPTIONAL|FIXED_LEN_BYTE_ARRAY|4|8,2|true|17"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Change only the new-name argument to gross."].

[Original evidence](<receipts/73fd3b61f67f08f5e1edc8915171f815234946042bef6391edceb3046827ebfc.json>).

<a id="claim-07c19bbb61b6ec23f6a05490"></a>
**q103** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Read the source field on both revisions with no rename..
The recorded intent is preserve, supplied by {"kind": "control", "record": "9553b6d3d2e2fbf8ed20d9ba737501460027f01ff8461b0f89db60854c023e98"}.
The domain is [{"args": ["3"], "expected": {"return": "amount|OPTIONAL|FIXED_LEN_BYTE_ARRAY|4|8,2|true|17"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Read the source field on both revisions with no rename."].

[Original evidence](<receipts/2ec89923af74d7d52cdcf7c22be5ba4bee9f0b7f0715aa1ac59accd90701d0eb.json>).

<a id="claim-02bf1d4116f0a1238c0ea912"></a>
**q104** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Through RewriteOptions.renameColumns and ParquetRewriter rename a top-level optional BINARY(STRING) field s to t, leaving a second int field n in place. Write one row ("hi",7) and reopen the output with ParquetFileReader..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[t, n]|STRING|hi|7|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ad89ba1450a7b6f515c3425bf816f4a3fa9a19c384d65c6a022ed3c391dd7f82"}.
The domain is [{"args": ["4"], "expected": {"return": "[t, n]|null|hi|7|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Through RewriteOptions.renameColumns and ParquetRewriter rename a top-level optional BINARY(STRING) field s to t, leaving a second int field n in place. Write one row (\"hi\",7) and reopen the output with ParquetFileReader."].

[Original evidence](<receipts/77b589a45da0f43aca99f70b5ded181f5443caf30be1609959b2e2bf49b7402d.json>).

<a id="claim-d6fc5661637155c0110ec2cb"></a>
**q105** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Construct a plain GroupType using a mutable ArrayList with child a. Rename the group and append a new child b to that caller-owned list. Read the renamed group's field count, names and containsField("b")..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2|[a, b]|false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e4bec8e7c15d575d9d9c704986671e8aaa4d4c64acbb6e53dc864d8aeb626acd"}.
The domain is [{"args": ["5"], "expected": {"return": "absent|group"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Construct a plain GroupType using a mutable ArrayList with child a. Rename the group and append a new child b to that caller-owned list. Read the renamed group's field count, names and containsField(\"b\")."].

[Original evidence](<receipts/e241d570d0533faf097ec7a24536801a28ced14d90bc25bd7372f2a50c7abcbd.json>).


<a id="entries"></a>
### Public entries

<a id="entry-3ea212cf439e0d3aa485c3d3"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

