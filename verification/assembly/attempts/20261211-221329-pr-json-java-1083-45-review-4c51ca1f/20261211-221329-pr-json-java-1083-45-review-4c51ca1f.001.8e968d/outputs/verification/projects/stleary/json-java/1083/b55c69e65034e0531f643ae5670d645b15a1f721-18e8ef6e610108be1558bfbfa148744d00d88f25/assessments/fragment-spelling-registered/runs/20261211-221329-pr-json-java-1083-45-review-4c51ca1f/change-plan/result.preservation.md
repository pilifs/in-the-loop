## Preservation review

- Registered checks [5 established](#claim-fda955eaab13fc75c0711ea8).
- Control checks [2 established](#claim-2089ebe5d06b8b31c133d3c8).
- Allowed differences [slash](#claim-fda955eaab13fc75c0711ea8), [single-tilde](#claim-fd9d4ecbc40791032ce15b19), [tilde](#claim-69d767c9187048eb4a150f6f).
  [slash](#claim-fda955eaab13fc75c0711ea8) applies {"allowedChanges": [{"expectedNew": {"return": "#/%7E1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f564d0f84d566b7b3ae2bc048f84be54c25b4e3bca53de7a6dcbbc56c8e6bb50"}.
  [single-tilde](#claim-fd9d4ecbc40791032ce15b19) applies {"allowedChanges": [{"expectedNew": {"return": "#/%7E0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "089c73fc64f3dc477fadb1dc7600d824def7e71bf6b3d1e4d3c5eab9d6a9e58f"}.
  [tilde](#claim-69d767c9187048eb4a150f6f) applies {"allowedChanges": [{"expectedNew": {"return": "/~01"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9b30101726cc2c32dfd6c856f8138c7a0b6d7eef4c42a092afdb834f116cb9c2"}.
- Established [slash](#claim-fda955eaab13fc75c0711ea8). F("/")
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-fda955eaab13fc75c0711ea8"></a>
**slash** · supplied deployments · established

The observation is F("/").
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "#/%7E1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f564d0f84d566b7b3ae2bc048f84be54c25b4e3bca53de7a6dcbbc56c8e6bb50"}.
The domain is [{"args": ["slash"], "expected": {"return": "#/%2F"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "F(\"/\")"].

[Original evidence](<receipts/1edcd124760a39c3a1bdb13e77bb10ed0ee919958676e62c06e655f0a1ab86d3.json>).

<a id="claim-fd9d4ecbc40791032ce15b19"></a>
**single-tilde** · supplied deployments · established

The observation is F("~").
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "#/%7E0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "089c73fc64f3dc477fadb1dc7600d824def7e71bf6b3d1e4d3c5eab9d6a9e58f"}.
The domain is [{"args": ["single-tilde"], "expected": {"return": "#/%7E"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "F(\"~\")"].

[Original evidence](<receipts/094e7939ec0d0b1bce024e5aaad785a9ee09d51fc25415e9e07b8ec15e821c12.json>).

<a id="claim-2089ebe5d06b8b31c133d3c8"></a>
**letter** · supplied deployments · established

The observation is F("a").
The recorded intent is preserve, supplied by {"kind": "control", "record": "d92181855274340459a495cb6d0f573415e644b4f2f3e79a4df012db03fcd244"}.
The domain is [{"args": ["letter"], "expected": {"return": "#/a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "F(\"a\")"].

[Original evidence](<receipts/aa840bf2879a64f26296f9ea418492316c3c029781d22a45ef7065ed2d73ef81.json>).

<a id="claim-b759aa26e8c4f43133d16167"></a>
**root** · supplied deployments · established

The observation is JSONPointer.builder().build().toURIFragment().
The recorded intent is preserve, supplied by {"kind": "control", "record": "25b3d4d9775eb0b454eb727f89ec152c1c796248d085f5ab9c1835f57b7cd6a1"}.
The domain is [{"args": ["root"], "expected": {"return": "#"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "JSONPointer.builder().build().toURIFragment()"].

[Original evidence](<receipts/9d8b87a1963bff2df7a0b6faafd05cdeb3cb2c09273ab80b1216505f97d5a1cc.json>).

<a id="claim-69d767c9187048eb4a150f6f"></a>
**tilde** · supplied deployments · established

The observation is new JSONPointer(F("~1")).toString().
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "/~01"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9b30101726cc2c32dfd6c856f8138c7a0b6d7eef4c42a092afdb834f116cb9c2"}.
The domain is [{"args": ["tilde"], "expected": {"return": "/~1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "new JSONPointer(F(\"~1\")).toString()"].

[Original evidence](<receipts/cc226e2577e91e4763f228c5232e2a44592e8a94dabc0a6ebb67c720a847262a.json>).

<a id="claim-fee883be22a82e57edb11ce0"></a>
**space** · supplied deployments · established

The observation is F("a b").
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "bc66382ab5d2d065decd7a83fecf0a9d3c89b701e02c6624016b906919a76188"}.
The domain is [{"args": ["space"], "expected": {"return": "#/a+b"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "F(\"a b\")"].

[Original evidence](<receipts/d571195bab4d2d1f9d753b1abf75f0d43fc6c20bb48f476d5b2c763f63fe6c49.json>).

<a id="claim-e95a5d3c823f3bf01568c865"></a>
**plus** · supplied deployments · established

The observation is new JSONPointer("#/a+b").toString().
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "25384eaedd4849c44e5efdeb11300d7e0e80ec8331139305fb72e1da8c534735"}.
The domain is [{"args": ["plus"], "expected": {"return": "/a b"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "new JSONPointer(\"#/a+b\").toString()"].

[Original evidence](<receipts/1c5e786b64c3199b03cb1988e3345766c8b65c0059e3ed3a2db02e93fabf059f.json>).


<a id="entries"></a>
### Public entries

<a id="entry-93058d1e29909dbb2e8c3f5a"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

