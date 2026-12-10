## Preservation review

- Registered checks [4 established](#claim-f3bb4473df3623f968f68e4d).
- Control checks [2 established](#claim-1f0636fb36178a609443624f).
- Allowed differences [Q1](#claim-f3bb4473df3623f968f68e4d), [Q2](#claim-c7567876a2a3e64f349946fc), [Q4](#claim-a84431e07bae1948a31f6e47).
  [Q1](#claim-f3bb4473df3623f968f68e4d) applies {"allowedChanges": [{"expectedNew": {"return": "2/0/2/false/[blue, blue] -> 0/0/0/true/[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4fd3606b0a7fa3855a8cbae9bfbba80f5c3843ac7b0ae73d21880709869056da"}.
  [Q2](#claim-c7567876a2a3e64f349946fc) applies {"allowedChanges": [{"expectedNew": {"return": "2/0/2/false/[blue, blue] -> 0/0/0/true/[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "17b03f36a594506d161512fb2f00683e8fccb0d1563ef5e819cea327f97411bc"}.
  [Q4](#claim-a84431e07bae1948a31f6e47) applies {"allowedChanges": [{"expectedNew": {"return": "k/0/0/java.util.ConcurrentModificationException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3e92ccd0e0b3e14d8893421c6a434687ae05c24b651c388e8a57f2bebe9dbe21"}.
- Established [Q1](#claim-f3bb4473df3623f968f68e4d). Add red × 3 then blue × 2 to HashMultiSet. Remove the named groups in red, blue order, using uniqueSet then entrySet. Read size, red count, blue count, isEmpty and the whole toArray after each removal.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-f3bb4473df3623f968f68e4d"></a>
**Q1** · supplied deployments · established

The observation is Add red × 3 then blue × 2 to HashMultiSet. Remove the named groups in red, blue order, using uniqueSet then entrySet. Read size, red count, blue count, isEmpty and the whole toArray after each removal..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2/0/2/false/[blue, blue] -> 0/0/0/true/[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4fd3606b0a7fa3855a8cbae9bfbba80f5c3843ac7b0ae73d21880709869056da"}.
The domain is [{"args": ["0"], "expected": {"return": "5/0/2/false/[blue, blue, null, null, null] -> 5/0/0/true/[null, null, null, null, null]"}}]. Recorded assumptions are ["Add red × 3 then blue × 2 to HashMultiSet. Remove the named groups in red, blue order, using uniqueSet then entrySet. Read size, red count, blue count, isEmpty and the whole toArray after each removal."].

[Original evidence](<receipts/3174474bfe796423c996600410587ac082ffcd42002bc4bde99ecdc48fd81bf2.json>).

<a id="claim-c7567876a2a3e64f349946fc"></a>
**Q2** · supplied deployments · established

The observation is Repeat Q1 changing only the view order to entrySet then uniqueSet. Keep the receiver, red then blue targets, multiplicities, and readback points fixed..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2/0/2/false/[blue, blue] -> 0/0/0/true/[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "17b03f36a594506d161512fb2f00683e8fccb0d1563ef5e819cea327f97411bc"}.
The domain is [{"args": ["1"], "expected": {"return": "5/0/2/false/[blue, blue, null, null, null] -> 5/0/0/true/[null, null, null, null, null]"}}]. Recorded assumptions are ["Repeat Q1 changing only the view order to entrySet then uniqueSet. Keep the receiver, red then blue targets, multiplicities, and readback points fixed."].

[Original evidence](<receipts/be71dcd18e03ab0937bb24e564e09dad6c2e5204826f2496468cfc3bc55a9011.json>).

<a id="claim-1f0636fb36178a609443624f"></a>
**Q3** · supplied deployments · established

The observation is Use the Q1 seed. Call remove("red",3), snapshot, remove("blue",2), snapshot..
The recorded intent is preserve, supplied by {"kind": "control", "record": "cfb4038cd8af0d85097e87e01b9492989258c0a921abb8f590ae15252d68b3c5"}.
The domain is [{"args": ["direct-groups"], "expected": {"return": "2/0/2/false/[blue, blue] -> 0/0/0/true/[]"}}]. Recorded assumptions are ["Use the Q1 seed. Call remove(\"red\",3), snapshot, remove(\"blue\",2), snapshot."].

[Original evidence](<receipts/9307e959db04186cc2ceaef43fdd6ea49cf5de39563a7537096faa70025f4591.json>).

<a id="claim-a84431e07bae1948a31f6e47"></a>
**Q4** · supplied deployments · established

The observation is Seed k × 3. Advance an ordinary reader once. A fresh entrySet iterator advances and removes k. Read size and getCount(k), then call reader.next()..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "k/0/0/java.util.ConcurrentModificationException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3e92ccd0e0b3e14d8893421c6a434687ae05c24b651c388e8a57f2bebe9dbe21"}.
The domain is [{"args": ["view-writer"], "expected": {"return": "k/3/0/k"}}]. Recorded assumptions are ["Seed k × 3. Advance an ordinary reader once. A fresh entrySet iterator advances and removes k. Read size and getCount(k), then call reader.next()."].

[Original evidence](<receipts/dc5649f26f7e67b7a96514baecdf5d0d0ae496aa95305c27cff1ced0fb1a0ad5.json>).

<a id="claim-f0caba0f4f13f114a872f3fa"></a>
**Q5** · supplied deployments · established

The observation is Seed k × 3 and prime reader.next(). Call owner.remove("k",1), read size and count, then reader.next()..
The recorded intent is preserve, supplied by {"kind": "control", "record": "51dfff50938362120508717144a6fe6f988fc90cf91a20926cf95b42b77fdaf0"}.
The domain is [{"args": ["direct-writer"], "expected": {"return": "k/2/2/java.util.ConcurrentModificationException"}}]. Recorded assumptions are ["Seed k × 3 and prime reader.next(). Call owner.remove(\"k\",1), read size and count, then reader.next()."].

[Original evidence](<receipts/59b5f8f1f354c327e560ed64c6d280cde5c50a752d98f63e4cc573f5e10886e6.json>).

<a id="claim-ee85fe99c2b2a930413c09ec"></a>
**Q6** · supplied deployments · established

The observation is Repeat Q5, using a separate ordinary iterator's next() and remove() as the one-copy writer. Both iterators are used on the same thread..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "cd88de905aa83051f8188ea20005904038a8ae20e65a0e417f36549998033307"}.
The domain is [{"args": ["occurrence-writer"], "expected": {"return": "k/2/2/k"}}]. Recorded assumptions are ["Repeat Q5, using a separate ordinary iterator's next() and remove() as the one-copy writer. Both iterators are used on the same thread."].

[Original evidence](<receipts/d4d1888e647f92ffe49296b401a177a5fd83200cd829e9f45e6a8bcd31a2ba46.json>).


<a id="entries"></a>
### Public entries

<a id="entry-2d7d1afb6a66b5450477cdbe"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

