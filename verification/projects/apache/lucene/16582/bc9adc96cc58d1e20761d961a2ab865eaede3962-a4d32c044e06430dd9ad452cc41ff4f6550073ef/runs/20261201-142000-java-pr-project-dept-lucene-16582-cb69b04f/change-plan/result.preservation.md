## Preservation review

- Registered checks [3 established](#claim-767033df83f7128e1c65f763).
- Control checks [1 established](#claim-461e0ff8f43a9ea475535deb).
- Allowed differences [q1](#claim-767033df83f7128e1c65f763), [q2](#claim-2ffc0ec366961a12f97b4bd3), [q4](#claim-b3e42ef211e9e1d56ac1ec81).
  [q1](#claim-767033df83f7128e1c65f763) applies {"allowedChanges": [{"expectedNew": {"return": "A|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c730eeed1cf24f574423beedb933d6f38592f3af2531605e59b801e3b4f969be"}.
  [q2](#claim-2ffc0ec366961a12f97b4bd3) applies {"allowedChanges": [{"expectedNew": {"return": "B|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "dec5cc362f5a378a01f11e1524f2ede1787379888331ad567fa22347833731e2"}.
  [q4](#claim-b3e42ef211e9e1d56ac1ec81) applies {"allowedChanges": [{"expectedNew": {"return": "exists:f|[0, 2]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6f51940354efbe4ed98ea496fab8063adc5525c411edd3fc820219f311c27e5e"}.
- Established [q1](#claim-767033df83f7128e1c65f763). Supply equivalent alternatives A then B.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-767033df83f7128e1c65f763"></a>
**q1** · supplied deployments · established

The observation is Supply equivalent alternatives A then B..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "A|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c730eeed1cf24f574423beedb933d6f38592f3af2531605e59b801e3b4f969be"}.
The domain is [{"args": ["1"], "expected": {"return": "wrapper|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply equivalent alternatives A then B."].

[Original evidence](<receipts/516c0dce6f43fceb2e8b104903c109c2127aeb49243a04cbf3db8e7b7afc18d7.json>).

<a id="claim-2ffc0ec366961a12f97b4bd3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the ordered alternatives to B then A..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "B|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "dec5cc362f5a378a01f11e1524f2ede1787379888331ad567fa22347833731e2"}.
The domain is [{"args": ["2"], "expected": {"return": "wrapper|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the ordered alternatives to B then A."].

[Original evidence](<receipts/8d80498d00b0005908eb445821f2da66a92d48df82109bd1900464a645b944be.json>).

<a id="claim-461e0ff8f43a9ea475535deb"></a>
**q3** · supplied deployments · established

The observation is Use the same match-all leaf on both sides..
The recorded intent is preserve, supplied by {"kind": "control", "record": "758fadb25d2f6b94560e069af9876ffea9ee8f3f31ae9c38875389a7300af91d"}.
The domain is [{"args": ["3"], "expected": {"return": "MatchAllDocsQuery"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the same match-all leaf on both sides."].

[Original evidence](<receipts/89dd1f5a4daf4f8371842992cc2dec0e1a393893d68c26c605151beac617266f.json>).

<a id="claim-b3e42ef211e9e1d56ac1ec81"></a>
**q4** · supplied deployments · established

The observation is On a single in-memory segment index three documents in order with indexed sorted numeric field f=[100, absent, 102]. Rewrite SortedNumericDocValuesField.newSlowRangeQuery("f",0,250) and search in Sort.INDEXORDER..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "exists:f|[0, 2]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6f51940354efbe4ed98ea496fab8063adc5525c411edd3fc820219f311c27e5e"}.
The domain is [{"args": ["4"], "expected": {"return": "SortedNumericDocValuesRangeQuery|[0, 2]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a single in-memory segment index three documents in order with indexed sorted numeric field f=[100, absent, 102]. Rewrite SortedNumericDocValuesField.newSlowRangeQuery(\"f\",0,250) and search in Sort.INDEXORDER."].

[Original evidence](<receipts/2e806fa7ec6e229146dfcbfd044845250be4fe17ce9f01760bad8816ae10904a.json>).


<a id="entries"></a>
### Public entries

<a id="entry-9be1f7f666aeb9a8a71b79db"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

