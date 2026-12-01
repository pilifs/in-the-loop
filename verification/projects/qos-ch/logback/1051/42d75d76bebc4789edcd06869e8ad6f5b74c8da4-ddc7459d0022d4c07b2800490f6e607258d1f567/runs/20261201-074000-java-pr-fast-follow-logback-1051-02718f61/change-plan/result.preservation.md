## Preservation review

- Registered checks [6 established](#claim-97bb4f387f3de49c454e88af).
- Control checks [1 established](#claim-a3745160060401aad8b77bae).
- Allowed differences [q1](#claim-97bb4f387f3de49c454e88af), [q2](#claim-636dc72a9bdb9102e5bf4bc4), [q4](#claim-16edf94e37a0d59473748afc), [q5](#claim-2fae9a21d664b15ab9e4a47e), [q6](#claim-124a580b0670bad7f8f06fc5), [q7](#claim-bb5760b84052da51a7743502).
  [q1](#claim-97bb4f387f3de49c454e88af) applies {"allowedChanges": [{"expectedNew": {"return": "HALF_DAY,2026-01-02T12:00:00Z"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ead0888538c4b4984e60a7d015b1a1e6d7d04a98c09ba62bc8cedab92c65ab51"}.
  [q2](#claim-636dc72a9bdb9102e5bf4bc4) applies {"allowedChanges": [{"expectedNew": {"return": "HALF_DAY,2026-01-03T00:00:00Z"}, "input": 0}]}. Source {"kind": "selected claim", "record": "14101369136193dc88315691f03f853388f85d9f4dabcffcf2ffb915f425a34a"}.
  [q4](#claim-16edf94e37a0d59473748afc) applies {"allowedChanges": [{"expectedNew": {"return": "3,[2026-01-02T12:00:00Z, 2026-01-03T00:00:00Z, 2026-01-03T12:00:00Z]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "aac8dde28beb6663a639166fc46968c6b28096c0599b1030cf30e97ec3967854"}.
  [q5](#claim-2fae9a21d664b15ab9e4a47e) applies {"allowedChanges": [{"expectedNew": {"return": "2026-03-08T17:00:00Z"}, "input": 0}]}. Source {"kind": "selected claim", "record": "df360e25f1827501f7ea7d94bf3d048a995596ac29be65d2e0bacf803253d011"}.
  [q6](#claim-124a580b0670bad7f8f06fc5) applies {"allowedChanges": [{"expectedNew": {"return": "same"}, "input": 0}]}. Source {"kind": "selected claim", "record": "649029e2623d4b29f0bc28b5931374958610e7cb383fae49313a222209ee9a22"}.
  [q7](#claim-bb5760b84052da51a7743502) applies {"allowedChanges": [{"expectedNew": {"return": "true,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b6ea30217b80e110e38a7472dae3485ddb68220881f457e594d90f82bfba3455"}.
- Established [q1](#claim-97bb4f387f3de49c454e88af). Start at 2026-01-02T11:59:59Z.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-97bb4f387f3de49c454e88af"></a>
**q1** · supplied deployments · established

The observation is Start at 2026-01-02T11:59:59Z..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "HALF_DAY,2026-01-02T12:00:00Z"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ead0888538c4b4984e60a7d015b1a1e6d7d04a98c09ba62bc8cedab92c65ab51"}.
The domain is [{"args": ["1"], "expected": {"return": "TOP_OF_DAY,2026-01-03T00:00:00Z"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start at 2026-01-02T11:59:59Z."].

[Original evidence](<receipts/daf5895895e6f6c5461d7131bd590fda89fa219c27a9536b0bd51b4f0b093b56.json>).

<a id="claim-636dc72a9bdb9102e5bf4bc4"></a>
**q2** · supplied deployments · established

The observation is Change only the start instant to 2026-01-02T12:00:00Z, exactly on the boundary..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "HALF_DAY,2026-01-03T00:00:00Z"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "14101369136193dc88315691f03f853388f85d9f4dabcffcf2ffb915f425a34a"}.
The domain is [{"args": ["2"], "expected": {"return": "TOP_OF_DAY,2026-01-03T00:00:00Z"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the start instant to 2026-01-02T12:00:00Z, exactly on the boundary."].

[Original evidence](<receipts/30302c15ece127a8a598139d2216013fe16e52e1730ca6ff04b6dc3f5028a2d6.json>).

<a id="claim-a3745160060401aad8b77bae"></a>
**q3** · supplied deployments · established

The observation is Use pattern yyyy-MM-dd with the original morning instant..
The recorded intent is preserve, supplied by {"kind": "control", "record": "ebaa0bde36de6f126f35d163cc7f63933c665c3351dfb584ed347c41a05caf26"}.
The domain is [{"args": ["3"], "expected": {"return": "TOP_OF_DAY,2026-01-03T00:00:00Z"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use pattern yyyy-MM-dd with the original morning instant."].

[Original evidence](<receipts/16e36a2bb46c636c145a225d320730cc4749caa40ad7979a0f95f8cbd43c9fc7.json>).

<a id="claim-16edf94e37a0d59473748afc"></a>
**q4** · supplied deployments · established

The observation is Use the AM/PM pattern. Call periodBarriersCrossed on January 2 00:00Z to January 3 12:00Z and independently enumerate the successive triggers..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "3,[2026-01-02T12:00:00Z, 2026-01-03T00:00:00Z, 2026-01-03T12:00:00Z]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "aac8dde28beb6663a639166fc46968c6b28096c0599b1030cf30e97ec3967854"}.
The domain is [{"args": ["4"], "expected": {"return": "1,[2026-01-03T00:00:00Z]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the AM/PM pattern. Call periodBarriersCrossed on January 2 00:00Z to January 3 12:00Z and independently enumerate the successive triggers."].

[Original evidence](<receipts/bd06820019cbbd74c9935ca1078611e4338ee2e05b275dc3bea7d6aba3c561f5.json>).

<a id="claim-2fae9a21d664b15ab9e4a47e"></a>
**q5** · supplied deployments · established

The observation is Use America/New_York, the same AM/PM pattern, and 2026-03-08T05:00Z, local midnight on the spring-forward day. Read the next trigger in local time..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2026-03-08T17:00:00Z"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "df360e25f1827501f7ea7d94bf3d048a995596ac29be65d2e0bacf803253d011"}.
The domain is [{"args": ["5"], "expected": {"return": "2026-03-09T04:00:00Z"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use America/New_York, the same AM/PM pattern, and 2026-03-08T05:00Z, local midnight on the spring-forward day. Read the next trigger in local time."].

[Original evidence](<receipts/0e71cd22784e3a8891c8cbc553000c38308f413b141af940f4f49404465b13ae.json>).

<a id="claim-124a580b0670bad7f8f06fc5"></a>
**q6** · supplied deployments · established

The observation is At 2026-01-02T00:00Z, call getEndOfNextNthPeriod(start, 1_073_741_824) with the AM/PM pattern..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "same"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "649029e2623d4b29f0bc28b5931374958610e7cb383fae49313a222209ee9a22"}.
The domain is [{"args": ["6"], "expected": {"return": "later"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "At 2026-01-02T00:00Z, call getEndOfNextNthPeriod(start, 1_073_741_824) with the AM/PM pattern."].

[Original evidence](<receipts/47c5a96d280cd965a804659993a706eb78fce6abca4835ac9b62d6a23752d8e0.json>).

<a id="claim-bb5760b84052da51a7743502"></a>
**q7** · supplied deployments · established

The observation is Construct RollingCalendar("EEE-a", UTC, Locale.US). Read isCollisionFree() and independently format two consecutive Mondays at 09:00 UTC with the same Java date pattern..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b6ea30217b80e110e38a7472dae3485ddb68220881f457e594d90f82bfba3455"}.
The domain is [{"args": ["7"], "expected": {"return": "false,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Construct RollingCalendar(\"EEE-a\", UTC, Locale.US). Read isCollisionFree() and independently format two consecutive Mondays at 09:00 UTC with the same Java date pattern."].

[Original evidence](<receipts/d0e7e9da4acd180f1d5c5df1d9ea8aefc3e3b854752b8062d2ceac93d2ba9c88.json>).


<a id="entries"></a>
### Public entries

<a id="entry-1b091c3a263fc589fd7e12f0"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

