## Preservation review

- Registered checks [6 established](#claim-a184e6b42c82cdf658b4f827).
- Control checks [1 established](#claim-69acb160a17f0e1ee5bc48b4).
- Allowed differences none recorded explicitly.
- Established [q1](#claim-a184e6b42c82cdf658b4f827). Convert the one-member group and read group epoch, target epoch, member epoch, target partition membership, current partition epochs and stored classic protocol names
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a184e6b42c82cdf658b4f827"></a>
**q1** · supplied deployments · established

The observation is Convert the one-member group and read group epoch, target epoch, member epoch, target partition membership, current partition epochs and stored classic protocol names.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "3d7bafe65e9a3ef8b93dec26963ac6b1003730a51ec3633b0be41ef6abb0d3b3"}.
The domain is [{"args": ["1"], "expected": {"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Convert the one-member group and read group epoch, target epoch, member epoch, target partition membership, current partition epochs and stored classic protocol names"].

[Original evidence](<receipts/9983733ec8f938409b38cb0d28ebf080bda81a07a67d9230d42773e8c78816b3.json>).

<a id="claim-874f37bcce9685ed47b34ee7"></a>
**q2** · supplied deployments · established

The observation is Reverse only M's join protocol collection to [roundrobin,range], retaining both metadata byte arrays and the selected protocol range.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "e923bdba550d7666f18d13a5638e944e72c9a288d86eb7ca948b8c1fb86751eb"}.
The domain is [{"args": ["2"], "expected": {"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[roundrobin, range]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only M's join protocol collection to [roundrobin,range], retaining both metadata byte arrays and the selected protocol range"].

[Original evidence](<receipts/faa10b2be5cd95185e9580da540e694d135d70ee9bbc8916eec74e576e66c765.json>).

<a id="claim-69acb160a17f0e1ee5bc48b4"></a>
**q3** · supplied deployments · established

The observation is Use Kafka's zero-length assignment bytes for an unsynced classic member, retaining the main subscription and protocol order.
The recorded intent is preserve, supplied by {"kind": "control", "record": "37a8174079c52a0f6a632ac5b64ee63455e71798e4c95db440ac1e3223674ad9"}.
The domain is [{"args": ["3"], "expected": {"return": "[10, 10, 10]|[false, false, false]|[-1, -1, -1]|[-1, -1, -1]|[range, roundrobin]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Kafka's zero-length assignment bytes for an unsynced classic member, retaining the main subscription and protocol order"].

[Original evidence](<receipts/07782cae4e6a36f0feca535347b55341f921588cb832e272b57ce2f9bb395d02.json>).

<a id="claim-3fca71f49dd0a954f016ebff"></a>
**q4** · supplied deployments · established

The observation is On the unchanged intent result call createConsumerGroupRecords into a fresh list and inspect the records and their payloads.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "d759ca835d011e76829dc407a4fe56f12efc404345efda106806094f5a58b4e3"}.
The domain is [{"args": ["4"], "expected": {"return": "ConsumerGroupMemberMetadataKey=[range, roundrobin]|ConsumerGroupMetadataKey=10|ConsumerGroupTargetAssignmentMemberKey=[T[0]]|ConsumerGroupTargetAssignmentMetadataKey=10|ConsumerGroupCurrentMemberAssignmentKey=10/[T[0]]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the unchanged intent result call createConsumerGroupRecords into a fresh list and inspect the records and their payloads"].

[Original evidence](<receipts/8aa21c64d6013f65ac734217ba1425adba898e1fa6d36c164b7ba3cef090e537.json>).

<a id="claim-1845708a02f0cbaef91fd2e2"></a>
**q5** · supplied deployments · established

The observation is Add member N with the same two protocols and an otherwise valid serialized assignment containing T/0, also claimed by M. Convert the group..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "ecdb1018b7a1ce7ba48c7e01510c583c04116241214b35c2598598ef6062824b"}.
The domain is [{"args": ["5"], "expected": {"return": "IllegalStateException|Cannot set the epoch of T-0 to 10 because the partition is still owned at epoch 10"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Add member N with the same two protocols and an otherwise valid serialized assignment containing T/0, also claimed by M. Convert the group."].

[Original evidence](<receipts/aa1fcdd27dae09fea7b926384c03b18b42878c056c74d4c7c428a53a4bf157d0.json>).

<a id="claim-89913527c8f57f20a5df2e53"></a>
**q6** · supplied deployments · established

The observation is Give M session timeout 500 ms. After conversion, retain the returned member, read its classicProtocolSessionTimeout(), call classicMemberMetadata().orElseThrow().setSessionTimeoutMs(777) on that member, then read the timeout again through the group's member lookup..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "343f8b31793b1d555ddba0d1b5ad9b27b6e9ad08a35110d750625b16a8147f4f"}.
The domain is [{"args": ["6"], "expected": {"return": "500|777|500"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Give M session timeout 500 ms. After conversion, retain the returned member, read its classicProtocolSessionTimeout(), call classicMemberMetadata().orElseThrow().setSessionTimeoutMs(777) on that member, then read the timeout again through the group's member lookup."].

[Original evidence](<receipts/2e53e43fefcace53f4ddbb204b10bb2268b4d19f268f3eaba0a1cde8c12cbe58.json>).

<a id="claim-d76c5b75f3473b62225a6175"></a>
**q7** · supplied deployments · established

The observation is Convert the otherwise ordinary one-member group using the first adapter, whose valid partitions return immutable empty rack lists..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "11e3bff6bb09cbaa5325dc1381e9af29bd6315515ac0838ee376e91d46bc2985"}.
The domain is [{"args": ["7"], "expected": {"return": "UnsupportedOperationException|sort=true|topicHash=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Convert the otherwise ordinary one-member group using the first adapter, whose valid partitions return immutable empty rack lists."].

[Original evidence](<receipts/3ed17733e7db7ecf49ec89fc081111c3a3103c971118b3b44484a9461be58e0f.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c8c9a19e943c257aba9a5eda"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

