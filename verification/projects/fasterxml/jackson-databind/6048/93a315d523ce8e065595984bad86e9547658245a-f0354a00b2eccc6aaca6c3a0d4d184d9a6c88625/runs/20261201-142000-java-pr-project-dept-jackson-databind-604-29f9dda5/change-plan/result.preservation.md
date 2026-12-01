## Preservation review

- Registered checks [3 established](#claim-23623abad164d2d65898b25d).
- Control checks [1 established](#claim-29b06665da78e92fb0b31ca6).
- Allowed differences [q101](#claim-23623abad164d2d65898b25d), [q102](#claim-c320bcb5fff4ba3209f5a002), [q104](#claim-88196bb98ec4e296aa21b560).
  [q101](#claim-23623abad164d2d65898b25d) applies {"allowedChanges": [{"expectedNew": {"return": "[ab!, cd!]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "04d178d413fb3debfc32a83d6fc070bacfd4a1ab88194f695de39c6506f6f8c4"}.
  [q102](#claim-c320bcb5fff4ba3209f5a002) applies {"allowedChanges": [{"expectedNew": {"return": "[cd!, ab!]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2ebb16e21810a7218d595eb31e4c61635ea19ecb060b85ae0b0f5ed72544c2f7"}.
  [q104](#claim-88196bb98ec4e296aa21b560) applies {"allowedChanges": [{"expectedNew": {"return": "[ab!, cd!]|[D(ab), C(AB!), D(cd), C(CD!)]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ee3877caf7fd82a02162d69e01a4d3945caf1c4f7c34f1a97370e8253afa24ac"}.
- Established [q101](#claim-23623abad164d2d65898b25d). All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. JSON texts array ["ab","cd"]
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-23623abad164d2d65898b25d"></a>
**q101** · supplied deployments · established

The observation is All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. JSON texts array ["ab","cd"].
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[ab!, cd!]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "04d178d413fb3debfc32a83d6fc070bacfd4a1ab88194f695de39c6506f6f8c4"}.
The domain is [{"args": ["1"], "expected": {"return": "[AB!, CD!]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. JSON texts array [\"ab\",\"cd\"]"].

[Original evidence](<receipts/cfb7d7e2871c2dbc0d745e8bd686c986a320ae81c4203d8fea9f8faf599df009.json>).

<a id="claim-c320bcb5fff4ba3209f5a002"></a>
**q102** · supplied deployments · established

The observation is All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. Reverse only the JSON array order to ["cd","ab"]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[cd!, ab!]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2ebb16e21810a7218d595eb31e4c61635ea19ecb060b85ae0b0f5ed72544c2f7"}.
The domain is [{"args": ["2"], "expected": {"return": "[CD!, AB!]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. Reverse only the JSON array order to [\"cd\",\"ab\"]."].

[Original evidence](<receipts/6746977c458e24b2ac131e49be22212059cb0de5bdb7391efa4a3921b9fa4647.json>).

<a id="claim-29b06665da78e92fb0b31ca6"></a>
**q103** · supplied deployments · established

The observation is All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. Remove contentUsing, keeping Lower and the input ["AB","CD"]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "596c0631611a342f0c8f14a9e36e84400caf83e77adfedaff63e561c7955fbb1"}.
The domain is [{"args": ["3"], "expected": {"return": "[ab, cd]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. Remove contentUsing, keeping Lower and the input [\"AB\",\"CD\"]."].

[Original evidence](<receipts/303fcb1301be5076d31d358c7751361193369d2c62fd85d8d16b015d3dd597f8.json>).

<a id="claim-88196bb98ec4e296aa21b560"></a>
**q104** · supplied deployments · established

The observation is All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. On the original input give the two callback objects one shared recording sink..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[ab!, cd!]|[D(ab), C(AB!), D(cd), C(CD!)]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ee3877caf7fd82a02162d69e01a4d3945caf1c4f7c34f1a97370e8253afa24ac"}.
The domain is [{"args": ["4"], "expected": {"return": "[AB!, CD!]|[D(ab), D(cd)]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. On the original input give the two callback objects one shared recording sink."].

[Original evidence](<receipts/f652ba09f6f9571725ba532e1363dc3777b39c239e97cf2bcf4c8ba869137e20.json>).


<a id="entries"></a>
### Public entries

<a id="entry-bf891881de502d5ebb2c0ba3"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

