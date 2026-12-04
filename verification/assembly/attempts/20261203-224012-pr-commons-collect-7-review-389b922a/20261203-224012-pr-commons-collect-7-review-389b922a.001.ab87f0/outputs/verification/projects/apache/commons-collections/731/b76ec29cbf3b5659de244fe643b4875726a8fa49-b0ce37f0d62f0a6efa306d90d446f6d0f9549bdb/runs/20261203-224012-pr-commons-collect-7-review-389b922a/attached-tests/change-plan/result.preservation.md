## Preservation review

- Registered checks [1 established](#claim-21a7a47a8ebc33df6f0af145).
- Control checks [1 established](#claim-0eec7229ae8bf7eed9053bd7).
- Allowed differences [q6](#claim-21a7a47a8ebc33df6f0af145).
  [q6](#claim-21a7a47a8ebc33df6f0af145) applies {"allowedChanges": [{"expectedNew": {"return": "[test,test]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4be67de39138dce9cddc052ade8eac78ca54e4a5054b88c9f97691cf7d75ea9e"}.
- Established [q6](#claim-21a7a47a8ebc33df6f0af145). In the attached test JAR, look up testPutAllIterableWithNullTransformers and then testPutAllIterableAppliesTransformValueOverride on TransformedMultiValuedMapTest.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-21a7a47a8ebc33df6f0af145"></a>
**q6** · supplied deployments · established

The observation is In the attached test JAR, look up testPutAllIterableWithNullTransformers and then testPutAllIterableAppliesTransformValueOverride on TransformedMultiValuedMapTest..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[test,test]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4be67de39138dce9cddc052ade8eac78ca54e4a5054b88c9f97691cf7d75ea9e"}.
The domain is [{"args": ["tests", "testPutAllIterableWithNullTransformers", "testPutAllIterableAppliesTransformValueOverride"], "expected": {"return": "[absent,absent]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "In the attached test JAR, look up testPutAllIterableWithNullTransformers and then testPutAllIterableAppliesTransformValueOverride on TransformedMultiValuedMapTest."].

[Original evidence](<receipts/00ca6ac7f7543a6b3c6d95ade32ec2a21ac9855cf0cfac5ce2e9d9b05fa05ac2.json>).

<a id="claim-0eec7229ae8bf7eed9053bd7"></a>
**q7** · supplied deployments · established

The observation is In each attached JAR independently look up testKeyTransformedMap on that same class..
The recorded intent is preserve, supplied by {"kind": "control", "record": "924bac44dd554195ad01a0953eb9bc1e772a16bb930bb04e1fa485127fc70899"}.
The domain is [{"args": ["tests", "testKeyTransformedMap"], "expected": {"return": "test"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "In each attached JAR independently look up testKeyTransformedMap on that same class."].

[Original evidence](<receipts/2a332744f613b6d9dc22b14b59c22d92a04973d5f84c140870ad88b063814108.json>).


<a id="entries"></a>
### Public entries

<a id="entry-17a7e0949027ce55d232fab8"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

