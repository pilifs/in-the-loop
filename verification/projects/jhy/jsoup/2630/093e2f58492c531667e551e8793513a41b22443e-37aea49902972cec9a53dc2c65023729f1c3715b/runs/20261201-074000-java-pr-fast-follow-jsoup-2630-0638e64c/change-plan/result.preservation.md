## Preservation review

- Registered checks [3 established](#claim-204b83d9c6446e63a2d9f85e).
- Control checks [1 established](#claim-d32856d0620601d510689592).
- Allowed differences [q1](#claim-204b83d9c6446e63a2d9f85e), [q2](#claim-a212bc1dea7e73b75811e945), [q4](#claim-8ebab1541ee303eb0bd7b6d1).
  [q1](#claim-204b83d9c6446e63a2d9f85e) applies {"allowedChanges": [{"expectedNew": {"return": "linearGradient,radialGradient,viewBox"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e75a4560e1605b608177a58a0590c79e7bc6275fe62bcb24cabccd09a6b824c5"}.
  [q2](#claim-a212bc1dea7e73b75811e945) applies {"allowedChanges": [{"expectedNew": {"return": "radialGradient,linearGradient,viewBox"}, "input": 0}]}. Source {"kind": "selected claim", "record": "fb2cf77921fc0bba6362ae1de48d3b8e175b9d364968a68d8ee4de6bc2dae693"}.
  [q4](#claim-8ebab1541ee303eb0bd7b6d1) applies {"allowedChanges": [{"expectedNew": {"return": "definitionURL=u,definitionURL=u"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1c4c62294cfb45ac3026f2be1f4c64659f7fdef0f4d76f584bc6df4dbb3c6258"}.
- Established [q1](#claim-204b83d9c6446e63a2d9f85e). Parse the two SVG child elements in the stated order.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-204b83d9c6446e63a2d9f85e"></a>
**q1** · supplied deployments · established

The observation is Parse the two SVG child elements in the stated order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "linearGradient,radialGradient,viewBox"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e75a4560e1605b608177a58a0590c79e7bc6275fe62bcb24cabccd09a6b824c5"}.
The domain is [{"args": ["1"], "expected": {"return": "lineargradient,radialgradient,viewbox"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse the two SVG child elements in the stated order."].

[Original evidence](<receipts/c83d068a3dbf4f1c1f3bc7885351f359c990fd0406aef48d7ca34c85935aa3cf.json>).

<a id="claim-a212bc1dea7e73b75811e945"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two complete sibling elements, leaving the attribute on lineargradient..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "radialGradient,linearGradient,viewBox"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "fb2cf77921fc0bba6362ae1de48d3b8e175b9d364968a68d8ee4de6bc2dae693"}.
The domain is [{"args": ["2"], "expected": {"return": "radialgradient,lineargradient,viewbox"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two complete sibling elements, leaving the attribute on lineargradient."].

[Original evidence](<receipts/a9a80f8d75978bc097ad3d8d0049b3e5da835f4265312015ab9d8417c7e8a29a.json>).

<a id="claim-d32856d0620601d510689592"></a>
**q3** · supplied deployments · established

The observation is Use an HTML div instead of the SVG containing element, keeping the child source spelling and attributes..
The recorded intent is preserve, supplied by {"kind": "control", "record": "2cd8b29124d824ec3da6cb0d9f2acd32ab3a4fdddf6718f56a117b678d244c58"}.
The domain is [{"args": ["3"], "expected": {"return": "lineargradient,radialgradient,viewbox"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use an HTML div instead of the SVG containing element, keeping the child source spelling and attributes."].

[Original evidence](<receipts/68e1a3088ce2c621164a0f728fa9bde4fe2e0eb0ab0c84b2d1d7fb242872e5c4.json>).

<a id="claim-8ebab1541ee303eb0bd7b6d1"></a>
**q4** · supplied deployments · established

The observation is Parse a MathML math element with an mi child bearing the lower-case definitionurl attribute. Read the stored key, serialize, then reparse with the HTML parser..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "definitionURL=u,definitionURL=u"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1c4c62294cfb45ac3026f2be1f4c64659f7fdef0f4d76f584bc6df4dbb3c6258"}.
The domain is [{"args": ["4"], "expected": {"return": "definitionurl=u,definitionurl=u"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse a MathML math element with an mi child bearing the lower-case definitionurl attribute. Read the stored key, serialize, then reparse with the HTML parser."].

[Original evidence](<receipts/d9580d6a28884f3d12181dd29a954fa1118a080b0a1456f13fa7b45152fc58db.json>).


<a id="entries"></a>
### Public entries

<a id="entry-779d54002e3d4017397e0264"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

