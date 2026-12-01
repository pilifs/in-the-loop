## Preservation review

- Registered checks [3 established](#claim-c593450d72392918be29c05b).
- Control checks [1 established](#claim-946ccadf2b0c7a63de397afd).
- Allowed differences [q1](#claim-c593450d72392918be29c05b), [q2](#claim-335fa16badfa94ad3ee3bfc1), [q4](#claim-0fc9b23c9e9f8a5df82c27ab).
  [q1](#claim-c593450d72392918be29c05b) applies {"allowedChanges": [{"expectedNew": {"return": "©-"}, "input": 0}]}. Source {"kind": "selected claim", "record": "460c8ba1d20104626f749d87c28485e7a573d4009c4379536fdbbd4e7bffdbd4"}.
  [q2](#claim-335fa16badfa94ad3ee3bfc1) applies {"allowedChanges": [{"expectedNew": {"return": "©_"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ae05f21b9e7a1f735d0b49a98241fca5d26573ce913fd4c8450457a3f1a30350"}.
  [q4](#claim-0fc9b23c9e9f8a5df82c27ab) applies {"allowedChanges": [{"expectedNew": {"return": "©-|©-"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e090dcb1cfae493cdb8bd82ccf7b893df6c2dce79f5e44ddabf52d9d7be57e13"}.
- Established [q1](#claim-c593450d72392918be29c05b). Pass `"&copy-"`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-c593450d72392918be29c05b"></a>
**q1** · supplied deployments · established

The observation is Pass `"&copy-"`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "©-"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "460c8ba1d20104626f749d87c28485e7a573d4009c4379536fdbbd4e7bffdbd4"}.
The domain is [{"args": ["1"], "expected": {"return": "&copy-"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass `\"&copy-\"`."].

[Original evidence](<receipts/a8824def80d95c1f5319123c11ccf0d01e19c55dbf7c93955170626fc657bdcd.json>).

<a id="claim-335fa16badfa94ad3ee3bfc1"></a>
**q2** · supplied deployments · established

The observation is Replace only the following hyphen with underscore..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "©_"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ae05f21b9e7a1f735d0b49a98241fca5d26573ce913fd4c8450457a3f1a30350"}.
The domain is [{"args": ["2"], "expected": {"return": "&copy_"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Replace only the following hyphen with underscore."].

[Original evidence](<receipts/aba5324a2f497f24c3a4f7b1da2c55eb32dcd2cdf36c14510e17bdebaa6bd1eb.json>).

<a id="claim-946ccadf2b0c7a63de397afd"></a>
**q3** · supplied deployments · established

The observation is Use `"&copy="` as the full attribute value..
The recorded intent is preserve, supplied by {"kind": "control", "record": "e92150f2c634bd8eca79e043d193ac54d2a30e6cb7cfbf9487ddbac644e67c16"}.
The domain is [{"args": ["3"], "expected": {"return": "&copy="}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `\"&copy=\"` as the full attribute value."].

[Original evidence](<receipts/9ec5dcc93c026895e114464b24731ccc95434831c95ea894ade49b7176cef51d.json>).

<a id="claim-0fc9b23c9e9f8a5df82c27ab"></a>
**q4** · supplied deployments · established

The observation is Parse `<a title="&copy-">&copy-</a>` with Jsoup.parse, then read attr("title") and text() in that order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "©-|©-"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e090dcb1cfae493cdb8bd82ccf7b893df6c2dce79f5e44ddabf52d9d7be57e13"}.
The domain is [{"args": ["4"], "expected": {"return": "&copy-|©-"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse `<a title=\"&copy-\">&copy-</a>` with Jsoup.parse, then read attr(\"title\") and text() in that order."].

[Original evidence](<receipts/a67b6727a39ccab92b46216092c0be5c6d604f43b4e32016453c2a6ffccc0b13.json>).


<a id="entries"></a>
### Public entries

<a id="entry-81d02577288decf695c21c4f"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

