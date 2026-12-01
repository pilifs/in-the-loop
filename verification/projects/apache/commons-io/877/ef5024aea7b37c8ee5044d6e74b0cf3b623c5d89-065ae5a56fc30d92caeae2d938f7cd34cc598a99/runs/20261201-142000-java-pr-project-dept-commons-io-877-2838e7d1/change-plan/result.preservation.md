## Preservation review

- Registered checks [3 blocked](#claim-68c53a4fdf91e178c2fe04ef).
- Control checks [1 blocked](#claim-641e53bc82c4f7f9fb77e823).
- Allowed differences [q1](#claim-68c53a4fdf91e178c2fe04ef), [q4](#claim-baef2a0f29b1131cdfc976c7).
  [q1](#claim-68c53a4fdf91e178c2fe04ef) applies {"allowedChanges": [{"expectedNew": {"return": "UTF-16LE"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f0603f6392a733a3bdc792952db5d916701e9f649e5a1a9763470e2c7ee0d3b8"}.
  [q4](#claim-baef2a0f29b1131cdfc976c7) applies {"allowedChanges": [{"expectedNew": {"return": "[-23, 0]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "65bd1648b81eb848010a180810635ae1e37896860ea0362fcf25fd1645e8e4ef"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-68c53a4fdf91e178c2fe04ef"></a>
**q1** · supplied deployments · blocked

The observation is Apply C then E..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "UTF-16LE"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f0603f6392a733a3bdc792952db5d916701e9f649e5a1a9763470e2c7ee0d3b8"}.
The domain is [{"args": ["1"], "expected": {"return": "ISO-8859-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Apply C then E."].
First missing evidence: 0.

[Original evidence](<receipts/35922cf6539d66df9d9caa22ac8266377e86d6e76dcdec3b24b461beddcf4e2d.json>).

<a id="claim-a445fa93dd5de2cbc5141102"></a>
**q2** · supplied deployments · blocked

The observation is Reverse only the setter order to E then C..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8b02101a183d0ec0f103f9fdb3bdf9409be46c3d882c36be6cef7fc34fd5c90f"}.
The domain is [{"args": ["2"], "expected": {"return": "ISO-8859-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the setter order to E then C."].
First missing evidence: 0.

[Original evidence](<receipts/8dc2de67616336166c16fca9846c8710379b9af3a06e7660ecbad60bf4983147.json>).

<a id="claim-641e53bc82c4f7f9fb77e823"></a>
**q3** · supplied deployments · blocked

The observation is Set only the current platform default via setCharset, then call getCharset..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7f19baf517212373b52678befb3a15d6ae674838d9135b0f23846167feab467b"}.
The domain is [{"args": ["3"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set only the current platform default via setCharset, then call getCharset."].
First missing evidence: 0.

[Original evidence](<receipts/15aca80247348bb540415b84f7705c1efdee4b2a52e179490c352a9170899318.json>).

<a id="claim-baef2a0f29b1131cdfc976c7"></a>
**q4** · supplied deployments · blocked

The observation is On C then E, give the builder a temporary File and call get(), write é, close and read the raw bytes..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[-23, 0]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "65bd1648b81eb848010a180810635ae1e37896860ea0362fcf25fd1645e8e4ef"}.
The domain is [{"args": ["4"], "expected": {"return": "IllegalStateException|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On C then E, give the builder a temporary File and call get(), write é, close and read the raw bytes."].
First missing evidence: 0.

[Original evidence](<receipts/955604e61a7cf572fec2813bd7a0dfdbc99e2db01fe3806dedc67d06fc8a32b6.json>).


<a id="entries"></a>
### Public entries

<a id="entry-193b4ff23cd5007478fba154"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

