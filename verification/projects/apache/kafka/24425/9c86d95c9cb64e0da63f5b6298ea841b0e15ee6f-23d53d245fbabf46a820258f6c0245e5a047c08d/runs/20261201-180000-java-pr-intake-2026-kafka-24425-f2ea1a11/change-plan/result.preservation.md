## Preservation review

- Registered checks [3 established](#claim-dc2abee4a1351bf9512cd591).
- Control checks [1 established](#claim-314658276a9afb79e25a72d5).
- Allowed differences [q8](#claim-835cfb6a69c3689c008e97e8).
  [q8](#claim-835cfb6a69c3689c008e97e8) applies {"allowedChanges": [{"expectedNew": {"return": "onMemberLeave[class java.lang.String, class java.lang.String, class java.lang.String]|[leave, empty]|0|0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ae0823366aab0a3e6f403725fc8c32cb69d51c0df82dd08b951ea7267f081c56"}.
- Established [q2](#claim-dc2abee4a1351bf9512cd591). Reverse only the order of replacement and completion of the old disconnect. Log leave but perform the identical replacement immediately after disconnect returns.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-dc2abee4a1351bf9512cd591"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of replacement and completion of the old disconnect. Log leave but perform the identical replacement immediately after disconnect returns..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "d01e33fa7fe3a8bfde5ab5bd7855f4cb307a3b3963213442313d8eda88725745"}.
The domain is [{"args": ["2"], "expected": {"return": "[leave, empty]|new|1|1|5"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of replacement and completion of the old disconnect. Log leave but perform the identical replacement immediately after disconnect returns."].

[Original evidence](<receipts/c5e8faae7ddf30fea65909a756fe39925a6c0b7c1a8e5367deeb30f5c0608a1b.json>).

<a id="claim-314658276a9afb79e25a72d5"></a>
**q3** · supplied deployments · established

The observation is Start with the same old session, disconnect an unknown ID and make no replacement.
The recorded intent is preserve, supplied by {"kind": "control", "record": "2d0bbe668f9ac7b6adb88c8f20f08726c1bf1d29fcab6bf96eed46815fd72ad3"}.
The domain is [{"args": ["3"], "expected": {"return": "[]|old|1|1|1|same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start with the same old session, disconnect an unknown ID and make no replacement"].

[Original evidence](<receipts/0aeaccf4a8d4e3f2aa24493835d046b1ae43242e904c57d3273fcb5dd2c9fb4f.json>).

<a id="claim-4de9b348d32629d3ed6a880c"></a>
**q7** · supplied deployments · established

The observation is Disconnect old, install new after return, then disconnect new after its successful installation..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "a178ec24b24562127af562ccaebe7c68f1af75209ffd0da68f48a339a6b9e689"}.
The domain is [{"args": ["7"], "expected": {"return": "[leave, empty, leave, empty]|absent|0|null|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Disconnect old, install new after return, then disconnect new after its successful installation."].

[Original evidence](<receipts/6044a138423cf0be736eac7a3cadf10fb8f06adea5b3ad23a4deab760283ad26.json>).

<a id="claim-835cfb6a69c3689c008e97e8"></a>
**q8** · supplied deployments · established

The observation is After a completed ordinary departure, inspect the public listener method and the recorded notifications and totals..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "onMemberLeave[class java.lang.String, class java.lang.String, class java.lang.String]|[leave, empty]|0|0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ae0823366aab0a3e6f403725fc8c32cb69d51c0df82dd08b951ea7267f081c56"}.
The domain is [{"args": ["8"], "expected": {"return": "onMemberLeave[class java.lang.String, class java.lang.String]|[leave, empty]|0|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After a completed ordinary departure, inspect the public listener method and the recorded notifications and totals."].

[Original evidence](<receipts/968b00daeae3011acd7ae4e44885b3f02046a909e7585472ca84657529d3482d.json>).


<a id="entries"></a>
### Public entries

<a id="entry-6a53d7f4511906967a424c62"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

