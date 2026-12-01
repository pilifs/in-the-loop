## Preservation review

- Registered checks [4 blocked, 1 established](#claim-1414636d0ec2f4077f34b0f4).
- Control checks [1 blocked](#claim-34f8f7c59e0970026b858635).
- Allowed differences none recorded explicitly.
- Established [q5](#claim-3d59b9c2321e74badf2d61ae). Add member N with the same two protocols and an otherwise valid serialized assignment containing T/0, also claimed by M. Convert the group.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-1414636d0ec2f4077f34b0f4"></a>
**q1** · supplied deployments · blocked

The observation is Convert the one-member group and read group epoch, target epoch, member epoch, target partition membership, current partition epochs and stored classic protocol names.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "3d7bafe65e9a3ef8b93dec26963ac6b1003730a51ec3633b0be41ef6abb0d3b3"}.
The domain is [{"args": ["1"], "expected": {"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Convert the one-member group and read group epoch, target epoch, member epoch, target partition membership, current partition epochs and stored classic protocol names"].
First missing evidence: 0.

[Original evidence](<receipts/8cd8dc1c416cd87cf26a27f162e582afe026f89b1be731fcf7790fc68c4577d1.json>).

<a id="claim-6437e4a7dd5e42c186f224cd"></a>
**q2** · supplied deployments · blocked

The observation is Reverse only M's join protocol collection to [roundrobin,range], retaining both metadata byte arrays and the selected protocol range.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "e923bdba550d7666f18d13a5638e944e72c9a288d86eb7ca948b8c1fb86751eb"}.
The domain is [{"args": ["2"], "expected": {"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[roundrobin, range]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only M's join protocol collection to [roundrobin,range], retaining both metadata byte arrays and the selected protocol range"].
First missing evidence: 0.

[Original evidence](<receipts/8750bbd865a094fce1f5e73dc60495d186e295c9d9acd116347aa0418629ea85.json>).

<a id="claim-34f8f7c59e0970026b858635"></a>
**q3** · supplied deployments · blocked

The observation is Use Kafka's zero-length assignment bytes for an unsynced classic member, retaining the main subscription and protocol order.
The recorded intent is preserve, supplied by {"kind": "control", "record": "37a8174079c52a0f6a632ac5b64ee63455e71798e4c95db440ac1e3223674ad9"}.
The domain is [{"args": ["3"], "expected": {"return": "[10, 10, 10]|[false, false, false]|[-1, -1, -1]|[-1, -1, -1]|[range, roundrobin]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Kafka's zero-length assignment bytes for an unsynced classic member, retaining the main subscription and protocol order"].
First missing evidence: 0.

[Original evidence](<receipts/17bf0fb2814946f5075443f97df984e535f0ff638c8197981bcffd2b00422417.json>).

<a id="claim-837e06c83f98601ab819f276"></a>
**q4** · supplied deployments · blocked

The observation is On the unchanged intent result call createConsumerGroupRecords into a fresh list and inspect the records and their payloads.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "d759ca835d011e76829dc407a4fe56f12efc404345efda106806094f5a58b4e3"}.
The domain is [{"args": ["4"], "expected": {"return": "ConsumerGroupMemberMetadataKey=[range, roundrobin]|ConsumerGroupMetadataKey=10|ConsumerGroupTargetAssignmentMemberKey=[T[0]]|ConsumerGroupTargetAssignmentMetadataKey=10|ConsumerGroupCurrentMemberAssignmentKey=10/[T[0]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the unchanged intent result call createConsumerGroupRecords into a fresh list and inspect the records and their payloads"].
First missing evidence: 0.

[Original evidence](<receipts/3f5bd9ba98e7555492716924ee67abdf08998a3ec37ef7965dd99c8da216fb83.json>).

<a id="claim-3d59b9c2321e74badf2d61ae"></a>
**q5** · supplied deployments · established

The observation is Add member N with the same two protocols and an otherwise valid serialized assignment containing T/0, also claimed by M. Convert the group..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "ecdb1018b7a1ce7ba48c7e01510c583c04116241214b35c2598598ef6062824b"}.
The domain is [{"args": ["5"], "expected": {"return": "IllegalStateException|Cannot set the epoch of T-0 to 10 because the partition is still owned at epoch 10"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Add member N with the same two protocols and an otherwise valid serialized assignment containing T/0, also claimed by M. Convert the group."].

[Original evidence](<receipts/a478c17076f1fe02633d933582df5bbabda188ba04c27ec5a8fb0c4ef2117bf2.json>).

<a id="claim-efcbcae16d1f3515c0ef4e70"></a>
**q6** · supplied deployments · blocked

The observation is Give M session timeout 500 ms. After conversion, retain the returned member, read its classicProtocolSessionTimeout(), call classicMemberMetadata().orElseThrow().setSessionTimeoutMs(777) on that member, then read the timeout again through the group's member lookup..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "343f8b31793b1d555ddba0d1b5ad9b27b6e9ad08a35110d750625b16a8147f4f"}.
The domain is [{"args": ["6"], "expected": {"return": "500|777|500"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Give M session timeout 500 ms. After conversion, retain the returned member, read its classicProtocolSessionTimeout(), call classicMemberMetadata().orElseThrow().setSessionTimeoutMs(777) on that member, then read the timeout again through the group's member lookup."].
First missing evidence: 0.

[Original evidence](<receipts/1153a92e6336a850c1fb45a3ffb9bac3e5a04d2eb3de28c6fc5f622057c0346b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-eab724315903532d5858ebae"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

