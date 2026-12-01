## Preservation review

- Registered checks [3 established](#claim-ca4b2ce0db395d141ff1534d).
- Control checks [1 established](#claim-193f9f4e21282c1040903aa4).
- Allowed differences [q1](#claim-ca4b2ce0db395d141ff1534d), [q2](#claim-8e4e14b6dcb09eb6507a38dd), [q4](#claim-d40d3ae0f2e90a5305b1ab44).
  [q1](#claim-ca4b2ce0db395d141ff1534d) applies {"allowedChanges": [{"expectedNew": {"return": "[1, 1, 1]|[65, 66, 67, 68, -1]|[1, 1, 1, 1, -1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e40fa9bb7f7fbabf42336608481cf83c4219529f320d4d8ddbb5397c62780d56"}.
  [q2](#claim-8e4e14b6dcb09eb6507a38dd) applies {"allowedChanges": [{"expectedNew": {"return": "[1, 1, 1]|[68, 67, 66, 65, -1]|[1, 1, 1, 1, -1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "594c32b64a6a2c3e533b375c4ee78fa1393263a91e31bd60bd185d34b742490d"}.
  [q4](#claim-d40d3ae0f2e90a5305b1ab44) applies {"allowedChanges": [{"expectedNew": {"return": "[1, 1, 1]|4|[65, 66, 67, 68]|-1|[1, 1, 1, 1, -1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6bd00d514199400c729ffc72a0af42b06fdb9c95906f57d1f2d1e430bf398ddf"}.
- Established [q1](#claim-ca4b2ce0db395d141ff1534d). Use the four bytes A,B,C,D.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-ca4b2ce0db395d141ff1534d"></a>
**q1** · supplied deployments · established

The observation is Use the four bytes A,B,C,D..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1, 1, 1]|[65, 66, 67, 68, -1]|[1, 1, 1, 1, -1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e40fa9bb7f7fbabf42336608481cf83c4219529f320d4d8ddbb5397c62780d56"}.
The domain is [{"args": ["1"], "expected": {"return": "[65, 66, 67]|[65, 66, 67, 68, -1]|[65, 66, 67]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the four bytes A,B,C,D."].

[Original evidence](<receipts/e53073aece2c0761a37c9d22402d2967ccea725735ce4b12918023e543764bc4.json>).

<a id="claim-8e4e14b6dcb09eb6507a38dd"></a>
**q2** · supplied deployments · established

The observation is Reverse only the four input bytes to D,C,B,A..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1, 1, 1]|[68, 67, 66, 65, -1]|[1, 1, 1, 1, -1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "594c32b64a6a2c3e533b375c4ee78fa1393263a91e31bd60bd185d34b742490d"}.
The domain is [{"args": ["2"], "expected": {"return": "[68, 67, 66]|[68, 67, 66, 65, -1]|[68, 67, 66]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the four input bytes to D,C,B,A."].

[Original evidence](<receipts/56b52a86fa7e05fdf77577815d53e03cb1bbef28d963cca67ca143da541751cc.json>).

<a id="claim-193f9f4e21282c1040903aa4"></a>
**q3** · supplied deployments · established

The observation is After construction clear calls, then read(dst,0,0)..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7369bcca86947d15f48fe0b6c0bda32ca64e7821e5d30c357076e2870796a958"}.
The domain is [{"args": ["3"], "expected": {"return": "0|[]|65"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After construction clear calls, then read(dst,0,0)."].

[Original evidence](<receipts/993015065b6024ab68abd8fbeed841a467cac5debbe3f397046f9f07d92cf3a3.json>).

<a id="claim-d40d3ae0f2e90a5305b1ab44"></a>
**q4** · supplied deployments · established

The observation is On the same four-byte input use a four-byte bulk destination, then a second bulk read at EOF..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1, 1, 1]|4|[65, 66, 67, 68]|-1|[1, 1, 1, 1, -1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6bd00d514199400c729ffc72a0af42b06fdb9c95906f57d1f2d1e430bf398ddf"}.
The domain is [{"args": ["4"], "expected": {"return": "[65, 66, 67]|4|[65, 66, 67, 68]|-1|[65, 66, 67, 1, -1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the same four-byte input use a four-byte bulk destination, then a second bulk read at EOF."].

[Original evidence](<receipts/9d44699e62d0f8bdc03d4e689dc74b461968ad6c888f940845282338ce580b45.json>).


<a id="entries"></a>
### Public entries

<a id="entry-3c062f86421c0d744ddff7bb"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

