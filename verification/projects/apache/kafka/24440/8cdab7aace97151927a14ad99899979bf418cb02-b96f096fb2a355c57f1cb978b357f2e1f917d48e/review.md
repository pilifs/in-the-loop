# Proof Workflow review

Preserve epochs, assignments and protocol preference during classic-group conversion

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both are predicted to throw IllegalStateException naming T's UUID, partition 0 and the already-held epoch 10. No converted group returns. Both revisions returned `IllegalStateException|Cannot set the epoch of T-0 to 10 because the partition is still owned at epoch 10`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json) · candidate [`RC-fb2635c92b`](../../../../../review-candidates.md#rc-fb2635c92b)
- `q6` · Both are predicted to report [500,777] even though the coordinator received no update. The source classic member should still report 500. Both revisions returned `500|777|500`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json) · candidate [`RC-634238dbe7`](../../../../../review-candidates.md#rc-634238dbe7)

**Primary intent — the property holds on the parent and on the merge.**

**Parent `8cdab7aace97`.** The original JVM observation was `{"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]"}`.

**Landed revision `b96f096fb2a3`.** The original JVM observation was `{"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]"}`.

[Landed comparison](https://github.com/apache/kafka/compare/8cdab7aace97151927a14ad99899979bf418cb02...b96f096fb2a355c57f1cb978b357f2e1f917d48e) · [Submitted PR](https://github.com/apache/kafka/pull/24440) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both give epochs [10,10,10], membership [true,false,false], current epochs [10,−1,−1], names [range,roundrobin]. M's current assignment contains T/0 at epoch 10 and has no T/1 or T/2.

Convert the one-member group and read group epoch, target epoch, member epoch, target partition membership, current partition epochs and stored classic protocol names

A stable group's existing generation carries forward. Only T/0 was assigned and still exists. The two join preferences are retained for the classic member.

Falsifier — Target and current disagree on partition 0, a stale partition survives, or the returned preference order changes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/9983733ec8f938409b38cb0d28ebf080bda81a07a67d9230d42773e8c78816b3.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)
- **fix** · finite original JVM · matched. {"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)

### Variation · q2

Both return names [roundrobin,range]. The three epochs and both partition vectors remain exactly as in the intent.

Reverse only M's join protocol collection to [roundrobin,range], retaining both metadata byte arrays and the selected protocol range

Both subscriptions describe the same topic. Reordering preferences changes stored priority while leaving the previously assigned partitions and generation intact.

Falsifier — Either result rewrites the names in the original order or changes ownership or epochs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/faa10b2be5cd95185e9580da540e694d135d70ee9bbc8916eec74e576e66c765.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[roundrobin, range]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)
- **fix** · finite original JVM · matched. {"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[roundrobin, range]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)

### Control · q3

Both return M with epochs [10,10,10], names [range,roundrobin], target membership [false,false,false] and current epochs [−1,−1,−1].

Use Kafka's zero-length assignment bytes for an unsynced classic member, retaining the main subscription and protocol order

A joined member can have no assignment yet. Its membership metadata and subscription still exist.

Falsifier — A decoding error or any reported ownership.

Independent control — Independent expected readback: A joined member can have no assignment yet. Its membership metadata and subscription still exist.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/07782cae4e6a36f0feca535347b55341f921588cb832e272b57ce2f9bb395d02.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[10, 10, 10]|[false, false, false]|[-1, -1, -1]|[-1, -1, -1]|[range, roundrobin]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)
- **fix** · finite original JVM · matched. {"return": "[10, 10, 10]|[false, false, false]|[-1, -1, -1]|[-1, -1, -1]|[range, roundrobin]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)

### Challenge · q4

Both append these five records in order — M's subscription, G's epoch, M's target assignment, G's target-assignment metadata, M's current assignment. The first retains [range,roundrobin]. Both assignment records name only T/0. The group and assignment epochs are 10.

On the unchanged intent result call createConsumerGroupRecords into a fresh list and inspect the records and their payloads

Recovery needs the subscription and group metadata as well as both assignment views. A correct in-memory member alone cannot establish what will be replayed.

Falsifier — Missing, reordered or extra records, a different protocol order, or a persisted target/current partition missing from its counterpart.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/8aa21c64d6013f65ac734217ba1425adba898e1fa6d36c164b7ba3cef090e537.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "ConsumerGroupMemberMetadataKey=[range, roundrobin]|ConsumerGroupMetadataKey=10|ConsumerGroupTargetAssignmentMemberKey=[T[0]]|ConsumerGroupTargetAssignmentMetadataKey=10|ConsumerGroupCurrentMemberAssignmentKey=10/[T[0]]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)
- **fix** · finite original JVM · matched. {"return": "ConsumerGroupMemberMetadataKey=[range, roundrobin]|ConsumerGroupMetadataKey=10|ConsumerGroupTargetAssignmentMemberKey=[T[0]]|ConsumerGroupTargetAssignmentMetadataKey=10|ConsumerGroupCurrentMemberAssignmentKey=10/[T[0]]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)

### Remaining defect · q5

Both are predicted to throw IllegalStateException naming T's UUID, partition 0 and the already-held epoch 10. No converted group returns.

Add member N with the same two protocols and an otherwise valid serialized assignment containing T/0, also claimed by M. Convert the group.

A single partition can have at most one owner. The converter updates members independently at epoch 10. The second attempt to install that epoch for an already owned partition is rejected. The PR reserves single-owner resolution for later work.

Falsifier — Either conversion returns a group with one resolved owner or returns a group with two owners, or a different error occurs before the ownership conflict.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/aa1fcdd27dae09fea7b926384c03b18b42878c056c74d4c7c428a53a4bf157d0.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalStateException|Cannot set the epoch of T-0 to 10 because the partition is still owned at epoch 10"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalStateException|Cannot set the epoch of T-0 to 10 because the partition is still owned at epoch 10"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)

### Remaining defect · q6

Both are predicted to report [500,777] even though the coordinator received no update. The source classic member should still report 500.

Give M session timeout 500 ms. After conversion, retain the returned member, read its classicProtocolSessionTimeout(), call classicMemberMetadata().orElseThrow().setSessionTimeoutMs(777) on that member, then read the timeout again through the group's member lookup.

ConsumerGroupMember documents itself as immutable. Its public metadata accessor returns the stored mutable classic metadata value, and timeout lookup reads that value.

Falsifier — The setter cannot affect the converted member or its timeout still reads 500 after mutation.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/2e53e43fefcace53f4ddbb204b10bb2268b4d19f268f3eaba0a1cde8c12cbe58.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "500|777|500"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)
- **fix** · finite original JVM · matched. {"return": "500|777|500"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)

### Narrower obligation · q7

Both conversions throw UnsupportedOperationException during the metadata hash computation when sorting the rack list.

Convert the otherwise ordinary one-member group using the first adapter, whose valid partitions return immutable empty rack lists.

Kafka sorts the list supplied by TopicMetadata.partitionRacks. The earlier adapter returned List.of() and the KRaft implementation returns a mutable list for an existing partition.

Falsifier — A returned group, a different exception, or a failure outside the topic-hash sort.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/3ed17733e7db7ecf49ec89fc081111c3a3103c971118b3b44484a9461be58e0f.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "UnsupportedOperationException|sort=true|topicHash=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)
- **fix** · finite original JVM · matched. {"return": "UnsupportedOperationException|sort=true|topicHash=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)

### Formal obligation · general

Preserve epochs, assignments and protocol preference during classic-group conversion

All supported public inputs, configurations and operation histories at this entry.

The moved test checks a stable member and a separately recreated topic. In testBuild the expected target contains only foo although the current assignment contains foo and bar, and the assertions omit targetAssignment(). The recreated-topic test checks both maps. These tests motivate reading target, current and emitted records separately. The PR supplies no successful migration of overlapping owners. The duplicate-owner prediction is independent of which member the classic group visits first.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 50.1 minutes after submission.

Attempt `20261201-180000-java-pr-intake-2026-kafka-24440-cad6bb89` used an earlier registration. [Original execution](runs/20261201-180000-java-pr-intake-2026-kafka-24440-cad6bb89/execution.json)

The change-plan attempt `20261201-180000-java-pr-intake-2026-kafka-24440-cad6bb89` first stopped at Compare the parent readback for ['1'] with the registered prediction. Expected {'return': '[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]'}, observed {'throws': 'java.lang.UnsupportedOperationException'}. [Original receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-cad6bb89/change-plan/receipts/8cd8dc1c416cd87cf26a27f162e582afe026f89b1be731fcf7790fc68c4577d1.json)

[`20261201-180000-java-pr-intake-2026-kafka-24440-cad6bb89` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-kafka-24440-cad6bb89.json)

[Change-plan attempt 20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7.json)

## Setup limitation

Bind the offline Gradle runtime by whole-JAR digest to the independently rebuilt consumer inventory. The two archives differ. The retained-runtime task verifies and reuses the exact offline bytes.

- [First differing archive, both inventory receipts and the retained runtime](runtime-binding.json)

## Paired-check limitation

The change plan requires the original parent to satisfy its frozen prediction before it can qualify the change. The independent caller confirmed the differing parent result in this attempt. [First operation and receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24440-cad6bb89/change-plan/receipts/8cd8dc1c416cd87cf26a27f162e582afe026f89b1be731fcf7790fc68c4577d1.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/execution.json)

The first caller compilation found two Kafka enums named ClassicGroupState. The explicit coordinator import compiled on the same runtime. [First compiler diagnostic and classpath receipt](scaffolding.json) The first measured image supplied immutable empty rack lists. The six original histories now read real KRaft metadata built by applying the pinned topic, partition and broker record types. The immutable-list history has its own registration in q7.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
