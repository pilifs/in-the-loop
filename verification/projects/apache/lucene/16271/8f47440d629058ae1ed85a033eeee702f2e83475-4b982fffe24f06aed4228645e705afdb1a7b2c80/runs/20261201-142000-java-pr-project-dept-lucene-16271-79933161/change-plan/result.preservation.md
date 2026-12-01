## Preservation review

- Registered checks [4 established](#claim-8ef45392b21f24e3ed2c6c9a).
- Control checks [1 established](#claim-4308efc98612ffbf23f4d622).
- Allowed differences [q1](#claim-8ef45392b21f24e3ed2c6c9a), [q2](#claim-5e2da130dd2e7a1d2aafe024), [q3](#claim-4308efc98612ffbf23f4d622), [q5](#claim-576a617a2c2fa5d184857ac2).
  [q1](#claim-8ef45392b21f24e3ed2c6c9a) applies {"allowedChanges": [{"expectedNew": {"return": "[false:0:Not in top 3 doc(s): excluded by filter, false:0:Not in top 3 doc(s): no vector value in field \"f\"]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4fdfe5fe0bffd1ad83fdf3ccd22ec0b612e5a950ca4943158c27f0f09daf82f3"}.
  [q2](#claim-5e2da130dd2e7a1d2aafe024) applies {"allowedChanges": [{"expectedNew": {"return": "[false:0:Not in top 3 doc(s): no vector value in field \"f\", false:0:Not in top 3 doc(s): excluded by filter]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ab4f3a28385f5086ad5f9a7766dfe34465878c712ffcba053ca113dc5fccebea"}.
  [q3](#claim-4308efc98612ffbf23f4d622) applies {"allowedChanges": [{"expectedNew": {"return": "[true:1:Within top 3 doc(s)]"}, "input": 0}]}. Source {"kind": "control", "record": "b3de41d542c7fdabf5f7c20192253fdafee52c014149d0774c6ac21d3363a910"}.
  [q5](#claim-576a617a2c2fa5d184857ac2) applies {"allowedChanges": [{"expectedNew": {"return": "[false:0:Not in top 3 doc(s)]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1f075786e19aaebca8414660642edf82493fa2b7bb17aa780c11ac5efea2b348"}.
- Established [q1](#claim-8ef45392b21f24e3ed2c6c9a). Explain doc 3 then 5. Record each isMatch, value and description
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-8ef45392b21f24e3ed2c6c9a"></a>
**q1** · supplied deployments · established

The observation is Explain doc 3 then 5. Record each isMatch, value and description.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[false:0:Not in top 3 doc(s): excluded by filter, false:0:Not in top 3 doc(s): no vector value in field \"f\"]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4fdfe5fe0bffd1ad83fdf3ccd22ec0b612e5a950ca4943158c27f0f09daf82f3"}.
The domain is [{"args": ["1"], "expected": {"return": "[false:0:not in top 3 docs, false:0:not in top 3 docs]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Explain doc 3 then 5. Record each isMatch, value and description"].

[Original evidence](<receipts/4eddf7d39df0ad071fdf35371ef50e720c7ee1d5ab0bff07b6052bb2176b7c01.json>).

<a id="claim-5e2da130dd2e7a1d2aafe024"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the two explain calls.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[false:0:Not in top 3 doc(s): no vector value in field \"f\", false:0:Not in top 3 doc(s): excluded by filter]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ab4f3a28385f5086ad5f9a7766dfe34465878c712ffcba053ca113dc5fccebea"}.
The domain is [{"args": ["2"], "expected": {"return": "[false:0:not in top 3 docs, false:0:not in top 3 docs]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the two explain calls"].

[Original evidence](<receipts/4ffa4c0721015057b751aed3291c7f1b988ef7bdd8a8a6d103ff8ae0a6da9917.json>).

<a id="claim-4308efc98612ffbf23f4d622"></a>
**q3** · supplied deployments · established

The observation is Explain matching doc 2 on the same query.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[true:1:Within top 3 doc(s)]"}, "input": 0}]}, supplied by {"kind": "control", "record": "b3de41d542c7fdabf5f7c20192253fdafee52c014149d0774c6ac21d3363a910"}.
The domain is [{"args": ["3"], "expected": {"return": "[true:1:within top 3 docs]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Explain matching doc 2 on the same query"].

[Original evidence](<receipts/fcb2c9c13d042b8ece80708695c2d58e0df2f644261828557c73d936e6cbf202.json>).

<a id="claim-3b280a36470cbbbe8066bf23"></a>
**q4** · supplied deployments · established

The observation is Search the same reader, then explain every returned doc from the ordered ScoreDocs.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "7560f710aeab2b140e648f58fbfd1d434fac99a014c74361b85d330b11afab2b"}.
The domain is [{"args": ["4"], "expected": {"return": "[2, 1, 0]|true|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Search the same reader, then explain every returned doc from the ordered ScoreDocs"].

[Original evidence](<receipts/be3773e137086cd1090b03970a70d86121f54478330830113aeef49b728ad994.json>).

<a id="claim-576a617a2c2fa5d184857ac2"></a>
**q5** · supplied deployments · established

The observation is Put only doc 5 into a second segment with no f field (prevent merging), with other documents, fields, filter and query unchanged. Explain doc 5.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[false:0:Not in top 3 doc(s)]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1f075786e19aaebca8414660642edf82493fa2b7bb17aa780c11ac5efea2b348"}.
The domain is [{"args": ["5"], "expected": {"return": "[false:0:not in top 3 docs]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Put only doc 5 into a second segment with no f field (prevent merging), with other documents, fields, filter and query unchanged. Explain doc 5"].

[Original evidence](<receipts/89fe2c460c7e0e1b6cf41d00a36405d3528bdc39bae81779582cfa6d33688554.json>).


<a id="entries"></a>
### Public entries

<a id="entry-50fdfcfcc1607ef2644811d8"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

